"""Looks for holes in the robe while she walks. Runs in a separate background Blender.

    blender -b --factory-startup mage.blend --python find_holes.py -- out_folder [fix_script.py]

The robe is a shell with an inner lining. Where a ray from outside lands on the back of a robe face with
the front of another one right behind it, the lining has poked through: it looks like a hole or slit.
"""
import json
import math
import sys
from collections import Counter

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1:]
OUT = args[0]
if len(args) > 1:
    g = {}
    exec(open(args[1]).read(), g)
    print("FIX", g["fix"]())

FRAMES = [1, 20] + list(range(76, 108, 4))
NAMES = ("white robe 3d model", "anime girl 3d model", "Mage_Face", "Mage_Hair")
sc = bpy.context.scene
robe = bpy.data.objects[NAMES[0]]
rest = np.array([v.co for v in robe.data.vertices])
print("USER POSE", {p.name: [round(x, 4) for x in p.location] for p in bpy.data.objects["Mage_Rig"].pose.bones if p.location.length > 1e-4})


def world():
    pts, tris, own, base = [], [], [], 0
    dg = bpy.context.evaluated_depsgraph_get()
    for k, n in enumerate(NAMES):
        e = bpy.data.objects[n].evaluated_get(dg)
        m = e.to_mesh()
        pts += [v.co.copy() for v in m.vertices]
        for p in m.polygons:
            tris.append(tuple(i + base for i in p.vertices))
            own.append((k, p.index, tuple(p.center)))
        base += len(m.vertices)
        e.to_mesh_clear()
    return BVHTree.FromPolygons(pts, tris), own


def rays(step=.012):
    for a in range(0, 360, 30):
        for up in (-10, 12, 40):
            d = Vector((math.sin(math.radians(a)) * math.cos(math.radians(up)), -math.cos(math.radians(a)) * math.cos(math.radians(up)), math.sin(math.radians(up))))
            u = Vector((0, 0, 1)).cross(d).normalized()
            v = d.cross(u)
            for x in np.arange(-.65, .65, step):
                for y in np.arange(-.75, .75, step):
                    yield (a, up), Vector((0, .05, .80)) + d * 3 + u * x + v * y, -d


ALL = list(rays())
seen, report = Counter(), {}
polys = [tuple(p.vertices) for p in robe.data.polygons]
for f in range(1, max(FRAMES) + 1):
    sc.frame_set(f)
    if f not in FRAMES:
        continue
    tree, own = world()
    hits = Counter()
    for view, o, d in ALL:
        h = tree.ray_cast(o, d)
        if h[0] is None or own[h[2]][0] != 0 or h[1].dot(d) <= .05:
            continue
        k = tree.ray_cast(h[0] + d * .0002, d, .03)       # the outside is hiding right behind it
        if k[0] is not None and own[k[2]][0] == 0 and k[1].dot(d) < 0:
            hits[own[h[2]][2]] += 1
            seen[(own[h[2]][2], view)] += 1
    c = [(n, i) for i, n in hits.items()]
    zones = Counter()
    for n, p in c:
        zones[(round(p[0] / .08) * .08, "front" if p[1] < .02 else "back", round(p[2] / .08) * .08)] += n
    report[f] = sum(hits.values())
    print("FRAME", f, "back-face hits", sum(hits.values()), [((round(k[0], 2), k[1], round(k[2], 2)), n) for k, n in zones.most_common(9)])
tot = Counter()
for (i, view), n in seen.items():
    tot[i] += n
json.dump({str(i): n for i, n in tot.items()}, open(OUT + "/holes.json", "w"))
print("TOTAL", sum(report.values()), report)
