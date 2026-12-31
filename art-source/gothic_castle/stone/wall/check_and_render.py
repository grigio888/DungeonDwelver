"""Checks the stone wall GLB against the worn one and renders before/after previews (Cycles, raking sun).

    flatpak run org.blender.Blender -b --factory-startup --python <absolute path of this file>
"""

import json
import math
import os
import struct

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = "/var/home/ps5/Desktop/testing"
HERE = os.path.join(ROOT, "art-source/gothic_castle/stone/wall")
PREV = os.path.join(HERE, "preview")
KIT = os.path.join(ROOT, "assets/models/castle_kit")
PATHS = {"before": f"{KIT}/worn/cs_wall_2p3.glb", "after": f"{KIT}/stone/cs_wall_2p3.glb",
         "head": f"{KIT}/rebuild/cs_vault_head_2p3.glb"}
G, T, HW = 2.3, 0.55, 5.2
os.makedirs(PREV, exist_ok=True)


def gltf(path):
    d = open(path, "rb").read()
    return json.loads(d[20:20 + struct.unpack("<I", d[12:16])[0]])


def contract(path):
    j = gltf(path)
    return {"nodes": [(n["name"], n.get("translation"), n.get("rotation"), n.get("scale")) for n in j["nodes"]],
            "materials": j["materials"], "images": [i["name"] for i in j["images"]],
            "attributes": [sorted(m["primitives"][0]["attributes"]) for m in j["meshes"]]}


a, b = contract(PATHS["before"]), contract(PATHS["after"])
for k in a:
    print("REPORT contract", k, "identical" if a[k] == b[k] else f"DIFFERS {a[k]} -> {b[k]}")
for tag in ("before", "after"):
    j = gltf(PATHS[tag])
    print("REPORT", tag, "bytes", os.path.getsize(PATHS[tag]),
          {m["name"]: (j["accessors"][m["primitives"][0]["indices"]]["count"] // 3,
                       j["accessors"][m["primitives"][0]["attributes"]["POSITION"]]["count"]) for m in j["meshes"]},
          "(tris, exported verts)")

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
objs, cols = {}, {}
for tag, p in PATHS.items():
    had = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=p)
    new = [o for o in bpy.data.objects if o not in had and o.type == "MESH"]
    for o in new:
        o.hide_render = True
    objs[tag] = next(o for o in new if "convcol" not in o.name)
    cols[tag] = next((o for o in new if "convcol" in o.name), None)
bpy.context.view_layer.update()


def co(o):
    return np.array([o.matrix_world @ v.co for v in o.data.vertices])


def islands(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6)
    seen, n, inside_out = set(), 0, 0
    for v0 in bm.verts:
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
        c0 = v0.co
        inside_out += sum((f.verts[0].co - c0).dot((f.verts[1].co - c0).cross(f.verts[2].co - c0)) for f in faces) <= 0
    # an edge shared by touching solids has 4 faces, so test per solid by even use
    open_edges = sum(len(e.link_faces) % 2 for e in bm.edges)
    sliver = sum(f.calc_area() < 1e-6 for f in bm.faces)
    bm.free()
    return n, inside_out, open_edges, sliver


def seam(o, x):
    me, out = o.data, {}
    ca = me.color_attributes[0]
    for l in me.loops:
        v = me.vertices[l.vertex_index].co
        if abs(v.x - x) < 1e-5:
            c = ca.data[l.index if ca.domain == "CORNER" else l.vertex_index].color
            out.setdefault((round(v.y, 4), round(v.z, 4)), set()).add(tuple(round(k, 2) for k in c))
    return out


for tag in ("before", "after"):
    p = co(objs[tag])
    s0, s1 = seam(objs[tag], 0.0), seam(objs[tag], G)
    print("REPORT", tag, "bbox", p.min(0).round(4).tolist(), p.max(0).round(4).tolist(),
          "solids/inside-out/open edges/slivers", islands(objs[tag]),
          f"seam verts {len(s0)}/{len(s1)}, position or colour differences {sum(s0.get(k) != s1.get(k) for k in set(s0) | set(s1))}")
print("REPORT proxy identical", np.allclose(sorted(map(tuple, co(cols["before"]).round(4))),
                                              sorted(map(tuple, co(cols["after"]).round(4)))))

# face depth, by rays: how far back the surface is just under 5.2 m, and at the seam next to a flat neighbour
for tag in ("before", "after"):
    o = objs[tag]
    inv = o.matrix_world.inverted()

    def depth(x, z, side):
        org, d = Vector((x, T + 1 if side > 0 else -1, z)), Vector((0, -side, 0))
        hit, loc, _, _ = o.ray_cast(inv @ org, (inv.to_3x3() @ d).normalized())
        if not hit:
            return 9.0
        y = (o.matrix_world @ loc).y
        return T - y if side > 0 else y

    joints = (G / 4, 3 * G / 4)
    xs = [x for x in np.linspace(0.01, G - 0.01, 231) if min(abs(x - k) for k in joints) > 0.05]
    d = np.array([[depth(x, HW - 0.001, s) for x in xs] for s in (1, -1)])
    e = np.array([[depth(x, z, s) for z in np.linspace(0.6, 5.1, 300)] for s in (1, -1) for x in (0.001, G - 0.001)])
    e = e[e < 0.06]
    print("REPORT", tag, f"recess 1 mm under the 5.2 m top edge: max {d.max() * 1000:.1f} mm; "
          f"odd-course recess at the cell boundary: median {np.median(e) * 1000:.0f}, 90% {np.quantile(e, .9) * 1000:.0f} mm")

# ---------------------------------------------------------------- renders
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


def preview_material(o, mode):
    """'stone' = the GLB's albedo only. 'game' = plus AO and the R, G, B masks, close to castle_stone.gdshader
    without its noise. 'ao', 'mask' = the raw data."""
    src = o.data.materials[0].node_tree
    imgs = {("ao" if "_ao" in n.image.name else "albedo"): n.image for n in src.nodes if n.type == "TEX_IMAGE"}
    m = bpy.data.materials.new(mode)
    m.use_nodes = True
    nt = m.node_tree
    L = nt.links.new
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    bsdf.inputs["Roughness"].default_value = 0.92

    def tex(img, layer):
        t, u = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeUVMap")
        t.image, u.uv_map = img, o.data.uv_layers[layer].name
        L(u.outputs[0], t.inputs["Vector"])
        return t.outputs["Color"]

    def mix(kind, a, b, f=1.0):
        n = nt.nodes.new("ShaderNodeMixRGB")
        n.blend_type = kind
        for s, v in ((0, f), (1, a), (2, b)):
            if isinstance(v, (int, float, tuple)):
                n.inputs[s].default_value = v
            else:
                L(v, n.inputs[s])
        return n.outputs[0]

    def scaled(v, k):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = "MULTIPLY"
        L(v, n.inputs[0])
        n.inputs[1].default_value = k
        return n.outputs[0]

    if mode in ("ao", "mask"):
        e = nt.nodes.new("ShaderNodeEmission")
        if mode == "ao":
            L(tex(imgs["ao"], 1), e.inputs[0])
        else:
            a = nt.nodes.new("ShaderNodeAttribute")
            a.attribute_name = o.data.color_attributes[0].name
            L(a.outputs["Color"], e.inputs[0])
        L(e.outputs[0], out.inputs["Surface"])
        return m
    c = tex(imgs["albedo"], 0)
    if mode == "game" and len(o.data.color_attributes):
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_name = o.data.color_attributes[0].name
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        L(a.outputs["Color"], sep.inputs[0])
        r, g, b = sep.outputs[0], sep.outputs[1], sep.outputs[2]
        c = mix("MULTIPLY", c, (1.4, 1.4, 1.4, 1), scaled(r, 0.3))
        c = mix("MULTIPLY", c, (0.55, 0.55, 0.55, 1), scaled(g, 0.3))
        c = mix("MIX", c, (0.13, 0.17, 0.08, 1), scaled(b, 0.25))
        c = mix("MULTIPLY", c, tex(imgs["ao"], 1), 0.6)
    L(c, bsdf.inputs["Base Color"])
    return m


mats = {(t, m): preview_material(objs[t], m) for t in ("before", "after") for m in ("stone", "game", "ao", "mask")}
mats["head", "stone"] = preview_material(objs["head"], "stone")
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sc.collection.objects.link(sun)
sun.data.energy = 4.5
sun.data.angle = math.radians(1.0)
RAKE = Vector((-0.72, -0.24, -0.65))        # as in wear/wall: about 14 degrees off the wall plane
sun.rotation_euler = RAKE.normalized().to_track_quat("-Z", "Y").to_euler()
torch = bpy.data.objects.new("torch", bpy.data.lights.new("torch", "POINT"))
sc.collection.objects.link(torch)
torch.data.energy, torch.data.color, torch.data.shadow_soft_size = 170, (1.0, 0.62, 0.32), 0.06
torch.hide_render = True
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam


def show(tag, mode, n=3, head=False, back=False):
    for o in [o for o in sc.collection.objects if o.name.startswith("tmp")]:
        bpy.data.objects.remove(o)
    for i in range(n):
        for src, z in [(tag, 0.0)] + ([("head", HW)] if head else []):
            o = objs[src].copy()
            o.data = o.data.copy()
            o.name = "tmp"
            for k in range(len(o.data.materials)):
                o.data.materials[k] = mats[src, mode if src != "head" else "stone"]
            o.hide_render = False
            o.location = (i * G, 0, z)
            if back:                    # turn the run so its -Y face is towards the camera and the sun
                o.rotation_mode = "XYZ"
                o.rotation_euler = (0, 0, math.pi)
                o.location = ((i + 1) * G, T, z)
            sc.collection.objects.link(o)


def shot(w, h, ortho=None, eye=None, at=None, lens=35):
    if ortho:
        cx, cz, scale = ortho
        cam.data.type, cam.data.ortho_scale = "ORTHO", scale
        cam.location, cam.rotation_euler = (cx, 8.0, cz), (math.radians(90), 0, math.radians(180))
    else:
        cam.data.type, cam.data.lens = "PERSP", lens
        cam.location = eye
        cam.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = w, h
    path = os.path.join(PREV, "_tmp.png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    os.remove(path)
    return px.reshape(h, w, 4)


def save(name, panels):
    """Panels left to right. Fails on a blank one."""
    row = []
    for p in panels:
        if p[..., :3].std() < 0.01:
            raise RuntimeError(f"{name}: blank panel")
        row += [np.ones((p.shape[0], 16, 4), dtype=np.float32), p]
    px = np.concatenate(row[1:], axis=1)
    img = bpy.data.images.new(name, px.shape[1], px.shape[0], alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = os.path.join(PREV, name + ".png")
    img.file_format = "PNG"
    img.save()
    print("REPORT preview", img.filepath_raw, [f"mean {p[..., :3].mean():.2f} std {p[..., :3].std():.3f}" for p in panels])


def pair(name, mode, w, h, head=False, back=False, **view):
    out = []
    for tag in ("before", "after"):
        show(tag, mode, head=head, back=back)
        out.append(shot(w, h, **view))
    save(name, out)


only = os.environ.get("SHOTS", "")
if not only or "raking" in only:
    pair("before_after_raking", "stone", 1000, 1000, ortho=(1.5 * G, 2.0, 3.6))
if not only or "game" in only:
    pair("before_after_masks_ao", "game", 1000, 1000, ortho=(1.5 * G, 1.7, 3.6))
if not only or "back" in only:
    pair("before_after_back_face", "stone", 1000, 1000, back=True, ortho=(1.5 * G, 2.6, 5.4))
if not only or "tiled" in only:
    pair("before_after_tiled_x3", "stone", 1100, 860, ortho=(1.5 * G, 2.6, 3 * G))
if not only or "top" in only:
    pair("before_after_top_edge", "stone", 1000, 640, head=True, eye=(1.5 * G + 0.9, 2.3, 4.75), at=(1.5 * G, 0.55, 5.2),
         lens=50)
if not only or "data" in only:
    show("after", "ao")
    p = [shot(900, 900, ortho=(1.5 * G, 2.0, 3.6))]
    show("after", "mask")
    save("after_ao_and_masks", p + [shot(900, 900, ortho=(1.5 * G, 2.0, 3.6))])
if not only or "torch" in only:
    sun.hide_render, torch.hide_render = True, False
    torch.location = (1.5 * G + 1.5, 1.05, 2.7)
    bg.inputs["Strength"].default_value = 0.12
    pair("before_after_torch_eye", "game", 1000, 800, eye=(1.5 * G + 0.8, 4.2, 1.7), at=(1.5 * G, 0.55, 1.95), lens=30)
