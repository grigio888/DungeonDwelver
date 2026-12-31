"""Plays one movement with the real cloth and saves how skirt, cape and hair moved. Background Blender, on v15.

    blender -b --factory-startup mage_v15.blend --python sim_take.py -- Idle out_folder [render_folder shots views]
"""
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_anim/"
args = sys.argv[sys.argv.index("--") + 1:]
NAME, OUT = args[:2]
AIR = dict(Idle=dict(wind=.45), Walk=dict(wind=1.1), Jog=dict(wind=1.7, gusts=1.5, inertia=1.3), Attack=dict(wind=.5), Spell=dict(wind=.5), Hurt=dict(wind=.5), Death=dict(wind=.3))
g, h, lk = {}, {}, {}
exec(open(HERE + "moves.py").read(), g)
exec(open(HERE + "hair_motion.py").read(), h)
exec(open(HERE + "look.py").read(), lk)
sc, rig = bpy.context.scene, bpy.data.objects["Mage_Rig"]
first, last, info = g["rehearse"](NAME)
n = g["LENGTH"][NAME]
h["bake"]("Take_" + NAME, weight=.6, **AIR[NAME])
cages = [bpy.data.objects[k] for k in ("Cloth_Skirt", "Cloth_Cape")]
for o in cages:
    c = next(m for m in o.modifiers if m.type == "CLOTH")
    c.point_cache.frame_start, c.point_cache.frame_end = 1, last + 1
sc.frame_start, sc.frame_end = 1, last + 1
if NAME in g["ONCE"]:                    # something to fall on
    me = bpy.data.meshes.new("Floor")
    w = rig.matrix_world.translation
    me.from_pydata([(w.x + x, w.y + y, w.z) for x, y in ((-3, -3), (3, -3), (3, 3), (-3, 3))], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new("Floor", me)
    sc.collection.objects.link(o)
    o.modifiers.new("Collision", "COLLISION")
    o.collision.thickness_outer, o.collision.cloth_friction = .004, 12
    for k in ("Collide_Skirt", "Collide_Cape"):
        bpy.data.collections[k].objects.link(o)
    o.hide_render = True
start = first if NAME in g["ONCE"] else first - n * (last - first and max(1, (first - 45) // n - 1))
shots = {}
if len(args) > 2:
    lk["stage"]()
    span = 74 if NAME in g["ONCE"] else n
    shots = {first + round(k * span / int(args[3])): k for k in range(int(args[3]))}
got = {o.name: [] for o in cages}
bones = [p.name for p in rig.pose.bones]
pose, t0 = [], time.time()
inv = rig.matrix_world.inverted()
for f in range(1, last + 1):
    sc.frame_set(f)
    if f >= start:
        dg = bpy.context.evaluated_depsgraph_get()
        for o in cages:
            e = o.evaluated_get(dg)
            m = e.to_mesh()
            P = np.empty(len(m.vertices) * 3, np.float32)
            m.vertices.foreach_get("co", P)
            e.to_mesh_clear()
            M = np.array(inv @ o.matrix_world)
            got[o.name].append(P.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
        pose.append([[x for r in p.matrix for x in r] for p in rig.pose.bones])
    if f in shots:
        lk["shot"](args[4].split(","), f"{args[2]}/{NAME}_{shots[f]}")
S, C = (np.array(got[o.name], np.float32) for o in cages)
np.savez_compressed(f"{OUT}/{NAME}.npz", skirt=S, cape=C, pose=np.array(pose, np.float32).reshape(len(pose), -1, 4, 4), bones=np.array(bones), first=first, start=start, n=n)
off = "" if NAME in g["ONCE"] else "loop gap mm: skirt %.1f cape %.1f" % tuple(float(np.linalg.norm(X[-1] - X[-1 - n], axis=1).max() * 1000) for X in (S, C))
step = max(float(np.linalg.norm(np.diff(X, axis=0), axis=2).max() * 1000) for X in (S, C))
print("SIM", NAME, "frames", first, last, "in", round(time.time() - t0), "s |", off, "| fastest point mm per frame", round(step), "| knee lowest mm", round(min(info.get("knee", [0])) * 1000), "| lowest cloth mm", round(float(min(S[:, :, 2].min(), C[:, :, 2].min())) * 1000))
