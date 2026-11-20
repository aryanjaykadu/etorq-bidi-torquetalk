"""Blender render of the Equa Drum tester (light studio, pastel brand palette).
blender --background --factory-startup --python render_drum.py -- <out.png> [samples]"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = Path(__file__).resolve().parent / "out"
OUTPNG = args[0] if args else str(HERE / "equa_drum_render.png")
SAMPLES = int(args[1]) if len(args) > 1 else 96
S = 0.001
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
for be in ("OPTIX", "CUDA"):
    try:
        pr.compute_device_type = be; pr.get_devices()
        if any(d.type != "CPU" for d in pr.devices):
            for d in pr.devices: d.use = d.type != "CPU"
            sc.cycles.device = "GPU"; break
    except Exception:
        pass
sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1920, 1200
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Base Contrast"
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.93, 0.91, 0.99, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.12

colors = json.load(open(HERE / "_render_colors.json"))
for name, col in colors.items():
    bpy.ops.wm.stl_import(filepath=str(HERE / f"_render_{name}.stl"))
    ob = bpy.context.selected_objects[0]; ob.scale = (S, S, S)
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*[c ** 2.2 for c in col], 1)
    p.inputs["Roughness"].default_value = 0.75 if name == "tyre" else 0.35
    p.inputs["Metallic"].default_value = 0.8 if name in ("drum", "shaft", "axle") else 0.0
    ob.data.materials.append(m)
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35))

bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, 0))
fl = bpy.context.object; fm = bpy.data.materials.new("floor"); fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.95, 0.94, 0.98, 1)
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.5
fl.data.materials.append(fm)


def area(loc, energy, size, color):
    L = bpy.data.lights.new("a", "AREA"); L.energy, L.size, L.color = energy, size, color
    o = bpy.data.objects.new("a", L); bpy.context.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((0, 0, 0.8)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


area((2.5, -3.0, 3.5), 900, 3.0, (1, 0.97, 0.94))
area((-3.0, -1.5, 2.5), 300, 3.0, (0.85, 0.88, 1))
area((0.5, 3.0, 2.0), 250, 2.0, (1, 0.85, 0.92))
cam = bpy.data.cameras.new("c"); cam.lens = 38
co = bpy.data.objects.new("c", cam); bpy.context.collection.objects.link(co)
co.location = (2.9, -3.6, 2.2)
co.rotation_euler = (Vector((0.15, 0.1, 0.8)) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.camera = co
sc.render.filepath = OUTPNG
bpy.ops.render.render(write_still=True)
print("saved", OUTPNG)
