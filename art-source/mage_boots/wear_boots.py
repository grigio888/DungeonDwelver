"""Puts the boots on the mage. Runs inside Blender on any mage file.

    g = {}; exec(open(".../wear_boots.py").read(), g); g["wear"](); g["lift"]()

wear(): adds "Mage_Boots", its weights (foot, toes, shin) and hides the feet inside them.
lift(): raises her in every animation so the soles stand on the floor (lift.npz, made by lift_motion.py).
"""
import os

import bpy
import numpy as np
from mathutils import Vector

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_boots/"
KEYS = "/var/home/ps5/Desktop/testing/art-source/mage_anim/mage_moves.npz"
BODY = "anime girl 3d model"


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def weights(o):
    co = np.array([v.co for v in o.data.vertices])
    shin = step(.045, .150, co[:, 2] - .25 * np.clip(.02 - co[:, 1], 0, .06))      # the collar goes with the leg, the tongue a little less
    toe = step(-.050, -.105, co[:, 1]) * (1 - shin)
    o.vertex_groups.clear()
    for s, side in (("L", co[:, 0] > 0), ("R", co[:, 0] < 0)):
        for n, w in (("shin", shin), ("toe", toe), ("foot", 1 - shin - toe)):
            g = o.vertex_groups.new(name=f"DEF-{n}.{s}")
            for i in np.nonzero((w > .002) & side)[0]:
                g.add([int(i)], float(w[i]), "REPLACE")


def wear():
    rig, body = bpy.data.objects["Mage_Rig"], bpy.data.objects[BODY]
    old = bpy.data.objects.get("Mage_Boots")
    if old:
        me = old.data
        bpy.data.objects.remove(old)
        if not me.users:
            bpy.data.meshes.remove(me)
    for box in (bpy.data.materials, bpy.data.images):
        for x in [x for x in box if x.name.split(".")[0] in ("Mage_Boots", "boots_color", "boots_normal") and not x.users]:
            box.remove(x)
    with bpy.data.libraries.load(HERE + "boots.blend") as (a, b):
        b.objects = ["Mage_Boots"]
    o = b.objects[0]
    for c in body.users_collection:
        c.objects.link(o)
    o.parent = rig
    o.matrix_parent_inverse.identity()
    o.matrix_basis.identity()
    weights(o)
    o.modifiers.new("Armature", "ARMATURE").object = rig
    g = body.vertex_groups.get("in_boots") or body.vertex_groups.new(name="in_boots")
    feet = [v.index for v in body.data.vertices if v.co.z < .108 and abs(v.co.x) < .25]
    g.remove(range(len(body.data.vertices)))
    g.add(feet, 1, "REPLACE")
    m = body.modifiers.get("Hide in boots") or body.modifiers.new("Hide in boots", "MASK")
    m.vertex_group, m.invert_vertex_group = "in_boots", True
    return dict(foot_points_hidden=len(feet), triangles=len(o.data.polygons))


def write(bag, path, i, y):
    c = bag.fcurves.find(path, index=i) or bag.fcurves.new(path, index=i)
    if len(c.keyframe_points) != len(y):
        c.keyframe_points.clear()
        c.keyframe_points.add(len(y))
    c.keyframe_points.foreach_set("co", np.stack([np.arange(1, len(y) + 1), y], 1).astype(np.float32).ravel())
    for p in c.keyframe_points:
        p.interpolation = "LINEAR"
    c.update()


def lift(path=HERE + "lift.npz", robe=HERE + "robe.npz"):
    """Hips from the original movement plus the lift, the staff that stays on the ground, her legs in Death,
    and the robe where the boots push it (robe.npz, made by robe_push.py; robe=None puts back the robe as it was).
    Everything is written whole, so it can be run again safely. Run it after install_moves.py or hold.py."""
    rig, d, k = bpy.data.objects["Mage_Rig"], np.load(path), np.load(KEYS)
    R, done = np.array(rig.data.bones["DEF-hips"].matrix_local.to_3x3()), {}
    who = [str(x) for x in k["names"]]
    j, cloth = who.index("DEF-hips"), [b for b in who if "robe" in b]
    e = np.load(robe) if robe and os.path.exists(robe) else None
    for m in d["moves"]:
        m = str(m)
        bag = bpy.data.actions["Mage_" + m].layers[0].strips[0].channelbags[0]
        loop = m != "Death"

        def turns(q):
            q = q.copy()
            for i in range(1, len(q)):
                q[i] *= -1 if q[i] @ q[i - 1] < 0 else 1
            return np.concatenate([q, q[:1] * (-1 if q[0] @ q[-1] < 0 else 1)]) if loop else q
        L, S = k[m + "_l"][:, j] + d[m][:, None] * R[2], d[m + "_staff_l"]
        if loop:
            L, S = np.concatenate([L, L[:1]]), np.concatenate([S, S[:1]])
        q = turns(d[m + "_staff_q"])
        for i in range(3):
            write(bag, 'pose.bones["DEF-hips"].location', i, L[:, i])
            write(bag, 'pose.bones["Staff"].location', i, S[:, i])
        for i in range(4):
            write(bag, 'pose.bones["Staff"].rotation_quaternion', i, q[:, i])
        at = k[m + "_l"][:, [who.index(b) for b in cloth]] if e is None else e[m][:, [list(e["names"]).index(b) for b in cloth]]
        at = np.concatenate([at, at[:1]]) if loop else at
        spin = k[m + "_q"][:, [who.index(b) for b in cloth]] if e is None or m + "_q" not in e else e[m + "_q"][:, [list(e["names"]).index(b) for b in cloth]]
        for x, b in enumerate(cloth):
            if not loop:
                y = turns(spin[:, x])
                for i in range(4):
                    write(bag, f'pose.bones["{b}"].rotation_quaternion', i, y[:, i])
            for i in range(3):
                write(bag, f'pose.bones["{b}"].location', i, at[:, x, i])
        if not loop:
            for b, x in zip(d["legs"], d["legs_q"]):
                x = turns(x)
                for i in range(4):
                    write(bag, f'pose.bones["{b}"].rotation_quaternion', i, x[:, i])
        done[m] = (len(L), round(float(d[m].min()) * 1000), round(float(d[m].max()) * 1000))
    still = bpy.data.actions.get("Mage_APose")
    if still:
        for i in range(3):
            write(still.layers[0].strips[0].channelbags[0], 'pose.bones["DEF-hips"].location', i, np.array([d["Idle"][0] * R[2][i]]))
        # everything else at rest there too, or she keeps parts of the movement shown before it
        bag, idle = still.layers[0].strips[0].channelbags[0], bpy.data.actions["Mage_Idle"].layers[0].strips[0].channelbags[0]
        have = {c.data_path for c in bag.fcurves}
        for c in list(idle.fcurves):
            if c.data_path not in have:
                rest = float(c.array_index == 0) if c.data_path.endswith("rotation_quaternion") else 0. if c.data_path.endswith("location") else c.keyframe_points[0].co.y
                write(bag, c.data_path, c.array_index, np.array([rest]))
    return done
