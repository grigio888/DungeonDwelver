"""EEVEE stills with the anime filter on and off. Restores the scene afterwards. Override TAG / VIEWS / STATES / LEVEL."""
import bpy
from mathutils import Vector

ROOT = "/var/home/ps5/Desktop/testing/art-source/female_mage/preview/"
g = globals()
TAG, VIEWS = g.get("TAG", "filter"), g.get("VIEWS", ["front", "q", "side"])
STATES, LEVEL = g.get("STATES", [True, False]), g.get("LEVEL", 1)
S = 0.298 / 691
DIRS = {"front": (0, -1, 0), "side": (1, 0, 0), "back": (0, 1, 0), "q": (.75, -1, .12), "qr": (-.6, -1, .05), "low": (.45, -1, -.55)}
sc = bpy.context.scene
r = sc.render
keep = (r.engine, r.resolution_x, r.resolution_y, r.filepath, sc.camera, sc.world, sc.view_settings.view_transform)
head = bpy.data.objects["Head"]
sub = head.modifiers["Subdivision"]
kl, kf = sub.render_levels, head["anime_filter"]
w = bpy.data.worlds.new("tmp_w")
w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value, bg.inputs[1].default_value = (.56, .57, .58, 1), .7
ld = bpy.data.lights.new("tmp_sun", "SUN")
ld.energy = 2.2
sun = bpy.data.objects.new("tmp_sun", ld)
sun.rotation_euler = Vector((.37, .62, -.69)).to_track_quat("-Z", "Y").to_euler()
cd = bpy.data.cameras.new("tmp_cam")
cam = bpy.data.objects.new("tmp_cam", cd)
for o in (sun, cam):
    sc.collection.objects.link(o)
try:
    r.engine = "BLENDER_EEVEE"
    sc.world, sc.camera, sc.view_settings.view_transform = w, cam, "Standard"
    r.resolution_x, r.resolution_y = 864, 1152
    cd.type, cd.clip_start, cd.ortho_scale = "ORTHO", .01, g.get("SPAN", 1152 * S)
    sub.render_levels = LEVEL
    for on in STATES:
        head["anime_filter"] = on
        head.update_tag()
        bpy.context.view_layer.update()
        for v in VIEWS:
            d = Vector(DIRS[v]).normalized()
            cx, cz = g.get("CEN", (0, 1.30 + (843 - 576) * S))
            cam.location = Vector((cx, g.get("CY", 0), cz)) + d * 2
            cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
            r.filepath = f"{ROOT}{TAG}_{'on' if on else 'off'}_{v}.png"
            bpy.ops.render.render(write_still=True)
finally:
    head["anime_filter"] = kf
    head.update_tag()
    sub.render_levels = kl
    for o in (sun, cam):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.lights.remove(ld)
    bpy.data.cameras.remove(cd)
    (r.engine, r.resolution_x, r.resolution_y, r.filepath, sc.camera, sc.world, sc.view_settings.view_transform) = keep
    bpy.data.worlds.remove(w)
print("rendered", TAG)
