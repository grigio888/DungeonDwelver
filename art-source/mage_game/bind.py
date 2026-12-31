"""Step 3a: ties every point of the light mesh to the original surface. Background Blender on mage.blend.

    blender -b --factory-startup mage.blend --python bind.py -- work_folder      -> work/bind.npz
"""
import glob
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

W = sys.argv[sys.argv.index("--") + 1]
PARTS = dict(body="anime girl 3d model", robe="white robe 3d model", hair="Mage_Hair", hat="Mage_Hat", boots="Mage_Boots", face="Mage_Face")
rec = np.load(glob.glob(W + "/rec_Idle.npz")[0])
names = list(rec["names"])
with bpy.data.libraries.load(W + "/low.blend") as (a, b):
    b.objects = list(a.objects)
low = {o.name[4:].split(".")[0]: o for o in b.objects}
out = {}
for k, n in PARTS.items():
    o = bpy.data.objects[n]
    me = o.data
    V = np.array([v.co for v in me.vertices])
    loose = None
    if me.shape_keys:
        key = me.shape_keys.key_blocks
        V = np.array([p.co for p in key["Under_Hat"].data])
        loose = np.array([p.co for p in key["Basis"].data]) - V
    keep = rec["keep_" + k]
    F = [t for p in me.polygons if keep[p.index] for t in [(p.vertices[0], p.vertices[i], p.vertices[i + 1]) for i in range(1, len(p.vertices) - 1)]]
    T = BVHTree.FromPolygons([Vector(v) for v in V], F)
    G = np.zeros((len(V), len(names)))
    extra = {g: np.zeros(len(V)) for g in ("follow_skirt", "follow_cape", "belt_strap")}
    gn = [g.name for g in o.vertex_groups]
    for i, v in enumerate(me.vertices):
        for g in v.groups:
            if gn[g.group] in names:
                G[i, names.index(gn[g.group])] = g.weight
            elif gn[g.group] in extra:
                extra[gn[g.group]][i] = g.weight
    L = low[k].data
    L.calc_loop_triangles()
    tri, bar, off, W0, ex, lo = [], [], [], [], [], []
    far = []
    for v in L.vertices:
        got = [h for h in T.find_nearest_range(v.co, .02)]
        good = [h for h in got if h[1].dot(v.normal) > .2] or got
        q, nn, i, d = min(good, key=lambda h: h[3]) if good else T.find_nearest(v.co)
        a, b_, c = (V[j] for j in F[i])
        w = np.linalg.lstsq(np.array([a - c, b_ - c]).T, np.array(q) - c, rcond=None)[0]
        w = np.clip([w[0], w[1], 1 - w.sum()], 0, 1)
        w /= w.sum()
        N = np.cross(b_ - a, c - a)
        N /= max(np.linalg.norm(N), 1e-12)
        tri.append(F[i]), bar.append(w), off.append(float((np.array(v.co) - w @ V[list(F[i])]) @ N)), far.append(d)
        W0.append(w @ G[list(F[i])]), ex.append([w @ extra[g][list(F[i])] for g in extra])
        lo.append(w @ loose[list(F[i])] if loose is not None else np.zeros(3))
    out.update({f"{k}_v": np.array([v.co for v in L.vertices]), f"{k}_n": np.array([v.normal for v in L.vertices]), f"{k}_tri": np.array(tri), f"{k}_bar": np.array(bar), f"{k}_off": np.array(off), f"{k}_w": np.array(W0), f"{k}_extra": np.array(ex),
                f"{k}_loose": np.array(lo), f"{k}_edges": np.array([e.vertices[:] for e in L.edges]), f"{k}_faces": np.array([t.vertices[:] for t in L.loop_triangles]), f"{k}_mat": np.array([p.material_index for p in L.polygons]), f"{k}_hi": V})
    print("BIND", k, len(L.vertices), "distance mm mean %.2f max %.2f" % (np.mean(far) * 1000, np.max(far) * 1000))
np.savez(W + "/bind.npz", **out)
