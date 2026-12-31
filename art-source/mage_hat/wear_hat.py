"""Puts the hat on the mage. Runs inside Blender on any mage file.

    g = {}; exec(open(".../wear_hat.py").read(), g); g["wear"](); g["animate"]()

wear():    adds "Mage_Hat", its bones and weights, and a shape key that tucks the hair under the hat.
animate(): writes the hat's movement (hat_keys.npz, made by hat_motion.py) into every animation.
Bones: DEF-hat moves the whole hat, DEF-hat_tip.01-04 the drooping tip, DEF-hat_brim_* the brim.
The property "Hat" on the bone DEF-head says whether the hair is tucked in (1) or loose (0).
"""
import heapq
import math
from collections import defaultdict

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_hat/"
SIZE, PLACE, TILT = .68, (0, 0, 1.467), -5             # the same as in build_hat.py
M = Matrix.Translation(PLACE) @ Matrix.Rotation(math.radians(TILT), 4, "X") @ Matrix.Scale(SIZE, 4)
LINE = [(0, .020, 1.700), (.004, .070, 1.780), (.022, .128, 1.862), (.090, .222, 1.800), (.189, .306, 1.708)]      # middle of the crown out to the tip
TIPS = [f"DEF-hat_tip.{i:02d}" for i in (1, 2, 3, 4)]
BRIM = [("DEF-hat_brim_front", 0), ("DEF-hat_brim_front.L", 60), ("DEF-hat_brim_back.L", 120), ("DEF-hat_brim_back", 180), ("DEF-hat_brim_back.R", 240), ("DEF-hat_brim_front.R", 300)]
EDGE, RIM = .25, .49                                   # where the brim starts and ends, in the units of the imported hat
NAMES = ["DEF-hat"] + TIPS + [b for b, _ in BRIM]
ROOM = .008                                            # the hair stays this far inside the hat


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def way(a):
    return Vector((math.sin(math.radians(a)), -math.cos(math.radians(a)), 0))


def bones(rig, hat):
    active, mode = bpy.context.view_layer.objects.active, rig.mode
    if active and active.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    hidden = rig.hide_get()
    rig.hide_set(False)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    e = rig.data.edit_bones
    for b in [b for b in e if b.name.startswith("DEF-hat")]:
        e.remove(b)
    up = (M.to_3x3() @ Vector((0, 0, 1))).normalized()

    def new(n, h, t, parent, z):
        b = e.new(n)
        b.head, b.tail, b.parent, b.use_connect = h, t, e[parent], False
        b.align_roll(z)
    c = M @ Vector((0, 0, .26))
    new("DEF-hat", c, c + up * .10, "DEF-head", Vector((0, -1, 0)))
    L = [Vector(p) for p in LINE]
    for i, n in enumerate(TIPS):
        new(n, L[i], L[i + 1], "DEF-hat" if i == 0 else TIPS[i - 1], Vector((0, 1, .3)) if i < 2 else up)
    co = np.array([v.co for v in hat.data.vertices])
    lo = (np.array(M.inverted()) @ np.c_[co, np.ones(len(co))].T).T[:, :3]
    ang, r = np.degrees(np.arctan2(lo[:, 0], -lo[:, 1])), np.hypot(lo[:, 0], lo[:, 1])
    for n, a in BRIM:
        near = (abs((ang - a + 180) % 360 - 180) < 14) & (lo[:, 2] < .33)
        z = [float(np.average(lo[:, 2], weights=np.exp(-((r - q) / .03) ** 2) * near)) for q in (EDGE + .02, RIM)]
        new(n, M @ (way(a) * EDGE + Vector((0, 0, z[0]))), M @ (way(a) * RIM + Vector((0, 0, z[1]))), "DEF-hat", up)
    bpy.ops.object.mode_set(mode="OBJECT")
    for n in NAMES:
        rig.pose.bones[n].rotation_mode = "QUATERNION"
    rig.hide_set(hidden)
    if active:
        bpy.context.view_layer.objects.active = active
    if mode != "OBJECT" and active == rig:
        bpy.ops.object.mode_set(mode=mode)


def from_tip(m, co):
    """Distance of every point from the end of the tip, along the cloth."""
    near = defaultdict(list)
    for e in m.edges:
        a, b = e.vertices
        d = float(np.linalg.norm(co[a] - co[b]))
        near[a].append((b, d)), near[b].append((a, d))
    s = int(np.argmin(np.linalg.norm(co - np.array(LINE[-1]), axis=1)))
    D = np.full(len(co), 9.)
    D[s], h = 0, [(0., s)]
    while h:
        d, i = heapq.heappop(h)
        if d > D[i]:
            continue
        for j, w in near[i]:
            if d + w < D[j]:
                D[j] = d + w
                heapq.heappush(h, (d + w, j))
    # the lining goes with the cloth right outside it
    return np.array([min(D[i], (D + np.where(q < .03, q, 9)).min()) for i, q in enumerate(np.linalg.norm(co[:, None] - co[None], axis=2))])


def weights(rig, hat):
    m = hat.data
    co = np.array([v.co for v in m.vertices])
    lo = (np.array(M.inverted()) @ np.c_[co, np.ones(len(co))].T).T[:, :3]
    D, P = from_tip(m, co), np.array(LINE)
    W = np.zeros((len(co), len(NAMES)))
    # crown and tip: where along the middle line is this point? 0 = middle of the first bone, 1 = of the second...
    best, at = np.full(len(co), 9.), np.zeros(len(co))
    for k in range(4):
        d = P[k + 1] - P[k]
        t = np.clip(((co - P[k]) @ d) / (d @ d), -.6 if k == 0 else 0, 1)
        q = np.linalg.norm(co - P[k] - t[:, None] * d, axis=1)
        q = np.where((D < .20) & (k < 2) | (D > .24) & (k == 3), 9, q)
        at, best = np.where(q < best, k + t - .5, at), np.minimum(q, best)
    for k in range(-1, 4):
        w = np.clip(1 - abs(at - k), 0, 1)
        if k == -1:
            w = np.where(at < -1, 1, w)
        if k == 3:
            w = np.where(at > 3, 1, w)
        W[:, k + 1] = w
    # brim
    r, ang = np.hypot(lo[:, 0], lo[:, 1]), np.degrees(np.arctan2(lo[:, 0], -lo[:, 1])) % 360
    brim = (lo[:, 2] < .33) & (r > EDGE - .02) & (D > .24)
    low = brim | (lo[:, 2] < .33)
    W[low] = 0
    W[low, 0] = 1
    k = step(EDGE - .01, EDGE + .17, r) * brim
    W[:, 0] *= 1 - k
    for i, (_, a) in enumerate(BRIM):
        t = np.clip(1 - abs((ang - a + 180) % 360 - 180) / 60, 0, 1)
        W[:, 5 + i] = k * t * t * (3 - 2 * t)
    W /= W.sum(1, keepdims=True)
    hat.vertex_groups.clear()
    for n, w in zip(NAMES, W.T):
        g = hat.vertex_groups.new(name=n)
        for i in np.nonzero(w > .002)[0]:
            g.add([int(i)], float(w[i]), "REPLACE")
    return {n[8:]: round(float(w.sum())) for n, w in zip(NAMES, W.T)}


def tuck(rig, hair, hat):
    """Shape key "Under_Hat": hair that would stick through the hat is drawn in, the rest stays."""
    if not hair.data.shape_keys:
        hair.shape_key_add(name="Basis", from_mix=False)
    old = hair.data.shape_keys.key_blocks.get("Under_Hat")
    if old:
        hair.shape_key_remove(old)
    key = hair.shape_key_add(name="Under_Hat", from_mix=False)
    t = BVHTree.FromPolygons([v.co.copy() for v in hat.data.vertices], [tuple(p.vertices) for p in hat.data.polygons])
    c, n = Vector((0, -.005, 1.555)), 0
    base = hair.data.shape_keys.key_blocks["Basis"].data
    for i in range(len(base)):
        d = base[i].co - c
        L = d.length
        d.normalize()
        p, _, _, q = t.ray_cast(c, d, 1)
        if p is not None and L > q - ROOM:
            key.data[i].co = c + d * (q - ROOM)
            n += 1
    head = rig.pose.bones["DEF-head"]
    head["Hat"] = 1.
    head.id_properties_ui("Hat").update(min=0., max=1., description="1: hair tucked under the hat, 0: hair loose")
    key.driver_remove("value")
    f = key.driver_add("value")
    v = f.driver.variables.new()
    v.name = "hat"
    v.targets[0].id, v.targets[0].data_path = rig, 'pose.bones["DEF-head"]["Hat"]'
    f.driver.expression = "hat"
    return n


def wear():
    rig, hair = bpy.data.objects["Mage_Rig"], bpy.data.objects["Mage_Hair"]
    old = bpy.data.objects.get("Mage_Hat")
    if old:
        me = old.data
        bpy.data.objects.remove(old)
        if not me.users:
            bpy.data.meshes.remove(me)
    for box in (bpy.data.materials, bpy.data.images):
        for x in [x for x in box if x.name.split(".")[0] in ("Mage_Hat", "hat_color", "hat_normal") and not x.users]:
            box.remove(x)
    with bpy.data.libraries.load(HERE + "hat.blend") as (a, b):
        b.objects = ["Mage_Hat"]
    hat = b.objects[0]
    for c in hair.users_collection:
        c.objects.link(hat)
    hat.parent = rig
    hat.matrix_parent_inverse.identity()
    hat.matrix_basis.identity()
    bones(rig, hat)
    w = weights(rig, hat)
    a = hat.modifiers.new("Armature", "ARMATURE")
    a.object = rig
    return dict(weights=w, hair_points_tucked=tuck(rig, hair, hat), bones=len(rig.data.bones))


def animate(path=HERE + "hat_keys.npz"):
    d, done = np.load(path), {}
    for m in d["moves"]:
        a, loop = bpy.data.actions["Mage_" + str(m)], str(m) != "Death"
        bag = a.layers[0].strips[0].channelbags[0]
        for c in [c for c in bag.fcurves if '"DEF-hat' in c.data_path or c.data_path.endswith('["Hat"]')]:
            bag.fcurves.remove(c)
        Q, L, K = d[f"{m}_q"].copy(), d[f"{m}_l"], d[f"{m}_on"]
        for i in range(1, len(Q)):
            Q[i] *= np.where((Q[i] * Q[i - 1]).sum(-1, keepdims=True) < 0, -1, 1)
        if loop:                                       # the last key is the first one again
            Q = np.concatenate([Q, Q[:1] * np.where((Q[:1] * Q[-1:]).sum(-1, keepdims=True) < 0, -1, 1)])
            L, K = np.concatenate([L, L[:1]]), np.concatenate([K, K[:1]])

        def curve(path, i, y):
            y = np.asarray(y, np.float32)
            y = y[:1] if np.ptp(y) < 1e-7 else y
            c = bag.fcurves.new(path, index=i)
            c.keyframe_points.add(len(y))
            c.keyframe_points.foreach_set("co", np.stack([np.arange(1, len(y) + 1), y], 1).astype(np.float32).ravel())
            for p in c.keyframe_points:
                p.interpolation = "LINEAR"
            if loop:
                c.modifiers.new("CYCLES")
            c.update()
        for j, n in enumerate(d["names"]):
            for i in range(4):
                curve(f'pose.bones["{n}"].rotation_quaternion', i, Q[:, j, i])
        for i in range(3):
            curve('pose.bones["DEF-hat"].location', i, L[:, i])
        curve('pose.bones["DEF-head"]["Hat"]', 0, K)
        done[str(m)] = len(Q)
    still = bpy.data.actions.get("Mage_APose")         # no movement there, but the hat belongs on her head
    if still:
        bag = still.layers[0].strips[0].channelbags[0]
        for c in [c for c in bag.fcurves if '"DEF-hat' in c.data_path or c.data_path.endswith('["Hat"]')]:
            bag.fcurves.remove(c)
        for path, values in [(f'pose.bones["{n}"].rotation_quaternion', (1, 0, 0, 0)) for n in d["names"]] + [('pose.bones["DEF-hat"].location', (0, 0, 0)), ('pose.bones["DEF-head"]["Hat"]', (1,))]:
            for i, v in enumerate(values):
                bag.fcurves.new(path, index=i).keyframe_points.insert(1, v)
    return done
