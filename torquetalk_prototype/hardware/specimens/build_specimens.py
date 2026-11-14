"""Physical tread-block test kit (CadQuery) — mirrors the ANSYS model so lab results compare 1:1.

Outputs (out/):
  block_ICE_5-20.stl / .step       3-block row, directional walls 5 deg / 20 deg (ANSYS: regen/drive 0.80)
  block_BiDi_12.5-12.5.stl / .step 3-block row, symmetric 12.5 deg walls       (ANSYS: 1.00)
  mold_ICE_*.stl, mold_BiDi_*.stl  open-top casting molds (PLA) for RTV silicone / PU rubber, Shore ~60A
  rig_base.stl, rig_road_plate.stl shear-rig parts (PLA/PETG) — fixed base + loaded "road" plate
Full-width (not half) geometry: 3 blocks 12 mm long x 20 mm wide, tread 5.5 mm on a 2 mm base, grooves 4 mm.
"""
from pathlib import Path

import cadquery as cq
import math

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)

BLOCK_L, BLOCK_W, TREAD, BASE, GROOVE, N = 12.0, 20.0, 5.5, 2.0, 4.0, 3
CHAMF = 0.8
END = GROOVE / 2


def block_row(lead_deg: float, trail_deg: float) -> cq.Workplane:
    """Base + 3 drafted blocks; walls lean outwards toward the base (like the FEA model)."""
    tl, tr = math.tan(math.radians(lead_deg)), math.tan(math.radians(trail_deg))
    length = N * BLOCK_L + (N - 1) * GROOVE + 2 * END + TREAD * (tl + tr)
    base = cq.Workplane("XY").box(length + 6, BLOCK_W, BASE, centered=(False, True, False)).translate((-3, 0, 0))
    x0 = END + TREAD * tl
    row = base
    for i in range(N):
        a = x0 + i * (BLOCK_L + GROOVE)            # top-left x
        b = a + BLOCK_L                             # top-right x
        prof = (cq.Workplane("XZ").polyline([(a - TREAD * tl, BASE), (b + TREAD * tr, BASE),
                                              (b, BASE + TREAD), (a, BASE + TREAD)]).close()
                .extrude(BLOCK_W / 2, both=True))
        # 0.8 mm x 45 deg chamfers on the top lateral edges (both sides, as in the FEA)
        prof = prof.edges(">Z").edges("|Y").chamfer(CHAMF)
        row = row.union(prof)
    return row


def mold(part: cq.Workplane, wall: float = 3.0) -> cq.Workplane:
    """Open-top mold: tread faces DOWN (best surface), base pours flush with the rim."""
    bb = part.val().BoundingBox()
    flipped = part.mirror("XY").translate((0, 0, bb.zmax))           # tread pointing down, base on top at z=bb.zmax
    fb = flipped.val().BoundingBox()
    box = (cq.Workplane("XY").box(fb.xlen + 2 * wall, fb.ylen + 2 * wall, fb.zlen + wall, centered=False)
           .translate((fb.xmin - wall, fb.ymin - wall, fb.zmin - wall)))
    return box.cut(flipped)


def rig_parts():
    # fixed base: pocket 0.2 mm larger than the specimen base, bolt holes for a vice / bench
    base = (cq.Workplane("XY").box(110, 60, 8).faces(">Z").workplane()
            .rect(56.9, 20.4).cutBlind(-2.2)
            .faces(">Z").workplane().pushPoints([(-45, -20), (45, -20), (-45, 20), (45, 20)]).hole(5.5))
    # road plate: flat face (glue P120 sandpaper = road texture), hook eyes both ends for the pull cord
    plate = (cq.Workplane("XY").box(90, 40, 6)
             .faces(">Z").workplane().rect(70, 30).cutBlind(-2)                       # pocket for weights' locator
             .faces("<X").workplane(centerOption="CenterOfBoundBox").hole(4, 40)
             .faces(">X").workplane(centerOption="CenterOfBoundBox").hole(4, 40))
    return base, plate


if __name__ == "__main__":
    for name, (lead, trail) in {"ICE_5-20": (5, 20), "BiDi_12.5-12.5": (12.5, 12.5)}.items():
        row = block_row(lead, trail)
        cq.exporters.export(row, str(OUT / f"block_{name}.stl"), tolerance=0.02)
        cq.exporters.export(row, str(OUT / f"block_{name}.step"))
        cq.exporters.export(mold(row), str(OUT / f"mold_{name}.stl"), tolerance=0.02)
        bb = row.val().BoundingBox()
        print(f"{name}: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm, volume {row.val().Volume() / 1000:.2f} cm3")
    base, plate = rig_parts()
    cq.exporters.export(base, str(OUT / "rig_base.stl"))
    cq.exporters.export(plate, str(OUT / "rig_road_plate.stl"))
    print("rig parts exported")
