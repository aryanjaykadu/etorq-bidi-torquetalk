"""TorqueTalk validation suite — runs fully on this computer.

  1. Wet-regen safety      : baseline vs TorqueTalk on a wet painted marking (+ sweep, + dry false-trigger check)
  2. Tyre life (500 rides) : does the motor read Code 1 / Code 2 at the designed wear? wear-% accuracy?
  3. Slow puncture         : pressure-alert latency, and false alarms over the whole life

Outputs  results/*.png, results/summary.json, results/dashboard_data.json,
         results/rust_check/*.csv  (inputs + expected outputs for the Rust firmware cross-check)
Run:     python run_validation.py
"""
from __future__ import annotations

import csv
import json
import math
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from torquetalk.firmware import TorqueTalk
from torquetalk.physics import (BiDiTyre, Scooter, Sensors, TyreState, generate_ride,
                                load_passport, simulate_wet_regen)

OUT = Path(__file__).resolve().parent / "results"
OUT.mkdir(exist_ok=True)
(OUT / "rust_check").mkdir(exist_ok=True)

# ---- chart style matching the slide (graphite + Eurogrip yellow + electric cyan) ----
BG, CARD, TXT, MUTED, GRID = "#0E1013", "#171B21", "#F1F3F6", "#A3ACB8", "#2A3038"
YEL, CYN, STEEL = "#FFC20E", "#22C7E8", "#7A8491"
plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": CARD, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "text.color": TXT, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "font.family": "Calibri", "font.size": 11, "axes.titleweight": "bold",
    "axes.titlesize": 13, "axes.titlecolor": TXT, "legend.frameon": False, "axes.spines.top": False,
    "axes.spines.right": False,
})

pp = load_passport()
tyre = BiDiTyre(pp)
scooter = Scooter()
summary: dict = {}


def fw_factory():
    return TorqueTalk(pp)


# =============================================================== 1. wet regen
def scenario_wet_regen():
    print("[1/3] Wet-regen safety ...")
    base = simulate_wet_regen(tyre, scooter, fw_factory, torquetalk_on=False)
    tt = simulate_wet_regen(tyre, scooter, fw_factory, torquetalk_on=True)
    entry_t = float(tt["t"][np.argmax(tt["mu"] < 0.5)])

    def locked(r):
        return bool(np.any((r["wheel_v"] < 0.2 * np.maximum(r["v"], 0.1)) & (r["v"] > 1.0)))

    res = {
        "baseline_wheel_lock": locked(base),
        "baseline_peak_slip_pct": float(-100 * base["kappa"].min()),
        "torquetalk_wheel_lock": locked(tt),
        "torquetalk_peak_slip_pct": float(-100 * tt["kappa"].min()),
        "detection_latency_ms": None if tt["first_flag_t"] is None else 1000 * (tt["first_flag_t"] - entry_t),
        "regen_scale_min": float(tt["scale"].min()),
    }

    # sweep: friction of the patch x regen strength; plus dry-road false-trigger check
    sweep = []
    for mu in (0.15, 0.25, 0.35, 0.55, 0.9):
        for g in (0.10, 0.14, 0.18, 0.22):
            b = simulate_wet_regen(tyre, scooter, fw_factory, False, regen_decel_g=g, mu_patch=mu, duration_s=3.0)
            t = simulate_wet_regen(tyre, scooter, fw_factory, True, regen_decel_g=g, mu_patch=mu, duration_s=3.0)
            sweep.append({"mu": mu, "regen_g": g, "baseline_lock": locked(b), "tt_lock": locked(t),
                          "tt_triggered": t["first_flag_t"] is not None})
    res["sweep_cases"] = len(sweep)
    res["sweep_baseline_locks"] = sum(s["baseline_lock"] for s in sweep)
    res["sweep_torquetalk_locks"] = sum(s["tt_lock"] for s in sweep)
    res["dry_road_false_triggers"] = sum(s["tt_triggered"] for s in sweep if s["mu"] == 0.9)
    summary["wet_regen"] = res

    fig, ax = plt.subplots(3, 1, figsize=(10, 8.2), sharex=True)
    fig.suptitle("Grip-Aware Regen: rear tyre crossing a wet painted marking (μ 0.25) under strong regen",
                 color=TXT, fontsize=14, fontweight="bold", x=0.02, ha="left")
    for a in ax:
        a.axvspan(entry_t, float(tt["t"][len(tt["mu"]) - 1 - np.argmax(tt["mu"][::-1] < 0.5)]), color=CYN, alpha=0.07)
    ax[0].plot(base["t"], base["v"] * 3.6, color=STEEL, lw=1.5, label="vehicle speed")
    ax[0].plot(base["t"], base["wheel_v"] * 3.6, color=STEEL, lw=2.4, ls="--", label="rear wheel, no TorqueTalk")
    ax[0].plot(tt["t"], tt["wheel_v"] * 3.6, color=YEL, lw=2.4, label="rear wheel, TorqueTalk")
    ax[0].set_ylabel("km/h"); ax[0].legend(loc="lower left", fontsize=10)
    ax[0].set_title("Without TorqueTalk the rear wheel locks; with it, the wheel keeps rolling", loc="left", fontsize=11, color=MUTED)
    ax[1].plot(base["t"], -100 * base["kappa"], color=STEEL, lw=2, ls="--", label="no TorqueTalk")
    ax[1].plot(tt["t"], -100 * tt["kappa"], color=YEL, lw=2.4, label="TorqueTalk")
    ax[1].set_ylim(-2, 105); ax[1].set_ylabel("rear slip %"); ax[1].legend(loc="upper left", fontsize=10)
    ax[2].plot(base["t"], -base["torque"], color=STEEL, lw=2, ls="--", label="regen torque, no TorqueTalk")
    ax[2].plot(tt["t"], -tt["torque"], color=CYN, lw=2.4, label="regen torque, TorqueTalk")
    if tt["first_flag_t"] is not None:
        ax[2].axvline(tt["first_flag_t"], color=CYN, lw=1, ls=":")
        ax[2].annotate(f"low grip detected +{res['detection_latency_ms']:.0f} ms", (tt["first_flag_t"], 20),
                       xytext=(8, 0), textcoords="offset points", color=CYN, fontsize=10)
    ax[2].set_ylabel("N·m"); ax[2].set_xlabel("time (s)"); ax[2].legend(loc="lower right", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(OUT / "1_wet_regen.png", dpi=150); plt.close(fig)

    # firmware replay log for the Rust cross-check (open-loop: same inputs -> same outputs)
    return base, tt


def export_fast_loop_check():
    """Record the exact 1 kHz inputs the Python firmware saw, and the scale it returned."""
    fw = TorqueTalk(pp)
    rows = []
    orig = fw.fast_step

    def spy(applied, wr, wf, req, dt):
        s = orig(applied, wr, wf, req, dt)
        rows.append((applied, wr, wf, req, dt, s, int(fw.low_grip)))
        return s
    fw.fast_step = spy
    simulate_wet_regen(tyre, scooter, lambda: fw, torquetalk_on=True)
    with open(OUT / "rust_check" / "fast_loop.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["applied", "w_rear", "w_front", "request", "dt", "scale", "low_grip"])
        w.writerows(rows)
    return len(rows)


# =============================================================== 2. tyre life
def scenario_life(n_rides: int = 500, ride_s: float = 180.0, export_rides: int = 30, seed: int = 11, report: bool = True):
    if report:
        print(f"[2/3] Tyre life: {n_rides} rides ...")
    rng = np.random.default_rng(seed)
    sens = Sensors(rng=np.random.default_rng(seed + 1))
    fw = TorqueTalk(pp)
    log = []
    false_pressure = 0
    slow_rows, ride_rows = [], []
    t0 = time.time()
    for i in range(n_rides):
        wear = min(0.995, i / (n_rides - 1))
        temp = float(rng.uniform(18.0, 40.0))
        st = TyreState(wear=wear, temperature_c=temp)
        ride = generate_ride(tyre, scooter, sens, st, duration_s=ride_s)
        fw.start_ride()
        for T, wr, wf in zip(ride["motor_torque"], ride["w_rear"], ride["w_front"]):
            if wf > 0:
                fw.slow_step(float(T), float(wr), float(wf), ride["dt"])
                if report and i < export_rides:
                    slow_rows.append((i, float(T), float(wr), float(wf), ride["dt"]))
        if fw.pressure_alert:
            false_pressure += 1
            fw.pressure_alert = False
        r = fw.end_ride(float(ride["ambient_c"]))
        ride_rows.append((i, float(ride["ambient_c"]), r.get("cx") or 0.0, int(r["valid"]), r["code"],
                          1.0 / fw.a, fw.d, fw.n_gated, fw.odo, fw.wear_est, int(fw.pressure_alert)))
        log.append({"ride": i + 1, "wear": wear, "temp": temp,
                    "true_cx_ref": pp["slip_stiffness_norm_new"] * tyre.stiffness_ratio(wear),
                    "cx_est": r.get("cx"), "code": r["code"], "event": r["event"], "wear_est": r.get("wear_est", 0.0)})
    if report:
        print(f"      done in {time.time() - t0:.1f} s")

    events = [e for e in fw.code_events]
    for e in events:
        e["true_wear"] = log[e["ride"] - 1]["wear"]
    valid = [l for l in log if l["cx_est"] is not None]
    late = [l for l in log if l["cx_est"] is not None and l["ride"] > 60]
    wear_err = [abs(l["wear_est"] - l["wear"]) for l in late]
    result = {
        "rides": n_rides, "valid_ride_estimates": len(valid),
        "code_events": [{"code": e["code"], "detected_at_wear_pct": round(100 * e["true_wear"], 1),
                         "designed_wear_pct": round(100 * pp["wear_code_steps"][e["code"] - 1]["wear"], 1),
                         "measured_jump_pct": round(100 * e["jump"], 1)} for e in events],
        "false_code_events": max(0, len(events) - len(pp["wear_code_steps"])),
        "wear_estimate_mae_pct": round(100 * float(np.mean(wear_err)), 1),
        "wear_estimate_p90_err_pct": round(100 * float(np.percentile(wear_err, 90)), 1),
        "false_pressure_alerts": false_pressure,
        "passport_mismatch_flag": fw.passport_mismatch,
    }
    if not report:
        return result
    summary["tyre_life"] = result
    summary["learnt_code0_baseline_cx"] = fw.cx_new

    # Rust cross-check exports
    with open(OUT / "rust_check" / "slow_loop.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["ride", "motor_torque", "w_rear", "w_front", "dt"]); w.writerows(slow_rows)
    with open(OUT / "rust_check" / "rides.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["ride", "ambient_c", "cx_comp", "valid", "code", "cx_raw", "d", "n_gated", "odo", "wear_est", "pressure_alert"])
        w.writerows(ride_rows)

    # plot
    rides = np.array([l["ride"] for l in log])
    wear = np.array([l["wear"] for l in log])
    fig, ax = plt.subplots(2, 1, figsize=(10, 7.4), sharex=True, gridspec_kw={"height_ratios": [3, 1.3]})
    fig.suptitle("TorqueTalk wear code over a full tyre life (500 rides, 18–40 °C, noisy production sensors)",
                 color=TXT, fontsize=14, fontweight="bold", x=0.02, ha="left")
    cx_est = np.array([l["cx_est"] if l["cx_est"] else np.nan for l in log])
    ax[0].scatter(100 * wear, cx_est, s=9, color=CYN, alpha=0.55, label="motor's per-ride estimate (temp-compensated)")
    ax[0].plot(100 * wear, [l["true_cx_ref"] for l in log], color=YEL, lw=2.2, label="ANSYS-measured tyre signature (passport)")
    for e in events:
        ax[0].axvline(100 * e["true_wear"], color=CYN, lw=1.2, ls=":")
        ax[0].annotate(f"CODE {e['code']} read\nat {100 * e['true_wear']:.0f}% wear", (100 * e["true_wear"], np.nanmin(cx_est)),
                       xytext=(6, 4), textcoords="offset points", va="bottom", color=CYN, fontsize=10, fontweight="bold")
    for s_ in pp["wear_code_steps"]:
        ax[0].axvspan(100 * s_["wear"] - 1.2, 100 * s_["wear"] + 1.2, color=YEL, alpha=0.08)
    ax[0].set_ylabel("slip stiffness Cx/Fz"); ax[0].legend(loc="upper left", fontsize=10)
    ax[1].plot(100 * wear, 100 * wear, color=STEEL, lw=1.2, ls="--", label="true wear")
    ax[1].plot(100 * wear, [100 * l["wear_est"] for l in log], color=YEL, lw=2, label="TorqueTalk wear estimate (continuous, ANSYS stiffness curve)")
    ax[1].set_ylabel("wear %"); ax[1].set_xlabel("true tread wear (% of life)"); ax[1].legend(loc="upper left", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(OUT / "2_tyre_life_wear_code.png", dpi=150); plt.close(fig)
    return log


# =============================================================== 3. slow puncture
def scenario_puncture():
    print("[3/3] Slow puncture ...")
    rng = np.random.default_rng(21)
    sens = Sensors(rng=np.random.default_rng(22))
    fw = TorqueTalk(pp)
    for _ in range(15):                                   # normal rides establish the reference
        st = TyreState(wear=0.3, temperature_c=float(rng.uniform(22, 34)))
        ride = generate_ride(tyre, scooter, sens, st)
        fw.start_ride()
        for T, wr, wf in zip(ride["motor_torque"], ride["w_rear"], ride["w_front"]):
            if wf > 0: fw.slow_step(float(T), float(wr), float(wf), ride["dt"])
        fw.end_ride(float(ride["ambient_c"]))
    dur, dt = 1500.0, 0.02
    n = int(dur / dt)
    t = np.arange(n) * dt
    leak_start, leak_dur, final = 240.0, 480.0, 0.70
    pr = 1.0 - (1.0 - final) * np.clip((t - leak_start) / leak_dur, 0, 1)
    st = TyreState(wear=0.3, temperature_c=28.0)
    ride = generate_ride(tyre, scooter, sens, st, duration_s=dur, dt=dt, pressure_profile=pr)
    fw.start_ride()
    alert_t, rise = None, []
    for k, (T, wr, wf) in enumerate(zip(ride["motor_torque"], ride["w_rear"], ride["w_front"])):
        if wf > 0:
            fw.slow_step(float(T), float(wr), float(wf), dt)
        rise.append(fw.d_fast - fw.d_ref)
        if fw.pressure_alert and alert_t is None:
            alert_t = float(t[k])
    t20 = float(t[np.argmax(pr <= 0.8)])
    summary["slow_puncture"] = {
        "leak": "100% -> 70% over 8 min, starting at 4 min",
        "time_pressure_reached_minus20pct_s": t20,
        "alert_time_s": alert_t,
        "alert_after_minus20pct_s": None if alert_t is None else alert_t - t20,
        "pressure_loss_at_alert_pct": None if alert_t is None else round(100 * (1 - float(pr[int(alert_t / dt)])), 1),
        "estimated_loss_at_alert_pct": round(100 * fw.pressure_loss_est, 1),
        "un_r141_style_target": "warn within 10 min of reaching -20 %",
    }
    fig, ax1 = plt.subplots(figsize=(10, 4.6))
    fig.suptitle("Pressure alert with zero sensors: slow puncture during a 25-minute ride",
                 color=TXT, fontsize=14, fontweight="bold", x=0.02, ha="left")
    ax1.plot(t / 60, 100 * pr, color=YEL, lw=2.4, label="true tyre pressure (%)")
    ax1.set_ylabel("pressure %"); ax1.set_xlabel("minutes"); ax1.set_ylim(60, 104)
    ax2 = ax1.twinx()
    ax2.plot(t / 60, 100 * np.array(rise), color=CYN, lw=1.6, alpha=0.9, label="rolling-radius offset rise (%)")
    ax2.axhline(100 * 0.0025, color=CYN, ls=":", lw=1)
    ax2.set_ylabel("radius offset rise %", color=CYN); ax2.tick_params(axis="y", colors=CYN); ax2.grid(False)
    if alert_t:
        ax1.axvline(alert_t / 60, color=TXT, lw=1, ls="--")
        ax1.annotate(f"ALERT at {alert_t / 60:.1f} min\n(true loss {summary['slow_puncture']['pressure_loss_at_alert_pct']}%)",
                     (alert_t / 60, 75), xytext=(8, 0), textcoords="offset points", color=TXT, fontsize=10, fontweight="bold")
    h1, l1 = ax1.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="center right", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(OUT / "3_slow_puncture.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    t_all = time.time()
    base, tt = scenario_wet_regen()
    n_fast = export_fast_loop_check()
    life = scenario_life()
    print("[2b] Repeatability: 5 more tyre lives with different random seeds ...")
    rep = [scenario_life(seed=s, report=False) for s in (101, 202, 303, 404, 505)]
    summary["repeatability"] = {
        "lives": len(rep),
        "code1_detected_at_wear_pct": [next((e["detected_at_wear_pct"] for e in r["code_events"] if e["code"] == 1), None) for r in rep],
        "code2_detected_at_wear_pct": [next((e["detected_at_wear_pct"] for e in r["code_events"] if e["code"] == 2), None) for r in rep],
        "false_code_events_total": sum(r["false_code_events"] for r in rep),
        "false_pressure_alerts_total": sum(r["false_pressure_alerts"] for r in rep),
        "wear_estimate_mae_pct": [r["wear_estimate_mae_pct"] for r in rep],
    }
    scenario_puncture()
    summary["rust_check_rows"] = {"fast_loop": n_fast}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # data for the live dashboard's "tyre life replay" panel
    dash = {
        "life": [{"w": round(l["wear"], 4), "cx": None if l["cx_est"] is None else round(l["cx_est"], 3),
                  "ref": round(l["true_cx_ref"], 3), "code": l["code"], "west": round(l["wear_est"], 3)} for l in life],
        "events": summary["tyre_life"]["code_events"],
        "summary": summary,
    }
    (OUT / "dashboard_data.json").write_text(json.dumps(dash), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"total {time.time() - t_all:.1f} s")
