"""Study D — wall-draft sweep: how symmetric must the block walls be to equalise drive/regen stiffness?"""
from dataclasses import replace

from run_study import DESIGNS
from tread_fea import run_case

for lead, trail in ((8.0, 16.0), (10.0, 14.0)):
    for sgn, d in ((1, "drive"), (-1, "regen")):
        c = replace(DESIGNS["D_BiDi_full"], name=f"D_walls_{int(lead)}_{int(trail)}_{d}",
                    wall_left_deg=lead, wall_right_deg=trail, shear=0.30 * sgn)
        r = run_case(c)
        s = f"K={r['k']:.2f} N/mm" if r.get("ok") else "FAILED " + r.get("error", "")[:200].replace("\n", " ")
        print(f"{c.name:28s} {r['solve_s']:6.1f}s {s}", flush=True)
