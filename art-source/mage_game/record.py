"""Step 1 of the Godot version. Background Blender on art-source/mage/mage.blend (which is not changed).

    blender -b --factory-startup mage.blend --python record.py -- work_folder Walk,Jog [frame step for seeing]

For each movement writes work/rec_<move>.npz: where every point of every part is in every frame, the pose of every bone,
the face, and which faces can be seen from outside (from any side, a little below the horizon to straight above).
"""
import math
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

W, MOVES, EVERY = (sys.argv[sys.argv.index("--") + 1:] + ["4"])[:3]
H = "/var/home/ps5/Desktop/testing/art-source/"
PARTS = dict(body="anime girl 3d model", robe="white robe 3d model", hair="Mage_Hair", hat="Mage_Hat", boots="Mage_Boots", face="Mage_Face")
rig, sc = bpy.data.objects["Mage_Rig"], bpy.context.scene
base = np.array(rig.matrix_world.translation)
hl = {}
exec(open(H + "mage_anim/hide_lining.py").read(), hl)


def group(o, n):
    i = o.vertex_groups[n].index
    return np.array([any(g.group == i and g.weight > 0 for g in v.groups) for v in o.data.vertices])


keep, polys = {}, {}
for k, n in PARTS.items():
    o = bpy.data.objects[n]
    polys[k] = [tuple(p.vertices) for p in o.data.polygons]
    keep[k] = np.ones(len(polys[k]), bool)
    for m in list(o.modifiers):                         # whole meshes, so a point keeps its number
        if m.name.startswith("Hide"):
            o.modifiers.remove(m)
b = bpy.data.objects[PARTS["body"]]
gone = group(b, "under_robe") | group(b, "in_boots")
keep["body"] = np.array([not any(gone[i] for i in p) for p in polys["body"]])
keep["robe"] = ~hl["lining"](bpy.data.objects[PARTS["robe"]], rig)[2]          # the outer layer only
hair = bpy.data.objects["Mage_Hair"].data.shape_keys
hair.animation_data_clear()
tuck = hair.key_blocks["Under_Hat"]


def points(n, dg):
    e = bpy.data.objects[n].evaluated_get(dg)
    me = e.to_mesh()
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    e.to_mesh_clear()
    m = np.array(e.matrix_world)
    return (v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3] - base).astype(np.float32)


WAYS = [Vector((math.cos(a) * math.cos(u), math.sin(a) * math.cos(u), math.sin(u))) for u, n in ((-.25, 12), (.1, 16), (.5, 12), (1., 8), (1.5, 1)) for a in np.arange(n) * 2 * math.pi / n]


def look(P, seen):
    V, F, own = [], [], []
    for k in PARTS:
        if k == "face":                                 # see-through sprites hide nothing
            continue
        s = len(V)
        V += [Vector(p) for p in P[k]]
        for i in np.nonzero(keep[k])[0]:
            F.append(tuple(j + s for j in polys[k][i])), own.append((k, i))
    T = BVHTree.FromPolygons(V, F)
    for (k, i), f in zip(own, F):
        if seen[k][i]:
            continue
        p = [V[j] for j in f]
        c = sum(p, Vector()) / len(p)
        n = (p[1] - p[0]).cross(p[2] - p[0]).normalized()
        for q in (c, c.lerp(p[0], .7), c.lerp(p[1], .7), c.lerp(p[2], .7)):
            for d in WAYS:
                s = n.dot(d)
                if s < .02 and k != "robe" or abs(s) < .02:           # the robe is seen from both sides
                    continue
                if T.ray_cast(q + n * (2e-4 if s > 0 else -2e-4), d, 4)[0] is None:
                    seen[k][i] = True
                    break
            if seen[k][i]:
                break


for m in MOVES.split(","):
    a = bpy.data.actions["Mage_" + m]
    rig.animation_data.action, rig.animation_data.action_slot = a, a.slots[0]
    n = int(a.frame_end) - (m != "Death")
    rec, bones, face, rod = {k: [] for k in PARTS}, [], [], []
    loose = []
    seen = {k: np.full(len(polys[k]), k == "face") for k in PARTS}
    names = [b.name for b in rig.data.bones]
    staff = bpy.data.objects["magic crystal staff 3d model"]
    for f in range(1, n + 1):
        sc.frame_set(f)
        head = rig.pose.bones["DEF-head"]
        face.append([float(head[x]) for x in ("Eyes", "Brows", "Mouth", "Hat")])
        tuck.value = 1
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        P = {k: points(PARTS[k], dg) for k in PARTS}
        for k in PARTS:
            rec[k].append(P[k])
        bones.append([np.array(rig.pose.bones[b].matrix) for b in names])
        rod.append(np.array(rig.matrix_world.inverted() @ staff.matrix_world))
        if (f - 1) % int(EVERY) == 0:
            if face[-1][3] < .5:
                tuck.value = 0
                bpy.context.view_layer.update()
                P["hair"] = points(PARTS["hair"], bpy.context.evaluated_depsgraph_get())
            look(P, seen)
    np.savez(f"{W}/rec_{m}.npz", names=np.array(names), rest=np.array([np.array(b.matrix_local) for b in rig.data.bones]), parents=np.array([b.parent.name if b.parent else "" for b in rig.data.bones]),
             bones=np.array(bones), face=np.array(face), staff=np.array(rod), **{"p_" + k: np.array(v) for k, v in rec.items()}, **{"seen_" + k: v for k, v in seen.items()}, **{"keep_" + k: v for k, v in keep.items()})
    print("REC", m, n, "frames; faces seen of kept", {k: (int(seen[k].sum()), int(keep[k].sum())) for k in PARTS})
