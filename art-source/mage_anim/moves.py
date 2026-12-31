"""The mage's movements: idle, walk, jog, attack, spell, hurt, death. Runs inside Blender.

    g = {}; exec(open(".../moves.py").read(), g); poses, loops = g["cycle"]("Idle")

cycle() returns one pose per frame (bone -> local rotation, hip offset). Loops end where they begin and all
their lengths divide 128, so a 1-128 timeline always wraps cleanly. rehearse() writes the same movement as a
long action that starts from the still pose, which the cloth simulation needs to settle.

A pose is a set of numbers (see IDLE): h = hips, c = chest, n = head: x y z position, p pitch forward,
r roll to her left, w turn to her left. L / R = each side: foot x y z p(itch) o(ut) k(nee out), hand a (out)
f (forward) u (up) from the shoulder in arm lengths, e elbow out, t twist, b wrist back, c finger curl, s shrug.
"""
import json
import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_anim/"
LENGTH = dict(Idle=64, Walk=32, Jog=16, Attack=32, Spell=64, Hurt=32, Death=128)
ONCE = {"Death"}
HOLD = {"Idle"}                          # movements in which her right hand holds the staff
GRIP = json.load(open("/var/home/ps5/Desktop/testing/art-source/mage_staff/grip.json"))
EDITS = json.load(open(HERE + "hand_edits.json"))   # her shoulders were moved a little by hand; the arm must allow for it
STAFF = dict(x=-.272, y=-.225, z=0, lean=0, side=-1.0, spin=180, turn=-34, out=8, drop=-2, share=.35)   # where the staff stands, how it leans, where the hand points
walk = {}
exec(open(HERE + "soft_walk.py").read(), walk)
rot, rest_step, align = walk["rot"], walk["rest_step"], walk["align"]
rad = math.radians

IDLE = dict(
    hx=-.024, hy=.045, hz=.842, hp=2, hr=5, hw=-4, cp=1, cr=-2.5, cw=2, np=2, nr=3, nw=3,
    Lx=.070, Ly=-.118, Lz=0, Lp=0, Lo=13, Lk=5, Rx=.046, Ry=-.066, Rz=0, Rp=0, Ro=6, Rk=0,
    La=.25, Lf=.20, Lu=-.90, Le=14, Lt=0, Lb=12, Lc=1.7, Ls=0,
    Ra=.24, Rf=.30, Ru=-.84, Re=16, Rt=6, Rb=16, Rc=1.6, Rs=0, lie=0,
)


def both(**k):
    return {s + a: v for a, v in k.items() for s in "LR"}


def idle():
    return [
        (0, {}),
        (16, dict(cp=-.6, hz=.845, np=1, nw=1, **both(s=2.2), Lu=-.885, Ru=-.825)),
        (32, dict(cp=1.2, hz=.841, hx=-.029, hr=5.8, np=2.5, nw=-3, nr=1.5, **both(s=0), Lu=-.90, Ru=-.84)),
        (48, dict(cp=-.6, hz=.845, hx=-.027, np=1, nw=-1, nr=2.5, **both(s=2.2), Lu=-.885, Ru=-.825)),
    ]


def attack():
    return [
        (7, dict(hx=-.030, hy=.058, hz=.826, hr=2, hw=-12, cp=-3, cr=-3, cw=-25, np=2, nr=0, nw=-2,
                 Ra=.46, Rf=.05, Ru=-.04, Re=42, Rt=0, Rb=32, Rc=1.2, Rs=5, La=.02, Lf=.62, Lu=-.32, Lb=22, Lc=1.1, Ly=-.15, Lz=.03, Lp=6)),
        (9, dict(Ly=-.215, Lz=.045, Lp=-8)),
        (11, dict(Ly=-.262, Lz=0, Lp=0, Lo=6)),
        (12, dict(hx=.004, hy=-.030, hz=.822, hr=-1, hw=8, cp=8, cr=2, cw=20, np=2, nr=-2, nw=0, Rp=26,
                  Ra=-.20, Rf=.96, Ru=.07, Re=12, Rt=0, Rb=62, Rc=.5, Rs=3, La=.66, Lf=.14, Lu=-.56, Le=30, Lb=26, Lc=1.2)),
        (17, dict(hy=-.034, hz=.824, cp=7, cw=23, nw=-1, Ra=-.27, Rf=.93, Ru=.03, Rb=58, La=.68, Lf=.10, Lu=-.55, Ly=-.262, Lz=0, Lp=0, Lo=6, Rp=28)),
        (22, dict(Ly=-.20, Lz=.034, Lp=12, Rp=10)),
        (26, dict(Ly=-.122, Lz=.002, Lp=3, Rp=0)),
        (29, dict(hr=4, cw=3)),
    ]


def spell():
    gather = dict(hx=0, hy=.045, hz=.822, hp=3, hr=0, hw=0, cp=9, cr=0, cw=0, np=16, nr=0, nw=0, **both(a=-.21, f=.53, u=-.31, e=28, t=38, b=8, c=1.3, s=2), Lk=2)
    return [
        (4, dict(Lx=.066, Ly=-.105, Lz=.022, Lp=8)),
        (9, dict(Lx=.056, Ly=-.080, Lz=0, Lp=0, Lo=6)),
        (13, gather),
        (24, dict(gather, hz=.817, np=13, **both(a=-.19, f=.55, u=-.20))),
        (27, both(p=0)),
        (33, dict(hy=.040, hz=.868, hp=-2, cp=-8, np=-13, **both(a=.14, f=.40, u=.85, e=36, t=0, b=28, c=.7, s=8), Lp=19, Rp=19, Ly=-.080, Lz=0)),
        (36, dict(Ly=-.175, Lz=.045, Lp=-4)),
        (39, dict(hy=-.034, hz=.816, hp=3, cp=11, np=1, **both(a=-.15, f=.95, u=.06, e=20, t=0, b=64, c=.45, s=3), Ly=-.255, Lz=0, Lp=0, Rp=24)),
        (47, dict(hy=-.030, hz=.820, cp=8, np=0, **both(a=-.13, f=.92, u=.10, b=60, c=.6), Ly=-.255, Lz=0, Lp=0, Rp=24)),
        (54, dict(Lx=.064, Ly=-.185, Lz=.034, Lp=11, Rp=7)),
        (58, dict(Ly=-.120, Lz=.002, Lp=2, Rp=0, Lo=11)),
        (60, dict(cp=2, hr=4)),
    ]


def hurt():
    return [
        (2, dict(Ry=-.01, Rz=.03, Rp=14)),
        (3, dict(hx=-.015, hy=.085, hz=.824, hp=-4, hr=2, hw=-8, cp=-9, cr=-5, cw=-16, np=-13, nr=-6, nw=-19, **both(s=9, b=20),
                 Ra=-.12, Rf=.50, Ru=-.30, Re=30, Rc=1.8, La=.42, Lf=.36, Lu=-.46, Le=30, Lc=1.1)),
        (4, dict(Ry=.072, Rz=0, Rp=24, Lk=-4)),
        (8, dict(hy=.080, hz=.806, hp=4, hr=1, cp=11, cr=-3, cw=-18, np=13, nr=-5, nw=-12, **both(s=7), Ra=-.27, Rf=.48, Ru=-.14, Rc=1.9, La=-.04, Lf=.52, Lu=-.32, Lc=1.7)),
        (14, dict(hy=.074, hz=.812, cp=8, np=10, cw=-14, nw=-8, Ra=-.26, Rf=.48, Ru=-.17, La=.0, Lf=.50, Lu=-.38, Ry=.072, Rz=0, Rp=24, Lk=-3)),
        (18, dict(Ry=.02, Rz=.032, Rp=16)),
        (22, dict(Ry=-.062, Rz=.002, Rp=2)),
        (27, dict(cp=2, hr=4, s=0)),
    ]


def death():
    """She sinks to her knees, sits back, tips over and comes to rest curled on her left side. Ankles are given in x y z."""
    kneel = dict(Lx=.085, Rx=-.085, Ly=.215, Ry=.215, Lz=.072, Rz=.072, Lp=152, Rp=152, Lo=0, Ro=0, Lk=4, Rk=4)
    lying = dict(Lx=-.17, Ly=.23, Lz=.065, Lp=100, Rx=-.12, Ry=.235, Rz=.130, Rp=100, Lk=0, Rk=0, Lo=0, Ro=0)
    rest = dict(hx=.230, hy=.110, hz=.162, hp=6, hr=83, hw=0, cp=15, cr=87, cw=0, np=14, nr=88, nw=0, Ra=-.62, Rf=.54, Ru=-.12, Rb=14, Rc=1.8, Rt=0, Rs=2, Re=0,
                La=-.02, Lf=.70, Lu=.52, Lb=10, Lc=1.6, Lt=0, Ls=0, Le=0, lie=1, **lying)
    return [
        (4, dict(hx=-.01, hy=.060, hz=.815, hp=-3, hr=2, cp=-6, cw=-8, np=-12, nw=-8, Ra=-.18, Rf=.46, Ru=-.26, Rc=1.9, Rs=6, Ls=6, La=.38, Lf=.30, Lu=-.55)),
        (12, dict(hx=0, hy=.030, hz=.64, hp=8, hr=0, hw=0, cp=16, cr=0, cw=-4, np=18, nr=0, nw=-3, Ra=-.29, Rf=.44, Ru=-.14, La=.34, Lf=.36, Lu=-.62,
                  Lx=.08, Rx=-.08, Ly=.10, Ry=.10, Lz=.13, Rz=.13, Lp=52, Rp=52, Lo=4, Ro=4, Lk=4, Rk=4)),
        (20, dict(hx=0, hy=-.090, hz=.486, hp=4, cp=15, np=25, cw=0, nw=0, Rs=2, Ls=0, La=.30, Lf=.24, Lu=-.80, **kneel)),
        (29, dict(hy=.165, hz=.340, hp=14, cp=22, np=30, Ra=-.29, Rf=.44, Ru=-.16, La=.26, Lf=.36, Lu=-.74, **kneel)),
        (39, dict(hx=.006, hy=.172, hz=.334, hr=3, cr=7, cp=20, np=32, nr=9, Ra=-.10, Rf=.50, Ru=-.42, Rc=1.7, La=.24, Lf=.42, Lu=-.68, lie=0, **kneel)),
        (50, dict(hx=.130, hy=.150, hz=.262, hr=42, cr=50, cp=17, hp=10, np=22, nr=52, Ra=-.10, Rf=.56, Ru=-.48, La=.16, Lf=.66, Lu=.18, Lb=40, Lc=1.1,
                  Lx=-.02, Ly=.215, Lz=.068, Rx=-.05, Ry=.225, Rz=.092, Lp=140, Rp=140, Lk=2, Rk=2, lie=.35)),
        (57, dict(rest, hz=.157, cr=89, nr=90)),
        (61, dict(hz=.167, cr=85, nr=84, Rf=.55)),
        (67, rest), (128, rest),
    ]


def pchip(x, y, at):
    """Smooth curve through the keys that never overshoots them."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.zeros(len(x))
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])
    i = np.clip(np.searchsorted(x, at, side="right") - 1, 0, len(h) - 1)
    t = (at - x[i]) / h[i]
    return y[i] * (1 + 2 * t) * (1 - t) ** 2 + m[i] * h[i] * t * (1 - t) ** 2 + y[i + 1] * t * t * (3 - 2 * t) + m[i + 1] * h[i] * t * t * (t - 1)


def late(k):
    """Head, hands and fingers arrive a little after the body."""
    return dict(n=1., a=.6, f=.6, u=.6, b=1.6, c=2.)[k[0] if k[0] == "n" else k[1]] if (k[0] == "n" or (k[0] in "LR" and k[1] in "afubc")) else 0


def ball_to_ankle(q, B):
    q = dict(q)
    for s, sg in (("L", 1), ("R", -1)):
        foot = rot(sg * q[s + "o"], "Z") @ rot(q[s + "p"], "X")
        toe, ank = B[f"DEF-toe.{s}"].head_local, B[f"DEF-foot.{s}"].head_local
        p = Vector((sg * q[s + "x"], q[s + "y"], toe.z + q[s + "z"])) - foot @ (toe - ank)
        q[s + "x"], q[s + "y"], q[s + "z"] = p.x, p.y, p.z
    return q


def keyed(name, table, n, B):
    base = ball_to_ankle(IDLE, B) if name in ONCE else IDLE
    out = [dict() for _ in range(n)]
    at = np.arange(n, dtype=float)
    for k, v0 in base.items():
        ks = {0.: v0}
        for t, d in table:
            if k in d and t > 0:
                ks[t + (late(k) if t < n else 0)] = d[k]
        if name not in ONCE:
            loop = {}
            for t, v in ks.items():
                loop.update({t - n: v, t: v, t + n: v})
            loop[2. * n] = v0
            ks = loop
        x = sorted(ks)
        y = [ks[t] for t in x]
        if len(x) == 1:
            x, y = x + [n + 1.], y + y
        val = pchip(x, y, np.minimum(at, x[-1] - 1e-6))
        for i in range(n):
            out[i][k] = float(val[i])
    return out


def jog(n):
    """Light, short steps: knees close, heels flicking up behind, elbows in."""
    ph = np.array([0, .06, .18, .30, .38, .50, .64, .80, .93])
    y = np.array([-.215, -.130, .040, .210, .320, .360, .110, -.190, -.255])
    z = np.array([.004, 0, 0, 0, 0, .185, .185, .095, .040])
    p = np.array([-9, 0, 0, 24, 52, 84, 62, 10, -11])
    x = np.array([.042, .042, .042, .042, .044, .062, .064, .052, .044])
    tile = lambda v: np.concatenate([v, v, v])
    X = np.concatenate([ph - 1, ph, ph + 1])
    out = []
    for i in range(n):
        q, t = dict(IDLE), i / n
        s, m = math.cos(2 * math.pi * t), math.cos(2 * math.pi * (t - .18))
        q.update(hx=.012 * m, hy=.030, hz=.824 - .021 * math.cos(4 * math.pi * (t - .17)), hp=6, hr=-5.5 * m, hw=-9 * s,
                 cp=8 + 1.2 * math.cos(4 * math.pi * (t - .2)), cr=2.2 * m, cw=11 * s, np=3 - 1.2 * math.cos(4 * math.pi * (t - .25)), nr=-1.5 * m, nw=1.5 * s)
        for side, off, sw in (("L", 0, -s), ("R", .5, s)):
            at = np.array([(t + off) % 1])
            for k, v in (("x", x), ("y", y), ("z", z), ("p", p)):
                q[side + k] = float(pchip(X, tile(v), at)[0])
            fw = .5 + .5 * sw                                   # 1 = hand in front
            q.update({side + "o": 4, side + "k": 1, side + "a": .34 - .38 * fw, side + "f": .04 + .56 * fw, side + "u": -.62 + .46 * fw,
                      side + "e": 24 - 6 * fw, side + "t": 4, side + "b": 14 + 8 * sw, side + "c": 1.6, side + "s": 1})
        out.append(q)
    return out


def setup():
    rig = bpy.data.objects["Mage_Rig"]
    bones = [b for b in rig.data.bones if "hair" not in b.name and "robe" not in b.name and b.name != "Staff"]
    src = walk["curves"](bpy.data.actions[walk["SRC"]], rig)
    return rig, bones, src


def staff_matrix(s=STAFF):
    return Matrix.Translation((s["x"], s["y"], s["z"])) @ (rot(s["side"], "Y") @ rot(s["lean"], "X") @ rot(s["spin"], "Z")).to_4x4()


def frame(up, ahead):
    up = up.normalized()
    ahead = (ahead - up * ahead.dot(up)).normalized()
    return Matrix((up, ahead, up.cross(ahead))).transposed()


def hand_on_staff(B, s=STAFF):
    """Turn of the right hand and place of its wrist, so that the closed fingers sit around the shaft."""
    M = staff_matrix(s)
    at, up = M @ Vector(GRIP["shaft_point"]), M.to_3x3() @ Vector(GRIP["shaft_way"])
    H = frame(up, rot(s["turn"], "Z") @ Vector((0, -1, 0))) @ frame(Vector(GRIP["axis"]), Vector((-1, 0, 0))).transposed()
    return H, at - H @ (Vector(GRIP["point"]) - B["DEF-hand.R"].head_local)


def solve(q, bones, still, fist, info):
    """Numbers -> local bone rotations, with legs and arms bent to reach their targets."""
    B = {b.name: b for b in bones}
    new, R = {}, {}
    lie = q["lie"]

    def put(name, r=None, at=None):
        b = B[name]
        base = new[b.parent.name] @ rest_step(b) if b.parent else rest_step(b)
        if q.get("hold") and name in EDITS:
            base = base @ Matrix.Translation(Vector(EDITS[name]))
        new[name] = Matrix.Translation(at if at is not None else base.translation) @ (r @ b.matrix_local.to_3x3()).to_4x4()
        R[name] = r

    def local(name, m):
        b = B[name]
        new[name] = new[b.parent.name] @ rest_step(b) @ m.to_4x4()
        R[name] = new[name].to_3x3() @ b.matrix_local.to_3x3().inverted()

    def joint(name):
        return (new[B[name].parent.name] @ rest_step(B[name]) @ Matrix.Translation(Vector(EDITS[name] if q.get("hold") and name in EDITS else (0, 0, 0)))).translation

    def bend(root, end, l1, l2, pole, lo):
        v = end - root
        info.setdefault("reach", []).append(v.length / (l1 + l2))
        d = min(max(v.length, (l1 + l2) * lo), (l1 + l2) * .9985)
        u = v.normalized()
        c = max(-1, min(1, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)))
        pole = (pole - u * pole.dot(u)).normalized()
        return root + u * (l1 * c) + pole * (l1 * math.sqrt(max(0, 1 - c * c))), root + u * d, pole.cross(u)

    face = lambda k: rot(q[k + "w"], "Z") @ rot(q[k + "r"], "Y") @ rot(q[k + "p"], "X")
    mix = lambda a, b, t: a.to_quaternion().slerp(b.to_quaternion(), t).to_matrix()
    new["root"] = rest_step(B["root"])
    R["root"] = Matrix.Identity(3)
    hips, chest, head = face("h"), face("c"), face("n")
    put("DEF-hips", hips, Vector((q["hx"], q["hy"], q["hz"])))
    put("DEF-spine.001", mix(hips, chest, .30))
    put("DEF-spine.002", mix(hips, chest, .68))
    put("DEF-spine.003", chest)
    put("DEF-neck", mix(chest, head, .5))
    put("DEF-head", head)
    for s, sg in (("L", 1), ("R", -1)):
        n = lambda k: f"DEF-{k}.{s}"
        h = lambda k: B[n(k)].head_local
        g = lambda k: q[s + k]
        # ---- arm
        d = Vector((sg * g("a"), -g("f"), g("u")))
        lift = max(0, g("u") + .1) * 18
        local(n("shoulder"), still[n("shoulder")][0].to_matrix())
        put(n("shoulder"), chest @ rot(-sg * (g("s") + lift), "Y") @ chest.inverted() @ R[n("shoulder")])
        up, fo = h("forearm") - h("upper_arm"), h("hand") - h("forearm")
        S = joint(n("upper_arm"))
        e = rad(g("e"))
        pole = chest @ Vector((sg * math.sin(e), .8 * math.cos(e), -.6 * math.cos(e)))
        goal, held = S + chest @ d * (up.length + fo.length), s == "R" and q.get("hold")
        if held:
            H, goal = hand_on_staff(B)
            e = rad(STAFF["out"])
            pole = Vector((sg * math.sin(e), math.cos(e), STAFF["drop"]))
        elbow, wrist, _ = bend(S, goal, up.length, fo.length, pole, .45)
        U = align(chest @ up, elbow - S) @ chest
        put(n("upper_arm"), U)
        d_fo = (wrist - elbow).normalized()
        F = align(U @ fo, d_fo) @ U
        put(n("forearm"), Matrix.Rotation(-sg * rad(g("t")) * .35, 3, d_fo) @ F)
        put(n("hand"), Matrix.Rotation(-sg * rad(g("t")), 3, d_fo) @ F @ rot(-sg * g("b"), "Y"))
        if held:                             # the forearm takes half of the hand's turn, like a real one
            w = (H @ F.transposed()).to_quaternion()
            w = 2 * math.atan2(Vector((w.x, w.y, w.z)).dot(d_fo), w.w)
            w = (w + math.pi) % (2 * math.pi) - math.pi
            info.setdefault("twist", []).append(math.degrees(w))
            put(n("forearm"), Matrix.Rotation(w * STAFF["share"], 3, d_fo) @ F)
            put(n("hand"), H)
            for k, v in (("fore", d_fo), ("fingers", H @ Vector((-1, 0, 0)))):
                info.setdefault(k, []).append((round(math.degrees(math.atan2(v.x, -v.y))), round(math.degrees(math.asin(v.z)))))
            info.setdefault("held", []).append((goal - S).length / (up.length + fo.length))
            info.setdefault("wrist", []).append(math.degrees((H @ Vector((-1, 0, 0))).angle(d_fo)))
            for k, v in GRIP["turns"].items():
                local(k, Quaternion(v).to_matrix())
        for b in () if held else bones:
            k = next((k for k in walk["CURL"] if k in b.name), None)
            if k and b.name.endswith("." + s):
                local(b.name, Quaternion().slerp(fist[b.name][0], min(1, walk["CURL"][k] * g("c"))).to_matrix())
        # ---- leg
        th, sh = h("shin") - h("thigh"), h("foot") - h("shin")
        foot = rot(sg * g("o"), "Z") @ rot(g("p"), "X")
        if q["ankle"]:
            ankle = Vector((g("x"), g("y"), g("z")))
        else:
            ankle = Vector((sg * g("x"), g("y"), h("toe").z + g("z"))) - foot @ (h("toe") - h("foot"))
            heel = ankle + foot @ (Vector((h("foot").x, .078, .002)) - h("foot"))
            ankle.z += max(0, .002 - heel.z)
        T = joint(n("thigh"))
        k = rad(g("k"))
        knee, ankle, hinge = bend(T, ankle, th.length, sh.length, hips @ Vector((sg * math.sin(k), -math.cos(k), 0)), .32)

        def hinged(r, d, amount):
            """Turn the bone about its length so the knee bends straight."""
            d = d.normalized()
            a, b = r @ Vector((1, 0, 0)), hinge
            a, b = (a - d * a.dot(d)).normalized(), (b - d * b.dot(d)).normalized()
            return Matrix.Rotation(math.atan2(a.cross(b).dot(d), a.dot(b)) * amount, 3, d) @ r

        A = hinged(align(hips @ th, knee - T) @ hips, knee - T, 1)
        put(n("thigh"), A)
        info.setdefault("knee", []).append(knee.z)
        A = align(A @ sh, ankle - knee) @ A
        put(n("shin"), A)
        if lie > 0:
            foot = mix(foot, A @ rot(34, "X"), min(1, lie * 2) if lie < .5 else 1)
        put(n("foot"), foot)
        t = new[n("foot")] @ rest_step(B[n("toe")])
        if q["ankle"] and (lie > .01 or abs(g("p")) > 60):
            put(n("toe"), foot @ rot(8, "X"))
        else:
            p = g("p") if g("p") < 0 else g("p") * .7 * min(1, max(0, t.translation.z - .02) / .08)
            dip = math.degrees(math.asin(min(1, max(0, t.translation.z - .010) / B[n("toe")].length)))
            put(n("toe"), rot(sg * g("o"), "Z") @ rot(min(p, dip), "X"))
    loc = {}
    for b in bones:
        base = new[b.parent.name] @ rest_step(b) if b.parent else rest_step(b)
        m = base.inverted() @ new[b.name]
        loc[b.name] = (m.to_quaternion(), m.translation.copy() if b.name == "DEF-hips" else Vector())
    return loc


def cycle(name):
    """One pose per frame; for loops, the pose after the last is the first again."""
    rig, bones, src = setup()
    n = LENGTH[name]
    info = {}
    still = walk["local_pose"](src, 1)
    if name == "Walk":
        old = [walk["forward"](bones, walk["local_pose"](src, walk["FIRST"] + i)) for i in range(n)]
        for side in "LR":
            a = [m[f"DEF-forearm.{side}"].translation - m[f"DEF-upper_arm.{side}"].translation for m in old]
            info["mean" + side] = float(np.mean([math.degrees(math.atan2(-v.y, -v.z)) for v in a]))
        return [walk["soften"](bones, m, walk["FIRST"] + i, walk["STYLE"], info) for i, m in enumerate(old)], info
    fist = walk["local_pose"](src, walk["FIRST"])
    B = {b.name: b for b in bones}
    rows = jog(n) if name == "Jog" else keyed(name, globals()[name.lower()](), n, B)
    return [solve(dict(q, ankle=name in ONCE, hold=name in HOLD), bones, still, fist, info) for q in rows], info


def write(action, frames, rows):
    """Write poses as keys on an action that already has the body's channels."""
    rig = bpy.data.objects["Mage_Rig"]
    fc = walk["curves"](action, rig)
    for c in [c for c in fc if "hair" in c.data_path or "robe" in c.data_path]:
        fc.remove(c)
    last, vals = {}, []
    for r in rows:
        row = {}
        for b, (q, t) in r.items():
            q = q.copy()
            if b in last and last[b].dot(q) < 0:
                q.negate()
            last[b] = q
            row[b] = (q, t)
        vals.append(row)
    for c in fc:
        b, k = walk["bone_of"](c)
        y = [(r[b][0] if k == "rotation_quaternion" else r[b][1])[c.array_index] for r in vals]
        c.keyframe_points.clear()
        c.keyframe_points.add(len(y))
        c.keyframe_points.foreach_set("co", np.array([v for p in zip(frames, y) for v in p], np.float32))
        for p in c.keyframe_points:
            p.interpolation = "LINEAR"
        c.update()


def rehearse(name):
    """Still pose -> movement -> enough repeats for the cloth to find its rhythm. Returns the first frame of the last pass."""
    rig, bones, src = setup()
    rows, info = cycle(name)
    lead = cycle("Idle")[0] if name in ONCE else rows
    n, still = len(rows), walk["local_pose"](src, 1)
    m = 1 if name in ONCE else max(3, math.ceil(128 / n) + 1)
    warm = 64 if name in ONCE else 0
    first = 45 + warm + (m - 1) * n
    frames = list(range(1, first + n + (0 if name in ONCE else 1)))
    out = []
    for f in frames:
        i = f - 45
        p = rows[i - warm] if name in ONCE and i >= warm else lead[(i - warm) % len(lead)] if name in ONCE else rows[i % n]
        w = min(1, max(0, (f - 20) / 24))
        w = w * w * (3 - 2 * w)
        out.append(p if w == 1 else {b: (still[b][0].slerp(p[b][0], w), still[b][1].lerp(p[b][1], w)) for b in p})
    a = bpy.data.actions.get("Take_" + name) or bpy.data.actions[walk["DST"]].copy()
    a.name = "Take_" + name
    write(a, frames, out)
    slot = rig.animation_data.action_slot
    rig.animation_data.action = a
    if rig.animation_data.action_slot is None:
        rig.animation_data.action_slot = a.slots[0]
    return first, frames[-1], info
