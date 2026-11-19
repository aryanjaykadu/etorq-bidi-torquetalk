"""Headless Blender render of the E-TORQ BiDi CAD model.
Run:  blender --background --factory-startup --python render.py -- <out_dir>
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

OUT = Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else Path(__file__).parent / "out"
HERE = Path(__file__).resolve().parent / "out"
S = 0.001  # mm -> m

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# --------------------------------------------------------------- render settings
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
device = "CPU"
for backend in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
    try:
        prefs.compute_device_type = backend
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type != "CPU"]
        if gpus:
            for d in prefs.devices:
                d.use = d.type != "CPU"
            device = "GPU"
            break
    except Exception:
        continue
scene.cycles.device = device
import os
scene.cycles.samples = int(os.environ.get("TT_SAMPLES","160"))
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = (2400, 1350) if os.environ.get("TT_FULL","1")=="1" else (640, 360)
scene.render.film_transparent = False
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
print("render device:", device, flush=True)

# --------------------------------------------------------------- world: graphite studio
world = bpy.data.worlds.new("graphite")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.012, 0.014, 0.017, 1)
bg.inputs[1].default_value = 1.0


def mat(name, color, rough, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if coat:
        p.inputs["Coat Weight"].default_value = coat
    return m


rubber = mat("rubber", (0.018, 0.018, 0.02), 0.62)
rubber_tread = mat("rubber_tread", (0.022, 0.022, 0.024), 0.72)
alloy = mat("alloy", (0.09, 0.095, 0.105), 0.38, metal=1.0)
hubm = mat("hub", (0.05, 0.055, 0.06), 0.45, metal=0.6)
cyan = mat("cyan", (0.02, 0.55, 0.75), 0.35)
yellow = mat("yellow", (1.0, 0.62, 0.02), 0.4)
letter = mat("letter", (0.55, 0.57, 0.6), 0.55)


def load(name, material):
    bpy.ops.wm.stl_import(filepath=str(HERE / f"{name}.stl"))
    ob = bpy.context.selected_objects[0]
    ob.name = name
    ob.scale = (S, S, S)
    ob.data.materials.append(material)
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
    return ob


tread = load("tread", rubber_tread)
body = load("body", rubber)
wheel = load("wheel", alloy)
hub = load("hub", hubm)

# cyan EV accent ring on the hub motor, yellow pin-stripe on the rim flange
bpy.ops.mesh.primitive_torus_add(major_radius=95 * S, minor_radius=1.6 * S, location=(0, 0, 32.5 * S))
bpy.context.object.data.materials.append(cyan)
bpy.ops.mesh.primitive_torus_add(major_radius=160.2 * S, minor_radius=0.9 * S, location=(0, 0, 30.2 * S))
bpy.context.object.data.materials.append(yellow)


def sidewall_text(txt, radius, z, size, start_deg, material, extrude=0.45):
    bpy.ops.curve.primitive_bezier_circle_add(radius=radius * S, location=(0, 0, z * S))
    circ = bpy.context.object
    circ.rotation_euler = (0, 0, math.radians(start_deg))
    cu = bpy.data.curves.new("t", type="FONT")
    cu.body = txt
    cu.size = size * S
    cu.extrude = extrude * S
    cu.space_character = 1.08
    cu.align_x = "CENTER"
    cu.follow_curve = circ
    cu.font = bpy.data.fonts.load(r"C:\Windows\Fonts\arialbd.ttf")
    ob = bpy.data.objects.new("text", cu)
    bpy.context.collection.objects.link(ob)
    ob.location = (0, 0, z * S)
    ob.data.materials.append(material)
    return ob


sidewall_text("EUROGRIP", 186, 47.4, 13, 95, letter)
sidewall_text("E-TORQ  BiDi", 186, 47.4, 9, -10, letter)
sidewall_text("90/90-12  58J  REINF  ·  TorqueTalk™ CODED TREAD", 172, 44.4, 4.6, 205, letter, 0.3)

# --------------------------------------------------------------- lights
def area(name, loc, energy, size, color):
    L = bpy.data.lights.new(name, type="AREA")
    L.energy, L.size, L.color = energy * float(os.environ.get("TT_LIGHT","0.05")), size, color
    ob = bpy.data.objects.new(name, L)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    d = Vector((0, 0, 0)) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


area("key", (0.55, -0.45, 0.75), 260, 0.9, (1.0, 0.96, 0.9))
area("fill", (-0.8, -0.2, 0.35), 60, 1.2, (0.85, 0.9, 1.0))
area("rim_cyan", (-0.35, 0.65, -0.25), 170, 0.5, (0.25, 0.85, 1.0))
area("rim_warm", (0.2, 0.9, 0.45), 40, 0.6, (1.0, 0.9, 0.75))

# floor (soft reflection)
bpy.ops.mesh.primitive_plane_add(size=6, location=(0, -0.234, 0), rotation=(math.radians(90), 0, 0))
floor = bpy.context.object
fm = mat("floor", (0.01, 0.011, 0.013), 0.35)
floor.data.materials.append(fm)

# wheel stands upright: axis Z -> rotate so the axle is horizontal (world X), contact at y = -R
rig = bpy.data.objects.new("rig", None)
bpy.context.collection.objects.link(rig)
for ob in list(bpy.data.objects):
    if ob.type in ("MESH", "FONT") and ob.name != "Plane" and ob is not floor:
        if ob.parent is None and ob.type != "CURVE":
            ob.parent = rig
for ob in bpy.data.objects:
    if ob.type == "CURVE" and ob.parent is None:
        ob.parent = rig
rig.rotation_euler = (0, math.radians(90), 0)
floor.location = (0, 0, -0.2335)
floor.rotation_euler = (0, 0, 0)


def camera(name, loc, target, lens):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.dof.use_dof = True
    cam.dof.aperture_fstop = 5.6
    ob = bpy.data.objects.new(name, cam)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.dof.focus_distance = d.length
    return ob


shots = [
    ("render_hero", camera("hero", (0.44, -1.12, 0.2), (0.03, 0.0, -0.02), 52)),
    ("render_tread", camera("tread", (0.06, -0.42, 0.36), (0.0, -0.06, 0.19), 60)),
]
for ob in bpy.data.objects:
    if ob.type=="MESH": print("MAT", ob.name, [sl.material.name if sl.material else None for sl in ob.material_slots], tuple(round(v,3) for v in ob.matrix_world.translation))
OUT.mkdir(parents=True, exist_ok=True)
for fname, cam in ([] if os.environ.get("TT_TURNTABLE") == "1" or os.environ.get("TT_PRODUCT") == "1" else shots):
    scene.camera = cam
    scene.render.filepath = str(OUT / f"{fname}.png")
    bpy.ops.render.render(write_still=True)
    print("saved", fname, flush=True)

# ----------------------------------------------------------------- turntable animation (TT_TURNTABLE=1)
if os.environ.get("TT_TURNTABLE") == "1":
    nfr = int(os.environ.get("TT_FRAMES", "48"))
    scene.render.resolution_x, scene.render.resolution_y = 960, 540
    scene.cycles.samples = int(os.environ.get("TT_SAMPLES", "48"))
    scene.camera = shots[0][1]
    frames_dir = OUT / "turntable"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for i in range(nfr):
        rig.rotation_euler = (0, math.radians(90), math.radians(360.0 * i / nfr))
        scene.render.filepath = str(frames_dir / f"f{i:03d}.png")
        bpy.ops.render.render(write_still=True)
    print("turntable done", flush=True)

# ----------------------------------------------------------------- product shot on transparent background (TT_PRODUCT=1)
if os.environ.get("TT_PRODUCT") == "1":
    scene.render.film_transparent = True
    floor.hide_render = True
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1400
    scene.cycles.samples = int(os.environ.get("TT_SAMPLES", "128"))
    for ob in bpy.data.objects:                       # brighter, softer studio for a light slide
        if ob.type == "LIGHT":
            ob.data.energy *= 1.6
    pcam = camera("product", (0.70, -1.05, 0.34), (0.0, 0.0, -0.005), 58)
    pcam.data.dof.use_dof = False
    scene.camera = pcam
    scene.render.filepath = str(OUT / "render_product.png")
    bpy.ops.render.render(write_still=True)
    print("product shot saved", flush=True)
