"""A5 — steady temperature map of the tyre cross-section (ANSYS MAPDL, PLANE55 axisymmetric).

Heat source: the rolling dissipation of every element ring (post.dissipation) x revolutions per second,
spread over the ring volume. Boundaries:
  * outer surface: forced convection, h = 10 + 3.5 v  (W/m^2K, v in m/s), ambient 35 C (Indian summer)
  * inner surface: convection to the cavity air; the cavity air balances against the rim (energy balance)
  * bead face: held at the rim temperature — 75 C on a hub-motor EV wheel, 45 C on an ICE wheel
tan(delta) depends on temperature, so heat <-> temperature is iterated to a fixed point.
"""
from __future__ import annotations

import math
import os
import subprocess

import numpy as np

from . import post
from .model import AWP, EXE, RUNS

K_RUBBER = 0.25e-3          # W/(mm K)
H_IN, H_RIM = 15e-6, 20e-6  # W/(mm^2 K)
RIM_AREA = 2 * math.pi * 160 * 55.0     # rim well area facing the cavity (mm^2)


def _solve(name, R, Y, ns, nl, q, t_amb, h_out, t_cav, t_rim):
    """One MAPDL steady thermal solve on the half cross-section. q[(i,l)] in W/mm^3. Returns nodal T, inner heat flow."""
    d = RUNS / name
    d.mkdir(parents=True, exist_ok=True)
    nid = lambda i, l: 1 + i * nl + l
    L = ["/BATCH", "/PREP7", "ET,1,PLANE55", "KEYOPT,1,3,1", f"MP,KXX,1,{K_RUBBER}"]
    for i in range(ns + 1):
        for l in range(nl):
            L.append(f"N,{nid(i, l)},{R[i][l]:.5f},{Y[i][l]:.5f}")
    eids = {}
    e = 0
    for i in range(ns):
        for l in range(nl - 1):
            e += 1; eids[(i, l)] = e
            a, b, c, dd = nid(i, l), nid(i + 1, l), nid(i + 1, l + 1), nid(i, l + 1)
            # ensure counter-clockwise in (r, y)
            p = np.array([[R[i][l], Y[i][l]], [R[i + 1][l], Y[i + 1][l]], [R[i + 1][l + 1], Y[i + 1][l + 1]], [R[i][l + 1], Y[i][l + 1]]])
            area = 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])
            L.append(f"E,{a},{b},{c},{dd}" if area > 0 else f"E,{dd},{c},{b},{a}")
    L += ["FINISH", "/SOLU", "ANTYPE,STATIC"]
    for (i, l), v in q.items():
        if (i, l) in eids:
            L.append(f"BFE,{eids[(i, l)]},HGEN,,{v:.6e}")
    # outer surface (node layer nl-1) and inner surface (layer 0): convection via SF on node pairs
    L.append("NSEL,NONE")
    for i in range(ns + 1):
        L.append(f"NSEL,A,NODE,,{nid(i, nl - 1)}")
    L.append(f"SF,ALL,CONV,{h_out:.6e},{t_amb}")
    L.append("NSEL,NONE")
    for i in range(ns + 1):
        L.append(f"NSEL,A,NODE,,{nid(i, 0)}")
    L.append(f"SF,ALL,CONV,{H_IN:.6e},{t_cav}")
    L.append("ALLSEL")
    for l in range(nl):
        L.append(f"D,{nid(ns, l)},TEMP,{t_rim}")
    L += ["SOLVE", "FINISH", "/POST1", "SET,LAST", f"*DIM,TA,,{(ns + 1) * nl}", "*VGET,TA(1),NODE,1,TEMP",
          "*CFOPEN,temps,txt", "*VWRITE,TA(1)", "(E16.7)", "*CFCLOS", "FINISH"]
    (d / "thermal.inp").write_text("\n".join(L) + "\n", encoding="ascii")
    env = dict(os.environ, AWP_ROOT261=AWP, ANSYS261_DIR=AWP + r"\ANSYS")
    (d / "temps.txt").unlink(missing_ok=True)
    subprocess.run([EXE, "-b", "-i", str(d / "thermal.inp"), "-o", str(d / "thermal.out"), "-dir", str(d), "-np", "1"],
                   env=env, cwd=d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    T = np.loadtxt(d / "temps.txt").reshape(ns + 1, nl)
    # heat into the cavity through the liner (W, half section, full ring)
    q_in = 0.0
    for i in range(ns):
        ds = math.hypot(R[i + 1][0] - R[i][0], Y[i + 1][0] - Y[i][0])
        rm = 0.5 * (R[i + 1][0] + R[i][0])
        tm = 0.5 * (T[i, 0] + T[i + 1, 0])
        q_in += H_IN * (tm - t_cav) * 2 * math.pi * rm * ds
    return T, q_in


def steady_temperature(run: dict, compound: str, fz: float, speed_kmh: float, t_rim: float, t_amb: float = 35.0,
                       tag: str = "th") -> dict:
    tm = run["model"]
    phis, R, Y = tm.section()
    ns, nl = tm.n_s, R.shape[1]
    v = speed_kmh / 3.6
    rps = v / (2 * math.pi * post.ROLL_R)
    h_out = (10 + 3.5 * v) * 1e-6
    temps = None
    t_cav = 0.5 * (t_amb + t_rim) + 10
    for it in range(6):
        rr = post.rolling_resistance(run, compound, fz, temps)
        q = {k: x["E_rev"] * 1e-3 * rps / x["V"] for k, x in rr["rings"].items()}        # W/mm^3
        T, q_in = _solve(f"{run['info']['name']}_{tag}", R, Y, ns, nl, q, t_amb, h_out, t_cav, t_rim)
        q_in_full = 2 * q_in
        t_cav_new = t_rim + q_in_full / (H_RIM * RIM_AREA)
        el_t = {(i, l): float(T[i:i + 2, l:l + 2].mean()) for i in range(ns) for l in range(nl - 1)}
        delta = max(abs(el_t[k] - temps[k]) for k in el_t) if temps else 99
        temps, t_cav = el_t, 0.5 * t_cav + 0.5 * t_cav_new
        if delta < 0.3:
            break
    crown = max(temps[(i, l)] for (i, l) in temps if phis[i] < 40 and l >= 2)
    belt = max(temps[(i, l)] for (i, l) in temps if phis[i] < 55 and l in (1, 2))
    return {"T_nodes": T.tolist(), "T_elem": {f"{k[0]},{k[1]}": v for k, v in temps.items()}, "crown_max_C": crown,
            "belt_edge_max_C": belt, "max_C": float(T.max()), "cavity_C": t_cav, "rr": {k: v for k, v in rr.items() if k != "rings"},
            "heat_W": rr["F_rr_N"] * v, "iterations": it + 1, "speed_kmh": speed_kmh, "t_rim": t_rim, "t_amb": t_amb}
