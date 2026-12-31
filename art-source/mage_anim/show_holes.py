"""Renders walk frames with any visible inside of the robe painted pink. Runs in a separate background Blender.

    blender -b --factory-startup mage.blend --python show_holes.py -- out_folder tag pink|plain frames views [fix_script.py]
"""
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
OUT, TAG, PINK, FRAMES, WHICH = args[0], args[1], args[2] == "pink", [int(x) for x in args[3].split(",")], args[4].split(",")
if len(args) > 5:
    g = {}
    exec(open(args[5]).read(), g)
    print("FIX", g["fix"]())

VIEWS = dict(
    front=((0, -4.2, 1.1), (0, 0, .82), 85), back=((0, 4.2, 1.3), (0, 0, .82), 85), left=((4.2, .3, 1.1), (0, .05, .82), 85), right=((-4.2, .3, 1.1), (0, .05, .82), 85),
    bl=((2.6, 3.2, 1.5), (0, .05, .85), 85), br=((-2.6, 3.2, 1.5), (0, .05, .85), 85), fl=((2.6, -3.2, 1.2), (0, .05, .85), 85), fr=((-2.6, -3.2, 1.2), (0, .05, .85), 85),
    neck=((.15, -1.6, 1.75), (0, -.02, 1.38), 110), waistl=((1.5, 1.2, 1.25), (.1, .05, 1.08), 95), waistr=((-1.5, 1.2, 1.25), (-.1, .05, 1.08), 95), waistf=((0, -1.9, 1.2), (0, 0, 1.08), 95),
    hfront=((0, -1.8, 1.52), (0, 0, 1.52), 105), hq=((1.1, -1.4, 1.58), (0, 0, 1.52), 105), hback=((-.8, 1.6, 1.68), (0, .02, 1.52), 105), hside=((1.8, -.05, 1.55), (0, 0, 1.52), 105),
    capein=((.7, -2.2, .8), (.25, .1, .75), 130), capeinr=((-.7, -2.2, .8), (-.25, .1, .75), 130),
    slitl=((1.2, 1.3, 1.25), (.27, .12, 1.10), 330), slitr=((-1.2, 1.3, 1.25), (-.27, .12, 1.10), 330), clasp=((.1, -1.6, 1.6), (.03, -.08, 1.34), 330),
    armpitl=((1.5, -.8, 1.15), (.2, .02, 1.2), 100), armpitr=((-1.5, -.8, 1.15), (-.2, .02, 1.2), 100), hem=((.6, -2.2, .5), (0, 0, .25), 80),
)
sc = bpy.context.scene
base = bpy.data.objects["Mage_Rig"].matrix_world.translation.copy()
keep = {"anime girl 3d model", "white robe 3d model", "Mage_Face", "Mage_Hair"}
for o in sc.objects:
    if o.name not in keep:
        o.hide_render = True
if PINK:
    m = bpy.data.objects["white robe 3d model"].data.materials[0]
    t = m.node_tree
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    src = out.inputs["Surface"].links[0].from_socket
    geo, mix, em = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeMixShader"), t.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1, 0, .8, 1)
    em.inputs["Strength"].default_value = 3
    t.links.new(geo.outputs["Backfacing"], mix.inputs[0])
    t.links.new(src, mix.inputs[1])
    t.links.new(em.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], out.inputs["Surface"])
cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
sun = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
for o in (cam, sun):
    sc.collection.objects.link(o)
sun.data.energy = 1.9
sun.rotation_euler = Vector((.45, .8, -.75)).to_track_quat("-Z", "Y").to_euler()
w = sc.world = bpy.data.worlds.new("_w")
w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (.35, .50, .75, 1)
bg.inputs["Strength"].default_value = .9
try:
    sc.render.engine = "BLENDER_EEVEE"
except TypeError as e:
    print(e)
sc.view_settings.view_transform = "Standard"
sc.render.resolution_x = sc.render.resolution_y = 520
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.eevee.taa_render_samples = 16
sc.camera = cam
for f in range(1, max(FRAMES) + 1):
    sc.frame_set(f)
    if f in FRAMES:
        for v in WHICH:
            at, to, lens = VIEWS[v]
            cam.location = base + Vector(at)
            cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
            cam.data.lens = lens
            sc.render.filepath = f"{OUT}/{TAG}_{f}_{v}.png"
            bpy.ops.render.render(write_still=True)
