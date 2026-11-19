"""TyreLab desktop rig — parametric CAD (CadQuery). All printable parts + casting molds + assembly.

Outputs out/:
  rig_assembly.step                        whole rig (open in SolidWorks / Fusion)
  print/*.stl                              3D-printable parts (PETG unless noted)
  molds/mold_tyre<ID>_<state>_{a,b}.stl    split casting molds for TreadCode wheels (PLA, 0.12 mm layers)
  molds/hub.stl                            wheel hub the rubber tread is cast onto
Units mm.  Wheel: 100 mm OD, 34-pitch TreadCode lateral grooves (2.5 mm wide, 3 mm deep, closed 2 mm shoulders).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import cadquery as cq
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
(OUT / "print").mkdir(parents=True, exist_ok=True)
(OUT / "molds").mkdir(parents=True, exist_ok=True)
BOOK = np.load(HERE.parents[1] / "results" / "treadcode_codebook.npy")
LENGTHS = (0.85, 1.00, 1.15)
HIDDEN = (2, 8, 13, 19, 25, 30)

WHEEL_OD, HUB_OD, TREAD_W = 100.0, 84.0, 30.0
GROOVE_W, GROOVE_D, SHOULDER = 2.5, 3.0, 2.0
DRUM_D, DRUM_W = 120.0, 44.0
AXLE_H = 95.0                       # drum axle height above the base


def edge_angles(seq, worn: bool):
    L = np.array([LENGTHS[s] for s in seq]); pitch = 360 * L / L.sum()
    starts = np.concatenate([[0], np.cumsum(pitch)[:-1]])
    e = list(starts) + ([starts[i] + pitch[i] / 2 for i in HIDDEN] if worn else [])
    return sorted(e)


def hub():
    h = (cq.Workplane("XY").circle(HUB_OD / 2).circle(4.1).extrude(TREAD_W)
         .faces(">Z").workplane().polarArray(9.0, 0, 360, 4).hole(3.2))          # M3 to the 5208 rotor
    for k in range(24):                                                          # keying ribs for the rubber
        rib = cq.Workplane("XY").box(2.0, 1.6, TREAD_W - 6).translate((HUB_OD / 2, 0, TREAD_W / 2)).rotate((0, 0, 0), (0, 0, 1), k * 15)
        h = h.union(rib)
    return h


def mold_halves(seq, worn):
    """Open-top cup: inner wall at the tread OD with inward ribs = grooves; split on the XZ plane."""
    wall = 4.0
    cup = cq.Workplane("XY").circle(WHEEL_OD / 2 + wall).extrude(TREAD_W + 3).translate((0, 0, -3))
    cavity = cq.Workplane("XY").circle(WHEEL_OD / 2).extrude(TREAD_W + 1)
    cup = cup.cut(cavity)
    ribs = []
    for a in edge_angles(seq, worn):
        rib = (cq.Workplane("XY").box(GROOVE_D + 0.5, GROOVE_W, TREAD_W - 2 * SHOULDER)
               .translate((WHEEL_OD / 2 - (GROOVE_D - 0.5) / 2, 0, TREAD_W / 2)))
        # groove centre sits half a groove-width after the leading edge
        ribs.append(rib.rotate((0, 0, 0), (0, 0, 1), a + math.degrees(GROOVE_W / 2 / (WHEEL_OD / 2))).val())
    cup = cup.union(cq.Workplane().add(cq.Compound.makeCompound(ribs)))
    # centring boss for the hub
    cup = cup.union(cq.Workplane("XY").circle(4.0).extrude(4).translate((0, 0, -0.5)))
    # split + bolt flanges
    flange = (cq.Workplane("XY").box(12, 6, TREAD_W + 3).translate((WHEEL_OD / 2 + wall + 6, 0, (TREAD_W - 3) / 2)))
    flange = flange.union(flange.mirror("YZ"))
    flange = flange.faces(">Y").workplane(centerOption="CenterOfBoundBox").pushPoints([(-(WHEEL_OD / 2 + wall + 6), 8), (WHEEL_OD / 2 + wall + 6, 8)]).hole(3.4)
    cup = cup.union(flange)
    big = 400
    a = cup.intersect(cq.Workplane("XY").box(big, big / 2, big, centered=(True, False, True)))
    b = cup.intersect(cq.Workplane("XY").box(big, big / 2, big, centered=(True, False, True)).translate((0, -big / 2, 0)))
    return a, b


def tread_solid(seq, worn):
    ring = cq.Workplane("XY").circle(WHEEL_OD / 2).circle(HUB_OD / 2).extrude(TREAD_W)
    cuts = []
    for a in edge_angles(seq, worn):
        g = (cq.Workplane("XY").box(GROOVE_D * 2, GROOVE_W, TREAD_W - 2 * SHOULDER)
             .translate((WHEEL_OD / 2, 0, TREAD_W / 2)))
        cuts.append(g.rotate((0, 0, 0), (0, 0, 1), a + math.degrees(GROOVE_W / 2 / (WHEEL_OD / 2))).val())
    return ring.cut(cq.Workplane().add(cq.Compound.makeCompound(cuts)))


def rig():
    base = cq.Workplane("XY").box(320, 200, 12).translate((0, 0, -6)).edges("|Z").fillet(8)
    base = base.faces(">Z").workplane().rarray(290, 170, 2, 2).hole(5)
    # drum on the gearmotor, outboard bearing pillar (608)
    drum = (cq.Workplane("YZ").circle(DRUM_D / 2).circle(3.1).extrude(DRUM_W).translate((-DRUM_W / 2, -40, AXLE_H)))
    motor_mount = (cq.Workplane("XY").box(10, 50, AXLE_H + 25).translate((-DRUM_W / 2 - 22, -40, (AXLE_H + 25) / 2))
                   .faces("<X").workplane(centerOption="CenterOfBoundBox").hole(12))
    gearmotor = cq.Workplane("YZ").circle(18.5).extrude(70).translate((-DRUM_W / 2 - 92, -40, AXLE_H))
    pillar = (cq.Workplane("XY").box(10, 40, AXLE_H + 18).translate((DRUM_W / 2 + 12, -40, (AXLE_H + 18) / 2))
              .faces(">X").workplane(centerOption="CenterOfBoundBox").hole(22))
    # swing arm: pivots at the back; the test wheel sits centred on top of the drum
    piv_y, piv_z = 70.0, AXLE_H + DRUM_D / 2 + WHEEL_OD / 2 - 20       # pivot a little below the wheel axle
    wheel_y, wheel_z = -40.0, AXLE_H + DRUM_D / 2 + WHEEL_OD / 2       # wheel axle (wheel touches the drum top)
    xL, xR = -50.0, 24.0                                               # arm planes (motor side / bearing side)

    def bar(y0, z0, y1, z1, x0, t=8.0, wdt=14.0):
        dy, dz = y1 - y0, z1 - z0; L = math.hypot(dy, dz); ny, nz = -dz / L * wdt / 2, dy / L * wdt / 2
        pts = [(y0 + ny, z0 + nz), (y1 + ny, z1 + nz), (y1 - ny, z1 - nz), (y0 - ny, z0 - nz)]
        return cq.Workplane("YZ").polyline(pts).close().extrude(t).translate((x0, 0, 0))

    arm = bar(piv_y, piv_z, wheel_y, wheel_z, xL).union(cq.Workplane("YZ").circle(11).extrude(8).translate((xL, piv_y, piv_z)))
    arm2 = bar(piv_y, piv_z, wheel_y, wheel_z, xR).union(cq.Workplane("YZ").circle(11).extrude(8).translate((xR, piv_y, piv_z)))
    up_z = wheel_z + WHEEL_OD / 2 + 14
    uprights = bar(wheel_y, wheel_z, wheel_y, up_z, xL).union(bar(wheel_y, wheel_z, wheel_y, up_z, xR))
    crossbar = cq.Workplane("XY").box(xR + 8 - xL, 14, 8).translate(((xL + xR + 8) / 2, wheel_y, up_z))
    arm = arm.union(uprights).union(crossbar)
    pivot_posts = (cq.Workplane("XY").box(10, 24, piv_z + 12).translate((xL - 6, piv_y, (piv_z + 12) / 2))
                   .union(cq.Workplane("XY").box(10, 24, piv_z + 12).translate((xR + 14, piv_y, (piv_z + 12) / 2))))
    motor_plate = cq.Workplane("YZ").circle(32).extrude(6).translate((xL + 8, wheel_y, wheel_z))
    bldc = cq.Workplane("YZ").circle(31).extrude(25).translate((xL + 14, wheel_y, wheel_z))
    wheel_hub = hub().rotate((0, 0, 0), (0, 1, 0), 90).translate((-TREAD_W / 2, wheel_y, wheel_z))
    tread = tread_solid(BOOK[3], False).rotate((0, 0, 0), (0, 1, 0), 90).translate((-TREAD_W / 2, wheel_y, wheel_z))
    weight_post = cq.Workplane("XY").circle(4).extrude(70).translate(((xL + xR + 8) / 2, wheel_y, up_z + 4))
    adxl_pad = cq.Workplane("YZ").rect(28, 22).extrude(3).translate((xL - 3, wheel_y + 34, wheel_z - 8))
    as5600 = cq.Workplane("YZ").rect(23, 23).extrude(3).translate((xR - 3, wheel_y, wheel_z))
    parts = {
        "base_plate": (base, (0.10, 0.11, 0.13)), "drum": (drum, (0.30, 0.32, 0.35)), "drum_motor_mount": (motor_mount, (0.16, 0.17, 0.2)),
        "gearmotor": (gearmotor, (0.55, 0.56, 0.58)), "bearing_pillar": (pillar, (0.16, 0.17, 0.2)),
        "pivot_posts": (pivot_posts, (0.16, 0.17, 0.2)), "swing_arm": (arm, (1.0, 0.76, 0.05)), "swing_arm_R": (arm2, (1.0, 0.76, 0.05)),
        "motor_plate": (motor_plate, (0.16, 0.17, 0.2)), "bldc_5208": (bldc, (0.13, 0.78, 0.91)),
        "wheel_hub": (wheel_hub, (0.3, 0.3, 0.32)), "treadcode_tyre3": (tread, (0.04, 0.04, 0.045)),
        "weight_post": (weight_post, (0.55, 0.56, 0.58)), "adxl345_pad": (adxl_pad, (0.13, 0.78, 0.91)), "as5600": (as5600, (0.13, 0.78, 0.91)),
    }
    assy = cq.Assembly(name="TyreLab")
    for name, (wp, col) in parts.items():
        assy.add(wp, name=name, color=cq.Color(*col))
    assy.save(str(OUT / "rig_assembly.step"))
    for name in ("drum", "drum_motor_mount", "bearing_pillar", "pivot_posts", "swing_arm", "swing_arm_R", "motor_plate", "adxl345_pad", "base_plate"):
        cq.exporters.export(parts[name][0], str(OUT / "print" / f"{name}.stl"), tolerance=0.05)
    for name, (wp, _) in parts.items():                                          # render meshes
        cq.exporters.export(wp, str(OUT / f"_render_{name}.stl"), tolerance=0.08)
    json.dump({n: c for n, (_, c) in parts.items()}, open(OUT / "_render_colors.json", "w"))


if __name__ == "__main__":
    cq.exporters.export(hub(), str(OUT / "molds" / "hub.stl"), tolerance=0.03)
    for cid, worn, tag in ((3, False, "new"), (3, True, "worn50"), (7, False, "new")):
        a, b = mold_halves(BOOK[cid], worn)
        cq.exporters.export(a, str(OUT / "molds" / f"mold_tyre{cid}_{tag}_a.stl"), tolerance=0.03)
        cq.exporters.export(b, str(OUT / "molds" / f"mold_tyre{cid}_{tag}_b.stl"), tolerance=0.03)
        cq.exporters.export(tread_solid(BOOK[cid], worn), str(OUT / f"tread_tyre{cid}_{tag}.step"))
        print(f"mold tyre {cid} {tag}: {len(edge_angles(BOOK[cid], worn))} groove edges")
    rig()
    print("rig assembly exported")
