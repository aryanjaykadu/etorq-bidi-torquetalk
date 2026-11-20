"""Structure sweep at the recommended 2.0 bar: close the last ride gap with breaker width and sidewall stiffness.

Variants (full-tyre ANSYS FEA, same mesh and load steps as the pressure sweep):
  breaker half-angle 55 deg (current, ~67 mm wide) / 45 deg (~58 mm) / 35 deg (~47 mm), sidewall modulus 100 % / 75 %.
Same checks: rough-road dynamic tyre load (quarter-car, hub motor, ISO C) vs the ICE baseline at 2.25 bar, deflection at
the LI 58 rated load vs the baseline's at LI 54, rolling resistance, crown temperature, and cord tension at rated load.
  python -m tyre_fea.breaker_sweep
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tyre_fea import post, thermal  # noqa: E402
from tyre_fea.model import CARC_A_Y, TyreModel  # noqa: E402
from tyre_fea.pressure_sweep import ride  # noqa: E402
from tyre_fea.run_all import FZ_WORK, MESH, RATED, SPEED  # noqa: E402

OUT = Path(__file__).resolve().parent / "out"
BAR = 2.0
VARIANTS = [  # (name, breaker_phi, sidewall_scale)
    ("press_spine_200", 55.0, 1.0),
    ("brk45", 45.0, 1.0),
    ("brk35", 35.0, 1.0),
    ("sw75", 55.0, 0.75),
    ("brk45_sw75", 45.0, 0.75),
]
CORD_BREAK = {"carcass": 230.0, "breaker": 560.0}


def width_mm(phi):
    return 2 * CARC_A_Y * math.sin(math.radians(phi))


def main():
    base = post.load("full_baseline")
    f1, f2 = FZ_WORK * 0.9, FZ_WORK * 1.1
    kt_of = lambda r: (f2 - f1) / (post.at_load(r, f2) - post.at_load(r, f1))
    _, fd_b, _ = ride(kt_of(base) * 1e3)
    rr_b = post.rolling_resistance(base, "baseline", FZ_WORK)["RRC"]
    limit = post.at_load(base, RATED["baseline"])
    rows = []
    for name, phi, sw in VARIANTS:
        tm = TyreModel(name, structure="spine", pressure=BAR / 10, fz_work=FZ_WORK, fz_rated=RATED["spine"],
                       d_work=13.0, d_rated=23.0, shear=0.0, breaker_phi=phi, sidewall_scale=sw, **MESH)
        info = tm.run(force=False)
        print(f"{name}: {'ok' if info['ok'] else 'FAILED'} {info.get('solve_s')} s", flush=True)
        r = post.load(name)
        lc = post.load_curve(r)
        k = kt_of(r)
        d_rated = post.at_load(r, RATED["spine"])
        rr = post.rolling_resistance(r, "coolcore", FZ_WORK)["RRC"]
        th = thermal.steady_temperature(r, "coolcore", FZ_WORK, SPEED, 75.0, tag=name)
        a, fd, hop = ride(k * 1e3)
        cords = post.cord_tension(r, RATED["spine"])
        sf = {kk: CORD_BREAK[kk] / v["max_tension_N_per_cord"] for kk, v in cords.items()}
        row = {"variant": name, "breaker_half_angle_deg": phi, "breaker_width_mm": width_mm(phi), "sidewall_modulus": sw,
               "k_t": k, "dyn_load": fd, "dyn_vs_baseline_pct": 100 * (fd / fd_b - 1), "ride_acc": a,
               "rated_defl_mm": d_rated, "load_ok": bool(d_rated <= limit + 1e-6),
               "max_load_N": float(lc["fz"][lc["valid"]].max()), "RR_vs_baseline_pct": 100 * (rr / rr_b - 1),
               "crown_C": th["crown_max_C"], "cord_SF_rated": sf}
        rows.append(row)
        print(json.dumps({kk: (round(v, 3) if isinstance(v, float) else v) for kk, v in row.items()}, default=float), flush=True)
    ok = [x for x in rows if x["load_ok"] and min(x["cord_SF_rated"].values(), default=99) >= 8]
    best = min(ok, key=lambda x: x["dyn_load"]) if ok else None
    res = {"pressure_bar": BAR, "baseline_dyn_load": fd_b, "deflection_limit_mm": limit, "variants": rows,
           "recommended": best["variant"] if best else None}
    (OUT / "breaker_sweep.json").write_text(json.dumps(res, indent=1, default=float))

    plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10.5, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.8))
    for x in rows:
        if x["rated_defl_mm"] != x["rated_defl_mm"]:          # NaN: did not reach the rated load
            continue
        col = "#2EC4A0" if x["load_ok"] else "#FF5FA2"
        ax[0].scatter(x["rated_defl_mm"], x["dyn_vs_baseline_pct"], s=140, color=col, edgecolor="white", zorder=3)
        lab = f"{x['breaker_width_mm']:.0f} mm breaker" + (", soft sidewall" if x["sidewall_modulus"] < 1 else "")
        ax[0].annotate(lab, (x["rated_defl_mm"], x["dyn_vs_baseline_pct"]), xytext=(6, 6), textcoords="offset points", fontsize=9)
    ax[0].axvline(limit, color="#8E8E93", ls="--"); ax[0].axhline(0, color="#8E8E93", ls=":")
    ax[0].text(limit, ax[0].get_ylim()[1], " load limit (LI 54 deflection)", color="#6E6E73", fontsize=8.5, va="top")
    ax[0].set_xlabel("deflection at 2315 N, LI 58 (mm)"); ax[0].set_ylabel("rough-road dynamic tyre load vs ICE baseline (%)")
    ax[0].set_title("Ride vs load capacity at 2.0 bar (green = LI 58 holds)", loc="left", fontweight="bold")
    names = [f"{x['breaker_width_mm']:.0f} mm" + (" + soft SW" if x["sidewall_modulus"] < 1 else "") for x in rows]
    ax[1].barh(names, [x["RR_vs_baseline_pct"] for x in rows], color="#6C5CE7")
    for i, x in enumerate(rows):
        ax[1].text(x["RR_vs_baseline_pct"] + 1, i, f"{x['RR_vs_baseline_pct']:.0f} %  ·  crown {x['crown_C']:.0f} °C",
                   va="center", ha="left", color="white", fontsize=9, fontweight="bold")
    ax[1].set_xlabel("rolling resistance vs ICE baseline (%)"); ax[1].invert_yaxis()
    ax[1].set_title("Efficiency and temperature", loc="left", fontweight="bold")
    for a_ in ax:
        a_.grid(alpha=0.3)
    fig.suptitle("Equa structure sweep: breaker width and sidewall stiffness (full-tyre ANSYS FEA, 2.0 bar)"
                 + (f"  ·  best: {best['breaker_width_mm']:.0f} mm breaker (current design)" if best else ""), x=0.02, ha="left", fontweight="bold", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.92)); fig.savefig(OUT / "breaker_sweep.png", dpi=140)
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
