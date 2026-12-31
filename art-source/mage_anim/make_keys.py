"""Gathers body, hair and robe movement of every animation into one file of keys. Background Blender, on v15.

    blender -b --factory-startup mage_v15.blend --python make_keys.py -- sims_folder fit.npz keys.npz
"""
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

IN, FIT, OUT = sys.argv[sys.argv.index("--") + 1:][:3]
HERE = "/var/home/ps5/Desktop/testing/art-source/mage_anim/"
g = {}
exec(open(HERE + "moves.py").read(), g)
fit = np.load(FIT)
rig = bpy.data.objects["Mage_Rig"]
B = rig.data.bones
body = [b for b in B if "hair" not in b.name]
hair = [b.name for b in B if "hair" in b.name]
step = {b.name: np.array(g["rest_step"](b)) for b in B}
out = {}

# ---- robe bones: a column of three from waist (or shoulders) to hem
robe = []
for kind, top in (("skirt", "DEF-hips"), ("cape", "DEF-spine.003")):
    cols, rows = fit[kind + "_size"]
    seat = fit[kind + "_seat"].reshape(cols, rows, 3)
    for c in range(cols):
        s = seat[c]
        j = [s[0] + (s[0] - s[1]) / 2] + [(s[i] + s[i + 1]) / 2 for i in range(rows - 1)] + [s[-1] + (s[-1] - s[-2]) / 2]
        for r in range(rows):
            n = f"DEF-robe_{kind}{c + 1:02d}.{r + 1:02d}"
            y = Vector(j[r + 1] - j[r]).normalized()
            z = Vector((s[r][0], s[r][1] - .02, 0)).normalized()
            z = (z - y * z.dot(y)).normalized()
            x = y.cross(z)
            M = Matrix((x, y, z)).transposed().to_4x4()
            M.translation = Vector(j[r])
            robe.append(dict(name=n, parent=f"DEF-robe_{kind}{c + 1:02d}.{r:02d}" if r else top, head=j[r], tail=j[r + 1], z=tuple(z), rest=np.array(M), fit=(kind, c * rows + r)))
rest = {b.name: np.array(b.matrix_local) for b in B}
rest.update({k["name"]: k["rest"] for k in robe})
for k in robe:
    step[k["name"]] = np.linalg.inv(rest[k["parent"]]) @ rest[k["name"]]


def quats(M):
    q = np.array([Matrix(m[:3, :3].tolist()).to_quaternion() for m in M])
    for i in range(1, len(q)):
        if q[i] @ q[i - 1] < 0:
            q[i] *= -1
    return q


at = 0
for m, n in zip(fit["moves"], fit["length"]):
    m, n = str(m), int(n)
    rows, _ = g["cycle"](m)
    names, Q, L = [], [], []
    world = [g["walk"]["forward"](body, r) for r in rows]
    for b in body:
        q = np.array([r[b.name][0] for r in rows])
        for i in range(1, n):
            if q[i] @ q[i - 1] < 0:
                q[i] *= -1
        names.append(b.name)
        Q.append(q)
        L.append(np.array([r[b.name][1] for r in rows]))
    d = np.load(f"{IN}/{m}.npz")
    P, who = d["pose"].astype(float), list(d["bones"])
    for h in hair:
        a = np.linalg.inv(P[:, who.index(B[h].parent.name)] @ step[h]) @ P[:, who.index(h)]
        q = quats(a)
        if m in g["ONCE"]:
            q = q[:n]
        else:
            K = (len(q) - 1) // n
            s = np.stack([q[k * n:(k + 1) * n + 1] for k in range(K)])
            s *= np.sign((s * s[:1]).sum(-1, keepdims=True))
            q = s.mean(0)
            q = (q - (q[-1] - q[0]) * np.linspace(-.5, .5, n + 1)[:, None])[:n]
            q /= np.linalg.norm(q, axis=1, keepdims=True)
        names.append(h)
        Q.append(q)
        L.append(np.zeros((n, 3)))
    done = {}
    for k in robe:
        kind, i = k["fit"]
        M = fit[kind + "_t"][i, at:at + n] @ k["rest"]
        up = done.get(k["parent"])
        if up is None:
            up = np.array([np.array(w[k["parent"]]) for w in world])
        a = np.linalg.inv(up @ step[k["name"]]) @ M
        done[k["name"]] = M
        names.append(k["name"])
        Q.append(quats(a))
        L.append(a[:, :3, 3])
    at += n
    out[m + "_q"], out[m + "_l"] = np.stack(Q, 1), np.stack(L, 1)
    turn = np.degrees(2 * np.arccos(np.clip(np.abs((out[m + "_q"][1:] * out[m + "_q"][:-1]).sum(-1)), 0, 1)))
    worst = np.argsort(-turn.max(0))[:3]
    print("   fastest", [(names[i][4:], int(turn[:, i].argmax()) + 1, round(float(turn[:, i].max()))) for i in worst])
    print("KEYS", m, "frames", n, "bones", len(names), "largest step between frames deg", round(float(np.degrees(2 * np.arccos(np.clip(np.abs((out[m + '_q'][1:] * out[m + '_q'][:-1]).sum(-1)), 0, 1))).max()), 1))
np.savez_compressed(OUT, names=np.array(names), moves=fit["moves"], robe_names=np.array([k["name"] for k in robe]), robe_parents=np.array([k["parent"] for k in robe]),
                    robe_head=np.array([k["head"] for k in robe]), robe_tail=np.array([k["tail"] for k in robe]), robe_z=np.array([k["z"] for k in robe]),
                    skirt_w=fit["skirt_w"], cape_w=fit["cape_w"], skirt_fixed=fit["skirt_fixed"], cape_fixed=fit["cape_fixed"], skirt_size=fit["skirt_size"], cape_size=fit["cape_size"], **out)
