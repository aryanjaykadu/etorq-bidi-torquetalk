"""Inflation-pressure sweep for Equa: win back ride comfort without giving up load capacity or the RR gain.

For each pressure: full-tyre FEA (same mesh and load sequence as run_all) -> vertical stiffness, deflection at the
LI 58 rated load, rolling resistance, crown temperature, then the rear quarter-car on an ISO 8608 class C road.
Constraints for a recommended pressure:
  * deflection at 2315 N (LI 58) <= the ICE baseline's deflection at its own rated 2080 N (same deflection ratio)
  * rolling resistance still clearly below the baseline
Goal: dynamic tyre load and sprung acceleration back to (or below) the baseline at 2.25 bar.
  python -m tyre_fea.pressure_sweep
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tyre_fea import post, thermal  # noqa: E402
from tyre_fea.model import TyreModel  # noqa: E402
from tyre_fea.run_all import FZ_WORK, MESH, RATED, SPEED  # noqa: E402
import vehicle.dynamics as D  # noqa: E402

OUT = Path(__file__).resolve().parent / "out"
PRESSURES = [1.75, 1.90, 2.00, 2.25]          # bar (2.25 = the run_all result, reused)


def run_one(bar: float):
    name = "full_spine" if abs(bar - 2.25) < 1e-6 else f"press_spine_{int(bar * 100)}"
    tm = TyreModel(name, structure="spine", pressure=bar / 10, fz_work=FZ_WORK, fz_rated=RATED["spine"],
                   d_work=13.0, d_rated=23.0, shear=0.0, **MESH)              # no shear step: vertical load only
    info = tm.run(force=name != "full_spine")
    print(f"{bar} bar: {'ok' if info['ok'] else 'FAILED'} {info.get('solve_s')} s", flush=True)
    return post.load(name)


def ride(kt):
    mu = D.UNSPRUNG["EV hub motor (motor + wheel + arm share)"]
    ms = D.VEH["m_total"] * D.VEH["rear_static_share"] - mu
    a, fd, hop = D.quarter_car(ms, mu, D.VEH["k_susp"], D.VEH["c_susp"], kt, 40 / 3.6, "C")
    return a, fd, hop


def main():
    base = post.load("full_baseline")
    f1, f2 = FZ_WORK * 0.9, FZ_WORK * 1.1
    kt_of = lambda r: (f2 - f1) / (post.at_load(r, f2) - post.at_load(r, f1))
    kb = kt_of(base)
    a_b, fd_b, _ = ride(kb * 1e3)
    rr_b = post.rolling_resistance(base, "baseline", FZ_WORK)["RRC"]
    defl_limit = post.at_load(base, RATED["baseline"])
    res = {"baseline_2.25bar": {"k_t": kb, "rated_defl_mm": defl_limit, "RRC_kgt": rr_b * 1000, "ride_acc": a_b, "ride_dyn_load": fd_b}}
    rows = []
    for bar in PRESSURES:
        r = run_one(bar)
        lc = post.load_curve(r)
        k = kt_of(r)
        d_rated = post.at_load(r, RATED["spine"])
        rr = post.rolling_resistance(r, "coolcore", FZ_WORK)["RRC"]
        th = thermal.steady_temperature(r, "coolcore", FZ_WORK, SPEED, 75.0, tag=f"p{int(bar * 100)}")
        a, fd, hop = ride(k * 1e3)
        fp = post.footprint(r, FZ_WORK)
        row = {"bar": bar, "k_t": k, "rated_defl_mm": d_rated, "max_load_N": float(lc["fz"][lc["valid"]].max()),
               "load_ok": bool(d_rated <= defl_limit + 1e-6), "RRC_kgt": rr * 1000, "RR_vs_baseline_pct": 100 * (rr / rr_b - 1),
               "crown_C": th["crown_max_C"], "ride_acc": a, "ride_dyn_load": fd, "wheel_hop_Hz": hop,
               "footprint_mm": [fp["length_mm"], fp["width_mm"]], "p_mean_MPa": fp["p_mean_MPa"]}
        rows.append(row)
        print(json.dumps({k_: (round(v, 3) if isinstance(v, float) else v) for k_, v in row.items()}), flush=True)
    ok = [r_ for r_ in rows if r_["load_ok"]]
    best = min(ok, key=lambda r_: r_["ride_dyn_load"]) if ok else None
    res["sweep"] = rows
    res["deflection_limit_mm"] = defl_limit
    res["recommended_bar"] = best["bar"] if best else None
    (OUT / "pressure_sweep.json").write_text(json.dumps(res, indent=1))

    plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10.5, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))
    P = [r_["bar"] for r_ in rows]
    ax[0].plot(P, [r_["ride_dyn_load"] for r_ in rows], "o-", color="#6C5CE7", lw=2, label="Equa")
    ax[0].axhline(fd_b, color="#8E8E93", ls="--", label="ICE baseline @ 2.25 bar")
    ax[0].set_ylabel("RMS dynamic tyre load / static"); ax[0].set_title("Road holding, ISO C, hub motor", loc="left", fontweight="bold")
    ax[1].plot(P, [r_["rated_defl_mm"] for r_ in rows], "o-", color="#3BA8FF", lw=2, label="Equa at 2315 N (LI 58)")
    ax[1].axhline(defl_limit, color="#8E8E93", ls="--", label="baseline at 2080 N (LI 54)")
    ax[1].set_ylabel("deflection at rated load (mm)"); ax[1].set_title("Load capacity check", loc="left", fontweight="bold")
    ax[2].plot(P, [r_["RRC_kgt"] for r_ in rows], "o-", color="#2EC4A0", lw=2, label="Equa")
    ax[2].axhline(rr_b * 1000, color="#8E8E93", ls="--", label="baseline @ 2.25 bar")
    ax[2].set_ylabel("RRC, modelled hysteresis (kg/t)"); ax[2].set_title("Rolling resistance", loc="left", fontweight="bold")
    for a_ in ax:
        a_.set_xlabel("inflation pressure (bar)"); a_.legend(frameon=False, fontsize=9); a_.grid(alpha=0.3)
        if best:
            a_.axvline(best["bar"], color="#FF5FA2", alpha=0.35, lw=8)
    fig.suptitle(f"Equa inflation-pressure sweep (full-tyre ANSYS FEA){'  ·  recommended ' + str(best['bar']) + ' bar' if best else ''}",
                 x=0.02, ha="left", fontweight="bold", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(OUT / "pressure_sweep.png", dpi=140)
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
