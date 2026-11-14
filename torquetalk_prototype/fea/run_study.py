"""Runs the full E-TORQ BiDi tread FEA study in ANSYS MAPDL (sequential, resumable).

Study A — drive vs regen tangential stiffness for 5 tread designs.
Study B — wear-code: tangential stiffness vs tread wear, with and without the coded features.
Results are cached per case in runs/<case>/result.json, so the script can be re-run safely.
"""
from __future__ import annotations

import json
import sys
import time
from dataclasses import replace

from tread_fea import Case, HERE, run_case

DESIGNS = {
    "A_ICE_directional": Case(name="", chamfer_left=0.8, chamfer_right=0.0),
    "B_double_chamfer": Case(name="", chamfer_left=0.8, chamfer_right=0.8),
    "C_double_chamfer_tiebar": Case(name="", chamfer_left=0.8, chamfer_right=0.8, tiebar_h=1.5),
    "D_BiDi_full": Case(name="", chamfer_left=0.8, chamfer_right=0.8, tiebar_h=1.5, sipe_depth=2.75),
    "E_symmetric_reference": Case(name="", wall_left_deg=12.5, wall_right_deg=12.5, chamfer_left=0.8,
                                  chamfer_right=0.8, tiebar_h=1.5, sipe_depth=2.75),
}
WEAR_MM = [0.0, 1.0, 2.0, 2.5, 3.0, 3.5, 3.75, 4.25, 4.75]
PLAIN = Case(name="", chamfer_left=0.8, chamfer_right=0.8)   # same block without sipes / tie-bars


def cases():
    out = []
    for key, c in DESIGNS.items():
        for sgn, d in ((1, "drive"), (-1, "regen")):
            out.append(("A", key, d, replace(c, name=f"A_{key}_{d}", shear=0.30 * sgn)))
    for w in WEAR_MM:
        tag = f"{w:.2f}".replace(".", "p")
        out.append(("B", "coded", w, replace(DESIGNS["D_BiDi_full"], name=f"B_coded_w{tag}", wear_mm=w)))
        out.append(("B", "plain", w, replace(PLAIN, name=f"B_plain_w{tag}", wear_mm=w)))
    return out


if __name__ == "__main__":
    allc = cases()
    t0 = time.time()
    for n, (study, key, var, c) in enumerate(allc, 1):
        r = run_case(c)
        status = f"K={r['k']:.2f} N/mm" if r.get("ok") else "FAILED: " + r.get("error", "")[:160].replace("\n", " ")
        print(f"[{n:2d}/{len(allc)}] {c.name:34s} {r['nodes']:6d} nodes  {r['solve_s']:6.1f}s  {status}", flush=True)
    print(f"done in {(time.time() - t0) / 60:.1f} min", flush=True)
    (HERE / "study_done.flag").write_text("ok")
