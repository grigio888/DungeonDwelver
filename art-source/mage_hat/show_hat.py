"""Checks and pictures of the hat on a copy. args: keys.npz out_folder "Walk:w,ws@1+5+9" ... [--check]"""
import bpy, sys, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
H = "/var/home/ps5/Desktop/testing/art-source/"
a = sys.argv[sys.argv.index("--") + 1:]
g, lk = {}, {}
exec(open(H + "mage_hat/wear_hat.py").read(), g)
exec(open(H + "mage_anim/look.py").read(), lk)
for x in a:
    if x.startswith("--staff="):
        h = {}; exec(open(H + "mage_anim/hold.py").read(), h); h["all_moves"](x[8:])
if a[0] != "-":
    g["wear"](), g["animate"](a[0])
sc, r, hat = bpy.context.scene, bpy.data.objects["Mage_Rig"], bpy.data.objects["Mage_Hat"]
r.data.pose_position = "POSE"
def show(m):
    ac = bpy.data.actions["Mage_" + m]
    r.animation_data.action = ac; r.animation_data.action_slot = ac.slots[0]
    return int(ac.frame_end) - (m != "Death")
def get(n, dg):
    e = bpy.data.objects[n].evaluated_get(dg); me = e.to_mesh()
    V = [e.matrix_world @ v.co for v in me.vertices]; F = [tuple(p.vertices) for p in me.polygons]
    e.to_mesh_clear()
    return V, F
if "--check" in a:
    for m in ("Idle", "Walk", "Jog", "Attack", "Spell", "Hurt", "Death"):
        n, rep = show(m), {}
        for f in range(1, min(n, 100) + 1, 1 if n < 40 else 2):
            sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
            V, F = get("Mage_Hat", dg); T = BVHTree.FromPolygons(V, F)
            for k in ("magic crystal staff 3d model", "white robe 3d model", "anime girl 3d model", "Mage_Hair"):
                W, G = get(k, dg); hit = T.overlap(BVHTree.FromPolygons(W, G))
                if hit:
                    c = np.array([np.mean([W[i] for i in G[h[1]]], 0) for h in hit]) - np.array(r.location)
                    rep.setdefault(k[:11], []).append((f, len(hit), c.mean(0).round(2).tolist()))
            z = min(v.z for v in V)
            if z < -.004: rep.setdefault("floor", []).append((f, round(z * 1000), 0))
        for k, v in rep.items(): print("TOUCH", m, k, "frames", len(v), v if len(v) < 9 else v[::max(1, len(v) // 7)])
        if not rep: print("TOUCH", m, "nothing")
lk["stage"](int(next((x[7:] for x in a if x.startswith("--size=")), 400))); hat.hide_render = bpy.data.objects["magic crystal staff 3d model"].hide_render = False
V = lk["VIEWS"]
V["w"] = ((-2.9, -3.6, 1.5), (-.05, -.1, 1.02), 58); V["wl"] = ((2.9, -3.6, 1.5), (-.05, -.1, 1.02), 58); V["ws"] = ((-4.6, -.1, 1.3), (0, -.1, 1.02), 58); V["wb"] = ((2.6, 3.6, 1.9), (0, 0, 1.02), 58); V["wf"] = ((0, -4.6, 1.3), (-.05, -.1, 1.02), 58)
V["c"] = ((-1.0, -2.6, 1.75), (0, 0, 1.6), 95); V["cb"] = ((1.7, 2.1, 1.9), (0, .03, 1.65), 95); V["cl"] = ((1.6, -2.2, 1.7), (0, 0, 1.6), 95)
V["lo"] = ((-.2, -4.6, 2.2), (.4, -.3, .55), 46); V["lc"] = ((1.6, -2.8, 1.3), (.75, -.1, .3), 60); V["up"] = ((.6, -1.6, 4.4), (.6, -.2, .2), 55)
for x in a[2:]:
    if ":" not in x: continue
    m, v = x.split(":"); show(m); v, at = v.split("@")
    for k, f in enumerate(at.split("+")):
        sc.frame_set(int(f)); lk["shot"](v.split(","), f"{a[1]}/{m}_{k:02d}")
