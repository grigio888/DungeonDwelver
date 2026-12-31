"""Gives every lock of the mage's hair its own chain of bones and makes them swing. Runs inside Blender.

    g = {}; exec(open(".../hair_motion.py").read(), g); g["add_bones"](); g["bake"]("Mage_Walk_Soft")

add_bones() finds the pointed tips of the hair, and hangs a chain from each one up to where the lock leaves
the head: three bones for long locks, two for the bangs. bake() swings them like soft springs along an action
and saves the result as keyframes, so it plays at any frame. Run bake() again after changing an action.
"""
import heapq
import math
from collections import defaultdict

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

WALK = "/var/home/ps5/Desktop/testing/art-source/mage_anim/soft_walk.py"
CENTRE = np.array((0, .012))
TAG = "DEF-hair_"
LOCKS, SPACING = 20, .030               # at most this many locks, their tips at least this far apart
SOFT = dict(speed=1.30, damping=.15, inertia=1.7, bounce=.85, wind=1.1, sideways=.4, stray=.85, blend=.014, limit=.65, gusts=.75, weight=.0)
# furthest swing of each bone in degrees: away from the head, towards it, sideways
LIMIT = dict(long=(15, 3, 13), ear=(15, 1, 10), back=(8, 4, 11), bang=(8, 1.5, 9))


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def angle(p):
    return math.degrees(math.atan2(p[0], -(p[1] - CENTRE[1])))


def graph(mesh, co):
    near = defaultdict(list)
    for e in mesh.edges:
        a, b = e.vertices
        d = float(np.linalg.norm(co[a] - co[b]))
        near[a].append((b, d))
        near[b].append((a, d))
    return near


def walk_out(near, n, start):
    """Distance along the hair's surface from one point, and the way back to it."""
    dist, back = np.full(n, 9.), np.full(n, -1)
    dist[start] = 0
    heap = [(0., start)]
    while heap:
        d, i = heapq.heappop(heap)
        if d > dist[i]:
            continue
        for j, w in near[i]:
            if d + w < dist[j]:
                dist[j], back[j] = d + w, i
                heapq.heappush(heap, (d + w, j))
    return dist, back


def find_locks(hair):
    """Tips of the visible locks, each with the joints of its chain (root first) and its loose length."""
    from mathutils.bvhtree import BVHTree
    m = hair.data
    co = np.array([v.co for v in m.vertices])
    near = graph(m, co)
    tree = BVHTree.FromPolygons([Vector(c) for c in co], [tuple(p.vertices) for p in m.polygons])
    flat = co[:, :2] - CENTRE
    r = np.linalg.norm(flat, axis=1)
    out = np.column_stack([flat / np.maximum(r, 1e-6)[:, None], np.zeros(len(co))])
    seen = np.array([tree.ray_cast(Vector(c + o * .002), Vector(o), .3)[0] is None for c, o in zip(co, out)])
    crown = int(np.argmax(co[:, 2]))
    down, back = walk_out(near, len(co), crown)
    found = []
    for i in np.nonzero(seen & (co[:, 2] < 1.60) & (r > .07))[0]:
        d = np.linalg.norm(co - co[i], axis=1)
        ring = seen & (d < .022) & (d > 0)
        if ring.sum() < 2:
            continue
        hangs = co[i, 2] <= co[ring][:, 2].min()
        flick = r[i] >= r[ring].max() and r[i] - r[seen & (d < .045)].mean() > .016
        if hangs or flick:
            wide = seen & (d < .04)
            found.append((float(co[wide][:, 2].mean() - co[i, 2]) + (float(r[i] - r[wide].mean()) if flick else 0), int(i)))
    tips = []
    for _, i in sorted(found, reverse=True):
        if all(np.linalg.norm(co[i] - co[j]) > SPACING for j in tips) and len(tips) < LOCKS:
            tips.append(i)
    tips.sort(key=lambda i: angle(co[i]))
    locks = []
    for i in tips:
        a = angle(co[i])
        bang = abs(a) < 52 and co[i, 2] > 1.49
        path, k = [i], i
        root = 1.632 if bang else 1.578
        while co[k, 2] < root and back[k] >= 0:
            k = int(back[k])
            path.append(k)
        run = down[i] - down[path]
        n = 2 if bang else 3
        length = float(run[-1])
        pts = [np.array([np.interp(length * (1 - q / n), run, co[path][:, c]) for c in range(3)]) for q in range(n + 1)]
        locks.append(dict(tip=i, angle=a, bang=bang, length=length, joints=pts, dist=walk_out(near, len(co), i)[0]))
    return co, locks


def add_bones(blend=SOFT["blend"]):
    rig, hair = bpy.data.objects["Mage_Rig"], bpy.data.objects["Mage_Hair"]
    co, locks = find_locks(hair)
    active, mode = bpy.context.view_layer.objects.active, rig.mode
    if active and active.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    e = rig.data.edit_bones
    for b in [b for b in e if b.name.startswith(TAG)]:
        e.remove(b)
    for q, k in enumerate(locks):
        k["bones"], up = [], e["DEF-head"]
        for j in range(len(k["joints"]) - 1):
            b = e.new(f"{TAG}{'bang' if k['bang'] else 'lock'}{q + 1:02d}.{j + 1:02d}")
            b.head, b.tail, b.parent, b.use_connect = k["joints"][j], k["joints"][j + 1], up, False
            b.align_roll(Vector((math.sin(math.radians(k["angle"])), -math.cos(math.radians(k["angle"])), 0)))
            k["bones"].append(b.name)
            up = b
    bpy.ops.object.mode_set(mode="OBJECT")
    for k in locks:
        for b in k["bones"]:
            rig.pose.bones[b].rotation_mode = "QUATERNION"
    if active:
        bpy.context.view_layer.objects.active = active
    if mode != "OBJECT" and active == rig:
        bpy.ops.object.mode_set(mode=mode)

    # a point belongs to the lock whose tip is nearest along the hair, blending into its neighbours
    D = np.stack([k["dist"] for k in locks], 1)
    near = np.exp(-(D - D.min(1, keepdims=True)) / blend)
    near[near < .02] = 0
    near /= near.sum(1, keepdims=True)
    names = ["DEF-head"] + [b for k in locks for b in k["bones"]]
    W, at = np.zeros((len(co), len(names))), 1
    for q, k in enumerate(locks):
        n = len(k["bones"])
        c = (1 - k["dist"] / k["length"]) * n - .5      # 0 at the middle of the first bone, 1 at the second...
        for j in range(-1, n):
            w = np.clip(1 - abs(c - j), 0, 1)
            if j == -1:
                w = np.where(c < -1, 1, w)
            if j == n - 1:
                w = np.where(c > j, 1, w)
            W[:, 0 if j < 0 else at + j] += near[:, q] * w
        at += n
    W[W < np.sort(W, 1)[:, -4][:, None]] = 0
    W /= W.sum(1, keepdims=True)
    hair.vertex_groups.clear()
    for b, c in zip(names, W.T):
        g = hair.vertex_groups.new(name=b)
        for i in np.nonzero(c > .001)[0]:
            g.add([int(i)], float(c[i]), "REPLACE")
    for k in locks:
        print("LOCK", k["bones"][0], "angle", round(k["angle"]), "length mm", round(k["length"] * 1000), "tip", co[k["tip"]].round(3).tolist())
    return dict(locks=len(locks), bones=len(names) - 1, moving_points=int((W[:, 0] < .5).sum()), of=len(co))


def limited(d, rest, out, lim):
    """Keeps a lock within its swing: d, rest and out are directions in the same frame."""
    side = rest.cross(out)
    side = (side if side.length > .3 else rest.cross(Vector((0, 0, 1)))).normalized()       # for locks that flick straight out
    front = side.cross(rest).normalized()               # away from the head, square to the lock
    x, y = math.degrees(math.atan2(d.dot(front), d.dot(rest))), math.degrees(math.atan2(d.dot(side), d.dot(rest)))
    soft = lambda v, m: m * math.tanh(v / m)
    x, y = soft(x, lim[0]) if x > 0 else -soft(-x, lim[1]), soft(y, lim[2])
    return (rest + front * math.tan(math.radians(x)) + side * math.tan(math.radians(y))).normalized()


def bake(action, sub=6, fps=24, **changes):
    s = {**SOFT, **changes}
    g = {}
    exec(open(WALK).read(), g)
    rig, act = bpy.data.objects["Mage_Rig"], bpy.data.actions[action]
    strip = act.layers[0].strips[0]
    bag = (strip.channelbag(rig.animation_data.action_slot) if rig.animation_data.action_slot else None) or strip.channelbags[0]
    fc = [c for c in bag.fcurves if TAG not in c.data_path]
    bones = rig.data.bones
    chain = []
    b = bones["DEF-head"]
    while b:
        chain.insert(0, b)
        b = b.parent
    f0, f1 = int(min(c.keyframe_points[0].co.x for c in fc)), int(max(c.keyframe_points[-1].co.x for c in fc))
    head = [g["forward"](chain, g["local_pose"](fc, f))["DEF-head"] for f in range(f0, f1 + 1)]
    dt, up = 1 / fps / sub, Vector((0, 0, 1))
    keys, most = {}, {}
    rng = np.random.default_rng(3)
    for first in [b for b in bones if b.name.startswith(TAG) and b.parent.name == "DEF-head"]:
        B = [first] + [b for b in first.children_recursive if b.name.startswith(TAG)]
        n, bang = len(B), "bang" in first.name
        a = angle(B[-1].tail_local)
        lim = LIMIT["bang" if bang else "back" if abs(a) > 125 else "ear" if 80 < abs(a) < 118 else "long"]
        lim = (lim[0], lim[1], lim[2] * s["limit"])
        # every lock has its own pace: short ones are quicker, and no two are quite alike
        length = sum(b.length for b in B)
        pace = s["speed"] * math.sqrt(.14 / length) * (1 + s["stray"] * rng.uniform(-.12, .12))
        own = s["stray"] * rng.uniform(-.5, .5)
        out0 = Vector((math.sin(math.radians(a)), -math.cos(math.radians(a)), 0))
        steps = [(b.parent.matrix_local.inverted() @ b.matrix_local) for b in B]
        off, vel, old, oldv, res = [Vector() for _ in B], [Vector() for _ in B], [None] * n, [Vector() for _ in B], [[] for _ in B]      # off: how far the tip is from where the head carries it
        for i, M in enumerate(head):
            prev = head[max(i - 1, 0)]
            for j in range(sub):
                t = (j + 1) / sub
                H = Matrix.LocRotScale(prev.translation.lerp(M.translation, t), prev.to_quaternion().slerp(M.to_quaternion(), t), None)
                turn = H.to_3x3() @ bones["DEF-head"].matrix_local.to_3x3().inverted()
                out, P = turn @ out0, H
                for k in range(n):
                    base = P @ steps[k]
                    rest, length = (base.to_3x3() @ Vector((0, 1, 0))).normalized(), B[k].length
                    goal = base.translation + rest * length
                    if old[k] is None:
                        old[k] = goal.copy()
                    gv = (goal - old[k]) / dt
                    ga = (gv - oldv[k]) / dt
                    old[k], oldv[k] = goal.copy(), gv
                    w = 2 * math.pi * pace * (1.18, 1., .88)[k]
                    x = off[k]
                    time = (i + t) / fps
                    acc = -x * w * w - vel[k] * 2 * s["damping"] * (1.3, 1., .85)[k] * w - ga * s["inertia"] * ((.75 if bang else 1) if k == 0 else .55)
                    acc += out * (-ga.dot(up)) * s["bounce"] * ((.4 if bang else 1) if k == 0 else 0)
                    walking = .2 + .8 * min(1, max(0, (i + f0 - 20) / 24))
                    beat = 2 * math.pi * time * s["gusts"]       # breaths of air per second: a whole number per loop
                    gust = .55 * math.sin(beat - math.radians(a) - k * .6 + own) + .35 * math.sin(2 * beat + 2 * math.radians(a) - k * .9 + 3 * own)
                    acc += (Vector((0, 1, .15)) * (.8 + gust) + rest.cross(out) * gust * s["sideways"]) * s["wind"] * walking * (1 + .35 * k)
                    acc += (turn @ up - up) * 9.81 * s["weight"]       # hangs down when the head is tipped over
                    vel[k] += acc * dt
                    x = x + vel[k] * dt
                    want = (goal + x - base.translation).normalized()
                    d = limited(want, rest, out, lim)
                    x2 = base.translation + d * length - goal
                    if (x2 - x).length > .002:
                        vel[k] *= .9
                    off[k] = x2
                    R = rest.rotation_difference(d).to_matrix()
                    P = Matrix.Translation(base.translation) @ (R @ base.to_3x3()).to_4x4()
                    if j == sub - 1:
                        res[k].append((base.to_3x3().inverted() @ P.to_3x3()).to_quaternion())
        for k in range(n):
            keys[B[k].name] = res[k]
            q = res[k][len(res[k]) // 2:]
            most[B[k].name[9:]] = (round(min(math.degrees(v.angle) for v in q), 1), round(max(math.degrees(v.angle) for v in q), 1))
    for c in [c for c in bag.fcurves if TAG in c.data_path]:
        bag.fcurves.remove(c)
    frames = np.arange(f0, f1 + 1)
    for b, q in keys.items():
        for i in range(1, len(q)):
            if q[i].dot(q[i - 1]) < 0:
                q[i].negate()
        for ch in range(4):
            c = bag.fcurves.new(f'pose.bones["{b}"].rotation_quaternion', index=ch)
            c.keyframe_points.add(len(frames))
            c.keyframe_points.foreach_set("co", np.stack([frames, [v[ch] for v in q]], 1).astype(np.float32).ravel())
            for p in c.keyframe_points:
                p.interpolation = "LINEAR"
            c.update()
    return most
