"""Generate firmware_esp32/TorqueTalk/passport.h from tyre_passport.json (what the QR scan would load OTA)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
pp = json.loads((ROOT.parent / "tyre_passport.json").read_text(encoding="utf-8"))
curve = pp["stiffness_curve"]
stages = [s["wear"] for s in pp["wear_code_steps"]]
def f(v):
    s = f"{float(v):.6g}"
    if "." not in s and "e" not in s:
        s += ".0"
    return s + "f"
lines = [
    "// AUTO-GENERATED from tyre_passport.json by make_passport_header.py — do not edit",
    "#pragma once", '#include "torquetalk_core.h"', "",
    f"// {pp['sku']}",
    f"// stiffness curve source: {pp.get('stiffness_curve_source', 'parametric')}",
    "static const tt::TyreFile PASSPORT = {",
    f"  {f(pp['rolling_radius_m'])}, {f(pp['tread_depth_mm'])}, {f(pp['slip_stiffness_norm_new'])},",
    "  {" + ", ".join(f(s) for s in stages) + "}, " + str(len(stages)) + ",",
    "  {" + ", ".join(f(c[0]) for c in curve) + "},",
    "  {" + ", ".join(f(c[1]) for c in curve) + "}, " + str(len(curve)) + ",",
    f"  {f(pp['temperature_coefficient_per_degC'])}, {f(pp['reference_temperature_degC'])}, {f(pp['radius_loss_per_unit_pressure_loss'])},",
    f"  {f(pp['grip_envelope']['slip_excess_ratio_alarm'])}, {f(pp['grip_envelope']['absolute_slip_alarm'])}, {f(pp['grip_envelope']['min_force_ratio_for_check'])},",
    f"  {f(pp['regen_limiter']['target_slip'])}, {f(pp['regen_limiter']['initial_cut_scale'])}, {f(pp['regen_limiter']['release_rate_per_s'])}, {f(pp['regen_limiter']['hold_time_s'])}",
    "};", ""]
out = ROOT / "firmware_esp32" / "TorqueTalk" / "passport.h"
out.write_text("\n".join(lines), encoding="utf-8")
print("wrote", out)
