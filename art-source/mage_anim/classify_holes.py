"""For each hole spot: is it the lining poking through the outer cloth, or a real gap? Background Blender."""
import sys
from collections import Counter, defaultdict

import bpy
import numpy as np
from mathutils import Vector

k = sys.argv.index("--")
path = sys.argv[k + 2]
sys.argv = sys.argv[:k + 2] + sys.argv[k + 3:]        # find_holes takes an optional fix script next
src = open(path).read().split("ALL = list(rays())")[0]
ns = {}
exec(src, ns)
rest, robe, sc = ns["rest"], ns["robe"], bpy.context.scene
polys = [tuple(p.vertices) for p in robe.data.polygons]
gn = {g.index: g.name for g in robe.vertex_groups}
W = [{gn[g.group]: round(g.weight, 2) for g in v.groups if g.weight > .02} for v in robe.data.vertices]
# connected pieces
par = list(range(len(rest)))


def root(i):
    while par[i] != i:
        par[i] = par[par[i]]
        i = par[i]
    return i


for p in polys:
    for i in p[1:]:
        par[root(i)] = root(p[0])
big = Counter(root(i) for i in range(len(rest))).most_common(3)
name = {big[0][0]: "cape", big[1][0]: "torso", big[2][0]: "skirt"}
part = lambda i: name.get(root(i), "belt")
ALL = list(ns["rays"](.010))
for f in range(1, 105):
    sc.frame_set(f)
    if f not in (1, 88, 104):
        continue
    tree, own = ns["world"]()
    kinds, ex = defaultdict(Counter), {}
    for view, o, d in ALL:
        h = tree.ray_cast(o, d)
        if h[0] is None or own[h[2]][0] != 0 or h[1].dot(d) <= .05:
            continue
        i = own[h[2]][1]
        c = rest[list(polys[i])].mean(0)
        k = tree.ray_cast(h[0] + d * .0002, d)
        if k[0] is None:
            t = "through"
        else:
            t = ("gap" if k[3] > .03 else "poke") + ">" + (part(polys[own[k[2]][1]][0]) if own[k[2]][0] == 0 else "body") + ("F" if k[1].dot(d) < 0 else "B")
        z = (part(polys[i][0]), "front" if c[1] < .02 else "back", "L" if c[0] > .06 else "R" if c[0] < -.06 else "mid", round(c[2] / .1) / 10)
        kinds[z][t] += 1
        ex[z] = i
    print("FRAME", f)
    for z, c in sorted(kinds.items(), key=lambda q: -sum(q[1].values()))[:14]:
        v = polys[ex[z]][0]
        print("  ", z, dict(c), "e.g.", rest[v].round(2).tolist(), dict(list(W[v].items())[:4]))
