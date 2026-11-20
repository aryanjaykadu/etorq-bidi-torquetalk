"""A — full-tyre FEA chain, end to end: ANSYS runs for both structures, then A3-A7 post-processing.

  python -m tyre_fea.run_all            (solves only what is missing; ANSYS Student: one job at a time)
Outputs tyre_fea/out/summary.json, tyre_fea/out/A_full_tyre.png, tyre_fea/out/A_thermal.png
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from . import materials, post, slip_wear, thermal
from .model import TyreModel

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)
MESH = dict(n_s=22, n_fine=26, n_coarse=26, substeps=40)
FZ_WORK = 1305.0
RATED = {"baseline": 2080.0, "spine": 2315.0}            # LI 54 = 212 kg, LI 58 = 236 kg
CORD_BREAK = {"nylon": 230.0, "aramid": 560.0}           # N per cord (1400 dtex/2 nylon 6,6; 1670 dtex/2 aramid)
SPEED = 50.0
PALETTE = {"baseline": "#8E8E93", "spine": "#6C5CE7"}
LABEL = {"baseline": "ICE baseline 54J", "spine": "Equa 58J (Spine)"}


def solve(force=False):
    runs = {}
    for s in ("baseline", "spine"):
        tm = TyreModel(f"full_{s}", structure=s, fz_work=FZ_WORK, fz_rated=RATED[s], **MESH)
        info = tm.run(force=force)
        print(s, "solved" if info["ok"] else "FAILED", info.get("solve_s"), "s", flush=True)
        runs[s] = post.load(f"full_{s}")
    return runs


def inflation(r):
    tm = r["model"]; m = tm.build(); nid = m["nid"]; d = r["disp_infl"]
    th = np.array(m["thetas"]); j = int(np.argmin(np.abs(th - 180)))
    crown = d[nid(0, 4, j) - 1]
    side = max(abs(d[nid(i, 4, j) - 1][1]) for i in range(tm.n_s + 1))
    return {"crown_growth_mm": float(crown[2]), "section_width_growth_mm": 2 * side}


def main(force=False):
    runs = solve(force)
    S = {"structures": {}, "rolling_resistance": {}, "thermal": {}, "wear": {}, "inputs": {
        "working_load_N": FZ_WORK, "rated_load_N": RATED, "pressure_bar": 2.25, "speed_kmh": SPEED,
        "materials": "literature-typical (see materials.json)", "mesh": MESH}}
    for s, r in runs.items():
        lc = post.load_curve(r)
        dw, dr = post.at_load(r, FZ_WORK), post.at_load(r, RATED[s])
        f1, f2 = FZ_WORK * 0.9, FZ_WORK * 1.1
        k_tan = (f2 - f1) / (post.at_load(r, f2) - post.at_load(r, f1))
        fp = post.footprint(r, FZ_WORK)
        ci, cw, cr = post.cord_tension(r), post.cord_tension(r, FZ_WORK), post.cord_tension(r, RATED[s])
        sf = {}
        for kind, ply in (("carcass", "nylon"), ("breaker", "aramid")):
            if kind in cr:
                sf[kind] = round(CORD_BREAK[ply] / cr[kind]["max_tension_N_per_cord"], 1)
        S["structures"][s] = {
            "label": LABEL[s], "max_load_reached_N": float(lc["fz"][lc["valid"]].max()),
            "rated_extrapolated_pct": max(0.0, 100 * (RATED[s] / float(lc["fz"][lc["valid"]].max()) - 1)),
            "deflection_work_mm": dw, "deflection_rated_mm": dr, "deflection_ratio_rated": dr / 81.0,
            "vertical_stiffness_N_per_mm": k_tan, "inflation": inflation(r),
            "footprint": {k: fp[k] for k in ("length_mm", "width_mm", "area_mm2", "p_mean_MPa", "p_max_MPa", "fz_from_pressure_N", "fz_snap_N")},
            "cords": {"inflated": ci, "working": cw, "rated": cr, "safety_factor_rated": sf},
            "longitudinal": slip_wear.longitudinal(r, FZ_WORK)}
    combos = {"ICE baseline (CB compound, 2-ply)": ("baseline", "baseline"),
              "Spine structure, CB compound": ("spine", "baseline"),
              "Equa (CoolCore + Spine)": ("spine", "coolcore")}
    for name, (s, c) in combos.items():
        rr = post.rolling_resistance(runs[s], c, FZ_WORK)
        S["rolling_resistance"][name] = {"RRC": rr["RRC"], "F_rr_N": rr["F_rr_N"], "share": rr["share"]}
    b = S["rolling_resistance"]["ICE baseline (CB compound, 2-ply)"]["RRC"]
    for v in S["rolling_resistance"].values():
        v["vs_baseline_pct"] = 100 * (v["RRC"] / b - 1)
    th = {}
    for name, (s, c, rim) in {"ICE tyre on ICE wheel (rim 45 C)": ("baseline", "baseline", 45.0),
                              "ICE tyre on EV hub motor (rim 75 C)": ("baseline", "baseline", 75.0),
                              "Equa on EV hub motor (rim 75 C)": ("spine", "coolcore", 75.0)}.items():
        t = thermal.steady_temperature(runs[s], c, FZ_WORK, SPEED, rim, tag=name.split()[0].lower() + str(int(rim)))
        th[name] = t
        S["thermal"][name] = {k: t[k] for k in ("crown_max_C", "belt_edge_max_C", "max_C", "cavity_C", "heat_W", "iterations")}
        S["thermal"][name]["RRC_hot"] = t["rr"]["RRC"]
    S["wear"] = slip_wear.wear_life(runs["baseline"], runs["spine"], FZ_WORK)
    (OUT / "summary.json").write_text(json.dumps(S, indent=1, default=float))
    print(json.dumps(S, indent=1, default=float))
    figures(runs, S, th)


def figures(runs, S, th):
    plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10.5, "axes.spines.top": False, "axes.spines.right": False})
    fig = plt.figure(figsize=(15, 9.2))
    fig.suptitle("Equa 90/90-12: full-tyre FEA (ANSYS MAPDL) · inflation 2.25 bar · working load 1305 N",
                 x=0.02, ha="left", fontsize=15, fontweight="bold")
    ax = fig.add_subplot(2, 3, 1)
    for s, r in runs.items():
        lc = post.load_curve(r)
        m = (((lc["t"] > 1.0001) & (lc["t"] <= 2.0001)) | (lc["t"] > 4.0001)) & lc["valid"] & (lc["defl"] > -0.5)
        o = np.argsort(lc["fz"][m])
        ax.plot(lc["defl"][m][o], lc["fz"][m][o] / 1000, color=PALETTE[s], lw=2.2, label=LABEL[s])
        ax.plot(S["structures"][s]["deflection_rated_mm"], RATED[s] / 1000, "o", color=PALETTE[s])
    ax.axhline(FZ_WORK / 1000, color="#C7C7CC", ls=":"); ax.set_xlabel("deflection (mm)"); ax.set_ylabel("wheel load (kN)")
    ax.set_title("A3 · Load vs deflection (dots: rated load)", loc="left", fontweight="bold"); ax.legend(frameon=False)
    for k, s in enumerate(("baseline", "spine")):
        ax = fig.add_subplot(2, 3, 2 + k)
        fp = post.footprint(runs[s], FZ_WORK)
        x, y, p = fp["x"], fp["y"], fp["p"]
        sc = ax.scatter(np.r_[x, x], np.r_[y, -y], c=np.r_[p, p], cmap="magma", s=18, marker="s", vmin=0, vmax=0.6)
        ax.set_aspect("equal"); ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
        ax.set_title(f"A3 · Footprint, {LABEL[s]}\n{fp['length_mm']:.0f} × {fp['width_mm']:.0f} mm, mean {fp['p_mean_MPa']:.2f} MPa",
                     loc="left", fontweight="bold", fontsize=10)
        fig.colorbar(sc, ax=ax, shrink=0.8, label="contact pressure (MPa)")
    ax = fig.add_subplot(2, 3, 4)
    names = list(S["rolling_resistance"]); vals = [S["rolling_resistance"][n]["RRC"] * 1000 for n in names]
    cols = ["#8E8E93", "#3BA8FF", "#6C5CE7"]
    bars = ax.barh(range(len(names)), vals, color=cols)
    for bi, n in zip(bars, names):
        d = S["rolling_resistance"][n]["vs_baseline_pct"]
        ax.text(bi.get_width() * 1.01, bi.get_y() + bi.get_height() / 2, f"{bi.get_width():.2f}" + (f"  ({d:+.0f} %)" if abs(d) > 0.1 else ""), va="center")
    ax.set_yticks(range(len(names)), [n.replace(" (", "\n(") for n in names]); ax.invert_yaxis()
    ax.set_xlabel("rolling resistance coefficient (kg/t)"); ax.set_xlim(0, max(vals) * 1.35)
    ax.set_title("A4 · Rolling resistance (strain-amplitude, 60 °C)", loc="left", fontweight="bold")
    ax = fig.add_subplot(2, 3, 5)
    kap = np.linspace(0, 0.15, 200)
    for s, pat in (("baseline", "directional"), ("spine", "balance")):
        lg = S["structures"][s]["longitudinal"]
        for dr, ls in (("drive", "-"), ("regen", "--")):
            ck = lg[f"{pat}_{dr}"]["C_kappa_N"]
            ax.plot(kap * 100, [slip_wear.fiala(ck, 0.45, FZ_WORK, k) for k in kap], ls, color=PALETTE[s], lw=2,
                    label=f"{LABEL[s]} {dr} (C/Fz {ck / FZ_WORK:.1f})")
    ax.set_xlabel("slip (%)"); ax.set_ylabel("Fx (N), wet μ 0.45"); ax.legend(frameon=False, fontsize=8.5)
    ax.set_title("A6 · Force vs slip, drive vs regen", loc="left", fontweight="bold")
    ax = fig.add_subplot(2, 3, 6); ax.axis("off")
    w = S["wear"]; st = S["structures"]
    lines = [("A2 · Inflation (Equa)", f"crown {st['spine']['inflation']['crown_growth_mm']:+.2f} mm, section width {st['spine']['inflation']['section_width_growth_mm']:+.2f} mm"),
             ("A3 · Rated-load deflection", f"{LABEL['baseline']}: {st['baseline']['deflection_rated_mm']:.1f} mm  |  Equa: {st['spine']['deflection_rated_mm']:.1f} mm"),
             ("A3 · Cord safety factor (rated)", f"carcass {st['spine']['cords']['safety_factor_rated'].get('carcass', '–')} · breaker {st['spine']['cords']['safety_factor_rated'].get('breaker', '–')}"),
             ("A5 · Crown temperature, 50 km/h", "\n".join(f"{k.split(' (')[0]}: {v['crown_max_C']:.0f} °C" for k, v in S["thermal"].items())),
             ("A7 · Tread life", f"Equa / baseline = {w['life_ratio_equa_over_base']:.2f}× (friction energy {w['friction_energy_ratio_base_over_equa']:.2f}×, rib peak {w['rib_peak_base']:.2f}→{w['rib_peak_equa']:.2f})")]
    yy = 0.95
    for h, t in lines:
        ax.text(0, yy, h, fontweight="bold", fontsize=10.5, color="#6C5CE7"); ax.text(0, yy - 0.075, t, fontsize=9.5, wrap=True)
        yy -= 0.19 if not h.startswith("A5") else 0.27
    fig.text(0.02, 0.01, "Rubber data literature-typical (not our compounds' lab data); cords computed from dtex/epdm/modulus. "
             "Smeared tread; block behaviour from the tread-block study.", fontsize=8.5, color="#6E6E73")
    fig.tight_layout(rect=(0, 0.02, 1, 0.95)); fig.savefig(OUT / "A_full_tyre.png", dpi=140)
    # thermal maps
    fig, axs = plt.subplots(1, len(th), figsize=(15, 4.8))
    for ax, (name, t) in zip(axs, th.items()):
        s = "spine" if name.startswith("Equa") else "baseline"
        phis, R, Y = runs[s]["model"].section()
        T = np.array(t["T_nodes"])
        from matplotlib.collections import PolyCollection
        polys, vals = [], []
        for i in range(R.shape[0] - 1):
            for l in range(R.shape[1] - 1):
                for sg in (1, -1):
                    polys.append([(sg * Y[i, l], R[i, l]), (sg * Y[i + 1, l], R[i + 1, l]),
                                  (sg * Y[i + 1, l + 1], R[i + 1, l + 1]), (sg * Y[i, l + 1], R[i, l + 1])])
                    vals.append(T[i:i + 2, l:l + 2].mean())
        tc = PolyCollection(polys, array=np.array(vals), cmap="inferno", edgecolors="face", linewidths=0.3)
        tc.set_clim(35, 85); ax.add_collection(tc); ax.autoscale_view()
        ax.set_aspect("equal"); ax.set_title(f"{name}\ncrown max {t['crown_max_C']:.0f} °C", fontsize=10, loc="left", fontweight="bold")
        ax.set_xlabel("y (mm)"); ax.set_ylabel("r (mm)")
    fig.colorbar(tc, ax=axs, shrink=0.85, label="°C")
    fig.suptitle(f"A5 · Steady temperature at {SPEED:.0f} km/h, 35 °C ambient, working load (ANSYS PLANE55, tan δ(T) iterated)",
                 x=0.02, ha="left", fontweight="bold")
    fig.savefig(OUT / "A_thermal.png", dpi=140)


if __name__ == "__main__":
    main(force="--force" in sys.argv)
