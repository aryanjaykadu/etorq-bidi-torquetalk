"""Blender render of the TyreLab rig (graphite studio, matching the project style).
blender --background --factory-startup --python render_rig.py -- <out.png> [samples]"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUTPNG = args[0] if args else str(Path(__file__).parent / "out" / "tyrelab_render.png")
SAMPLES = int(args[1]) if len(args) > 1 else 96
HERE = Path(__file__).resolve().parent / "out"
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
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.014, 0.017, 1)

colors = json.load(open(HERE / "_render_colors.json"))
for name, col in colors.items():
    bpy.ops.wm.stl_import(filepath=str(HERE / f"_render_{name}.stl"))
    ob = bpy.context.selected_objects[0]; ob.scale = (S, S, S)
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*col, 1)
    p.inputs["Roughness"].default_value = 0.65 if name.startswith("treadcode") else 0.4
    p.inputs["Metallic"].default_value = 0.7 if name in ("gearmotor", "weight_post", "drum") else 0.0
    ob.data.materials.append(m)
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35))

bpy.ops.mesh.primitive_plane_add(size=4, location=(0, 0, -0.0121))
fl = bpy.context.object; fm = bpy.data.materials.new("floor"); fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.01, 0.011, 0.013, 1)
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.4
fl.data.materials.append(fm)


def area(loc, energy, size, color):
    L = bpy.data.lights.new("a", "AREA"); L.energy, L.size, L.color = energy, size, color
    o = bpy.data.objects.new("a", L); bpy.context.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((0, 0, 0.1)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


area((0.5, -0.6, 0.7), 9, 0.8, (1, 0.96, 0.9))
area((-0.7, -0.2, 0.4), 3, 1.0, (0.85, 0.9, 1))
area((-0.3, 0.6, 0.2), 6, 0.5, (0.25, 0.85, 1))
cam = bpy.data.cameras.new("c"); cam.lens = 40
co = bpy.data.objects.new("c", cam); bpy.context.collection.objects.link(co)
co.location = (0.52, -0.62, 0.42)
co.rotation_euler = (Vector((0.0, -0.01, 0.12)) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.camera = co
sc.render.filepath = OUTPNG
bpy.ops.render.render(write_still=True)
print("saved", OUTPNG)
