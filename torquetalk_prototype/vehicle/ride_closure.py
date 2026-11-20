"""Can the last ride gap (Equa 2.0 bar vs ICE-baseline tyre, hub-motor EV) be closed at vehicle level?

Uses the FEA vertical stiffnesses (baseline 2.25 bar, Equa 2.0 bar from the pressure sweep) in the rear quarter-car on
an ISO 8608 class C road at 40 km/h:
  1. rear shock retune: spring 16-34 kN/m x damper 600-2200 Ns/m
  2. unsprung mass of the hub-motor wheel
  3. reference: a petrol scooter (engine-swingarm unit, 22 kg unsprung) on its normal tyre
Output: vehicle/out/ride_closure.json
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import vehicle.dynamics as D  # noqa: E402

FEA = ROOT / "tyre_fea" / "out"


def main():
    ps = json.loads((FEA / "pressure_sweep.json").read_text())
    kb = ps["baseline_2.25bar"]["k_t"] * 1e3
    ke = next(r for r in ps["sweep"] if abs(r["bar"] - 2.0) < 1e-6)["k_t"] * 1e3
    q = lambda m_u, ks, cs, kt: D.quarter_car(D.VEH["m_total"] * D.VEH["rear_static_share"] - m_u, m_u, ks, cs, kt, 40 / 3.6, "C")
    hub = D.UNSPRUNG["EV hub motor (motor + wheel + arm share)"]
    a_b, fd_b, _ = q(hub, D.VEH["k_susp"], D.VEH["c_susp"], kb)
    a_e, fd_e, _ = q(hub, D.VEH["k_susp"], D.VEH["c_susp"], ke)
    grid = [(q(hub, ks, cs, ke), cs, ks) for cs in np.arange(600, 2201, 100) for ks in np.arange(16e3, 34001, 2000)]
    (a_r, fd_r, _), cs_r, ks_r = min(grid, key=lambda g: g[0][1])
    masses = np.arange(10.0, 16.01, 0.25)
    fds = [q(m, D.VEH["k_susp"], D.VEH["c_susp"], ke)[1] for m in masses]
    m_match = float(np.interp(fd_b, fds, masses))                 # dyn load rises with unsprung mass
    a_ice, fd_ice, _ = q(D.UNSPRUNG["ICE scooter (engine-swingarm unit)"], D.VEH["k_susp"], D.VEH["c_susp"], kb)
    res = {"baseline_tyre_hub_EV": {"acc": a_b, "dyn_load": fd_b},
           "equa_2bar_stock_shock": {"acc": a_e, "dyn_load": fd_e, "vs_baseline_pct": 100 * (fd_e / fd_b - 1)},
           "best_shock_retune": {"spring_N_per_m": float(ks_r), "damper_Ns_per_m": float(cs_r), "acc": a_r, "dyn_load": fd_r,
                                 "closes_gap": bool(fd_r <= fd_b)},
           "unsprung_mass_to_match_baseline_kg": m_match, "unsprung_saving_needed_kg": hub - m_match,
           "petrol_scooter_on_normal_tyre": {"acc": a_ice, "dyn_load": fd_ice}}
    (Path(__file__).resolve().parent / "out" / "ride_closure.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
