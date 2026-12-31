"""Fits the Tripo hair ("brown hair 3d model") to the mage's head as "Mage_Hair". Runs inside Blender.

    g = {}; exec(open(".../fit_hair.py").read(), g); g["fit_hair"](5000)

The Tripo model is only read, never changed.
"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SOURCE, BODY = "brown hair 3d model", "anime girl 3d model"
SCALE, OFFSET = np.array((.345, .345, .325)), np.array((0, .010, 1.418))
HEAD = np.array((0, .012, 1.585))       # centre of the skull
GAP = .006                              # smallest distance between skull and hair


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bvh(points, tris):
    return BVHTree.FromPolygons([Vector(p) for p in points], tris)


def mesh_data(mesh):
    mesh.calc_loop_triangles()
    return np.array([v.co for v in mesh.vertices]), [tuple(t.vertices) for t in mesh.loop_triangles]


def simplified(src, target):
    """A copy of the source mesh with about `target` triangles."""
    mesh = src.data.copy()
    mesh.transform(src.matrix_world)
    mesh.materials.clear()
    tmp = bpy.data.objects.new("_dec", mesh)
    bpy.context.scene.collection.objects.link(tmp)
    count = sum(len(p.vertices) - 2 for p in mesh.polygons)
    if target < count:
        d = tmp.modifiers.new("d", "DECIMATE")
        d.ratio = target / count
        d.use_collapse_triangulate = True
    out = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    bpy.data.meshes.remove(mesh)
    return out


def push_map(hair, skull, nt=72, nu=30):
    """How far the hair has to move out from the head centre, by direction, to clear the skull."""
    el = np.linspace(-.55, 1.5, nu)
    need = np.zeros((nu, nt))
    for i, e in enumerate(el):
        for j in range(nt):
            a = 2 * math.pi * j / nt
            d = np.array((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
            start = Vector(HEAD + d * .4)
            h, k = hair.ray_cast(start, Vector(-d), .4), skull.ray_cast(start, Vector(-d))
            if h[0] is None or k[0] is None:
                continue
            w = HEAD + d * (.4 - k[3])
            ear = abs(w[0]) > .09 and w[2] < 1.562
            face = w[1] < -.05 and w[2] < 1.60
            if not (ear or face or w[2] < 1.49):
                need[i, j] = max(0, h[3] - k[3] + GAP)
    near = lambda m: (np.roll(m, 1, 1), np.roll(m, -1, 1), np.vstack([m[1:], m[-1:]]), np.vstack([m[:1], m[:-1]]))
    m = need.copy()
    for _ in range(3):
        m = np.maximum.reduce([m] + [n * .92 for n in near(m)])
    for _ in range(4):
        m = (m * 2 + sum(near(m))) / 6
    return el, np.maximum(m, need)


def fit_hair(target=5000):
    src, body = bpy.data.objects[SOURCE], bpy.data.objects[BODY]
    mesh = simplified(src, target)
    mesh.name = "Mage_Hair"
    p, tris = mesh_data(mesh)
    p = p * SCALE + OFFSET
    bp, bt = mesh_data(body.data)

    el, m = push_map(bvh(p, tris), bvh(bp, bt))
    nu, nt = m.shape
    d = p - HEAD
    d /= np.linalg.norm(d, axis=1)[:, None]
    e = np.clip((np.arcsin(np.clip(d[:, 2], -1, 1)) - el[0]) / (el[1] - el[0]), 0, nu - 1.001)
    a = (np.arctan2(d[:, 0], -d[:, 1]) % (2 * math.pi)) / (2 * math.pi) * nt
    i, j = e.astype(int), a.astype(int) % nt
    f, g = e - i, a - a.astype(int)
    push = (m[i, j] * (1 - g) + m[i, (j + 1) % nt] * g) * (1 - f) + (m[i + 1, j] * (1 - g) + m[i + 1, (j + 1) % nt] * g) * f
    p = p + d * push[:, None]

    # tuck the ends at the back into the hood
    ang = abs(np.degrees(np.arctan2(p[:, 0], -(p[:, 1] - HEAD[1]))))
    k = 1 - .13 * step(1.505, 1.44, p[:, 2]) * step(95, 125, ang)
    p[:, 0] *= k
    p[:, 1] = HEAD[1] + (p[:, 1] - HEAD[1]) * k

    mesh.vertices.foreach_set("co", p.astype(np.float32).ravel())
    if mesh.attributes.get("custom_normal"):
        mesh.attributes.remove(mesh.attributes["custom_normal"])
    for q in mesh.polygons:
        q.use_smooth = True
    mesh.update()

    o = bpy.data.objects.get("Mage_Hair")
    if o:
        old, o.data = o.data, mesh
        bpy.data.meshes.remove(old)
        o.vertex_groups.clear()
    else:
        o = bpy.data.objects.new("Mage_Hair", mesh)
        body.users_collection[0].objects.link(o)
        o.parent = body.parent
        o.matrix_parent_inverse = body.matrix_parent_inverse.copy()
        o.matrix_basis = body.matrix_basis.copy()
        o.modifiers.new("Armature", "ARMATURE").object = bpy.data.objects["Mage_Rig"]
    o.vertex_groups.new(name="DEF-head").add(range(len(p)), 1., "REPLACE")

    tree, bare = bvh(p, tris), 0
    for q in bp[bp[:, 2] > 1.60]:
        n = Vector((q - HEAD) / np.linalg.norm(q - HEAD))
        bare += tree.ray_cast(Vector(q) + n * .0005, n, .3)[0] is None
    return o, dict(tris=len(tris), verts=len(p), max_push_mm=round(float(push.max() * 1000), 1), bare_skull_points=bare)
