"""Study F — lab-rig prediction: same specimens at 0.1 MPa contact pressure (7.3 kg on the 3-block row)."""
from dataclasses import replace

from run_study import DESIGNS
from tread_fea import run_case

for key, tag in (("D_BiDi_full", "ICE_5-20"), ("E_symmetric_reference", "BiDi_12.5")):
    for sgn, d in ((1, "drive"), (-1, "regen")):
        c = replace(DESIGNS[key], name=f"F_lab_{tag}_{d}", pressure=0.10, shear=0.30 * sgn, sipe_depth=0.0, tiebar_h=0.0)
        r = run_case(c)
        s = f"K={r['k']:.2f} N/mm" if r.get("ok") else "FAILED " + r.get("error", "")[:200].replace("\n", " ")
        print(f"{c.name:26s} {r['solve_s']:6.1f}s {s}", flush=True)
