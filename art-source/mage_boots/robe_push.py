"""Lets the boots push the robe and the cape outwards, by moving the robe's bones a little. Background Blender on a copy
of the mage (v22 or newer):   blender -b --factory-startup mage.blend --python robe_push.py -- robe.npz

For every frame: boot points that stick out of the cloth (or nearly) ask the cloth in front of them to move out; the
smallest bone movement that does it is found, then eased over the frames around it. Only bone locations change.
"""
import bpy, sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_boots/"
OUT = sys.argv[sys.argv.index("--") + 1]
ROOM = dict(Cloth_Skirt=.010, Cloth_Cape=.018)      # space kept between boot and cloth
REACH = .085                                        # a boot point further out than this is simply outside the robe
g = {}
exec(open(HERE + "wear_boots.py").read(), g)
g["wear"](), g["lift"](robe=None)
rig, sc = bpy.data.objects["Mage_Rig"], bpy.context.scene
B, P = rig.data.bones, rig.pose.bones
REST = {b.name: np.array(b.matrix_local.inverted()) for b in B}
robe = [b.name for b in B if "robe" in b.name]


def skin(o):
    names = [v.name for v in o.vertex_groups]
    ok = [i for i, n in enumerate(names) if n in REST]
    W = np.zeros((len(o.data.vertices), len(names)))
    for i, v in enumerate(o.data.vertices):
        for q in v.groups:
            W[i, q.group] = q.weight
    W = W[:, ok] / np.maximum(W[:, ok].sum(1, keepdims=True), 1e-9)
    return np.array([[*v.co, 1] for v in o.data.vertices]), W, [names[i] for i in ok]


def pose(s):
    X, W, N = s
    M = np.array([np.array(P[n].matrix) @ REST[n] for n in N])
    return np.einsum("ij,jkl,il->ik", W, M, X)[:, :3]


boots = skin(bpy.data.objects["Mage_Boots"])
SHELL = [tuple(p.vertices) for p in bpy.data.objects["Mage_Boots"].data.polygons]
cages = {}
for n in ROOM:
    o = bpy.data.objects[n]
    s = skin(o)
    C = s[0][:, :3]
    F = []
    for p in o.data.polygons:                         # every face turned outwards
        c, m = np.array(p.center), np.array(p.normal)
        way = np.array([c[0], c[1] - .03, 0]) if n == "Cloth_Skirt" else np.array([c[0] * .5, 1, 0])
        v = list(p.vertices)
        v = v if m @ way > 0 else v[::-1]
        F += [(v[0], v[i], v[i + 1]) for i in range(1, len(v) - 1)]
    count = {}
    for p in o.data.polygons:
        for e in p.edge_keys:
            count[e] = count.get(e, 0) + 1
    rim = {v for e, k in count.items() if k == 1 for v in e}
    J = [i for i, b in enumerate(s[2]) if b in robe]
    cages[n] = dict(s=s, F=F, rim=rim, J=J, to=[robe.index(s[2][i]) for i in J], W=s[1][:, J])


def asks(name, V, BV):
    """Boot points that need the cloth to move: weights of the cloth in front of them, its direction, how far."""
    c = cages[name]
    T = BVHTree.FromPolygons([Vector(v) for v in V], c["F"])
    S = BVHTree.FromPolygons([Vector(v) for v in BV], SHELL)
    rows, ways, far = [], [], []
    for p in BV:
        q, n, i, d = T.find_nearest(Vector(p), REACH)
        if q is None:
            continue
        s = (Vector(p) - q).dot(n)
        if s < -ROOM[name] or d > abs(s) + .004:      # well inside, or past the edge of the cloth
            continue
        if s > .003:                                  # only cloth that really runs through the boot, not another fold of it
            h = S.find_nearest(q)
            if (q - h[0]).dot(h[1]) > 0:
                continue
        t = c["F"][i]
        a, b, e = (V[k] for k in t)
        M = np.array([a - e, b - e]).T
        w = np.linalg.lstsq(M, np.array(q) - e, rcond=None)[0]
        w = np.array([w[0], w[1], 1 - w.sum()])
        if any(w[(k + 1) % 3] + w[(k + 2) % 3] > .97 and t[(k + 1) % 3] in c["rim"] and t[(k + 2) % 3] in c["rim"] for k in range(3)):
            continue                                  # on the hem itself
        rows.append(w @ c["W"][list(t)]), ways.append(np.array(n)), far.append(min(s, .05) + ROOM[name])
    return np.array(rows), np.array(ways), np.array(far)


def solve(V, BV, move, calm):
    """One round of extra bone movement for one frame."""
    k = len(robe)
    A, y = [], []
    for n in cages:
        c = cages[n]
        X = V[n] + c["W"] @ move[c["to"]]
        w, d, f = asks(n, X, BV)
        if not len(f):
            continue
        R = np.zeros((len(f), k * 3))
        for a, b in enumerate(c["to"]):
            for x in range(3):
                R[:, b * 3 + x] = w[:, a] * d[:, x]
        A.append(R), y.append(f)
    if not A:
        return np.zeros((k, 3)), 0.
    A, y = np.concatenate(A), np.concatenate(y)
    return np.linalg.solve(A.T @ A + np.eye(k * 3) * calm, A.T @ y).reshape(k, 3), float(y.max())


def settle(a, n, start=55, end=68, like=(61, 68)):
    """The simulated cloth trembled while she lay still. Lets it come to rest, in the shape it has just after the fall."""
    bag, Q = a.layers[0].strips[0].channelbags[0], np.zeros((n, len(robe), 4))
    t = np.clip((np.arange(1, n + 1) - start) / (end - start), 0, 1)
    t = (t * t * (3 - 2 * t))[:, None]
    for j, b in enumerate(robe):
        for path, k in (("rotation_quaternion", 4), ("location", 3)):
            c = [bag.fcurves.find(f'pose.bones["{b}"].{path}', index=i) for i in range(k)]
            y = np.array([[p.co.y for p in x.keyframe_points] for x in c]).T
            for i in range(1, n) if k == 4 else ():
                y[i] *= -1 if y[i] @ y[i - 1] < 0 else 1
            rest = y[like[0] - 1:like[1]].mean(0)
            y = y * (1 - t) + rest * t
            if k == 4:
                y /= np.linalg.norm(y, axis=1, keepdims=True)
                Q[:, j] = y
            for i in range(k):
                g["write"](bag, f'pose.bones["{b}"].{path}', i, y[:, i])
    return Q


out = {"names": np.array(robe)}
ONLY = sys.argv[-1].split(",") if len(sys.argv) > sys.argv.index("--") + 2 else None
for m in ONLY or ("Idle", "Walk", "Jog", "Attack", "Spell", "Hurt", "Death"):
    a = bpy.data.actions["Mage_" + m]
    rig.animation_data.action, rig.animation_data.action_slot = a, a.slots[0]
    loop = m != "Death"
    n = int(a.frame_end) - loop
    if not loop:
        out[m + "_q"] = settle(a, n)
    V, BV, W = [], [], []
    for f in range(1, n + 1):
        sc.frame_set(f)
        V.append({k: pose(c["s"]) for k, c in cages.items()}), BV.append(pose(boots)), W.append({b: P[b].matrix.copy() for b in robe + ["DEF-hips", "DEF-spine.003"]})
    calm = .25 if loop else .8
    move, first = np.zeros((n, len(robe), 3)), None
    for r in range(9):
        got = [solve(V[i], BV[i], move[i], calm) for i in range(n)]
        first = [x[1] for x in got] if first is None else first
        step = np.array([x[0] for x in got]) * 1.15
        s = max(1.8 - .3 * r, 0)                      # eased over the neighbours at first, exact at the end
        if s > .2:
            k = np.arange(-6, 7)
            w = np.exp(-.5 * (k / s) ** 2)
            pad = np.pad(step, ((6, 6), (0, 0), (0, 0)), mode="wrap" if loop else "edge")
            step = np.stack([np.tensordot(w / w.sum(), pad[i:i + 13], 1) for i in range(n)])
        move += step
        far = np.linalg.norm(move, axis=2, keepdims=True)
        move *= np.minimum(1, .10 / np.maximum(far, 1e-9))
    k = np.array([.25, .5, .25])
    pad = np.pad(move, ((1, 1), (0, 0), (0, 0)), mode="wrap" if loop else "edge")
    move = np.stack([np.tensordot(k, pad[i:i + 3], 1) for i in range(n)])
    if not loop:                                      # the crumpled cloth must not flicker: slower changes, and still when she is
        k = np.arange(-8, 9)
        w = np.exp(-.5 * (k / 1.4) ** 2)
        speed = [0] + [float(np.abs(np.linalg.norm(V[i][q] - V[i - 1][q], axis=1)).max()) for i in range(1, n) for q in ["Cloth_Cape"]]
        print("SPEED mm", [round(x * 1000, 1) for x in speed[50::4]])
        still = next((i for i in range(60, n) if max(speed[i:]) < .006), 72)
        move[still:] = np.median(move[still:], axis=0)
        pad = np.pad(move, ((8, 8), (0, 0), (0, 0)), mode="edge")
        move = np.stack([np.tensordot(w / w.sum(), pad[i:i + 17], 1) for i in range(n)])
        print("STILL from frame", still + 1)
    left = [solve(V[i], BV[i], move[i], .25)[1] for i in range(n)]
    L = np.zeros((n, len(robe), 3))
    for i in range(n):
        new = {b: W[i][b].copy() for b in W[i]}
        for j, b in enumerate(robe):
            new[b].translation += Vector(move[i, j])
        for j, b in enumerate(robe):
            p = B[b].parent.name
            L[i, j] = ((new[p] @ B[p].matrix_local.inverted() @ B[b].matrix_local).inverted() @ new[b]).translation
    out[m] = L
    z = max(1, n // 16)
    print("PUSH", m, "asked mm", (np.array(first)[::z] * 1000).round().astype(int).tolist(), "left", (np.array(left)[::z] * 1000).round().astype(int).tolist(), "bones move at most mm", round(float(np.linalg.norm(move, axis=2).max()) * 1000),
          "per frame", (np.linalg.norm(np.diff(move, axis=0), axis=2).max(1)[::max(1, n // 32)] * 1000).round().astype(int).tolist(), "cloth itself", [round(float(np.linalg.norm(V[i]["Cloth_Cape"] - V[i - 1]["Cloth_Cape"], axis=1).max()) * 1000) for i in range(1, n, max(1, n // 32))])
np.savez_compressed(OUT, **out)
