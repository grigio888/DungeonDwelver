"""Closes the mage's right hand around the staff. Background Blender on a mage file.

    blender -b --factory-startup mage.blend --python solve_grip.py
Works in the rest pose (arm out to her right, palm down, thumb to the front), with the repaired hand (fix_hand.py).
First the four fingers and the staff, then the thumb. Writes grip.json: the turn of every finger bone, and where the
staff's axis lies in the resting hand (point, direction).
"""
import json, math
import bpy
import numpy as np
from mathutils import Matrix

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_staff/"
R = .0153
rig, o = bpy.data.objects["Mage_Rig"], bpy.data.objects["anime girl 3d model"]
h = {}
exec(open("/var/home/ps5/Desktop/testing/art-source/mage_anim/fix_hand.py").read(), h)
if abs(rig.data.bones["DEF-f_pinky.01.R"].head_local.x + .605) > .002:
    print("repaired first", h["repair"]("R"))
B = rig.data.bones
FING = ["index", "middle", "ring", "pinky"]
names = ["DEF-hand.R"] + [f"DEF-f_{f}.0{i}.R" for f in FING for i in (1, 2, 3)] + [f"DEF-thumb.0{i}.R" for i in (1, 2, 3)]
to = np.array(rig.matrix_world.inverted() @ o.matrix_world)
V = np.array([v.co for v in o.data.vertices]) @ to[:3, :3].T + to[:3, 3]
gi = {g.index: g.name for g in o.vertex_groups}
W = np.zeros((len(V), len(names)))
for i, v in enumerate(o.data.vertices):
    for g in v.groups:
        if gi[g.group] in names:
            W[i, names.index(gi[g.group])] = g.weight
use = np.nonzero(W.sum(1) > .5)[0]
V, W = V[use], W[use] / W[use].sum(1, keepdims=True)
rest = [np.array(B[n].matrix_local) for n in names]
head = np.array([m[:3, 3] for m in rest])
tail = np.array([B[n].tail_local for n in names])
par = [-1] + [0 if i % 3 == 0 else i for i in range(12)] + [0, 13, 14]
unit = lambda v: v / np.linalg.norm(v)


def turn(axis, a):
    x, y, z = unit(axis)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s], [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s], [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]])


bend = [None] * 16                                 # hinge of every finger bone: closes towards the palm
for i in range(1, 13):
    bend[i] = unit(np.cross([0, 0, 1.], tail[i] - head[i]))
td = [unit(tail[i] - head[i]) for i in (13, 14, 15)]
for i in (14, 15):
    k = np.array([.49, 0, -.87])
    bend[i] = unit(k - td[i - 13] * (k @ td[i - 13]))


def pose(f, t):
    """f: per finger 3 bends + sideways lean; t: thumb root turn (3) + 2 bends."""
    r, at = [np.eye(3)], [head[0]]
    for i in range(1, 16):
        if i < 13:
            a, j = divmod(i - 1, 3)
            q = turn(bend[i], f[4 * a + j])
            if j == 0:                             # lean sideways around the axis square to the bent bone
                d = q @ unit(tail[i] - head[i])
                q = turn(np.cross(d, [0, 1., 0]), f[4 * a + 3]) @ q
        elif i == 13:
            k = np.linalg.norm(t[:3])
            q = turn(t[:3], k) if k > 1e-6 else np.eye(3)
        else:
            q = turn(bend[i], t[3 + i - 14])
        k = par[i]
        r.append(r[k] @ q)
        at.append(at[k] + r[k] @ (head[i] - head[k]))
    return np.array(r), np.array(at)


def skin(r, at, k):
    X = np.einsum("bij,bvj->bvi", r, V[k][None] - head[:, None]) + at[:, None]
    return np.einsum("vb,bvi->vi", W[k], X)


thumbish = W[:, 13:].sum(1)
KF, KT = np.nonzero(thumbish < .3)[0], np.nonzero(thumbish >= .3)[0]
low = lambda i, k: np.argsort(-W[k, i])[:max(6, int((W[k, i] > .5).sum()))]
pad = {i: low(i, KF) for i in range(1, 13)}
padt = {i: low(i, KT) for i in (14, 15)}
palm = np.nonzero((W[KF, 0] > .6) & (V[KF, 0] < -.575))[0]
WIDE = (.0170, .0160, .0150)                       # neighbours touch at this distance


def shaft(X, a):
    g, u = np.array([a[0], .03, a[1]]), unit(np.array([-math.sin(a[2]), -math.cos(a[2]), a[3]]))
    d = X - g
    s = d @ u
    return np.linalg.norm(d - np.outer(s, u), axis=1) - R, g, u


def tips(r, at):
    return np.array([at[i] + r[i] @ (tail[i] - head[i]) for i in range(16)])


def fingers(x, full=False):
    f, a = x[:16], x[16:]
    r, at = pose(f, np.zeros(5))
    d, g, u = shaft(skin(r, at, KF), a)
    c = 1.0e7 * (np.maximum(0, -d - .0008) ** 2).sum()
    gap = {i: np.sort(d[pad[i]])[:4].mean() for i in pad}
    for i, m in gap.items():
        c += (60 if i % 3 == 1 else 160) * (max(0, m) / .003) ** 1.5
    c += 100 * (max(0, np.sort(d[palm])[:4].mean()) / .003) ** 1.5
    e = tips(r, at)
    for k in range(3):                              # side by side: index | middle | ring | pinky
        for j in (1, 2, 3):
            c += 60 * ((((e[3 * k + j] - e[3 * k + 3 + j]) @ u) - WIDE[k]) / .003) ** 2 * (1 if j > 1 else .5)
    b = f.reshape(4, 4)
    c += 25 * (np.diff(b[:, :3], axis=0) ** 2).sum() / .03 + 6 * ((b[:, 2] - .6 * b[:, 1]) ** 2).sum() / .03
    return (c, d, gap, e, u, g) if full else c


rad = np.radians
lo = np.concatenate([np.tile(rad([35, 60, 25, -35]), 4), [-.625, 1.300, rad(-6), -.10]])
hi = np.concatenate([np.tile(rad([95, 112, 85, 35]), 4), [-.575, 1.330, rad(16), .10]])


def search(fun, x, lo, hi, rounds, rng, wide=.12):
    c, s = fun(x), (hi - lo) * wide
    for it in range(rounds):
        k = rng.random(len(x)) < rng.choice([.08, .2, .5])
        if not k.any():
            continue
        y = np.clip(x + k * rng.normal(0, 1, len(x)) * s, lo, hi)
        cy = fun(y)
        if cy < c:
            x, c = y, cy
            s = np.where(k, np.minimum(s * 1.3, (hi - lo) * .2), s)
        else:
            s = np.where(k, np.maximum(s * .985, (hi - lo) * .0005), s)
    return c, x


best = None
for n in range(3):
    rng = np.random.default_rng(n)
    x = np.concatenate([[v for l in (12, 4, -7, -16) for v in rad([75, 98, 58, l * (0 if n == 0 else 1)])], [-.602, 1.318, rad(4), 0]])
    c, x = search(fingers, np.clip(x + rng.normal(0, .02, 20) * (hi - lo), lo, hi), lo, hi, 9000, rng)
    print("FINGERS try", n, round(c, 1))
    if best is None or c < best[0]:
        best = (c, x)
c, x = search(fingers, best[1], lo, hi, 4000, np.random.default_rng(9), .01)
_, d, gap, e, u, g = fingers(x, True)
print("GRIP fingers cost", round(c, 1), "deepest mm %.1f" % (-d.min() * 1000), "gaps mm", {names[i][6:-2]: round(float(v) * 1000, 1) for i, v in gap.items()})
print("   bends", np.degrees(x[:16]).reshape(4, 4).round().tolist(), "axis", g.round(4).tolist(), "tilt", round(math.degrees(x[18])))
print("   neighbours mm (joint 2, joint 3, tip)", [[round(float((e[3 * k + j] - e[3 * k + 3 + j]) @ u) * 1000, 1) for j in (1, 2, 3)] for k in range(3)])

f, a = x[:16], x[16:]
r0, at0 = pose(f, np.zeros(5))
XF = skin(r0, at0, KF)
XF = XF[W[KF, 1:13].sum(1) > .5]                   # the closed fingers


def thumb(t, full=False):
    r, at = pose(f, t)
    X = skin(r, at, KT)
    d, g, u = shaft(X, a)
    c = 1.0e7 * (np.maximum(0, -d - .0008) ** 2).sum()
    gap = {i: np.sort(d[padt[i]])[:5].mean() for i in padt}
    c += 90 * (max(0, gap[14]) / .003) ** 1.5 + 160 * (max(0, gap[15]) / .003) ** 1.5
    near = np.linalg.norm(X[:, None] - XF[None], axis=2)[W[KT, 14] + W[KT, 15] > .5]
    c += 250 * (max(0, .0045 - near.min()) / .001) ** 2 + 40 * (max(0, near.min() - .006) / .003) ** 2
    e = tips(r, at)
    way = unit(e[15] - at[14])
    c += 500 * max(0, abs(way @ u) - .25) ** 2
    s = e[15] - g
    s = unit(s - u * (s @ u))
    c += 150 * (1 - s @ unit(np.array([-.45, 0, -1.]) - u * (np.array([-.45, 0, -1.]) @ u)))
    c += 12 * (t[:3] ** 2).sum() + 6 * (t[3:] ** 2).sum()
    return (c, d, gap, near.min(), way @ u) if full else c


tl, th_ = rad([-85, -85, -85, -10, -10]), rad([85, 85, 85, 65, 80])
best = None
for n in range(6):
    rng = np.random.default_rng(20 + n)
    c, t = search(thumb, rng.uniform(tl, th_) * .7, tl, th_, 4000, rng, .15)
    print("THUMB try", n, round(c, 1))
    if best is None or c < best[0]:
        best = (c, t)
c, t = search(thumb, best[1], tl, th_, 2500, np.random.default_rng(5), .01)
_, d, gap, near, along = thumb(t, True)
print("GRIP thumb cost", round(c, 1), "deepest mm %.1f" % (-d.min() * 1000), "gaps mm", [round(float(v) * 1000, 1) for v in gap.values()], "to the index mm %.1f" % (near * 1000), "turns", np.degrees(t).round().tolist())

r, _ = pose(f, t)
out = {}
for i in range(1, 16):
    m = rest[i][:3, :3]
    out[names[i]] = list(Matrix((m.T @ r[par[i]].T @ r[i] @ m).tolist()).to_quaternion())
with bpy.data.libraries.load(HERE + "staff.blend") as (p, q):
    q.meshes = ["Mage_Staff"]
S = np.array([v.co for v in q.meshes[0].vertices])
mid = lambda z: (lambda k: (k.min(0) + k.max(0)) / 2)(S[abs(S[:, 2] - z) < .035])
way = mid(1.03) - mid(.95)
json.dump(dict(shaft_point=[*mid(1.0)[:2].tolist(), 1.0], shaft_way=unit(way).tolist(), turns=out, point=g.tolist(), axis=u.tolist(), radius=R), open(HERE + "grip.json", "w"), indent=1)
