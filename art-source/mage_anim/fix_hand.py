"""Refits the finger bones and their skin to the fingers of the mage's hand. Runs inside Blender.

    g = {}; exec(open(".../fix_hand.py").read(), g); g["repair"]("R")

The automatic rig had the little finger hanging on one bone and the index tip on none, so the hand could not close.
Points are for the right hand in the rest pose, x mirrored (positive = away from the body).
"""
import bpy
import numpy as np
from mathutils import Vector

BODY = "anime girl 3d model"
FINGERS = dict(                                        # knuckle, tip (just inside the palm side of the finger)
    index=((.615, .001, 1.338), (.708, -.009, 1.342)), middle=((.617, .023, 1.337), (.715, .0235, 1.338)),
    ring=((.615, .046, 1.334), (.705, .055, 1.330)), pinky=((.605, .061, 1.329), (.673, .085, 1.323)))
THUMB = ((.560, .002, 1.322), (.590, -.013, 1.314), (.614, -.026, 1.307), (.640, -.040, 1.299))
SPLIT = (0, .44, .74, 1)


def chain(name):
    if name == "thumb":
        return [np.array(p) for p in THUMB]
    a, b = (np.array(p) for p in FINGERS[name])
    return [a + (b - a) * t for t in SPLIT]


def ramp(x, half):
    t = np.clip((x + half) / (2 * half), 0, 1)
    return t * t * (3 - 2 * t)


def skin(o, rig, side):
    sg = -1 if side == "R" else 1
    M = np.array(rig.matrix_world.inverted() @ o.matrix_world)
    V = (np.array([v.co for v in o.data.vertices]) @ M[:3, :3].T + M[:3, 3]) * (sg, 1, 1)
    gi = {g.index: g.name for g in o.vertex_groups}
    hand = f"DEF-hand.{side}"
    names = [f"DEF-f_{f}.0{i}.{side}" for f in FINGERS for i in (1, 2, 3)] + [f"DEF-thumb.0{i}.{side}" for i in (1, 2, 3)]
    th, all_ = np.zeros(len(V)), np.zeros(len(V))
    for i, v in enumerate(o.data.vertices):
        for g in v.groups:
            n = gi[g.group]
            if n in names or n == hand:
                all_[i] += g.weight
                th[i] += g.weight * ("thumb" in n)
    use = np.nonzero((all_ > .5) & (V[:, 0] > .555))[0]
    # which finger: separate pieces beyond the webs, side by side blend before them
    nb = {i: set() for i in use}
    for e in o.data.edges:
        a, b = e.vertices
        if a in nb and b in nb:
            nb[a].add(b), nb[b].add(a)
    lines = {f: chain(f) for f in FINGERS}
    order = list(FINGERS)
    who = {}
    left = {i for i in use if V[i, 0] > .640 and th[i] < .5}
    while left:
        st = [left.pop()]
        c = [st[0]]
        while st:
            for j in nb[st.pop()]:
                if j in left:
                    left.remove(j), st.append(j), c.append(j)
        m = V[c].mean(0)
        f = min(order, key=lambda f: abs(m[1] - np.interp(m[0], [lines[f][0][0], lines[f][3][0]], [lines[f][0][1], lines[f][3][1]])))
        who.update({i: f for i in c})
    out = {}
    for i in use:
        w = {}
        x, y, _ = V[i]
        t = min(1, th[i] / all_[i])
        if t > .02:
            c = chain("thumb")
            d = (c[3] - c[0]) / np.linalg.norm(c[3] - c[0])
            s = (V[i] - c[0]) @ d
            k1, k2 = (ramp(s - (c[j] - c[0]) @ d, .006) for j in (1, 2))
            for j, v in enumerate((1 - k1, k1 * (1 - k2), k1 * k2)):
                w[f"DEF-thumb.0{j + 1}.{side}"] = t * v
        if i in who:
            share = {who[i]: 1}
        else:
            c = [np.interp(x, [lines[f][0][0] - .03, lines[f][3][0]], [lines[f][0][1] - .03 * (lines[f][3][1] - lines[f][0][1]) / (lines[f][3][0] - lines[f][0][0]), lines[f][3][1]]) for f in order]
            k = int(np.clip(np.searchsorted(c, y) - 1, 0, 2))
            u = float(np.clip((y - c[k]) / (c[k + 1] - c[k]), 0, 1))
            u = float(np.clip((u - .5) * 1.5 + .5, 0, 1))
            share = {order[k]: 1 - u, order[k + 1]: u}
        for f, h in share.items():
            c = lines[f]
            L = np.linalg.norm(c[3] - c[0])
            s = (V[i] - c[0]) @ (c[3] - c[0]) / L
            k0, k1, k2 = ramp(s - .002, .010), ramp(s - SPLIT[1] * L, .0055), ramp(s - SPLIT[2] * L, .005)
            for n, v in ((hand, 1 - k0), (f"DEF-f_{f}.01.{side}", k0 * (1 - k1)), (f"DEF-f_{f}.02.{side}", k0 * k1 * (1 - k2)), (f"DEF-f_{f}.03.{side}", k0 * k1 * k2)):
                w[n] = w.get(n, 0) + (1 - t) * h * v
        out[int(i)] = {n: v * all_[i] for n, v in sorted(w.items(), key=lambda q: -q[1])[:4] if v > .004}
    for n in names + [hand]:
        if n not in o.vertex_groups:
            o.vertex_groups.new(name=n)
    G = {n: o.vertex_groups[n] for n in names + [hand]}
    for i, w in out.items():
        for n in G:
            G[n].remove([i])
        s = sum(w.values())
        for n, v in w.items():
            G[n].add([i], v / s * all_[i], "REPLACE")
    return len(out)


def bones(rig, side):
    sg = -1 if side == "R" else 1
    active, mode = bpy.context.view_layer.objects.active, rig.mode
    if active and active.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    e = rig.data.edit_bones
    for f in [*FINGERS, "thumb"]:
        c = [Vector((sg * p[0], p[1], p[2])) for p in chain(f)]
        for i in range(3):
            b = e[f"DEF-{'thumb' if f == 'thumb' else 'f_' + f}.0{i + 1}.{side}"]
            z, y = b.z_axis.copy(), (b.tail - b.head).normalized()
            b.use_connect = False
            b.head, b.tail = c[i], c[i + 1]
            b.align_roll(y.rotation_difference((c[i + 1] - c[i]).normalized()) @ z)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = active
    if mode != "OBJECT" and active == rig:
        bpy.ops.object.mode_set(mode=mode)


def repair(side="R"):
    o, rig = bpy.data.objects[BODY], bpy.data.objects["Mage_Rig"]
    n = skin(o, rig, side)
    bones(rig, side)
    return dict(side=side, points=n)


def once(side="R"):
    """Repairs the hand only if that has not been done yet."""
    b = bpy.data.objects["Mage_Rig"].data.bones[f"DEF-f_pinky.01.{side}"]
    return repair(side) if abs(abs(b.head_local.x) - FINGERS["pinky"][0][0]) > .002 else "already repaired"
