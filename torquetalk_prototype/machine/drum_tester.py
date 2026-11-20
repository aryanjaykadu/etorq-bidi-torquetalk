"""D — Equa Drum: a load/speed endurance tester for 10-14 inch two-wheeler tyres (ECE R75-style test).

Engineering calculations (machine design) + a parametric CAD assembly (CadQuery -> STEP, STL, SVG views).
Spec (sized for the Equa 90/90-12 58J and its siblings):
  * drum OD 1700 mm (the R75 test-drum diameter), 300 mm face, steel shell
  * speed 0-130 km/h (speed symbol J = 100 km/h + margin), load 0-3.0 kN (130 % of LI 58)
  * tyre on a carriage running on linear rails, pushed onto the drum by a pneumatic cylinder via an S-type load cell
  * AC motor + VFD, poly-V belt; burst-containment guard
Run with the CadQuery venv:  ..\\cad\\.venv\\Scripts\\python.exe drum_tester.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)
G = 9.81
RHO_STEEL = 7850.0


def calcs() -> dict:
    c = {}
    # ---- drum
    D, Wf, t_shell = 1.700, 0.300, 0.012
    m_shell = math.pi * D * Wf * t_shell * RHO_STEEL
    m_discs = 2 * math.pi * (D / 2) ** 2 * 0.010 * RHO_STEEL * 0.55          # two lightened end discs (55 % solid)
    m_drum = m_shell + m_discs + 25                                             # + hubs
    J = m_shell * (D / 2) ** 2 + m_discs * (D / 2) ** 2 / 2 + 25 * 0.08 ** 2
    v_max = 130 / 3.6
    w_max = v_max / (D / 2)
    rpm_max = w_max * 60 / (2 * math.pi)
    c["drum"] = {"OD_mm": D * 1000, "face_mm": Wf * 1000, "shell_mm": t_shell * 1000, "mass_kg": round(m_drum, 1),
                 "J_kgm2": round(J, 1), "rpm_at_130": round(rpm_max, 1),
                 "hoop_stress_MPa_at_130": round(RHO_STEEL * v_max ** 2 / 1e6, 2)}
    # ---- power: tyre rolling resistance (worst RRC 0.020 at 3 kN) + bearing/windage + spin-up 0-130 km/h in 60 s
    F_load = 3000.0
    p_rr = 0.020 * F_load * v_max
    p_loss = 0.15 * p_rr + 300
    alpha = w_max / 60
    T_acc = J * alpha
    p_acc = T_acc * w_max
    p_need = p_rr + p_loss + p_acc
    motor_kw = 11.0
    ratio = 1460 / rpm_max
    c["drive"] = {"P_rolling_W": round(p_rr), "P_losses_W": round(p_loss), "P_spinup_W": round(p_acc),
                  "P_total_W": round(p_need), "motor": f"{motor_kw} kW IE3 4-pole + VFD (service factor {motor_kw * 1000 / p_need:.2f})",
                  "belt_ratio": round(ratio, 2), "pulleys_mm": [round(100), round(100 * ratio)],
                  "spinup_torque_drum_Nm": round(T_acc + (p_rr + p_loss) / w_max, 1)}
    # ---- shaft (C45, ASME code with shock factors): drum weight down + test load horizontal + belt pull
    span = 0.700
    Wd = m_drum * G
    T_drum = c["drive"]["spinup_torque_drum_Nm"]
    belt = 2.5 * T_drum / (0.1 * ratio / 2)                                     # F1+F2 ~ 2.5 x effective pull
    R_res = math.hypot(Wd, F_load + belt * 0.15)                                # belt pulley overhung near bearing
    M = R_res * span / 4
    Km, Kt, tau_allow = 1.75, 1.25, 0.75 * 0.18 * 600e6 * 0.5                   # keyway 0.75, 0.18 Sut, 0.5 extra safety
    d = (16 / (math.pi * tau_allow) * math.sqrt((Km * M) ** 2 + (Kt * T_drum) ** 2)) ** (1 / 3)
    d_sel = 60
    E, I = 210e9, math.pi * (d_sel / 1000) ** 4 / 64
    defl = R_res * span ** 3 / (48 * E * I)
    w_n = math.sqrt(48 * E * I / (m_drum * span ** 3))
    c["shaft"] = {"material": "C45 (EN8) normalised", "span_mm": span * 1000, "M_Nm": round(M, 1), "T_Nm": round(T_drum, 1),
                  "d_required_mm": round(d * 1000, 1), "d_selected_mm": d_sel, "deflection_mm": round(defl * 1000, 3),
                  "first_critical_rpm": round(w_n * 60 / (2 * math.pi)), "critical_over_max_speed": round(w_n / w_max, 1)}
    # ---- bearings: UCP212 pillow blocks (C = 52.4 kN)
    P = R_res / 2 * 1.2
    L10 = (52.4e3 / P) ** 3 * 1e6
    c["bearings"] = {"type": "UCP212 pillow block (60 mm bore), 2 off", "C_kN": 52.4, "P_kN": round(P / 1000, 2),
                     "L10_h_at_130": round(L10 / (rpm_max * 60))}
    # ---- loading: pneumatic cylinder, 6 bar, rails friction 5 %, 25 % margin
    F_cyl = F_load * 1.05 * 1.25
    bore = math.sqrt(4 * F_cyl / (math.pi * 0.6e6))
    c["loading"] = {"cylinder_force_N": round(F_cyl), "bore_required_mm": round(bore * 1000, 1), "bore_selected_mm": 100,
                    "load_cell": "S-type 5 kN, C3", "control": "proportional pressure regulator, closed loop on load cell",
                    "rails": "2 x HGR25 linear guides, 4 carriages"}
    # ---- frame: RHS 100x100x5 base, 1.2 m between supports, worst case reaction
    Z = 2 * 1e-6 * (100 ** 3 * 100 / 6 - 90 ** 3 * 90 / 6) / 100 * 1e-3 * 1e3  # m^3 (approx box section modulus)
    Ix = (0.1 ** 4 - 0.09 ** 4) / 12
    Zx = Ix / 0.05
    Mf = (Wd + F_load) * 1.2 / 4
    c["frame"] = {"section": "RHS 100x100x5 (S275), welded", "bending_stress_MPa": round(Mf / Zx / 1e6, 1),
                  "allowable_MPa": 165, "deflection_mm": round((Wd + F_load) * 1.2 ** 3 / (48 * 210e9 * Ix) * 1000, 3)}
    # ---- containment: tyre burst energy at 2.25 bar, 5 L cavity
    E_burst = 0.225e6 * 0.005 / (1.4 - 1) * (1 - (0.101 / 0.326) ** ((1.4 - 1) / 1.4))
    c["safety"] = {"burst_energy_J": round(E_burst), "guard": "3 mm steel mesh + 6 mm polycarbonate window, interlocked door",
                   "e_stop": "Cat 3 safety relay, VFD safe torque off, cylinder dump valve"}
    return c


def cad(c: dict):
    import cadquery as cq
    D = c["drum"]["OD_mm"]; Wf = c["drum"]["face_mm"]
    parts = {}
    # base frame (RHS ladder)
    L_base, W_base, Hc = 2400, 900, 1050                   # drum axis height
    frame = cq.Workplane("XY")
    for y in (-W_base / 2, W_base / 2):
        frame = frame.union(cq.Workplane("XY").box(L_base, 100, 100).translate((0, y, 50)))
    for x in (-L_base / 2 + 50, -200, 300, L_base / 2 - 50):
        frame = frame.union(cq.Workplane("XY").box(100, W_base, 100).translate((x, 0, 50)))
    for x in (-180, 180):                                   # drum pedestals
        for y in (-W_base / 2, W_base / 2):
            frame = frame.union(cq.Workplane("XY").box(120, 120, Hc - 160).translate((x - 100, y, 100 + (Hc - 160) / 2)))
    frame = frame.union(cq.Workplane("XY").box(480, 120, 20).translate((-100, -W_base / 2, Hc - 60)))
    frame = frame.union(cq.Workplane("XY").box(480, 120, 20).translate((-100, W_base / 2, Hc - 60)))
    parts["frame"] = (frame, (0.18, 0.19, 0.21))
    # drum + shaft (axis along Y at x = -100, z = Hc)
    drum = cq.Workplane("XZ").circle(D / 2).circle(D / 2 - 12).extrude(Wf / 2, both=True)
    for s in (-1, 1):
        disc = cq.Workplane("XZ").circle(D / 2 - 12).circle(60).extrude(5, both=True).translate((0, s * (Wf / 2 - 5), 0))
        for k in range(6):
            a = math.radians(30 + 60 * k)
            disc = disc.cut(cq.Workplane("XZ").center(500 * math.cos(a), 500 * math.sin(a)).circle(170).extrude(10, both=True)
                            .translate((0, s * (Wf / 2 - 5), 0)))
        drum = drum.union(disc)
    parts["drum"] = (drum.translate((-100, 0, Hc)), (0.62, 0.64, 0.68))
    shaft = cq.Workplane("XZ").circle(30).extrude(W_base / 2 + 150, both=True).translate((-100, 0, Hc))
    parts["shaft"] = (shaft, (0.75, 0.76, 0.78))
    for y in (-W_base / 2, W_base / 2):                     # pillow blocks
        pb = cq.Workplane("XY").box(200, 70, 30).translate((-100, y, Hc - 45)).union(
            cq.Workplane("XZ").circle(65).extrude(35, both=True).translate((-100, y, Hc)))
        parts[f"bearing{int(y > 0)}"] = (pb, (0.25, 0.47, 0.85))
    # drive: motor + pulleys + belt guard
    motor = cq.Workplane("YZ").circle(130).extrude(380).translate((-900, W_base / 2 + 220, 330))
    parts["motor"] = (motor, (0.23, 0.66, 1.0))
    guard = cq.Workplane("XZ").rect(1100, 900).extrude(60).edges("|Y").fillet(40).translate((-480, W_base / 2 + 260, 700))
    parts["belt_guard"] = (guard, (1.0, 0.62, 0.35))
    # tyre carriage on rails (+x side), pneumatic cylinder behind it
    x_tyre = -100 + D / 2 + 233.4 - 4                      # tyre touching the drum
    rails = cq.Workplane("XY").box(900, 30, 25).translate((x_tyre + 250, -160, Hc - 380))
    rails = rails.union(cq.Workplane("XY").box(900, 30, 25).translate((x_tyre + 250, 160, Hc - 380)))
    stand = cq.Workplane("XY").box(900, 420, Hc - 480).translate((x_tyre + 250, 0, 100 + (Hc - 480) / 2))
    parts["rails"] = (rails.union(stand), (0.18, 0.19, 0.21))
    carriage = cq.Workplane("XY").box(360, 420, 30).translate((x_tyre, 0, Hc - 355))
    carriage = carriage.union(cq.Workplane("XY").box(40, 40, 360).translate((x_tyre, -110, Hc - 160)))
    carriage = carriage.union(cq.Workplane("XY").box(40, 40, 360).translate((x_tyre, 110, Hc - 160)))
    parts["carriage"] = (carriage, (0.42, 0.36, 0.91))
    tyre = cq.Workplane("XZ").circle(233.4).circle(152.4).extrude(45, both=True).edges().fillet(30).translate((x_tyre, 0, Hc))
    parts["tyre"] = (tyre, (0.06, 0.06, 0.07))
    axle = cq.Workplane("XZ").circle(10).extrude(130, both=True).translate((x_tyre, 0, Hc))
    parts["axle"] = (axle, (0.75, 0.76, 0.78))
    cyl = cq.Workplane("YZ").circle(60).extrude(450).translate((x_tyre + 230, 0, Hc - 230))
    rod = cq.Workplane("YZ").circle(14).extrude(160).translate((x_tyre + 70, 0, Hc - 230))
    parts["cylinder"] = (cyl.union(rod), (1.0, 0.37, 0.64))
    cell = cq.Workplane("XY").box(30, 60, 70).translate((x_tyre + 55, 0, Hc - 230))
    parts["load_cell"] = (cell, (0.18, 0.77, 0.63))
    asm = cq.Assembly(name="equa_drum")
    for n, (p, col) in parts.items():
        asm.add(p, name=n, color=cq.Color(*col))
        cq.exporters.export(p, str(OUT / f"_render_{n}.stl"), tolerance=0.5, angularTolerance=0.3)
    asm.save(str(OUT / "equa_drum.step"))
    (OUT / "_render_colors.json").write_text(json.dumps({n: col for n, (p, col) in parts.items()}))
    allp = None
    for p, _ in parts.values():
        allp = p if allp is None else allp.union(p)
    for name, proj in (("front", (0, -1, 0)), ("top", (0, 0, 1)), ("side", (1, 0, 0))):
        cq.exporters.export(allp, str(OUT / f"view_{name}.svg"), opt={"projectionDir": proj, "showHidden": False,
                                                                     "width": 900, "height": 600, "strokeWidth": 0.6})
    return list(parts)


if __name__ == "__main__":
    c = calcs()
    (OUT / "calcs.json").write_text(json.dumps(c, indent=1))
    print(json.dumps(c, indent=1))
    try:
        print("parts:", cad(c))
    except ImportError:
        print("CadQuery not available: calcs only")
