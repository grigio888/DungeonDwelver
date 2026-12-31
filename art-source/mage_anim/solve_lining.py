"""Works out which lining faces to hide. Runs in a separate background Blender; writes hidden_faces.json.

    blender -b --factory-startup mage.blend --python solve_lining.py -- hide_lining.py

Looks at her from all around on many frames. A face is hidden when it pokes out (its back is seen with the
outside right behind it). It is brought back if hiding it would open a real hole.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

g = {}
exec(open(sys.argv[sys.argv.index("--") + 1]).read(), g)
sc, robe, rig = bpy.context.scene, bpy.data.objects[g["ROBE"]], bpy.data.objects["Mage_Rig"]
if g["MOD"] in robe.modifiers:
    robe.modifiers.remove(robe.modifiers[g["MOD"]])
M = {}                                             # the finished animations move the robe, so any frame can be visited directly
exec(open("/var/home/ps5/Desktop/testing/art-source/mage_anim/install_moves.py").read(), M)
print("installed", M["install"]())
NF, DEPTH = len(robe.data.polygons), 7
SEE = dict(Idle=[1, 17, 33], Walk=range(1, 33, 4), Jog=range(1, 17, 2), Attack=[5, 8, 10, 13, 17, 22, 27], Spell=[7, 14, 26, 30, 34, 37, 40, 47, 54, 59], Hurt=[3, 5, 9, 15, 20, 26], Death=[5, 13, 21, 30, 40, 50, 58, 70])
FRAMES = [(m, f) for m, k in SEE.items() for f in k]
OTHERS = ("anime girl 3d model", "Mage_Face", "Mage_Hair")
ids, ts, slant, where = [], [], [], []             # face number + 1, negative when seen from behind; NF + 5 = body or hair


def rays(step=.017):
    for a in range(0, 360, 20):
        for up in (-8, 12, 40):
            ca, sa, cu, su = math.cos(math.radians(a)), math.sin(math.radians(a)), math.cos(math.radians(up)), math.sin(math.radians(up))
            d = Vector((sa * cu, -ca * cu, su))
            u = Vector((0, 0, 1)).cross(d).normalized()
            v = d.cross(u)
            for x in np.arange(-.6, .6, step):
                for y in np.arange(-.75, .75, step):
                    yield Vector((0, .05, .80)) + d * 3 + u * (x + step * .3 * math.sin(a + 9 * y)) + v * y, -d


RAYS = list(rays())
for shot, (move, f) in enumerate(FRAMES):
    M["show"](move)
    sc.frame_set(f)
    middle = rig.pose.bones["DEF-spine.001"].head       # aim at her, also when she lies down
    low = Vector((middle.x, middle.y - .0, max(.45, middle.z - .17))) - Vector((0, .05, .80))
    dg, pts, tris = bpy.context.evaluated_depsgraph_get(), [], []
    for n in (robe.name,) + OTHERS:
        e = bpy.data.objects[n].evaluated_get(dg)
        m = e.to_mesh()
        b = len(pts)
        pts += [v.co.copy() for v in m.vertices]
        tris += [tuple(i + b for i in p.vertices) for p in m.polygons]
        assert n != robe.name or len(tris) == NF
        e.to_mesh_clear()
    tree = BVHTree.FromPolygons(pts, tris)
    for o, d in RAYS:
        o = o + low
        h = tree.ray_cast(o, d)
        if h[0] is None or h[2] >= NF:
            continue
        ri, rt, t = [0] * DEPTH, [99.] * DEPTH, 0.
        slant.append(abs(h[1].dot(d)))
        for k in range(DEPTH):
            t += h[3]
            back = h[1].dot(d) > 0
            ri[k] = (NF + 5) if h[2] >= NF else -(h[2] + 1) if back else h[2] + 1
            rt[k] = t
            if h[2] >= NF:
                break
            h = tree.ray_cast(h[0] + d * .00005, d)
            if h[0] is None:
                break
        ids.append(np.array(ri, np.int32))
        ts.append(np.array(rt, np.float32))
        where.append(list(SEE).index(move))
I, T, S, where = np.array(ids), np.array(ts), np.array(slant, np.float32), np.array(where)
del ids, ts, slant
A = np.abs(I)
row = np.arange(len(I))
inner, hide = g["deep"](robe, rig)
print("lining faces", int(inner.sum()), "of", NF, "| deep", int(hide.sum()), "| rays", len(I))
mid = np.array([p.center for p in robe.data.polygons])
lock = (mid[:, 2] > 1.27) & (mid[:, 1] < -.03) & (abs(mid[:, 0]) < .17)      # the folds at the clasp are fine as they are
hide &= ~lock


def look(hide):
    """First and second visible thing along every ray."""
    H = np.zeros(NF + 6, bool)
    H[1:NF + 1] = hide
    vis = (A > 0) & ~H[A]
    a = np.where(vis.any(1), vis.argmax(1), -1)
    v2 = vis.copy()
    v2[row, a] = False
    b = np.where(v2.any(1), v2.argmax(1), -1)
    fa, fb = np.where(a >= 0, I[row, a], 0), np.where(b >= 0, I[row, b], 0)
    ta, tb = np.where(a >= 0, T[row, a], 99.), np.where(b >= 0, T[row, b], 99.)
    poke = (fa < 0) & (fb > 0) & (fb <= NF) & (tb - ta < .03)
    deep_ = (ta - T[:, 0]) * S                          # straight through the cloth, not along the ray
    opened = (I[:, 0] > 0) & (a != 0) & ((a < 0) | (deep_ > .10) | ((fa > 0) & (deep_ > .04) & (ta - T[:, 0] > .06)))
    return fa, poke, opened


per = lambda m: {k: int(m[where == i].sum()) for i, k in enumerate(SEE)}
f0, p0, _ = look(np.zeros(NF, bool))
SHOWS = np.bincount(np.abs(f0[p0]) - 1, minlength=NF)          # how often each face pokes out while it is there
print("BEFORE pokes", int(p0.sum()), per(p0))
for it in range(14):
    fa, poke, opened = look(hide)
    P = np.bincount(np.abs(fa[poke]) - 1, minlength=NF)
    F = np.bincount(fa[fa > 0][fa[fa > 0] <= NF] - 1, minlength=NF)
    back = np.unique(A[opened, 0] - 1)
    add = (P > 0) & ~lock & ~hide & (inner | (P > F))
    n_open = np.bincount(A[opened, 0] - 1, minlength=NF)
    print("pass", it, "pokes", int(poke.sum()), "opened", int(opened.sum()), "hide", int(add.sum()), "bring back", int(((n_open > np.maximum(1, .6 * SHOWS)) & hide).sum()))
    SHOWS = np.maximum(SHOWS, P)
    bring = (n_open > np.maximum(1, .6 * SHOWS)) & hide      # only if the hole is seen more than the poking was
    if not add.any() and not bring.any():
        break
    hide = (hide | add) & ~bring
    lock |= bring
fa, poke, opened = look(hide)
print("AFTER pokes", int(poke.sum()), per(poke), "| real holes opened", int(opened.sum()))
rest = np.array([p.center for p in robe.data.polygons])
P = np.bincount(np.abs(fa[poke]) - 1, minlength=NF)
F = np.bincount(fa[(fa > 0) & (fa <= NF)] - 1, minlength=NF)
for i in np.argsort(-P)[:14]:
    print("   left", int(P[i]), "front", int(F[i]), "lining" if inner[i] else "outside", rest[i].round(2).tolist(), "locked" if lock[i] else "")
json.dump([int(i) for i in np.nonzero(hide)[0]], open(g["LIST"], "w"))
H2 = (mid[:, 2] < 1.2) & inner & ~hide
print("cape lining still shown", int((H2 & (mid[:, 1] > .0) & (abs(mid[:, 0]) > .2)).sum()), "of which brought back", int((H2 & lock).sum()))
print("SAVED", int(hide.sum()), "faces")
