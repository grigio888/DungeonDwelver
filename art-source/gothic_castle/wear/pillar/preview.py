"""Before/after renders (raking sun) and a check of the exported GLB.

    blender -b --factory-startup --python preview.py
"""

import json
import math
import os
import struct

import bpy
import numpy as np
from mathutils import Vector

ROOT = "/var/home/ps5/Desktop/testing"
HERE = os.path.join(ROOT, "art-source/gothic_castle/wear/pillar")
OUT = os.path.join(HERE, "preview")
BEFORE = os.path.join(ROOT, "assets/models/castle_kit/cs_pillar_round.glb")
AFTER = os.path.join(ROOT, "assets/models/castle_kit/worn/cs_pillar_round.glb")
os.makedirs(OUT, exist_ok=True)

raw = open(AFTER, "rb").read()
js = json.loads(raw[20:20 + struct.unpack("<I", raw[12:16])[0]])
print("GLB bytes", len(raw))
print("GLB nodes", [n["name"] for n in js["nodes"]])
for m in js["meshes"]:
    for p in m["primitives"]:
        print("GLB prim", m["name"], p.get("material"), sorted(p["attributes"]),
              "tris", js["accessors"][p["indices"]]["count"] // 3,
              {k: js["accessors"][v]["componentType"] for k, v in p["attributes"].items() if k.startswith("COLOR")})
print("GLB materials", json.dumps(js["materials"]))
print("GLB images", [(i.get("name"), i["mimeType"]) for i in js["images"]], "textures", js["textures"])

SIZE = (600, 900)
# name, camera position, target, focal length, sun direction (towards the light)
SHOTS = [
    ("full", (4.6, 7.4, 3.0), (0, 0, 2.6), 62, (-0.92, 0.3, 0.28)),
    ("base", (1.15, 1.95, 0.95), (0, 0, 0.32), 58, (-0.9, 0.35, 0.3)),
    ("capital", (-1.3, 1.95, 3.9), (0, 0, 4.95), 62, (0.9, 0.35, -0.12)),
    ("shaft_crack", (1.1, 1.75, 1.85), (0.1, 0.15, 1.75), 55, (-0.75, 0.6, 0.25)),
]


V2 = os.path.join(ROOT, "assets/models/castle_kit/worn/cs_pillar_round_v2.glb")
# seen from across a room, two opposite corners
SHOTS.append(("distance", (6.5, 9.0, 2.2), (0, 0, 2.6), 58, (-0.92, 0.3, 0.28)))
SHOTS.append(("distance_back", (-6.5, -9.0, 2.2), (0, 0, 2.6), 58, (0.92, -0.3, 0.28)))


SHOTS.append(("base_minus_x", (-2.0, -0.9, 0.9), (0, 0, 0.25), 58, (-0.35, -0.9, 0.3)))


def setup(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    for o in list(bpy.data.objects):
        if "colonly" in o.name:
            bpy.data.objects.remove(o)
    # show albedo only: the COLOR_0 masks must not tint the stone
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and "albedo" in n.image.name), None)
        if tex:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.seed = 1207
    sc.render.resolution_x, sc.render.resolution_y = SIZE
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.16, 0.18, 0.22, 1)
    bg.inputs["Strength"].default_value = 0.7
    me = bpy.data.meshes.new("f")
    me.from_pydata([(-8, -8, -0.002), (8, -8, -0.002), (8, 8, -0.002), (-8, 8, -0.002)], [], [(0, 1, 2, 3)])
    fm = bpy.data.materials.new("floor")
    fm.use_nodes = True
    next(n for n in fm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.08, 0.08, 0.085, 1)
    me.materials.append(fm)
    sc.collection.objects.link(bpy.data.objects.new("f", me))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 4.0
    sun.data.angle = math.radians(1)
    sc.collection.objects.link(sun)
    return sc, cam, sun


def pixels(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)


def save(arr, path):
    h, w = arr.shape[:2]
    img = bpy.data.images.new("o", w, h, alpha=True)
    img.pixels.foreach_set(arr.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()


def render(sc, cam, sun, shot, path):
    name, pos, tgt, lens, sdir = shot
    cam.location = pos
    cam.data.lens = lens
    cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    sun.rotation_euler = Vector(sdir).to_track_quat("Z", "Y").to_euler()
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


for v2path in (V2,):
    raw2 = open(v2path, "rb").read()
    j2 = json.loads(raw2[20:20 + struct.unpack("<I", raw2[12:16])[0]])
    print("GLB v2 bytes", len(raw2), [n["name"] for n in j2["nodes"]], [m["name"] for m in j2["materials"]],
          "tris", [j2["accessors"][p["indices"]]["count"] // 3 for m in j2["meshes"] for p in m["primitives"]],
          "occlusion", [m.get("occlusionTexture") for m in j2["materials"]],
          sorted(j2["meshes"][0]["primitives"][0]["attributes"]))

for tag, path in (("before", BEFORE), ("after", AFTER), ("v2", V2)):
    sc, cam, sun = setup(path)
    for shot in SHOTS:
        render(sc, cam, sun, shot, os.path.join(OUT, f"_{tag}_{shot[0]}.png"))

# vertex mask sheet from the exported GLB: R, G, B channels as grey emission
sc, cam, sun = setup(AFTER)
obj = bpy.data.objects["cs_pillar_round"]  # v1 mask sheet; v2 uses the same rules
col = obj.data.color_attributes[0]
vals = np.array([d.color[:] for d in col.data])
print("MASK", col.name, col.domain, len(vals), "min", vals.min(0).round(3), "max", vals.max(0).round(3), "mean", vals.mean(0).round(3))
m = bpy.data.materials.new("mask")
m.use_nodes = True
nt = m.node_tree
nt.nodes.clear()
at = nt.nodes.new("ShaderNodeAttribute")
at.attribute_name = col.name
sep = nt.nodes.new("ShaderNodeSeparateColor")
em = nt.nodes.new("ShaderNodeEmission")
out = nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(at.outputs["Color"], sep.inputs["Color"])
nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
for i in range(len(obj.data.materials)):
    obj.data.materials[i] = m
sheet = []
for ch in ("Red", "Green", "Blue"):
    nt.links.new(sep.outputs[ch], em.inputs["Color"])
    p = os.path.join(OUT, f"_mask_{ch}.png")
    render(sc, cam, sun, SHOTS[0], p)
    sheet.append(pixels(p))
    os.remove(p)
save(np.concatenate(sheet, axis=1), os.path.join(OUT, "masks_RGB.png"))

# original | v1 | v2 sheets, and blank checks
for shot in SHOTS:
    a, b, c = (pixels(os.path.join(OUT, f"_{t}_{shot[0]}.png")) for t in ("before", "after", "v2"))
    bar = np.ones((a.shape[0], 8, 4), dtype=np.float32)
    save(np.concatenate([a, bar, b, bar, c], axis=1), os.path.join(OUT, f"compare_{shot[0]}.png"))
    diff = lambda x, y: 100 * (np.abs(x - y)[..., :3].max(-1) > 0.04).mean()
    print("CHECK", shot[0], "std %.3f %.3f %.3f" % tuple(i[..., :3].std() for i in (a, b, c)),
          "differs v1 %.1f%% v2 %.1f%% v1-v2 %.1f%%" % (diff(a, b), diff(a, c), diff(b, c)))
    for t in ("before", "after", "v2"):
        os.remove(os.path.join(OUT, f"_{t}_{shot[0]}.png"))
ao = pixels(os.path.join(HERE, "cs_pillar_round_ao.png"))
print("CHECK ao", ao.shape, "min %.3f max %.3f mean %.3f std %.3f" % (ao[..., 0].min(), ao[..., 0].max(), ao[..., 0].mean(), ao[..., 0].std()))
