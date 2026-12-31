"""Puts staff_moves.py's result on a copy and takes pictures. args: keys.npz out_folder "Walk:fr,side@1+5+9" ... [--check]"""
import bpy, sys, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
H = "/var/home/ps5/Desktop/testing/art-source/mage_anim/"
a = sys.argv[sys.argv.index("--") + 1:]
g, lk = {}, {}
exec(open(H + "hold.py").read(), g)
exec(open(H + "look.py").read(), lk)
print("PUT", g["all_moves"](a[0]))
sc, r, o = bpy.context.scene, bpy.data.objects["Mage_Rig"], bpy.data.objects[g["STAFF"]]
def show(m):
    ac = bpy.data.actions["Mage_" + m]
    r.animation_data.action = ac; r.animation_data.action_slot = ac.slots[0]
    return int(ac.frame_end) - (m != "Death")
if "--check" in a:
    for m in [x.split(":")[0] for x in a[2:] if ":" in x]:
        n = show(m); rep = {}
        for f in range(1, min(n, 80) + 1):
            sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); M = o.matrix_world
            V = [M @ v.co for v in o.data.vertices]; T = BVHTree.FromPolygons(V, [tuple(p.vertices) for p in o.data.polygons])
            for n_ in ("white robe 3d model", "Mage_Hair", "anime girl 3d model"):
                e = bpy.data.objects[n_].evaluated_get(dg); me = e.to_mesh(); W = [e.matrix_world @ v.co for v in me.vertices]
                S = BVHTree.FromPolygons(W, [tuple(p.vertices) for p in me.polygons]); hit = T.overlap(S)
                if hit:
                    c = [sum((V[i] for i in o.data.polygons[h[0]].vertices), Vector()) / 3 - r.location for h in hit]
                    c = [x for x in c if not (n_.startswith("anime") and min((x - r.pose.bones["DEF-f_middle.01." + s].head).length for s in "RL") < .09)]
                    c = [x for x in c if min((x - r.pose.bones["DEF-hand." + s].tail).length for s in "RL") > .16]
                    if c: rep.setdefault(n_[:10], []).append((f, len(c), [round(sum(x[i] for x in c) / len(c), 2) for i in range(3)]))
                e.to_mesh_clear()
        for k, v in rep.items(): print("TOUCH", m, k, v if len(v) < 14 else v[::max(1, len(v) // 12)], "frames", len(v))
        if not rep: print("TOUCH", m, "nothing")
lk["stage"](360); o.hide_render = False
VW = lk["VIEWS"]; b = Vector((0, 0, 0))
VW["w"] = ((-2.9, -3.6, 1.3), (-.05, -.1, .95), 62); VW["wl"] = ((2.9, -3.6, 1.3), (-.05, -.1, .95), 62); VW["ws"] = ((-4.6, -.1, 1.1), (0, -.1, .95), 62); VW["wf"] = ((0, -4.6, 1.2), (-.05, -.1, .95), 62); VW["wb"] = ((-2.4, 3.9, 1.6), (0, 0, .95), 62)
VW["c"] = ((-1.1, -2.6, 1.5), (-.1, -.15, 1.2), 95); VW["cl"] = ((1.1, -2.6, 1.5), (-.05, -.15, 1.2), 95); VW["up"] = ((-.8, -2.6, 3.4), (0, -.3, .4), 50); VW["lo"] = ((-.6, -4.6, 2.0), (.2, -.4, .45), 50)
VW["hl"] = ((1.0, -1.3, 1.1), (.22, -.06, .92), 170); VW["hl2"] = ((1.6, .3, 1.0), (.22, -.06, .92), 170)
VW["f"] = ((0, -1.7, 1.45), (0, 0, 1.42), 150)
for x in a[2:]:
    if ":" not in x: continue
    m, v = x.split(":"); show(m); v, at = v.split("@")
    for k, f in enumerate(at.split("+")):
        sc.frame_set(int(f)); lk["shot"](v.split(","), f"{a[1]}/{m}_{k:02d}")
