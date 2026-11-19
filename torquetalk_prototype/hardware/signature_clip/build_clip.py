"""Signature Clip enclosure — parametric CAD (CadQuery). Units mm.

Parts (out/):
  clip_body.stl / clip_lid.stl   PETG shell for XIAO ESP32-S3 + ADXL345 + 400 mAh LiPo
  hall_boom.stl                  arm that holds the A3144 hall switch 4-6 mm from the rim magnet
  signature_clip.step            assembly for SolidWorks / Fusion
Mounting: two 4.8 mm cable ties around the swing-arm (fits 20-45 mm tubes) + 3M VHB pad under the body.
The ADXL345 is screwed to a boss on the floor: a rigid path to the swing-arm (tread impacts must reach it).
"""
from pathlib import Path

import cadquery as cq

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)
L, W, H, WALL, R = 58.0, 32.0, 18.0, 2.0, 4.0

# ---- body: rounded box, open top, saddle underside for a round swing-arm
body = cq.Workplane("XY").box(L, W, H).edges("|Z").fillet(R).edges("<Z").fillet(1.2)
body = body.cut(cq.Workplane("XY").workplane(offset=WALL).box(L - 2 * WALL, W - 2 * WALL, H, centered=(True, True, False))
                .edges("|Z").fillet(R - WALL))
saddle = cq.Workplane("YZ").center(0, -H / 2 - 18.0).circle(19.0).extrude(L / 2 + 1, both=True)
body = body.cut(saddle)
for x in (-L / 2 + 12, L / 2 - 12):                                   # cable-tie slots through the floor ribs
    body = body.cut(cq.Workplane("XY").center(x, 0).box(5.2, W + 2, 2.2).translate((0, 0, -H / 2 + 3.2)))
# ADXL345 boss (2x M2.5 at 15.2 mm, GY-291 breakout) — rigid to the floor
for y in (-7.6, 7.6):
    boss = cq.Workplane("XY").center(-12, y).circle(2.6).extrude(5).translate((0, 0, -H / 2 + WALL))
    body = body.union(boss).cut(cq.Workplane("XY").center(-12, y).circle(1.05).extrude(8).translate((0, 0, -H / 2 + WALL)))
# XIAO USB-C window and hall-cable gland
body = body.cut(cq.Workplane("YZ").center(0, -H / 2 + 7.5).rect(10.0, 4.4).extrude(5).translate((L / 2 - 3, 0, 0)))
body = body.cut(cq.Workplane("YZ").center(0, -H / 2 + 9).circle(2.2).extrude(5).translate((-L / 2 - 2, 0, 0)))

# ---- lid: snap-fit plate with a light pipe for the status LED and an embossed name
lid = cq.Workplane("XY").box(L, W, 2.0).edges("|Z").fillet(R)
lid = lid.union(cq.Workplane("XY").box(L - 2 * WALL - 0.4, W - 2 * WALL - 0.4, 2.0).edges("|Z").fillet(R - WALL)
                .translate((0, 0, -2.0)))
lid = lid.cut(cq.Workplane("XY").center(L / 2 - 14, 0).circle(1.6).extrude(5, both=True))
lid = lid.cut(cq.Workplane("XY").workplane(offset=0.6).text("EQUA", 7.0, 0.6, kind="bold", halign="center")
              .translate((-6, 0, 0)))
lid = lid.translate((0, 0, H / 2 + 1.0))

# ---- hall boom: an L-arm, slotted so the gap to the rim magnet can be set to 4-6 mm
boom = (cq.Workplane("XY").box(70, 10, 3).edges("|Z").fillet(2)
        .union(cq.Workplane("XY").box(10, 10, 22).translate((35, 0, 9.5)).edges("|Z").fillet(2))
        .cut(cq.Workplane("XY").center(-20, 0).slot2D(26, 4.4).extrude(5, both=True))
        .cut(cq.Workplane("YZ").center(0, 16).rect(4.6, 3.2).extrude(6, both=True).translate((35, 0, 0))))   # A3144 pocket
boom = boom.translate((-L / 2 - 40, 0, -H / 2 + 1.5))

for name, part in (("clip_body", body), ("clip_lid", lid), ("hall_boom", boom)):
    cq.exporters.export(part, str(OUT / f"{name}.stl"), tolerance=0.05, angularTolerance=0.1)
asm = cq.Assembly(name="signature_clip")
asm.add(body, name="body", color=cq.Color(0.42, 0.36, 0.91))
asm.add(lid, name="lid", color=cq.Color(0.96, 0.96, 0.97))
asm.add(boom, name="hall_boom", color=cq.Color(1.0, 0.37, 0.64))
asm.save(str(OUT / "signature_clip.step"))
print("wrote", *sorted(p.name for p in OUT.iterdir()))
