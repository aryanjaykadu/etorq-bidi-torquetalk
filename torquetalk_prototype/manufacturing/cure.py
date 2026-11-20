"""B2 — press-cure simulation: how long must an Equa tyre stay in the press, and what does it cost?

1-D transient conduction through the thickest sections (crown and bead), mold outside, steam bladder inside,
then demolding and cooling in air (cure continues while the core is still hot — 'post-cure credit').
Cure state by the equivalent-cure-time (Arrhenius) method used on the shop floor:
    t_eq(x) = integral exp(-Ea/R (1/T - 1/T_ref)) dt,   cured when t_eq >= 1.1 * t90(T_ref)   (rheometer t90)
Overcure check at the surface: t_eq <= 3 * t90 (reversion limit).
Compound data are typical values (t90 from an MDR at 160 C); replace with our rheometer curves.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)
R_GAS, T_REF = 8.314, 160.0
ALPHA = 0.25 / (1150 * 1800)            # m^2/s  (k / rho cp) for filled rubber
T_MOLD, T_BLADDER, T_START, T_AIR = 165.0, 180.0, 40.0, 35.0
H_AIR = 12.0                             # W/m^2K after demolding
K = 0.25
LOAD_UNLOAD_MIN = 1.5

# section build-ups (mm) — crown: liner | carcass | (breaker) | base | tread (+ pattern rubber); bead: apex + bead
SECTIONS = {
    "baseline_crown": 1.2 + 2.0 + 2.5 + 5.5 + 1.0,
    "equa_crown":     1.2 + 2.0 + 1.6 + 2.5 + 5.5 + 1.0,      # Spine: 2 aramid breaker plies with skim (+1.6 mm)
    "bead":           14.0,
}
COMPOUNDS = {   # t90 at 160 C (min), activation energy (J/mol)
    "baseline": {"t90": 7.5, "Ea": 92e3, "label": "CB tread (ICE baseline)"},
    "coolcore": {"t90": 9.0, "Ea": 95e3, "label": "CoolCore silica tread (silica slows sulfur cure; DPG-boosted)"},
}


def simulate(th_mm: float, press_min: float, comp: dict, cool_min: float = 25.0, n: int = 61, dt: float = 0.25):
    L = th_mm / 1000
    x = np.linspace(0, L, n); dx = x[1] - x[0]
    T = np.full(n, T_START)
    teq = np.zeros(n)
    r = ALPHA * dt / dx ** 2
    # implicit (backward Euler) tridiagonal system, rebuilt per phase
    def step(T, left, right):
        A = np.zeros((n, n)); b = T.copy()
        for i in range(1, n - 1):
            A[i, i - 1] = -r; A[i, i] = 1 + 2 * r; A[i, i + 1] = -r
        for side, i, j in (("l", 0, 1), ("r", n - 1, n - 2)):
            bc = left if side == "l" else right
            if bc[0] == "T":
                A[i, i] = 1; b[i] = bc[1]
            else:                       # convection: -k dT/dx = h (T - Ta)
                h, ta = bc[1], bc[2]
                bi = h * dx / K
                A[i, i] = 1 + 2 * r + 2 * r * bi; A[i, j] = -2 * r; b[i] = T[i] + 2 * r * bi * ta
        return np.linalg.solve(A, b)
    hist_t, hist_core, hist_teq = [], [], []
    t = 0.0
    total = (press_min + cool_min) * 60
    while t < total:
        in_press = t < press_min * 60
        left = ("T", T_BLADDER) if in_press else ("h", H_AIR, T_AIR)
        right = ("T", T_MOLD) if in_press else ("h", H_AIR, T_AIR)
        T = step(T, left, right)
        teq += np.exp(-comp["Ea"] / R_GAS * (1 / (T + 273.15) - 1 / (T_REF + 273.15))) * dt / 60
        t += dt
        if int(t / dt) % 20 == 0:
            hist_t.append(t / 60); hist_core.append(T.min() if in_press else T[n // 2]); hist_teq.append(teq.min())
    return {"teq_min": float(teq.min()), "teq_max": float(teq.max()), "x_slowest_mm": float(x[np.argmin(teq)] * 1000),
            "hist": (hist_t, hist_core, hist_teq)}


def min_press_time(th_mm, comp):
    need = 1.1 * comp["t90"]
    lo, hi = 2.0, 40.0
    for _ in range(18):
        mid = 0.5 * (lo + hi)
        if simulate(th_mm, mid, comp)["teq_min"] >= need:
            hi = mid
        else:
            lo = mid
    s = simulate(th_mm, hi, comp)
    return {"press_min": round(hi, 2), "teq_core": round(s["teq_min"], 2), "teq_surface": round(s["teq_max"], 2),
            "overcure_ratio_surface": round(s["teq_max"] / comp["t90"], 2), "need": round(need, 2)}


def main():
    res = {}
    cases = {"ICE baseline (CB tread, no breaker)": ("baseline_crown", "baseline"),
             "Equa (CoolCore + Spine breaker)": ("equa_crown", "coolcore"),
             "bead, baseline compound": ("bead", "baseline"), "bead, CoolCore line": ("bead", "coolcore")}
    for name, (sec, comp) in cases.items():
        r = min_press_time(SECTIONS[sec], COMPOUNDS[comp])
        r.update(thickness_mm=SECTIONS[sec], compound=COMPOUNDS[comp]["label"])
        res[name] = r
        print(name, r, flush=True)
    base = max(res["ICE baseline (CB tread, no breaker)"]["press_min"], res["bead, baseline compound"]["press_min"])
    equa = max(res["Equa (CoolCore + Spine breaker)"]["press_min"], res["bead, CoolCore line"]["press_min"])
    per_day = lambda m: 24 * 60 / (m + LOAD_UNLOAD_MIN) * 2       # two-cavity press
    summary = {"cases": res, "governing_press_min": {"baseline": base, "equa": equa},
               "tyres_per_press_day": {"baseline": round(per_day(base)), "equa": round(per_day(equa))},
               "capacity_change_pct": round(100 * (per_day(equa) / per_day(base) - 1), 1),
               "curing_cost_note": "curing ~8-10 % of conversion cost; a capacity loss x that share = cost per tyre",
               "assumptions": {"mold_C": T_MOLD, "bladder_C": T_BLADDER, "start_C": T_START, "alpha_m2s": ALPHA,
                               "post_cure_cooling_min": 25, "two_cavity_press": True, "load_unload_min": LOAD_UNLOAD_MIN}}
    (OUT / "cure.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))
    # figure: governing (crown) histories
    plt.rcParams.update({"font.family": "Segoe UI", "font.size": 11})
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.6))
    for name, (sec, comp), col in (("ICE baseline", ("baseline_crown", "baseline"), "#8E8E93"),
                                   ("Equa", ("equa_crown", "coolcore"), "#6C5CE7")):
        pm = res[[k for k in res if k.startswith(name)][0]]["press_min"]
        s = simulate(SECTIONS[sec], pm, COMPOUNDS[comp])
        t, core, teq = s["hist"]
        ax[0].plot(t, core, color=col, lw=2, label=f"{name}: coldest point, press {pm:.1f} min")
        ax[0].axvline(pm, color=col, ls=":", lw=1)
        ax[1].plot(t, teq, color=col, lw=2, label=name)
        ax[1].axhline(1.1 * COMPOUNDS[comp]["t90"], color=col, ls="--", lw=1)
    ax[0].set_xlabel("time (min)"); ax[0].set_ylabel("temperature (°C)"); ax[0].legend(frameon=False, fontsize=9)
    ax[0].set_title("Crown core temperature (press, then demold)", loc="left", fontweight="bold")
    ax[1].set_xlabel("time (min)"); ax[1].set_ylabel("equivalent cure at 160 °C (min)")
    ax[1].set_title("Slowest point reaches 1.1 × t90 (dashed)", loc="left", fontweight="bold"); ax[1].legend(frameon=False)
    for a in ax:
        a.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "cure.png", dpi=150)


if __name__ == "__main__":
    main()
