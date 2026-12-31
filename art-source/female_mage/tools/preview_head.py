"""Render clay + wire previews of the head to art-source/female_mage/preview/. Leaves the scene as it was.

Set VIEWS / LEVEL / WIRE / TAG in globals before exec to override.
"""
import math
import os
import bpy
from mathutils import Vector

ROOT = "/var/home/ps5/Desktop/testing/art-source/female_mage/preview/"
g = globals()
VIEWS = g.get("VIEWS") or ["front", "side", "q"]
LEVEL = g.get("LEVEL", 0)
WIRE = g.get("WIRE", True)
TAG = g.get("TAG", "wip")
CEN = g.get("CEN")            # optional (x, z) world centre for close-ups
SPAN = g.get("SPAN")
S = 0.298 / 691.0
DIRS = {"front": (0, -1, 0), "side": (1, 0, 0), "back": (0, 1, 0), "q": (.75, -1, .12), "low": (.45, -1, -.55),
        "top": (.3, -.5, 1.2), "qb": (.8, .8, .2)}
sc = bpy.context.scene
r = sc.render
keep = (r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath, sc.camera,
        r.image_settings.file_format, r.film_transparent)
sh = sc.display.shading
keep_sh = {k: getattr(sh, k) for k in ("light", "color_type", "show_cavity", "show_shadows", "cavity_type", "show_specular_highlight")}
tmp = []
hidden = [o for o in sc.objects if o.type == "EMPTY" and not o.hide_render]
try:
    try:
        r.engine = "BLENDER_WORKBENCH"
    except TypeError as e:
        print(e)
    sh.show_specular_highlight = False
    sh.light, sh.color_type, sh.show_cavity, sh.show_shadows = "STUDIO", "MATERIAL", True, False
    r.resolution_x, r.resolution_y, r.resolution_percentage = 864, 1152, 100
    r.image_settings.file_format = "PNG"
    head = bpy.data.objects["Head"]
    sub = head.modifiers["Subdivision"]
    kl = sub.render_levels
    sub.render_levels = LEVEL
    kf = head.get("anime_filter")
    if kf is not None:                           # the outline shell is not culled by Workbench
        head["anime_filter"] = False
        head.update_tag()
    if WIRE:
        wm = bpy.data.materials.new("tmp_wire")
        wm.diffuse_color = (.01, .01, .01, 1)
        for name in ("Head", "Eyes"):
            o = bpy.data.objects[name].copy()
            o.data = o.data.copy()
            o.data.materials.clear()
            o.data.materials.append(wm)
            for p in o.data.polygons:
                p.material_index = 0
            m = o.modifiers.new("w", "WIREFRAME")
            m.thickness = .0007
            m.use_even_offset = False
            sc.collection.objects.link(o)
            tmp.append(o)
    cd = bpy.data.cameras.new("tmp_cam")
    cam = bpy.data.objects.new("tmp_cam", cd)
    sc.collection.objects.link(cam)
    cd.type = "ORTHO"
    cd.clip_start = .01
    cd.ortho_scale = SPAN or 1152 * S            # front view lines up 1:1 with the reference sheet
    sc.camera = cam
    cx, cz = CEN or (0, 1.30 + (843 - 576) * S)
    for v in VIEWS:
        d = Vector(DIRS[v]).normalized()
        c = Vector((cx, g.get("CY", 0), cz))
        cam.location = c + d * 2
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        r.filepath = f"{ROOT}{TAG}_{v}.png"
        bpy.ops.render.render(write_still=True)
    sub.render_levels = kl
    if kf is not None:
        head["anime_filter"] = kf
        head.update_tag()
finally:
    for o in tmp:
        d = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.meshes.remove(d)
    if "cam" in dir():
        bpy.data.objects.remove(cam, do_unlink=True)
        bpy.data.cameras.remove(cd)
    if WIRE and "wm" in dir():
        bpy.data.materials.remove(wm)
    (r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath, sc.camera,
     r.image_settings.file_format, r.film_transparent) = keep
    for k, v in keep_sh.items():
        setattr(sh, k, v)
print("rendered", TAG, VIEWS)
