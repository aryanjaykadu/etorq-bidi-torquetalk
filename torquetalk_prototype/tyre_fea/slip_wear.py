"""A6 — longitudinal force vs slip for the whole tyre; A7 — tread-wear prediction (launch + regen duty).

A6: the full-tyre FE gives the static longitudinal stiffness K_x (road sheared under load) and the contact
length 2a. The smeared FE tread is swapped for the real block behaviour from the tread-block study
(drive and regen stiffness differ for directional blocks): springs in series,
    1/K_dir = 1/K_carcass + 1/(k_block,dir * A_net).
Brush model: slip stiffness C_k = K_x * a; force curve with a parabolic pressure (Fiala):
    Fx = mu Fz (3 t - 3 t^2 + t^3),  t = C_k |s| / (3 mu Fz),  saturating at t = 1.
A7: in the adhesion range the frictional work per metre rolled is Fx * slip = Fx^2 / C_k (Archard/Schallamach:
wear volume ~ frictional energy). Across the width, local wear depth ~ local pressure, so the most-loaded rib
sets the life. Life ratio = (energy ratio) x (rib-peak ratio).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .materials import RUBBERS
from .model import NTG
from . import post

FEA_BLOCK = Path(__file__).resolve().parents[1] / "fea" / "fea_summary.json"
BLOCK_AREA = 3 * 12.0 * 10.0          # block-study row: 3 blocks x 12 mm x 10 mm (half width), mm^2
TREAD_H = 5.5


def block_stiffness() -> dict:
    d = json.loads(FEA_BLOCK.read_text())["study_D_wall_draft_sweep"]
    k = lambda key, dr: d[key][f"K_{dr}"] / BLOCK_AREA
    return {"directional": {"drive": k("5/20", "drive"), "regen": k("5/20", "regen")},
            "balance": {"drive": k("12.5/12.5", "drive"), "regen": k("12.5/12.5", "regen")}}


def longitudinal(run: dict, fz: float) -> dict:
    lc = post.load_curve(run)
    s3 = (lc["t"] > 2 + 1e-4) & (lc["t"] <= 3 + 1e-4)
    kx_fe = float(lc["fx"][s3][-1] / abs(lc["ux"][s3][-1]))                 # N/mm, full tyre
    fz_shear = float(lc["fz"][s3][-1])                                       # load at which the road was sheared
    fp = post.footprint(run, fz)
    a = fp["length_mm"] / 2
    a_gross = fp["area_mm2"]
    g = RUBBERS["tread_cb"].G * NTG
    k_tread_fe = g * a_gross / TREAD_H
    k_carc = 1.0 / max(1e-9, 1.0 / kx_fe - 1.0 / k_tread_fe)
    blocks = block_stiffness()
    out = {"Kx_FE_N_per_mm": kx_fe, "Fz_during_shear_N": fz_shear, "half_length_mm": a, "contact_area_mm2": a_gross, "K_carcass_N_per_mm": k_carc,
           "K_tread_smeared_FE_N_per_mm": k_tread_fe}
    for pattern, kb in blocks.items():
        for dr in ("drive", "regen"):
            kt = kb[dr] * a_gross * NTG
            k = 1.0 / (1.0 / k_carc + 1.0 / kt)
            ck = k * a                                                      # N per unit slip
            out[f"{pattern}_{dr}"] = {"K_N_per_mm": k, "C_kappa_N": ck, "C_kappa_over_Fz": ck / fz}
        out[f"{pattern}_regen_over_drive"] = out[f"{pattern}_regen"]["C_kappa_N"] / out[f"{pattern}_drive"]["C_kappa_N"]
    return out


def fiala(ck: float, mu: float, fz: float, kappa: np.ndarray) -> np.ndarray:
    s = np.abs(kappa) / (1 + np.abs(kappa))
    t = np.minimum(ck * s / (3 * mu * fz), 1.0)
    return np.sign(kappa) * mu * fz * (3 * t - 3 * t ** 2 + t ** 3)


def rib_peak(run: dict, fz: float, bins: int = 8) -> float:
    """Most-loaded lateral rib: max over width bins of the mean contact pressure / overall mean."""
    fp = post.footprint(run, fz)
    y, p = np.abs(fp["y"]), fp["p"]
    edges = np.linspace(0, y.max() + 1e-6, bins + 1)
    m = [p[(y >= edges[k]) & (y < edges[k + 1])].mean() for k in range(bins) if ((y >= edges[k]) & (y < edges[k + 1])).any()]
    return float(max(m) / p.mean())


def wear_life(base_run: dict, equa_run: dict, fz: float, regen_share: float = 0.5) -> dict:
    """Relative tread life, ICE-pattern baseline vs Equa, on an EV duty where the same force magnitudes act in
    drive and in regen (regen_share = share of tangential work done braking)."""
    lb, le = longitudinal(base_run, fz), longitudinal(equa_run, fz)
    e = lambda l, pat: (1 - regen_share) / l[f"{pat}_drive"]["C_kappa_N"] + regen_share / l[f"{pat}_regen"]["C_kappa_N"]
    e_base, e_equa = e(lb, "directional"), e(le, "balance")
    e_base_ice = 1.0 / lb["directional_drive"]["C_kappa_N"]          # same tyre on an ICE bike (no regen)
    rb, re_ = rib_peak(base_run, fz), rib_peak(equa_run, fz)
    energy_ratio = e_base / e_equa
    return {"friction_energy_ratio_base_over_equa": energy_ratio, "rib_peak_base": rb, "rib_peak_equa": re_,
            "life_ratio_equa_over_base": energy_ratio * rb / re_,
            "ev_penalty_on_baseline": e_base / e_base_ice, "regen_share": regen_share,
            "note": "abrasion resistance of CoolCore vs CB tread assumed equal (needs DIN 53516 / LAT100 test)"}
