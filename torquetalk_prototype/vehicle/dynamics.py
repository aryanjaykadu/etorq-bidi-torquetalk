"""C — vehicle dynamics with the FEA tyre: ride / road holding (C1) and braking with regen (C2).

C1  Rear quarter-car, frequency domain, ISO 8608 road classes B and C at 40 km/h.
    Outputs: RMS sprung acceleration (comfort, ISO 2631 weighting not applied), RMS dynamic tyre load / static
    load (road holding: when it nears 1 the tyre leaves the road), wheel-hop frequency.
    The point: a hub motor adds unsprung mass; the tyre's vertical stiffness (from the FEA) decides how much
    road holding that costs.
C2  Straight-line braking from 50 km/h with load transfer. Rear force limited by the FEA force-slip curve
    (dry mu 0.9, wet painted line mu 0.45). Regen alone, and regen + front brake. Reports stopping distance,
    mean fully developed deceleration and the rear slip needed for a given regen force (lock margin).
Weave / wobble need a full multibody motorcycle model (lean, steer, frame compliance): not done here.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)
G = 9.81
FEA = ROOT / "tyre_fea" / "out" / "summary.json"

VEH = {"m_total": 205.0, "rear_static_share": 0.60, "h_cg": 0.55, "wheelbase": 1.30,
       "k_susp": 26e3, "c_susp": 1300.0}
UNSPRUNG = {"ICE scooter (engine-swingarm unit)": 22.0, "EV hub motor (motor + wheel + arm share)": 16.0,
            "EV mid-drive (light wheel)": 9.0}


def fea_inputs() -> dict:
    if FEA.exists():
        s = json.loads(FEA.read_text())
        return {"kt": {k: v["vertical_stiffness_N_per_mm"] * 1e3 for k, v in s["structures"].items()},
                "ck": {k: v["longitudinal"] for k, v in s["structures"].items()}}
    raise SystemExit("run tyre_fea/run_all.py first")


# ------------------------------------------------------------------ C1 ride
def iso8608_psd(n, cls):
    gd0 = {"A": 16e-6, "B": 64e-6, "C": 256e-6, "D": 1024e-6}[cls]       # m^3 at n0 = 0.1 cycle/m
    return gd0 * (n / 0.1) ** -2


def quarter_car(ms, mu, ks, cs, kt, v, cls):
    f = np.linspace(0.3, 40, 4000)
    w = 2 * np.pi * f
    n = f / v
    Sz = iso8608_psd(n, cls) / v                                          # road displacement PSD in time (m^2/Hz)
    H_acc, H_fd = [], []
    for wi in w:
        M = np.array([[-ms * wi ** 2 + 1j * wi * cs + ks, -(1j * wi * cs + ks)],
                      [-(1j * wi * cs + ks), -mu * wi ** 2 + 1j * wi * cs + ks + kt]])
        x = np.linalg.solve(M, np.array([0, kt]))
        H_acc.append(-wi ** 2 * x[0]); H_fd.append(kt * (1 - x[1]))       # sprung accel, dynamic tyre force per unit road
    H_acc, H_fd = np.abs(H_acc), np.abs(H_fd)
    df = f[1] - f[0]
    acc = math.sqrt(np.sum(H_acc ** 2 * Sz) * df)
    fd = math.sqrt(np.sum(H_fd ** 2 * Sz) * df)
    hop = math.sqrt((ks + kt) / mu) / (2 * math.pi)
    return acc, fd / ((ms + mu) * G), hop


# ------------------------------------------------------------------ C2 braking
def fiala(ck, mu, fz, kappa):
    s = abs(kappa) / (1 + abs(kappa))
    t = min(ck * s / (3 * mu * fz), 1.0)
    return mu * fz * (3 * t - 3 * t ** 2 + t ** 3)


def slip_for(fx, ck, mu, fz):
    if fx >= mu * fz:
        return float("inf")
    lo, hi = 0.0, 1.0
    for _ in range(60):
        k = 0.5 * (lo + hi)
        if fiala(ck, mu, fz, k) < fx:
            lo = k
        else:
            hi = k
    return hi


def stop(v0_kmh, a_req_g, mu, ck_rear, rear_only):
    m, h, L = VEH["m_total"], VEH["h_cg"], VEH["wheelbase"]
    v, x, dt, a_hist = v0_kmh / 3.6, 0.0, 0.002, []
    while v > 0.05:
        a = a_req_g * G
        for _ in range(30):                                   # load transfer depends on the deceleration achieved
            fz_r = m * G * VEH["rear_static_share"] - m * a * h / L
            fz_f = m * G - fz_r
            fr_max = fiala(ck_rear, mu, max(fz_r, 1), 0.2)    # peak usable rear force (slip-limited)
            ff_max = 0.0 if rear_only else mu * fz_f
            a = 0.5 * a + 0.5 * min(a_req_g * G, (fr_max + ff_max) / m)
        a_hist.append(a)
        v -= a * dt; x += v * dt
    return x, float(np.mean(a_hist))


def main():
    fe = fea_inputs()
    res = {"C1_ride": {}, "C2_braking": {}}
    for tyre, kt in fe["kt"].items():
        for name, mu in UNSPRUNG.items():
            ms = VEH["m_total"] * VEH["rear_static_share"] - mu
            for cls in ("B", "C"):
                a, fd, hop = quarter_car(ms, mu, VEH["k_susp"], VEH["c_susp"], kt, 40 / 3.6, cls)
                res["C1_ride"][f"{tyre} | {name} | ISO {cls}"] = {"rms_accel_ms2": round(a, 3), "dyn_load_ratio": round(fd, 3),
                                                                  "wheel_hop_Hz": round(hop, 1)}
    for tyre, lg in fe["ck"].items():
        pat = "balance" if tyre == "spine" else "directional"
        ck_d, ck_r = lg[f"{pat}_drive"]["C_kappa_N"], lg[f"{pat}_regen"]["C_kappa_N"]
        fz_r = VEH["m_total"] * G * VEH["rear_static_share"]
        for road, mu in (("dry", 0.9), ("wet painted line", 0.45)):
            d_r, a_r = stop(50, 1.0, mu, ck_r, True)
            d_c, a_c = stop(50, 1.0, mu, ck_r, False)
            regen = 0.15 * VEH["m_total"] * G
            res["C2_braking"][f"{tyre} ({pat} tread) | {road}"] = {
                "rear_only_stop_m": round(d_r, 1), "rear_only_mfdd_ms2": round(a_r, 2),
                "combined_stop_m": round(d_c, 1), "regen_0.15g_slip_pct": round(100 * slip_for(regen, ck_r, mu, fz_r), 2),
                "regen_over_drive_stiffness": round(ck_r / ck_d, 3)}
    (OUT / "dynamics.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    # figure: road holding vs unsprung mass for both tyres, ISO C
    plt.rcParams.update({"font.family": "Segoe UI", "font.size": 11})
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.6))
    mus = np.linspace(6, 26, 21)
    for (tyre, kt), col in zip(fe["kt"].items(), ("#8E8E93", "#6C5CE7")):
        fd = [quarter_car(VEH["m_total"] * VEH["rear_static_share"] - m_, m_, VEH["k_susp"], VEH["c_susp"], kt, 40 / 3.6, "C")[1] for m_ in mus]
        ac = [quarter_car(VEH["m_total"] * VEH["rear_static_share"] - m_, m_, VEH["k_susp"], VEH["c_susp"], kt, 40 / 3.6, "C")[0] for m_ in mus]
        ax[0].plot(mus, fd, color=col, lw=2, label=f"{tyre} (k_t {kt / 1e3:.0f} N/mm)")
        ax[1].plot(mus, ac, color=col, lw=2, label=tyre)
    for name, m_ in UNSPRUNG.items():
        for a_ in ax:
            a_.axvline(m_, color="#C7C7CC", ls=":", lw=1)
        ax[0].text(m_ + 0.2, 0.04, name.split(" (")[0], rotation=90, fontsize=8, color="#6E6E73",
                   transform=ax[0].get_xaxis_transform(), va="bottom")
    ax[0].set_xlabel("rear unsprung mass (kg)"); ax[0].set_ylabel("RMS dynamic tyre load / static")
    ax[0].set_title("Road holding, ISO 8608 class C, 40 km/h", loc="left", fontweight="bold"); ax[0].legend(frameon=False)
    ax[1].set_xlabel("rear unsprung mass (kg)"); ax[1].set_ylabel("RMS sprung acceleration (m/s²)")
    ax[1].set_title("Comfort (unweighted)", loc="left", fontweight="bold")
    for a_ in ax:
        a_.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "dynamics.png", dpi=150)


if __name__ == "__main__":
    main()
