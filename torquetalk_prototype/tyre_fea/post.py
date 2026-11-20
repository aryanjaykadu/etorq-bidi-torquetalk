"""A3-A4 (+ inputs for A5-A7) — post-processing of a full-tyre run.

The run is displacement-controlled; every loaded result set k has a snapshot (strains, footprint, cord stress).
Quantities at a target wheel load are interpolated linearly between the two bracketing snapshots.

Rolling resistance (strain-amplitude method): as the tyre rolls, every material point travels once around
the ring and sees the strain history found around the loaded FE ring. Per element ring:
    dissipated energy per revolution = pi * tan(delta) * G * |d_eps|^2 * V_ring,
with d_eps = half the peak-to-peak deviatoric strain (cylindrical frame, so the ring is rotation-invariant).
Compounds differ only in tan(delta), so one FE run per structure serves every compound set.
"""
from __future__ import annotations

import json
import math
import re

import numpy as np

from .materials import COMPOUNDS, PLIES, RUBBERS
from .model import NTG, RUNS, TyreModel

ROLL_R = 0.2335           # m
R_OUT_MM = 233.4


def read_num(path, width=16) -> np.ndarray:
    """Fortran E16.7 fixed-width reader (handles '0.5183901-315' style 3-digit exponents)."""
    rows = []
    for line in open(path):
        line = line.rstrip("\n")
        vals = []
        for k in range(0, len(line), width):
            f = line[k:k + width].strip()
            if not f:
                continue
            if "E" not in f and re.search(r"\d[+-]\d+$", f):
                f = re.sub(r"(\d)([+-]\d+)$", r"\1E\2", f)
            vals.append(float(f))
        if vals:
            rows.append(vals)
    return np.array(rows)


def load(name: str) -> dict:
    d = RUNS / name
    info = json.loads((d / "mesh.json").read_text())
    p = {k: v for k, v in info["params"].items() if k not in ("phi_b", "r0")}
    tm = TyreModel(**p)
    r = {"info": info, "model": tm, "dir": d, "pilot": read_num(d / "pilot.txt")}
    if (d / "cord_infl.txt").exists():
        r["cord_infl"] = read_num(d / "cord_infl.txt")
    if (d / "disp_infl.txt").exists():
        r["disp_infl"] = read_num(d / "disp_infl.txt")
    r["snaps"] = sorted(int(f.stem[6:]) for f in d.glob("snap_E*.txt"))
    return r


def snap(r: dict, k: int) -> dict:
    d = r["dir"]
    return {"E": read_num(d / f"snap_E{k}.txt"), "F": read_num(d / f"snap_F{k}.txt"), "C": read_num(d / f"snap_C{k}.txt")}


# ------------------------------------------------------------------ load / deflection
def load_curve(r: dict) -> dict:
    c = r["pilot"]
    valid = ~((c[:, 0] > 1.0001) & (np.abs(c[:, 4]) < 1e-9) & (c[:, 1] > 1.0))    # a failed final set reads zero
    t, uz, ux, fx, fz = c[:, 0], c[:, 1], c[:, 2], np.abs(c[:, 3]) * 2, np.abs(c[:, 4]) * 2
    s2 = (t > 1.0001) & (t <= 2.0001)
    touch = float(np.interp(5.0, fz[s2], uz[s2])) if s2.any() and fz[s2].max() > 5 else float("nan")
    return {"t": t, "uz": uz, "fz": fz, "defl": uz - touch, "touch_uz": touch, "fx": fx, "ux": ux, "valid": valid,
            "t_end": float(t[valid][-1])}


def bracket(r: dict, f_target: float) -> list[tuple[int, float]]:
    """Two snapshots around f_target (prefer step 2, else step 5) with linear weights."""
    lc = load_curve(r)
    for lo, hi in ((1.0001, 2.0001), (4.0001, 5.0001)):
        ks = [k for k in r["snaps"] if k <= len(lc["t"]) and lc["valid"][k - 1] and lo < lc["t"][k - 1] <= hi]
        fs = [lc["fz"][k - 1] for k in ks]
        for a in range(len(ks) - 1):
            if fs[a] <= f_target <= fs[a + 1]:
                w = (f_target - fs[a]) / max(1e-9, fs[a + 1] - fs[a])
                return [(ks[a], 1 - w), (ks[a + 1], w)]
    # up to 3 % beyond the last solved load: linear extrapolation from the last two snapshots (flagged in the report)
    ks = [k for k in r["snaps"] if k <= len(lc["t"]) and lc["valid"][k - 1]]
    if len(ks) >= 2 and f_target <= 1.03 * lc["fz"][ks[-1] - 1]:
        f1, f2 = lc["fz"][ks[-2] - 1], lc["fz"][ks[-1] - 1]
        w = (f_target - f1) / max(1e-9, f2 - f1)
        return [(ks[-2], 1 - w), (ks[-1], w)]
    return []


def at_load(r: dict, f: float) -> float:
    lc = load_curve(r)
    m = (((lc["t"] > 1.0001) & (lc["t"] <= 2.0001)) | (lc["t"] > 4.0001)) & lc["valid"]
    fz, de = lc["fz"][m], lc["defl"][m]
    o = np.argsort(fz)
    if fz.max() >= f * 0.999:
        return float(np.interp(f, fz[o], de[o]))
    if fz.max() >= f / 1.03:                       # <= 3 % extrapolation from the last two points
        f1, f2, d1, d2 = fz[o][-2], fz[o][-1], de[o][-2], de[o][-1]
        return float(d2 + (f - f2) * (d2 - d1) / max(1e-9, f2 - f1))
    return float("nan")


# ------------------------------------------------------------------ rolling resistance
def _meta(r):
    meta = r["info"]["meta"]
    return (np.array([m[0] for m in meta]), np.array([m[1] for m in meta]), np.array([m[3] for m in meta]))


def dissipation_snap(r: dict, E: np.ndarray, compound: str, temps: dict | None = None) -> dict:
    vol, eps = E[:, 0], E[:, 1:7]
    I, Lr, M = _meta(r)
    cset = COMPOUNDS[compound]
    out = {}
    for i in np.unique(I):
        for l in np.unique(Lr):
            sel = (I == i) & (Lr == l)
            e = eps[sel]
            mat = M[sel][0]
            dev = e[:, :3] - e[:, :3].mean(axis=1, keepdims=True)
            amp_n = (dev.max(axis=0) - dev.min(axis=0)) / 2
            amp_s = (e[:, 3:].max(axis=0) - e[:, 3:].min(axis=0)) / 2 / 2      # tensor shear = engineering / 2
            de2 = float((amp_n ** 2).sum() + 2 * (amp_s ** 2).sum())
            key = {"tread": cset["tread"], "base": cset["base"]}.get(mat, mat)
            rb = RUBBERS[key]
            G = rb.G * (NTG if mat == "tread" else (getattr(r["model"], "sidewall_scale", 1.0) if mat == "sidewall" else 1.0))
            T = temps.get((int(i), int(l)), 60.0) if temps else 60.0
            v = float(vol[sel].sum())
            out[(int(i), int(l))] = {"mat": mat, "rubber": key, "E_rev": math.pi * rb.tan_d(T) * G * de2 * v,
                                     "V": v, "de": math.sqrt(de2), "tan_d": rb.tan_d(T)}
    return out


def dissipation(r: dict, compound: str, fz: float, temps=None) -> dict:
    out = {}
    for k, w in bracket(r, fz):
        d = dissipation_snap(r, snap(r, k)["E"], compound, temps)
        for key, x in d.items():
            o = out.setdefault(key, {**x, "E_rev": 0.0, "de": 0.0})
            o["E_rev"] += w * x["E_rev"]; o["de"] += w * x["de"]
    return out


def rolling_resistance(r: dict, compound: str, fz: float, temps=None) -> dict:
    d = dissipation(r, compound, fz, temps)
    e_rev = 2 * sum(x["E_rev"] for x in d.values())          # full tyre, N.mm per revolution
    f_rr = e_rev / (2 * math.pi * ROLL_R * 1000)
    share = {}
    for x in d.values():
        share[x["mat"]] = share.get(x["mat"], 0) + 2 * x["E_rev"] / e_rev
    return {"E_rev_J": e_rev / 1000, "F_rr_N": f_rr, "RRC": f_rr / fz, "share": share, "rings": d}


# ------------------------------------------------------------------ cords
def _cord(r: dict, s: np.ndarray) -> dict:
    shells = r["model"].build()["shells"]
    res = {}
    for kind, base, ply in (("carcass", 100, "nylon"), ("breaker", 200, "aramid")):
        idx = [k for k, (_, sid) in enumerate(shells) if base <= sid < base + 100]
        if not idx:
            continue
        sig = float(np.abs(s[idx]).max())
        res[kind] = {"max_stress_MPa_smeared": sig, "max_tension_N_per_cord": sig * 100.0 / PLIES[ply].epdm}
    return res


def cord_tension(r: dict, fz: float | None = None) -> dict:
    if fz is None:
        return _cord(r, r["cord_infl"])
    out = {}
    for k, w in bracket(r, fz):
        for kind, v in _cord(r, snap(r, k)["C"]).items():
            o = out.setdefault(kind, {"max_stress_MPa_smeared": 0.0, "max_tension_N_per_cord": 0.0})
            for kk in o:
                o[kk] += w * v[kk]
    return out


# ------------------------------------------------------------------ footprint
def footprint(r: dict, fz: float) -> dict:
    br = bracket(r, fz)
    k = max(br, key=lambda x: x[1])[0]                       # nearest snapshot
    f = snap(r, k)["F"]
    f = f[(np.round(f[:, 0]) == 3) & (f[:, 4] >= 2) & (f[:, 3] > 1e-5)]
    x, y, p = f[:, 1], f[:, 2], f[:, 3]
    tm = r["model"]
    phis, R, Y = tm.section()
    yo, ro = Y[:, -1], R[:, -1]
    ds = np.hypot(np.diff(yo), np.diff(ro))
    ym = 0.5 * (yo[1:] + yo[:-1])
    dth = np.radians(2 * tm.fine_deg / tm.n_fine)
    face = np.interp(y, ym, ds) * R_OUT_MM * dth
    lc = load_curve(r)
    return {"snap": k, "fz_snap_N": float(lc["fz"][k - 1]), "n": int(len(f)), "x": x, "y": y, "p": p, "face": face,
            "length_mm": float(x.max() - x.min()), "width_mm": float(2 * y.max()), "p_max_MPa": float(p.max()),
            "p_mean_MPa": float((p * face).sum() / face.sum()), "area_mm2": 2 * float(face.sum()),
            "fz_from_pressure_N": 2 * float((p * face).sum())}
