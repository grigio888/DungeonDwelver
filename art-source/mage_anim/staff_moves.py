"""Moves the mage's staff, and her arms with it, in every animation. Background Blender on a mage file.

    blender -b --factory-startup mage.blend --python staff_moves.py -- out.npz [Move ...]

Body, robe, hair and the free arm come from mage_moves.npz and are not changed. For each frame the tables below say
where the right hand holds the shaft (x y z), how the staff leans (lean = crystal forward, side = crystal to her left,
yaw = turn of that lean) and how firmly each hand holds (R, L: 0..1; at = height of the left hand on the shaft).
The hand's turn around the shaft is found by itself: the one that keeps the wrist straightest.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_anim/"
mv, fx = {}, {}
exec(open(HERE + "moves.py").read(), mv)
exec(open(HERE + "fix_hand.py").read(), fx)
rot, rest_step, align, pchip, rad = mv["rot"], mv["rest_step"], mv["align"], mv["pchip"], math.radians
for s in "RL":
    print("hand", s, fx["once"](s))
rig = bpy.data.objects["Mage_Rig"]
bones = [b for b in rig.data.bones if "hair" not in b.name and "robe" not in b.name and b.name != "Staff"]
B = {b.name: b for b in bones}
EDIT = {f"DEF-{k}.{s}": rig.pose.bones[f"DEF-{k}.{s}"].location.copy() for k in ("shoulder", "upper_arm") for s in "LR"}
KEYS = np.load(HERE + "mage_moves.npz")
GRIP = json.load(open("/var/home/ps5/Desktop/testing/art-source/mage_staff/grip.json"))
with bpy.data.libraries.load("/var/home/ps5/Desktop/testing/art-source/mage_staff/staff.blend") as (a_, b_):
    b_.meshes = ["Mage_Staff"]
SM = b_.meshes[0]
SV = np.array([v.co for v in SM.vertices])
ONCE, STAFF = mv["ONCE"], mv["STAFF"]
ARM = lambda s: [f"DEF-{k}.{s}" for k in ("shoulder", "upper_arm", "forearm", "hand")] + [f"DEF-f_{f}.0{i}.{s}" for f in ("index", "middle", "ring", "pinky") for i in (1, 2, 3)] + [f"DEF-thumb.0{i}.{s}" for i in (1, 2, 3)]


def shaft(z):
    k = SV[abs(SV[:, 2] - z) < .035]
    k = (k.min(0) + k.max(0)) / 2
    return Vector((k[0], k[1], z))


GRIPS = dict(R=dict(point=Vector(GRIP["point"]), axis=Vector(GRIP["axis"]), turns={k: Quaternion(v) for k, v in GRIP["turns"].items()}, ahead=Vector((-1, 0, 0))))
L = dict(point=Vector(GRIP["point"]), axis=Vector(GRIP["axis"]), turns={}, ahead=Vector((1, 0, 0)))
L["point"].x *= -1
L["axis"].x *= -1
for k, q in GRIPS["R"]["turns"].items():             # the left hand is the right one in a mirror
    m, n = B[k].matrix_local.to_3x3(), k[:-1] + "L"
    w = (m @ q.to_matrix() @ m.transposed()).to_quaternion()
    m = B[n].matrix_local.to_3x3()
    L["turns"][n] = (m.transposed() @ Quaternion((w.w, w.x, -w.y, -w.z)).to_matrix() @ m).to_quaternion()
GRIPS["L"] = L


def lean(yaw, side, fwd):
    return rot(yaw, "Z") @ rot(side, "Y") @ rot(fwd, "X")


IDLE_R = lean(0, STAFF["side"], STAFF["lean"])
IDLE_AT = Vector((STAFF["x"], STAFF["y"], STAFF["z"])) + IDLE_R @ rot(180, "Z") @ Vector(GRIP["shaft_point"])
S0 = GRIP["shaft_point"][2]
frame = mv["frame"]
ahead0 = rot(STAFF["turn"], "Z") @ Vector((0, -1, 0))
G = {}
RI = IDLE_R @ rot(180, "Z")
G["R"] = RI.transposed() @ frame(RI @ Vector(GRIP["shaft_way"]), ahead0) @ frame(GRIPS["R"]["axis"], GRIPS["R"]["ahead"]).transposed()


def left_hand(M, z, spin):
    way = (shaft(z + .04) - shaft(z - .04)).normalized()
    H = frame(M.to_3x3() @ way, M.to_3x3() @ rot(spin, "Z") @ Vector((0, -1, 0))) @ frame(L["axis"], L["ahead"]).transposed()
    return H, M @ shaft(z) - H @ (L["point"] - B["DEF-hand.L"].head_local)


def body(row):
    """World matrices of all bones from local turns, with the shoulders where the user put them."""
    m = {}
    for b in bones:
        q, t = row[b.name]
        base = m[b.parent.name] @ rest_step(b) if b.parent else rest_step(b)
        m[b.name] = base @ Matrix.Translation(t + EDIT.get(b.name, Vector())) @ q.to_matrix().to_4x4()
    return m


def arm(s, m, row, H, wrist, pole, share):
    """Bends arm s so that the hand sits at `wrist` turned by H. Returns local turns and how hard that is."""
    sg = 1 if s == "L" else -1
    n = lambda k: f"DEF-{k}.{s}"
    h = lambda k: B[n(k)].head_local
    chest = m["DEF-spine.003"].to_3x3() @ B["DEF-spine.003"].matrix_local.to_3x3().inverted()
    S = m[n("upper_arm")].translation
    up, fo = h("forearm") - h("upper_arm"), h("hand") - h("forearm")
    l1, l2, v = up.length, fo.length, wrist - S
    d = min(max(v.length, (l1 + l2) * .42), (l1 + l2) * .9985)
    u = v.normalized()
    c = max(-1, min(1, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)))
    p = (pole - u * pole.dot(u)).normalized()
    elbow = S + u * (l1 * c) + p * (l1 * math.sqrt(max(0, 1 - c * c)))
    U = align(chest @ up, elbow - S) @ chest
    df = (S + u * d - elbow).normalized()
    F = align(U @ fo, df) @ U
    w = (H @ F.transposed()).to_quaternion()
    w = 2 * math.atan2(Vector((w.x, w.y, w.z)).dot(df), w.w)
    w = (w + math.pi) % (2 * math.pi) - math.pi
    F2 = Matrix.Rotation(w * share, 3, df) @ F
    out, par = {n("shoulder"): row[n("shoulder")][0].copy()}, m[n("shoulder")]
    for k, r in (("upper_arm", U), ("forearm", F2), ("hand", H)):
        b = B[n(k)]
        W = (r @ b.matrix_local.to_3x3()).to_4x4()
        base = par @ rest_step(b)
        out[b.name] = (base.to_3x3().inverted() @ W.to_3x3()).to_quaternion()
        W.translation = (base @ Vector(EDIT.get(b.name, Vector())))
        par = W
    out.update({k: q.copy() for k, q in GRIPS[s]["turns"].items()})
    return out, dict(bend=math.degrees((H @ GRIPS[s]["ahead"]).angle(df)), twist=math.degrees(w), reach=v.length / (l1 + l2), elbow=elbow, wrist=wrist)


def best_spins(cost, grid, loop, start=None, end=None, step=16.):
    """The smoothest run of hand turns with the lowest cost (cheapest path through frames x turns)."""
    n, k = cost.shape
    c = cost.copy()
    if loop:                                        # go round twice so both ends meet
        c = np.concatenate([c, c])
    gap = np.abs((grid[:, None] - grid[None] + 180) % 360 - 180)
    move = (gap / step) ** 2 * 6 + np.where(gap > 32, 1e4, 0)
    if start is not None:
        c[0] += np.where(np.abs((grid - start + 180) % 360 - 180) < 1, 0, 1e5)
    if end is not None:
        c[-1] += np.where(np.abs((grid - end + 180) % 360 - 180) < 1, 0, 1e5)
    best, back = c[0], []
    for i in range(1, len(c)):
        t = best[:, None] + move
        j = t.argmin(0)
        back.append(j)
        best = t[j, np.arange(k)] + c[i]
    p = [int(best.argmin())]
    for j in back[::-1]:
        p.append(int(j[p[-1]]))
    a = np.unwrap(np.radians(grid[p[::-1]]))
    if loop:
        q = n // 2
        a = a[q:q + n]
        a = np.roll(a, q) if abs(a[-1] - a[0]) < 3 else a
        a = np.unwrap(a)
        x = np.concatenate([a, a, a])
    else:
        x = np.concatenate([np.full(6, a[0]), a, np.full(6, a[-1])])
    w = np.exp(-np.arange(-4, 5) ** 2 / 6.)
    x = np.convolve(np.pad(x, 4, mode="edge"), w / w.sum(), "valid")
    x = x[n:2 * n] if loop else x[6:-6]
    if start is not None:                           # exactly the standing pose at both ends
        f = np.clip(np.arange(n) / 4, 0, 1)
        x = a[0] * (1 - f) + x * f
        if end is not None:
            f = np.clip((n - 1 - np.arange(n)) / 4, 0, 1)
            x = a[-1] * (1 - f) + x * f
    return np.degrees(x)


STAND = dict(x=IDLE_AT.x, y=IDLE_AT.y, z=IDLE_AT.z, yaw=0, side=STAFF["side"], lean=0, R=1, L=0, at=.80,
             px=-math.sin(rad(STAFF["out"])), py=math.cos(rad(STAFF["out"])), pz=STAFF["drop"], qx=.35, qy=.6, qz=-1., share=STAFF["share"], open=0)      # open: her free arm swung outward, degrees


def keyed(table, n, once):
    out = [dict() for _ in range(n + 1)]
    for k, v0 in STAND.items():
        ks = {0.: v0}
        ks.update({float(t): d[k] for t, d in table if k in d})
        if not once:
            ks = {t + o * n: v for o in (-1, 0, 1) for t, v in ks.items()}
            ks[2. * n] = v0
        x = sorted(ks)
        y = [ks[t] for t in x]
        if len(x) == 1:
            x, y = x + [n + 1.], y * 2
        val = pchip(x, y, np.minimum(np.arange(n + 1.), x[-1] - 1e-6))
        for i in range(n + 1):
            out[i][k] = float(val[i])
    return out[:n]


exec(open(HERE + "staff_tables.py").read())


FOOT = Vector((shaft(.03).x, shaft(.03).y, 0))


def matrix(q, spin):
    if "fx" in q:                                   # placed by its foot on the ground instead of by the hand
        R = lean(0, q["side"], q["lean"]) @ rot(spin, "Z")
        return Matrix.Translation(Vector((q["fx"], q["fy"], q["fz"])) - R @ FOOT) @ R.to_4x4()
    R = lean(q["yaw"], q["side"], q["lean"]) @ rot(spin, "Z")
    return Matrix.Translation(Vector((q["x"], q["y"], q["z"])) - R @ Vector(GRIP["shaft_point"])) @ R.to_4x4()


def right_hand(M, z=None):
    """z: height on the shaft when the hand slides along it."""
    H, p = M.to_3x3() @ G["R"], Vector(GRIP["shaft_point"])
    if z is not None:
        p += shaft(z) - shaft(S0)
    return H, M @ p - H @ (GRIPS["R"]["point"] - B["DEF-hand.R"].head_local)


def price(i):
    return max(0, i["bend"] - 25) ** 2 / 90 + max(0, abs(i["twist"]) - 40) ** 2 / 150 + max(0, i["reach"] - .97) * 400


def make(move):
    names = [str(x) for x in KEYS["names"]]
    Q, T = KEYS[move + "_q"], KEYS[move + "_l"]
    n, once = len(Q), move in ONCE
    rows = [{b: (Quaternion(Q[i, names.index(b)]), Vector(T[i, names.index(b)]) if b == "DEF-hips" else Vector()) for b in B} for i in range(n)]
    pose = [body(r) for r in rows]
    q = globals()["plan_" + move.lower()](n, pose)
    grid = np.arange(0, 360, 6.)
    tied = move not in ("Walk", "Jog")               # starts from the standing pose
    P = [Vector((k["px"], k["py"], k["pz"])) for k in q]
    PL = [Vector((k["qx"], k["qy"], k["qz"])) for k in q]
    X = lambda i, s: q[i].get("M") or matrix(q[i], s)
    cost = np.array([[price(arm("R", pose[i], rows[i], *right_hand(matrix(q[i], s), q[i].get("hz")), P[i], q[i]["share"])[1]) * q[i]["R"] for s in grid] for i in range(n)])
    if "spin" in q[0]:
        spin = np.array([k["spin"] for k in q])
    else:
        spin = best_spins(cost, grid, not once and not tied, 180 if tied else None, 180 if tied and not once else None)
    M = [matrix(q[i], spin[i]) for i in range(n)]
    if "fx" in q[0]:
        M = topple(q, spin, M)
    if any(k["L"] > 0 for k in q):
        cost = np.array([[price(arm("L", pose[i], rows[i], *left_hand(M[i], q[i]["at"], s), PL[i], .4)[1]) * (q[i]["L"] > 0) for s in grid] for i in range(n)])
        spl = best_spins(cost, grid, not once)
    out, info = {b: [] for s in "RL" for b in ARM(s)}, dict(R=[], L=[])
    hands = []
    for i in range(n):
        for s in "RL":
            w = q[i][s]
            base = {b: rows[i][b][0] for b in ARM(s)}
            if s == "L" and q[i].get("open", 0) > .01:
                k, m = "DEF-upper_arm.L", pose[i]
                r = m["DEF-shoulder.L"] @ rest_step(B[k])
                base[k] = (r.to_3x3().inverted() @ rot(q[i]["open"], "Y") @ m[k].to_3x3()).to_quaternion()
            if w > 0:
                t = right_hand(M[i], q[i].get("hz")) if s == "R" else left_hand(M[i], q[i]["at"], spl[i])
                a, f = arm(s, pose[i], rows[i], *t, P[i] if s == "R" else PL[i], q[i]["share"] if s == "R" else .4)
                info[s].append((i, w, f))
                base = {b: base[b].slerp(a[b], w) for b in base}
            for b in base:
                out[b].append(base[b])
        full = body({**rows[i], **{b: (out[b][-1], Vector()) for b in out}})
        hands.append(full["DEF-hand.R"])
    # the staff's own bone: still in the palm while she holds it, free when she lets go
    return dict(n=n, out=out, M=M, hands=hands, info=info, q=q, rows=rows)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    moves = [x for x in a[1:] if x[0] != "-"] or ["Walk", "Jog", "Attack", "Spell", "Hurt", "Death"]
    stand = matrix(dict(STAND), 180)
    idle = {b: (Quaternion(KEYS["Idle_q"][0, list(KEYS["names"]).index(b)]), Vector(KEYS["Idle_l"][0, list(KEYS["names"]).index(b)]) if b == "DEF-hips" else Vector()) for b in B}
    im = body(idle)
    ia, inf = arm("R", im, idle, *right_hand(stand), Vector((STAND["px"], STAND["py"], STAND["pz"])), STAND["share"])
    d = np.load(HERE + "hold_keys.npz")
    print("same as Idle, largest difference deg", round(max(math.degrees(Quaternion(d["Idle_q"][0, j]).rotation_difference(ia[str(b)]).angle % 6.28318) for j, b in enumerate(d["names"])), 3), {k: v if not isinstance(v, float) else round(v, 2) for k, v in inf.items() if k in ("bend", "twist", "reach")})
    hand0 = body({**idle, **{b: (ia[b], Vector()) for b in ia}})["DEF-hand.R"]
    J = hand0.inverted() @ stand                      # where the staff sits in the closed hand
    step = rest_step(rig.data.bones["Staff"])
    res, J3 = {}, J
    for m in moves:
        r = make(m)
        for b in r["out"]:
            res.setdefault("names", list(r["out"]))
        res[m + "_q"] = np.array([[list(r["out"][b][i]) for b in r["out"]] for i in range(r["n"])])
        loc, slip = [], []
        for i in range(r["n"]):
            K = step.inverted() @ r["hands"][i].inverted() @ r["M"][i] @ J.inverted() @ step
            slip.append((K.translation.length, math.degrees(K.to_quaternion().angle)))
            held = r["q"][i]["R"] >= 1 and not r["q"][i].get("free") and not r["q"][i].get("slide")
            loc.append([0, 0, 0, 1, 0, 0, 0] if held else [*K.translation, *K.to_quaternion()])
        res[m + "_staff"], res[m + "_world"] = np.array(loc), np.array([np.array(x) for x in r["M"]])
        for s in "RL":
            f = [x for x in r["info"][s] if x[1] > .99]
            if f:
                worst = max(f, key=lambda x: x[2]["bend"])
                if "--each" in sys.argv:
                    print("   each", m, s, [(x[0] + 1, round(x[2]["bend"]), round(x[2]["twist"]), round(x[2]["reach"], 2)) for x in f][::2])
                print("MOVE", m, s, "frames held", len(f), "wrist bend mean %.0f worst %.0f at %d" % (np.mean([x[2]["bend"] for x in f]), worst[2]["bend"], worst[0] + 1), "twist worst %.0f" % max(abs(x[2]["twist"]) for x in f),
                      "reach %.2f-%.2f" % (min(x[2]["reach"] for x in f), max(x[2]["reach"] for x in f)), "too far at", [x[0] + 1 for x in f if x[2]["reach"] > .9985])
        print("   staff slip while held mm %.1f deg %.1f" % max((s for s, k in zip(slip, r["q"]) if k["R"] >= 1 and not k.get("free") and not k.get("slide")), default=(0, 0)), "lowest point mm", [round(float((np.array(M.to_3x3()) @ SV.T).T[:, 2].min() + M.translation.z) * 1000) for M in r["M"]][:: max(1, r["n"] // 16)])
        A = res[m + "_q"]
        t = np.degrees(2 * np.arccos(np.clip(np.abs((A * np.roll(A, 1, 0)).sum(-1)), 0, 1)))[1 if m in ONCE else 0:]
        print("   fastest", [(res["names"][j][4:], int(t[:, j].argmax()) + 1 + (m in ONCE), round(float(t[:, j].max()))) for j in np.argsort(-t.max(0))[:3]])
    np.savez(a[0], moves=np.array(moves), **{k: np.array(v) for k, v in res.items()})
