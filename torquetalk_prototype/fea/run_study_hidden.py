"""Study C — emerging (hidden) sipe: molded 2.75-5.0 mm below the new surface, opens at 50 % wear."""
from dataclasses import replace

from run_study import DESIGNS
from tread_fea import run_case

WEAR = [0.0, 2.0, 2.5, 3.0, 3.5, 4.25]
base = replace(DESIGNS["D_BiDi_full"], sipe_depth=5.0, sipe_top_depth=2.75)
for w in WEAR:
    c = replace(base, name=f"C_hidden_w{w:.2f}".replace(".", "p"), wear_mm=w)
    r = run_case(c)
    s = f"K={r['k']:.2f} N/mm" if r.get("ok") else "FAILED " + r.get("error", "")[:200].replace("\n", " ")
    print(f"{c.name:24s} {r['solve_s']:6.1f}s {s}", flush=True)
