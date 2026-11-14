"""E-TORQ BiDi 90/90-12 rear tyre — parametric CAD (CadQuery / OpenCascade B-rep).

Exports
  out/ETORQ_BiDi_90-90-12.step     tyre (body + tread) + rim/hub-motor, opens in SolidWorks / Fusion / SpaceClaim
  out/*.stl                        meshes for rendering
Axis of rotation = Z. Units mm.
"""
from __future__ import annotations

import json
import math
import random
import time
from pathlib import Path

import cadquery as cq

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)

# ----------------------------------------------------------------- tyre size 90/90-12
RIM_R = 12 * 25.4 / 2            # 152.4
SECTION_H = 0.90 * 90            # 81
R_OUT = RIM_R + SECTION_H        # 233.4  (matches tyre_passport rolling radius 0.2335 m)
RC = 55.0                        # crown radius of the round 2W profile
RC0 = R_OUT - RC                 # centre of the crown arc (radial coordinate)
TREAD = 5.5                      # tread depth
TIEBAR = 1.5                     # tie-bar height above groove bottom
SIPE = 2.75                      # centre-rib sipe depth (Code 1 at 50 % wear)
Z_TREAD = 44.0                   # tread half-width (lateral)
GROOVE_W = 4.0
GROOVE_ANGLE = 20.0              # degrees to the meridian
N_PITCH = 34
PITCH_RATIOS = (0.85, 1.00, 1.15)


def crown_r(radius: float, z: float) -> float:
    return RC0 + math.sqrt(max(radius * radius - z * z, 0.0))


def ring(r_in: float, r_out: float, zmax: float) -> cq.Workplane:
    """Revolved band between two concentric crown arcs, clipped to |z| <= zmax."""
    a1, a2 = crown_r(r_in, zmax), crown_r(r_out, zmax)
    prof = (cq.Workplane("XZ").moveTo(a1, -zmax).lineTo(a2, -zmax)
            .threePointArc((RC0 + r_out, 0), (a2, zmax)).lineTo(a1, zmax)
            .threePointArc((RC0 + r_in, 0), (a1, -zmax)).close())
    return prof.revolve(360, (0, 0, 0), (0, 1, 0))


def body() -> cq.Workplane:
    """Carcass + sidewalls + beads (everything below the groove bottom)."""
    rgb = RC - TREAD - 0.3                      # 0.3 mm overlap into the tread ring
    zc = 45.5
    crown_edge = crown_r(rgb, zc - 0.5)
    outer_right = [(158.0, 28.0), (167.0, 38.0), (180.0, 45.0), (192.0, 47.0), (crown_edge, zc - 0.5)]
    p = (cq.Workplane("XZ").moveTo(*outer_right[0]).spline(outer_right[1:], includeCurrent=True)
         .threePointArc((RC0 + rgb, 0), (crown_edge, -(zc - 0.5)))
         .spline([(192.0, -47.0), (180.0, -45.0), (167.0, -38.0), (158.0, -28.0)], includeCurrent=True)
         .lineTo(RIM_R, -28.0).lineTo(RIM_R, -22.0)
         .spline([(165.0, -33.0), (182.0, -38.0), (200.0, -29.0), (212.0, -14.0)], includeCurrent=True)
         .threePointArc((RC0 + RC - 15.0, 0), (212.0, 14.0))
         .spline([(200.0, 29.0), (182.0, 38.0), (165.0, 33.0), (RIM_R, 22.0)], includeCurrent=True)
         .lineTo(RIM_R, 28.0).close())
    return p.revolve(360, (0, 0, 0), (0, 1, 0))


def pitch_sequence(seed: int = 7) -> list[float]:
    """34-pitch variable sequence, no more than 3 identical pitches in a row, sums to 360 deg."""
    rnd = random.Random(seed)
    seq: list[float] = []
    while len(seq) < N_PITCH:
        p = rnd.choice(PITCH_RATIOS)
        if len(seq) >= 3 and seq[-1] == seq[-2] == seq[-3] == p:
            continue
        seq.append(p)
    total = sum(seq)
    return [360.0 * p / total for p in seq]


def groove_cutter(theta_deg: float, side: int, z0: float, z1: float, r_mid: float = 222.0) -> cq.Workplane:
    """Straight angled lateral groove from z0..z1 on one shoulder (side = +1/-1)."""
    length = (z1 - z0) / math.cos(math.radians(GROOVE_ANGLE))
    zm = side * 0.5 * (z0 + z1)
    box = cq.Workplane("XY").box(40.0, GROOVE_W, length).translate((r_mid, 0, zm))
    box = box.rotate((r_mid, 0, zm), (r_mid + 1, 0, zm), side * GROOVE_ANGLE)
    return box.rotate((0, 0, 0), (0, 0, 1), theta_deg)


def build():
    t0 = time.time()
    seq = pitch_sequence()
    angles, a = [], 0.0
    for p in seq:
        angles.append((a, p))
        a += p
    # rings
    tread = ring(RC - TREAD - 0.3, RC, Z_TREAD)
    tie_zone = ring(RC - TREAD + TIEBAR, RC + 2.0, Z_TREAD)
    sipe_zone = ring(RC - SIPE, RC + 2.0, Z_TREAD)

    full, tie, sipes = [], [], []
    for a0, p in angles:
        for side, off in ((+1, 0.0), (-1, 0.5)):              # staggered V (directional)
            th = a0 + off * p
            full.append(groove_cutter(th, side, 17.0, 42.0).val())   # stops 2 mm short: closed shoulder
            tie.append(groove_cutter(th, side, 11.0, 17.5).val())    # inner end: tie-bar zone
        sip = cq.Workplane("XY").box(40.0, 0.6, 20.0).translate((222.0, 0, 0)).rotate((0, 0, 0), (0, 0, 1), a0 + 0.5 * p)
        sipes.append(sip.val())
    full_c = cq.Compound.makeCompound(full)
    tie_c = cq.Workplane().add(cq.Compound.makeCompound(tie)).intersect(tie_zone).val()
    sipe_c = cq.Workplane().add(cq.Compound.makeCompound(sipes)).intersect(sipe_zone).val()
    print(f"cutters ready {time.time() - t0:.1f}s")
    tread = tread.cut(full_c).cut(tie_c).cut(sipe_c)
    print(f"tread cut {time.time() - t0:.1f}s")
    tyre_body = body()

    # rim + hub motor (for the render / fitment context)
    rim = (cq.Workplane("XZ").moveTo(RIM_R - 6, -30).lineTo(RIM_R + 8, -30).lineTo(RIM_R + 8, -27)
           .lineTo(RIM_R, -26).lineTo(RIM_R, 26).lineTo(RIM_R + 8, 27).lineTo(RIM_R + 8, 30)
           .lineTo(RIM_R - 6, 30).lineTo(RIM_R - 6, 20).lineTo(RIM_R - 14, 18).lineTo(RIM_R - 14, -18)
           .lineTo(RIM_R - 6, -20).close().revolve(360, (0, 0, 0), (0, 1, 0)))
    hub = cq.Workplane("XY").circle(95).circle(22).extrude(64).translate((0, 0, -32))
    disc = cq.Workplane("XY").circle(RIM_R - 10).circle(90).extrude(8).translate((0, 0, -4))
    for k in range(5):                                       # 5 lightening windows
        win = (cq.Workplane("XY").center(118, 0).rect(30, 34).extrude(20).translate((0, 0, -10))
               .rotate((0, 0, 0), (0, 0, 1), 72 * k + 36))
        disc = disc.cut(win)
    wheel = rim.union(disc)

    assy = cq.Assembly(name="ETORQ_BiDi_90-90-12_rear")
    assy.add(tyre_body, name="carcass_sidewall_bead", color=cq.Color(0.08, 0.08, 0.09))
    assy.add(tread, name="tread_BiDi_CoolCore", color=cq.Color(0.10, 0.10, 0.11))
    assy.add(wheel, name="rim", color=cq.Color(0.25, 0.27, 0.30))
    assy.add(hub, name="hub_motor", color=cq.Color(0.15, 0.16, 0.18))
    assy.save(str(OUT / "ETORQ_BiDi_90-90-12.step"))
    print(f"STEP saved {time.time() - t0:.1f}s")
    for name, wp, tol in (("tread", tread, 0.05), ("body", tyre_body, 0.1), ("wheel", wheel, 0.1), ("hub", hub, 0.2)):
        cq.exporters.export(wp, str(OUT / f"{name}.stl"), tolerance=tol, angularTolerance=0.1)
    tv, bv = tread.val().Volume(), tyre_body.val().Volume()
    info = {"outer_radius_mm": R_OUT, "section_width_mm": 90, "tread_depth_mm": TREAD, "pitches": N_PITCH,
            "pitch_sequence_deg": [round(x, 3) for x in seq], "tread_volume_cm3": round(tv / 1000, 1),
            "body_volume_cm3": round(bv / 1000, 1),
            "rubber_mass_estimate_kg": round((tv + bv) / 1e6 * 1.15, 2), "build_s": round(time.time() - t0, 1)}
    (OUT / "model_info.json").write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    build()
