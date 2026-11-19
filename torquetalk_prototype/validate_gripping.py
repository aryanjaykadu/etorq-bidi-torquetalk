"""GripPing validation: characterise -> validate grip estimation -> wet-marking stop comparison."""
from __future__ import annotations

import json
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from torquetalk.physics import BiDiTyre, Scooter, load_passport, simulate_cruise_regen

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
BG, CARD, TXT, MUTED, GRID = "#0E1013", "#171B21", "#F1F3F6", "#A3ACB8", "#2A3038"
YEL, CYN, STEEL = "#FFC20E", "#22C7E8", "#7A8491"
plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": CARD, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "text.color": TXT, "font.family": "Segoe UI",
                     "font.size": 11, "axes.titlecolor": TXT, "legend.frameon": False, "axes.grid": True, "grid.color": GRID})
pp = load_passport(); tyre, sc = BiDiTyre(pp), Scooter()
CAL_MU = (0.18, 0.22, 0.26, 0.30, 0.35, 0.45, 0.55, 0.70, 0.90, 1.10)


def ping_R(mu, v0, seed):
    r = simulate_cruise_regen(tyre, sc, "gripping", v0=v0, mu_patch=mu, patch_from_m=0, patch_to_m=1e9,
                              close_after_entry_s=99, duration_s=3.2, seed=seed)
    return float(np.median(r["R_hist"][1:])) if len(r["R_hist"]) > 1 else float("nan")


def main():
    t0 = time.time()
    # 1. characterisation (what the TyreLab rig measures per SKU): R at each grip level x speed
    speeds = [30, 35, 40, 45, 50, 55, 60]
    mus = list(CAL_MU)
    RR = [[round(float(np.mean([ping_R(mu, kmh / 3.6, s) for s in (1, 2)])), 4) for mu in mus] for kmh in speeds]
    table = {"speeds_kmh": speeds, "mu": mus, "R": RR}
    mono = all(all(row[i] > row[i + 1] for i in range(len(row) - 1)) for row in RR)
    print("ping table rows (per speed):", RR[0], RR[-1], "monotonic:", mono, flush=True)
    pp["ping_table"] = table
    # 2. validation of mu estimation on unseen speeds / seeds
    from torquetalk.gripping import GripPing
    gp = GripPing(table, pp["rolling_radius_m"])
    est = []
    for mu in (0.9, 0.55, 0.35, 0.25, 0.20):
        for v0, s in ((9.0, 31), (11.9, 32), (13.2, 33), (15.8, 34)):
            R = ping_R(mu, v0, s)
            est.append((mu, v0 * 3.6, gp._mu_from_R(R)))
    err = [abs(e - m) for m, _, e in est]
    wet_err = [abs(e - m) for m, _, e in est if m <= 0.35]
    print("mu estimates", [(m, round(v), round(e, 2)) for m, v, e in est], flush=True)
    # 3. wet-marking stop: none vs reactive vs GripPing
    comp = {}
    traces = {}
    for delay in (0.3, 0.7, 1.2):
        for mode in ("none", "reactive", "gripping"):
            r = simulate_cruise_regen(tyre, sc, mode, close_after_entry_s=delay, table=table)
            m = r["t"] >= r["close_t"]
            w = (r["t"] >= r["close_t"]) & (r["t"] <= r["close_t"] + 1.0)
            dv = (r["v"][w][0] - r["v"][w][-1]) / 1.0
            lock = bool(np.any((r["wheel_v"] < 0.2 * np.maximum(r["v"], 0.1)) & (r["v"] > 1.0)))
            comp[f"{mode}@{delay}"] = {"peak_slip_pct": round(float(-100 * r["kappa"][m].min()), 2), "wheel_lock": lock,
                                       "decel_first_1s_g": round(dv / 9.81, 3), "mu_est_at_close": round(float(r["mu_est"][np.argmax(m)]), 2),
                                       "regen_preset": round(r["preset"], 2)}
            if delay == 0.7:
                traces[mode] = r
            print(delay, mode, comp[f"{mode}@{delay}"], flush=True)
    # dry road: GripPing must not cost braking
    dry = {}
    for mode in ("reactive", "gripping"):
        r = simulate_cruise_regen(tyre, sc, mode, mu_patch=0.88, close_after_entry_s=0.7, table=table)
        w = (r["t"] >= r["close_t"]) & (r["t"] <= r["close_t"] + 1.0)
        dry[mode] = round((r["v"][w][0] - r["v"][w][-1]) / 9.81, 3)
    # perceptibility: speed ripple and accel spike of a ping during cruise
    r = simulate_cruise_regen(tyre, sc, "gripping", mu_patch=0.9, close_after_entry_s=99, duration_s=2.0, table=table)
    acc = np.gradient(r["v"], r["t"])
    ripple = float((r["v"].max() - r["v"].min()) * 3.6)
    summary = {"ping_table": table, "monotonic": mono,
               "mu_estimate_mae": round(float(np.mean(err)), 3), "mu_estimate_mae_wet": round(float(np.mean(wet_err)), 3),
               "mu_estimates": [[m, round(v), round(e, 3)] for m, v, e in est], "wet_stop": comp,
               "dry_decel_first_1s_g": dry, "ping_peak_accel_g": round(float(np.abs(acc).max() / 9.81), 3),
               "cruise_speed_ripple_kmh": round(ripple, 3), "probe": "±0.15·Fz doublet, 60 ms + 60 ms, every 0.5 s while cruising",
               "runtime_s": round(time.time() - t0, 1)}
    (OUT / "gripping_summary.json").write_text(json.dumps(summary, indent=1))
    pp_file = ROOT / "tyre_passport.json"
    pj = json.loads(pp_file.read_text()); pj["ping_table"] = table
    pj["ping_table_source"] = "simulated characterisation (validate_gripping.py) — replace with TyreLab rig measurements per SKU"
    pp_file.write_text(json.dumps(pj, indent=2))

    # figure
    fig = plt.figure(figsize=(13, 7.4))
    fig.suptitle("GripPing™: the motor knocks on the road and measures grip before you brake", x=0.02, ha="left",
                 fontsize=15, fontweight="bold")
    a1 = fig.add_axes([0.06, 0.56, 0.4, 0.32])
    for mode, col, ls, lab in (("none", STEEL, "--", "no protection"), ("reactive", CYN, "-", "reactive Grip-Aware Regen"),
                               ("gripping", YEL, "-", "GripPing + reactive")):
        tr = traces[mode]
        a1.plot(tr["t"] - tr["close_t"], -100 * tr["kappa"], color=col, ls=ls, lw=2.2, label=lab)
    a1.set_xlim(-0.8, 1.6); a1.set_ylim(-2, 25); a1.set_xlabel("time from throttle close (s)"); a1.set_ylabel("rear slip %")
    a1.axvline(0, color=MUTED, lw=1, ls=":"); a1.legend(loc="upper right", labelcolor=TXT, fontsize=10)
    a1.set_title("Wet marking (μ 0.25), throttle closed 0.7 s after entry", loc="left", fontsize=12, fontweight="bold")
    a2 = fig.add_axes([0.56, 0.56, 0.4, 0.32])
    tr = traces["gripping"]
    a2.plot(tr["t"], tr["mu_true"], color=STEEL, lw=2, label="true road grip μ")
    a2.plot(tr["t"], tr["mu_est"], color=YEL, lw=2.4, drawstyle="steps-post", label="GripPing estimate")
    a2.plot(tr["t"], 0.9 + tr["ping"] / 400, color=CYN, lw=1, alpha=0.8, label="torque pings (scaled)")
    a2.axvline(tr["close_t"], color=MUTED, lw=1, ls=":")
    a2.set_ylim(0, 1.3); a2.set_xlabel("time (s)"); a2.legend(loc="lower left", labelcolor=TXT, fontsize=10)
    a2.set_title("Grip measured by pinging, before the rider brakes", loc="left", fontsize=12, fontweight="bold")
    a3 = fig.add_axes([0.06, 0.09, 0.4, 0.33])
    xs = np.arange(3); wbar = 0.26
    for k, (mode, col) in enumerate((("none", STEEL), ("reactive", CYN), ("gripping", YEL))):
        vals = [min(comp[f"{mode}@{d}"]["peak_slip_pct"], 30) for d in (0.3, 0.7, 1.2)]
        a3.bar(xs + (k - 1) * wbar, vals, wbar, color=col)
        for x_, v_ in zip(xs + (k - 1) * wbar, vals):
            a3.text(x_, v_ + 0.5, "lock" if v_ >= 30 else f"{v_:.1f}", ha="center", fontsize=9, color=TXT)
    a3.set_xticks(xs, ["0.3 s", "0.7 s", "1.2 s"]); a3.set_xlabel("throttle closed this long after reaching the wet marking")
    a3.set_ylabel("peak rear slip % (capped)"); a3.set_ylim(0, 34)
    a3.set_title("Peak slip: GripPing pre-limits regen once a ping has landed", loc="left", fontsize=12, fontweight="bold")
    a4 = fig.add_axes([0.56, 0.09, 0.4, 0.33])
    m_true = np.array([m for m, _, _ in est]); m_est = np.array([e for _, _, e in est])
    a4.plot([0, 1.2], [0, 1.2], color=STEEL, ls="--", lw=1)
    a4.scatter(m_true, m_est, color=YEL, s=50, zorder=3)
    a4.set_xlabel("true road grip μ"); a4.set_ylabel("GripPing estimate")
    a4.set_title(f"Unseen speeds 32–57 km/h · wet-range error ±{summary['mu_estimate_mae_wet']:.2f}", loc="left",
                 fontsize=12, fontweight="bold")
    fig.savefig(OUT / "5_gripping.png", dpi=150)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("wet_stop", "mu_estimates")}, indent=1))


if __name__ == "__main__":
    main()
