"""Verifies the worn wall variants against the original and each other; renders mixed tiled previews (Cycles)."""

import json
import math
import os
import struct

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = "/var/home/ps5/Desktop/testing"
HERE = os.path.join(ROOT, "art-source/gothic_castle/wear/wall")
PREV = os.path.join(HERE, "preview")
KIT = os.path.join(ROOT, "assets/models/castle_kit")
ALBEDO = os.path.join(ROOT, "art-source/gothic_castle/textures/castle_masonry_albedo.png")
G = 2.3
NAMES = ["cs_wall_2p3", "cs_wall_2p3_v2", "cs_wall_2p3_v3"]
PATHS = {"orig": f"{KIT}/cs_wall_2p3.glb", **{n: f"{KIT}/worn/{n}.glb" for n in NAMES}}
os.makedirs(PREV, exist_ok=True)

for tag, p in PATHS.items():
    d = open(p, "rb").read()
    j = json.loads(d[20:20 + struct.unpack("<I", d[12:16])[0]])
    print("REPORT", tag, [x["name"] for x in j["nodes"]], [m["name"] for m in j["materials"]],
          "emissive", any("emissiveFactor" in m for m in j["materials"]),
          "occlusion", [m.get("occlusionTexture") for m in j["materials"]])
    for m in j["meshes"]:
        pr = m["primitives"][0]
        print("REPORT  ", m["name"], sorted(pr["attributes"]), "tris", j["accessors"][pr["indices"]]["count"] // 3)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
objs = {}
for tag, p in PATHS.items():
    had = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=p)
    new = [o for o in bpy.data.objects if o not in had]
    vis = next(o for o in new if "convcol" not in o.name)
    col = next(o for o in new if "convcol" in o.name)
    vis.name, col.name = "src_" + tag, "col_" + tag
    col.hide_render = vis.hide_render = True
    objs[tag] = (vis, col)
bpy.context.view_layer.update()


def key(v):
    return (round(v.x, 4), round(v.y, 4), round(v.z, 4))


def pts(o):
    return [o.matrix_world @ v.co for v in o.data.vertices]


def seam(o, x):
    """(y, z) -> set of COLOR_0 values on the plane x."""
    me, out = o.data, {}
    cols = me.color_attributes[0]
    for loop in me.loops:
        v = me.vertices[loop.vertex_index].co
        if abs(v.x - x) < 1e-4:
            c = cols.data[loop.index if cols.domain == "CORNER" else loop.vertex_index].color
            out.setdefault((round(v.y, 4), round(v.z, 4)), set()).add(tuple(round(a, 2) for a in c))
    return out


def solids(o):
    """(closed solids, inside-out solids, non-manifold edges)."""
    tm = bmesh.new()
    tm.from_mesh(o.data)
    bmesh.ops.remove_doubles(tm, verts=list(tm.verts), dist=1e-6)
    seen, bad, n = set(), 0, 0
    for v0 in tm.verts:
        if v0 in seen:
            continue
        seen.add(v0)
        stack, faces = [v0], set()
        while stack:
            v = stack.pop()
            faces.update(v.link_faces)
            for e in v.link_edges:
                w = e.other_vert(v)
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        n += 1
        bad += sum(f.verts[0].co.dot(f.verts[1].co.cross(f.verts[2].co)) for f in faces) <= 0
    nm = sum(len(e.link_faces) != 2 for e in tm.edges)
    tm.free()
    return n, bad, nm


ref = seam(objs[NAMES[0]][0], 0.0)
for n in NAMES:
    vis, col = objs[n]
    a = np.array(pts(vis))
    print("REPORT", n, "bbox", a.min(0).round(4).tolist(), a.max(0).round(4).tolist(),
          "proxy identical", {key(v) for v in pts(col)} == {key(v) for v in pts(objs["orig"][1])},
          "solids/inside-out/non-manifold", solids(vis))
    for x in (0.0, G):
        missing = {key(v) for v in pts(objs["orig"][0]) if abs(v.x - x) < 1e-4} - {key(v) for v in pts(vis)}
        s = seam(vis, x)
        diff = [k for k in set(s) | set(ref) if s.get(k) != ref.get(k)]
        print(f"REPORT   seam x={x}: original verts missing {len(missing)}, "
              f"position/colour differences vs v1 x=0: {len(diff)}", sorted(diff)[:3])

# ---- renders
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 48
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "Standard"
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.25, 0.27, 0.32, 1)
bg.inputs["Strength"].default_value = 0.45

albedo = bpy.data.images.load(ALBEDO)


def make(mode):
    m = bpy.data.materials.new(mode)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    bsdf.inputs["Roughness"].default_value = 0.92
    if mode == "stone":
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = albedo
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
        return m
    e = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(e.outputs[0], out.inputs["Surface"])
    if mode == "ao":
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = ao
        u = nt.nodes.new("ShaderNodeUVMap")
        u.uv_map = uv_ao
        nt.links.new(u.outputs[0], t.inputs["Vector"])
        nt.links.new(t.outputs["Color"], e.inputs["Color"])
    else:
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_name = col_name
        nt.links.new(a.outputs["Color"], e.inputs["Color"])
    return m


mats = {}
for tag in NAMES:
    ao = bpy.data.images.load(os.path.join(HERE, tag + "_ao.png"))
    ao.colorspace_settings.name = "Non-Color"
    uv_ao = objs[tag][0].data.uv_layers[1].name
    col_name = objs[tag][0].data.color_attributes[0].name
    mats[tag] = {m: make(m) for m in ("stone", "ao", "mask")}
stone = make("stone")

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sc.collection.objects.link(sun)
sun.data.energy = 4.5
sun.data.angle = math.radians(1.0)
# raking: travels down and sideways, only about 14 degrees off the wall plane
sun.rotation_euler = Vector((-0.72, -0.24, -0.65)).normalized().to_track_quat("-Z", "Y").to_euler()
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"


def show(tags, mode="stone"):
    """One wall per tag, left to right as seen by the camera (which looks along -Y)."""
    for o in [o for o in sc.collection.objects if o.name.startswith("tmp")]:
        bpy.data.objects.remove(o)
    for i, tag in enumerate(tags):
        o = objs[tag][0].copy()
        o.data = o.data.copy()
        o.name = "tmp"
        o.data.materials[0] = stone if tag == "orig" else mats[tag][mode]
        o.hide_render = False
        o.location.x = (len(tags) - 1 - i) * G
        sc.collection.objects.link(o)


def shot(cx, cz, scale, w, h):
    cam.location = (cx, 8.0, cz)
    cam.rotation_euler = (math.radians(90), 0, math.radians(180))
    cam.data.ortho_scale = scale
    sc.render.resolution_x, sc.render.resolution_y = w, h
    path = os.path.join(PREV, "_tmp.png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    os.remove(path)
    return a.reshape(h, w, 4)


def save(name, panels, vertical=False):
    """panels are given in reading order (left to right, or top to bottom)."""
    if vertical:
        panels = panels[::-1]   # Blender pixel rows run bottom-up
    row = [panels[0]]
    for p in panels[1:]:
        gap = np.ones((16, p.shape[1], 4) if vertical else (p.shape[0], 16, 4), dtype=np.float32)
        row += [gap, p]
    a = np.concatenate(row, axis=0 if vertical else 1)
    h, w = a.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(a.ravel())
    img.filepath_raw = os.path.join(PREV, name + ".png")
    img.file_format = "PNG"
    img.save()
    print("REPORT preview", img.filepath_raw, [f"std {p[..., :3].std():.3f}" for p in panels])


v1, v2, v3 = NAMES
MIX = [v1, v3, v2, v2, v1, v3]
MIX2 = [v2, v1, v1, v3, v3, v2]     # together the two rows cover all nine ordered neighbour pairs
W = 6 * G


def full(tags, mode="stone"):
    show(tags, mode)
    return shot(W / 2, 2.6, W, 2200, 830)


save("mixed_tiled_original_vs_worn", [full(["orig"] * 6), full(MIX), full(MIX2)], vertical=True)
save("mixed_tiled_ao_and_masks", [full(MIX, "ao"), full(MIX, "mask")], vertical=True)
show(MIX)
save("mixed_seam_close", [shot(5 * G, 1.6, 3.4, 1100, 1000), shot(3 * G, 2.6, 3.4, 1100, 1000)])
singles = []
for n in NAMES:
    show([n])
    singles.append(shot(G / 2, 2.6, 5.4, 640, 1440))
save("variants_v1_v2_v3", singles)
