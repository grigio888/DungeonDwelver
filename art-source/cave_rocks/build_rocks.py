"""Builds the cave rock set: five pieces, two LODs each, one baked atlas.

Run inside Blender (exec the file). Works in its own "CaveRocks" scene and
leaves every other scene untouched. Writes into assets/models/ and
art-source/cave_rocks/; it overwrites only its own cave_rocks* outputs.
"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise

ROOT = "/var/home/ps5/Desktop/testing"
NAMES = ["bulge", "ledge", "buttress", "rubble", "roof"]
TRIS = {"bulge": 640, "ledge": 520, "buttress": 760, "rubble": 300, "roof": 560}
LOD1_TRIS = {"bulge": 160, "ledge": 140, "buttress": 190, "rubble": 96, "roof": 150}
TILES = {"bulge": (0, 1), "ledge": (1, 1), "buttress": (2, 1), "rubble": (0, 0), "roof": (1, 0)}
W, H = 1536, 1024

previous = bpy.context.window.scene
scene = bpy.data.scenes.get("CaveRocks") or bpy.data.scenes.new("CaveRocks")
bpy.context.window.scene = scene
for ob in list(scene.collection.objects):
    bpy.data.objects.remove(ob)
for block in (bpy.data.meshes, bpy.data.cameras, bpy.data.lights):
    for item in list(block):
        if item.users == 0 and item.name.split(".")[0].split("_")[0] in NAMES + ["p", "c", "s", "base", "t0", "t1", "t2"]:
            block.remove(item)
for im in list(bpy.data.images):
    if im.name.startswith("cave_rocks_"):
        bpy.data.images.remove(im)


def blob(rng, half, cuts, rough, center=Vector((0, 0, 0)), sub=5):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    planes = []
    # Deep, fully flattening cuts give broken faces instead of rounded lumps.
    for _ in range(int(cuts * 1.5)):
        n = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1) * 0.7)).normalized()
        planes.append((n, rng.uniform(0.52, 0.86)))
    off = Vector((rng.uniform(0, 50),) * 3)
    for v in bm.verts:
        p = v.co.copy()
        for n, d in planes:
            e = p.dot(n) - d
            if e > 0:
                p -= n * e * 0.98
        nrm = v.co.normalized()
        p += nrm * (noise.fractal(p * 1.6 + off, 1.0, 2.0, 3) * rough)
        p += nrm * (noise.fractal(p * 6.0 + off, 1.0, 2.0, 3) * rough * 0.18)
        v.co = Vector((p.x * half.x, p.y * half.y, p.z * half.z)) + center
    return bm


def to_obj(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    return ob


def join(objs, name):
    bm = bmesh.new()
    for o in objs:
        bm.from_mesh(o.data)
    for o in objs:
        me = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
    return to_obj(bm, name)


def tris(o):
    o.data.calc_loop_triangles()
    return len(o.data.loop_triangles)


def apply(o, kind, **settings):
    m = o.modifiers.new("m", kind)
    for key, value in settings.items():
        setattr(m, key, value)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)


def copy_as(src, name):
    o = src.copy()
    o.data = src.data.copy()
    o.name = name
    o.data.name = name
    scene.collection.objects.link(o)
    return o


def make(name, seed):
    rng = random.Random(seed)
    V = Vector
    if name == "bulge":
        return to_obj(blob(rng, V((1.2, 0.62, 0.9)), 16, 0.2), name + "_HI")
    if name == "ledge":
        # Two offset slabs: a broken stratum rather than a single disc.
        a = to_obj(blob(rng, V((1.45, 0.62, 0.46)), 14, 0.16), "base")
        b = to_obj(blob(rng, V((1.05, 0.55, 0.36)), 12, 0.16, center=V((0.3, 0.06, 0.38))), "t0")
        return join([a, b], name + "_HI")
    if name == "buttress":
        o = to_obj(blob(rng, V((0.68, 0.6, 2.05)), 18, 0.19), name + "_HI")
        for v in o.data.vertices:
            t = max(0.0, min(1.0, (v.co.z + 2.05) / 4.1))
            k = 1.25 - 0.5 * t
            v.co.x *= k
            v.co.y *= k
        return o
    if name == "rubble":
        parts = []
        stones = [(-0.55, 0.05, 0.24), (-0.15, -0.1, 0.18), (0.2, 0.08, 0.3), (0.58, -0.05, 0.17),
                  (0.02, -0.25, 0.11), (-0.38, -0.22, 0.1), (0.44, -0.24, 0.12)]
        for x, y, s in stones:
            h = V((s * rng.uniform(0.9, 1.3), s * rng.uniform(0.8, 1.1), s * rng.uniform(0.6, 0.85)))
            parts.append(to_obj(blob(rng, h, 9, 0.18, sub=4, center=V((x, y, h.z * 0.45))), "p"))
        return join(parts, name + "_HI")
    parts = [to_obj(blob(rng, V((1.15, 1.15, 0.42)), 12, 0.2), "base")]
    for i, (x, y, r, length) in enumerate([(-0.4, 0.15, 0.36, 0.55), (0.35, -0.3, 0.28, 0.42), (0.3, 0.45, 0.24, 0.32)]):
        o = to_obj(blob(rng, V((r, r, length)), 5, 0.1, sub=4, center=V((x, y, -0.22))), "t%d" % i)
        for v in o.data.vertices:
            if v.co.z < -0.22:
                k = 1.0 - 0.6 * min(1.0, (-0.22 - v.co.z) / length)
                v.co.x = x + (v.co.x - x) * k
                v.co.y = y + (v.co.y - y) * k
        parts.append(o)
    return join(parts, name + "_HI")


mat = bpy.data.materials.get("rockbake") or bpy.data.materials.new("rockbake")
mat.use_nodes = True
tex_node = next((n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"), None) or mat.node_tree.nodes.new("ShaderNodeTexImage")
mat.node_tree.nodes.active = tex_node

pieces = {}
for i, name in enumerate(NAMES):
    hi = make(name, 4100 + i * 17)
    # Union the shells and drop the thin fins that would shade as black shards.
    apply(hi, "REMESH", mode="VOXEL", voxel_size=0.025 if name == "rubble" else 0.055)
    apply(hi, "SMOOTH", factor=0.5, iterations=1)
    lo = copy_as(hi, name + "_LOD0")
    apply(lo, "DECIMATE", ratio=min(1.0, TRIS[name] / tris(lo)))
    for o, angle in ((hi, 35), (lo, 36)):
        o.data.shade_smooth()
        o.data.set_sharp_from_angle(angle=math.radians(angle))

    bpy.ops.object.select_all(action="DESELECT")
    lo.select_set(True)
    bpy.context.view_layer.objects.active = lo
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.015)
    bpy.ops.object.mode_set(mode="OBJECT")
    tx, ty = TILES[name]
    for d in lo.data.uv_layers.active.data:
        d.uv = ((tx + 0.01 + d.uv.x * 0.98) / 3.0, (ty + 0.01 + d.uv.y * 0.98) / 2.0)
    lo.data.materials.clear()
    lo.data.materials.append(mat)
    hi.location.x = lo.location.x = i * 12
    pieces[name] = (hi, lo)

scene.render.engine = "CYCLES"
scene.cycles.samples = 24
world = bpy.data.worlds.get("rw") or bpy.data.worlds.new("rw")
scene.world = world
world.light_settings.distance = 0.5
images = {}
for key, fill in (("normal", (0.5, 0.5, 1.0, 1.0)), ("ao", (1.0, 1.0, 1.0, 1.0))):
    im = bpy.data.images.new("cave_rocks_" + key, W, H, alpha=False)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.tile(np.array(fill, np.float32), W * H))
    images[key] = im
for key, bake_type in (("normal", "NORMAL"), ("ao", "AO")):
    tex_node.image = images[key]
    for hi, lo in pieces.values():
        bpy.ops.object.select_all(action="DESELECT")
        hi.select_set(True)
        lo.select_set(True)
        bpy.context.view_layer.objects.active = lo
        bpy.ops.object.bake(type=bake_type, use_selected_to_active=True, cage_extrusion=0.12,
                            max_ray_distance=0.3, margin=8, use_clear=False, normal_space="TANGENT")

ao = np.array(images["ao"].pixels[:], dtype=np.float32).reshape(H, W, 4)
orm = np.zeros((H, W, 4), dtype=np.float32)
orm[..., 0] = ao[..., 0]
orm[..., 1] = 0.92
orm[..., 3] = 1.0
packed = bpy.data.images.new("cave_rocks_orm", W, H, alpha=False)
packed.colorspace_settings.name = "Non-Color"
packed.pixels.foreach_set(orm.ravel())
for im, filename in ((images["normal"], "cave_rocks_normal.png"), (packed, "cave_rocks_orm.png")):
    im.filepath_raw = ROOT + "/assets/models/" + filename
    im.file_format = "PNG"
    im.save()

export = []
for name, (hi, lo) in pieces.items():
    hi.location = lo.location = (0, 0, 0)
    lo.data.materials.clear()
    low = copy_as(lo, name + "_LOD1")
    apply(low, "DECIMATE", ratio=min(1.0, LOD1_TRIS[name] / tris(low)))
    export += [lo, low]
    print(name, "HI", tris(hi), "LOD0", tris(lo), "LOD1", tris(low), "size", [round(d, 2) for d in lo.dimensions])

bpy.ops.object.select_all(action="DESELECT")
for o in export:
    o.select_set(True)
bpy.ops.export_scene.gltf(filepath=ROOT + "/assets/models/cave_rocks.glb", export_format="GLB",
                          use_selection=True, export_materials="NONE", export_tangents=True,
                          export_yup=True, export_animations=False, use_active_scene=True)

# Lay the set out for anyone opening the source file.
for i, name in enumerate(NAMES):
    scene.objects[name + "_HI"].location = (i * 4, 3, 0)
    scene.objects[name + "_LOD0"].location = (i * 4, 0, 0)
    scene.objects[name + "_LOD1"].location = (i * 4, -3, 0)
bpy.data.libraries.write(ROOT + "/art-source/cave_rocks/cave_rocks.blend", {scene},
                         path_remap="NONE", compress=True)
bpy.context.window.scene = previous
