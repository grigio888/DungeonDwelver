"""Works out how the mage's hat moves in every animation. Background Blender on a mage file; does not save the file.

    blender -b --factory-startup mage.blend --python hat_motion.py -- hat_keys.npz

The head's movement drives soft springs: the tip trails behind and overshoots, the brim flaps, the whole hat gives a
little. Loops are run until they repeat exactly. In Death the hat is a loose thing from FREE on: it falls off her head
when she hits the ground (simple physics against her head, her shoulder and the floor).
"""
import math
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_hat/"
w = {}
exec(open(HERE + "wear_hat.py").read(), w)
rig, sc = bpy.data.objects["Mage_Rig"], bpy.context.scene
print("WORN", w["wear"]())
rig.data.pose_position = "POSE"
B, TIPS, BRIM, FPS, SUB = rig.data.bones, w["TIPS"], w["BRIM"], 24, 8
UP = Vector((0, 0, 1))
# air: how fast she moves through it. beats: gusts per loop, always whole numbers so the loop closes
MOVES = dict(Idle=dict(air=.28, beats=(1, 2)), Walk=dict(air=.50, beats=(1, 2)), Jog=dict(air=1., beats=(1, 2)), Attack=dict(air=.15, beats=(1, 2)),
             Spell=dict(air=.35, beats=(2, 3)), Hurt=dict(air=.10, beats=(1, 2)), Death=dict(air=.05, beats=(3, 5)))
#            swings per second, damping, how much of the head's jolts it feels, furthest swing in degrees
TIP = [(4.2, .28, .70, 7), (3.2, .22, .80, 11), (2.4, .18, .85, 19), (1.9, .15, .85, 30)]
FLAP = dict(speed=3.4, damping=.20, feel=.75, up=17, down=8)
SEAT = dict(speed=5.0, damping=.35, feel=.18, most=2.2)      # the hat on her head
FREE = 53                                                    # frame of Death from which the hat is loose


def rest_step(b):
    return b.parent.matrix_local.inverted() @ b.matrix_local


def soft(v, m):
    return m * math.tanh(v / m)


def head_path(move):
    a = bpy.data.actions["Mage_" + move]
    rig.animation_data.action = a
    rig.animation_data.action_slot = a.slots[0]
    n = int(a.frame_end) - (move != "Death")
    out = []
    for f in range(1, n + 1):
        sc.frame_set(f)
        out.append((rig.pose.bones["DEF-head"].matrix.copy(), rig.pose.bones["DEF-upper_arm.L"].matrix.translation.copy(), rig.pose.bones["DEF-spine.003"].matrix.translation.copy()))
    return [x[0] for x in out], out


class Swing:
    """The end of a bone on a spring: x is how far it is from where it would be if it were stiff."""

    def __init__(self):
        self.x, self.v, self.goal, self.gv = Vector(), Vector(), None, None

    def push(self, goal, speed, damping, feel, extra, dt):
        if self.goal is None:
            self.goal, self.gv = goal.copy(), Vector()
        gv = (goal - self.goal) / dt
        ga = (gv - self.gv) / dt
        self.goal, self.gv = goal.copy(), gv
        k = 2 * math.pi * speed
        self.v += (-self.x * k * k - self.v * 2 * damping * k - ga * feel + extra) * dt
        self.x += self.v * dt


def turned(base, d):
    """The bone at `base` turned the short way until it points along d."""
    y = (base.to_3x3() @ Vector((0, 1, 0))).normalized()
    return Matrix.Translation(base.translation) @ (y.rotation_difference(d).to_matrix() @ base.to_3x3()).to_4x4()


def simulate(move, head, given=None):
    """Local turns of all hat bones per frame. given: matrices of DEF-hat where it is not carried by the head."""
    c, n, loop = MOVES[move], len(head), move != "Death"
    laps, dt = (max(3, math.ceil(160 / n)) if loop else 1), 1 / FPS / SUB
    S = {b: Swing() for b in w["NAMES"]}
    q = np.zeros((n, len(w["NAMES"]), 4))
    q[..., 0] = 1
    L, most = np.zeros((n, 3)), {b: 0. for b in w["NAMES"]}
    st = {b: rest_step(B[b]) for b in w["NAMES"]}
    rest_up = {b: (B[b].matrix_local.to_3x3() @ Vector((0, 0, 1))).normalized() for b in w["NAMES"]}
    H0 = B["DEF-hat"].matrix_local.to_3x3().inverted()
    first = None
    for i in range(n * laps):
        f = i % n
        a, b = head[(i - 1) % n if loop else max(f - 1, 0)], head[f]
        for j in range(SUB):
            t = (j + 1) / SUB
            H = Matrix.LocRotScale(a.translation.lerp(b.translation, t), a.to_quaternion().slerp(b.to_quaternion(), t), None)
            time = (f + t) / n
            gust = lambda p: .6 * math.sin(2 * math.pi * c["beats"][0] * time + p) + .4 * math.sin(2 * math.pi * c["beats"][1] * time + 1.7 * p + 1)
            # the hat as a whole
            base, name = H @ st["DEF-hat"], "DEF-hat"
            loose = given is not None and given[f] is not None
            if loose:
                p0 = given[f - 1] if given[f - 1] is not None else base
                P = Matrix.LocRotScale(p0.translation.lerp(given[f].translation, t), p0.to_quaternion().slerp(given[f].to_quaternion(), t), None)
            else:
                y, length = (base.to_3x3() @ Vector((0, 1, 0))).normalized(), .25
                s = S[name]
                s.push(base.translation + y * length, SEAT["speed"], SEAT["damping"], SEAT["feel"], Vector((0, c["air"] * 1.5, 0)), dt)
                d = y * length + s.x
                ang = math.degrees(y.angle(d))
                P = turned(base, y.slerp(d.normalized(), soft(ang, SEAT["most"]) / ang) if ang > 1e-4 else y)
            now = {name: base.inverted() @ P}
            turn = P.to_3x3() @ H0                          # how the hat is turned from its rest pose
            sag = turn.transposed() @ -UP + UP               # gravity as the hat feels it, compared with standing upright
            # tip
            up = P
            for k, tip in enumerate(TIPS):
                sp, da, fe, lim = TIP[k]
                base = up @ st[tip]
                y, length = (base.to_3x3() @ Vector((0, 1, 0))).normalized(), B[tip].length
                extra = Vector((0, 1, .12)) * c["air"] * (5 + 4 * gust(k * -.7)) * (k + 1) / 4 + turn @ Vector((1, 0, 0)) * gust(1.3 - k * .8) * (1.1 + 2.2 * c["air"]) * (k + 1) / 4 + turn @ sag * 3.2 * (k + 1) / 4
                s = S[tip]
                s.push(base.translation + y * length, sp, da, fe * (1 if k == 0 else .62), extra, dt)
                d = y * length + s.x
                ang = math.degrees(y.angle(d))
                if ang > 1e-4:
                    new = soft(ang, lim)
                    d = y.slerp(d.normalized(), new / ang)
                    if new < ang * .93:
                        s.x, s.v = s.x.lerp(d * length - y * length, .35), s.v * .97
                up = turned(base, d if ang > 1e-4 else y)
                now[tip] = base.inverted() @ up
                most[tip] = max(most[tip], math.degrees(now[tip].to_quaternion().angle))
            # brim: only flaps up and down
            for name, a_ in BRIM:
                base = P @ st[name]
                y, z, length = (base.to_3x3() @ Vector((0, 1, 0))).normalized(), (base.to_3x3() @ Vector((0, 0, 1))).normalized(), B[name].length
                s = S[name]
                face = math.cos(math.radians(a_))             # 1 at the front, where the wind gets under it
                lift = c["air"] * (3.2 * face + 1.2 + 2.2 * gust(-math.radians(a_))) + .5 * gust(math.radians(a_)) + (turn @ sag).dot(z) * 2.4
                s.push(base.translation + y * length, FLAP["speed"], FLAP["damping"], FLAP["feel"], z * lift, dt)
                h = s.x.dot(z)
                s.x, s.v = z * h, z * s.v.dot(z)
                ang = math.degrees(math.atan2(h, length))
                ang = soft(ang, FLAP["up"]) if ang > 0 else -soft(-ang, FLAP["down"])
                ang = max(ang, -.5) if loose else ang      # the floor holds it up
                now[name] = Matrix.Rotation(math.radians(ang), 4, "X")
                most[name] = max(most[name], abs(ang))
        if i >= n * (laps - 1):
            for k, name in enumerate(w["NAMES"]):
                q[f, k] = now[name].to_quaternion()
            L[f] = now["DEF-hat"].translation
        if i == n * (laps - 1) - 1:
            first = [now[x].to_quaternion() for x in w["NAMES"]]
    gap = max(math.degrees(x.rotation_difference(Quaternion(q[-1, k])).angle % 6.2831) for k, x in enumerate(first)) if first else 0
    return q, L, dict(open_loop_deg=round(gap, 3), most={k[8:] or "hat": round(v) for k, v in most.items()})


OFF, AIR, SPIN, GRIP, HARD = 54, 2.5, 5., .7, 60             # drag on the falling hat, on its spin, friction, how little it bounces


KICK, KX, KZ, KW = 55, 2.4, 1.1, -3.        # the bounce it gets when she hits the ground: frame, along, up, turn back upright


def fall(path, talk=True):
    """The hat after FREE: a rigid thing that rests on her head until the ground throws it off."""
    m = bpy.data.objects["Mage_Hat"].data
    R0 = B["DEF-hat"].matrix_local
    V = np.array([R0.inverted() @ v.co for v in m.vertices])
    N = np.array([R0.to_3x3().inverted() @ v.normal for v in m.vertices])
    mid = V.mean(0)
    mid[1] -= .02
    V = V - mid
    I = np.diag((V[:, None] ** 2).sum(-1).mean(0).sum() - (V ** 2).mean(0))
    st = rest_step(B["DEF-hat"])
    pose = [np.array(p[0] @ st) for p in path]
    head_c = np.array(B["DEF-head"].matrix_local.inverted() @ Vector((0, .012, 1.60)))      # middle of the skull
    crown_c = np.array(B["DEF-head"].matrix_local.inverted() @ Vector((0, .008, 1.625)))
    n, sub, dt = len(path), 60, 1 / FPS / 60
    k0 = FREE - 1
    R = pose[k0][:3, :3].copy()
    x = pose[k0][:3, 3] + R @ mid
    v = (x - (pose[k0 - 1][:3, 3] + pose[k0 - 1][:3, :3] @ mid)) * FPS
    dq = Matrix((pose[k0][:3, :3] @ pose[k0 - 1][:3, :3].T).tolist()).to_quaternion()
    om = np.array(dq.axis) * dq.angle * FPS
    out = [None] * (k0 + 1)
    rest = 0
    for f in range(k0 + 1, n):
        a, b = path[f - 1], path[f]
        if f + 1 == KICK:
            v, om = np.array((KX, v[1] * .3, KZ)), np.array((om[0] * .3, KW, om[2] * .3))
        for j in range(sub):
            t = (j + 1) / sub
            ball, grow = [], min(1, max(0, (f + t - OFF) / 6))       # from OFF on her loose hair pushes the hat away
            for c, r in ((head_c, .128 + .032 * grow), (crown_c, .118 + .040 * grow)):
                p0, p1 = np.array(a[0] @ Vector(c)), np.array(b[0] @ Vector(c))
                ball.append((p0 * (1 - t) + p1 * t, (p1 - p0) * FPS, r))
            for s_, r in ((1, .085), (2, .12)):
                p0, p1 = np.array(a[s_]), np.array(b[s_])
                ball.append((p0 * (1 - t) + p1 * t, (p1 - p0) * FPS, r))
            arm = V @ R.T
            P = x + arm
            U = v + np.cross(om, arm)
            F, T = np.array((0, 0, -9.81)), np.zeros(3)
            # floor
            for hit, dep, nor, ref in [(P[:, 2] < 0, -P[:, 2], np.array((0, 0, 1.)), np.zeros(3))] + [(np.linalg.norm(P - c, axis=1) < r, r - np.linalg.norm(P - c, axis=1), None, u) for c, u, r in ball]:
                if not hit.any():
                    continue
                q = arm[hit]
                nn = np.tile(nor, (len(q), 1)) if nor is not None else (lambda e: e / np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-6))(P[hit] - next(c for c, u, r in ball if u is ref))
                rel = U[hit] - ref
                vn = (rel * nn).sum(1)
                fn = np.maximum(0, 2600 * dep[hit] - HARD * vn) / (len(q) + 2)
                vt = rel - vn[:, None] * nn
                sp = np.linalg.norm(vt, axis=1)
                mu = GRIP if nor is not None else .25
                fo = fn[:, None] * nn - (mu * fn * np.minimum(1, sp / .08) / np.maximum(sp, 1e-6))[:, None] * vt
                F = F + fo.sum(0)
                T = T + np.cross(q, fo).sum(0)
            v = (v + F * dt) * (1 - AIR * dt)
            Iw = R @ I @ R.T
            om = (om + np.linalg.solve(Iw, T - np.cross(om, Iw @ om)) * dt) * (1 - SPIN * dt)
            sp = np.linalg.norm(om)
            if sp > 14:
                om *= 14 / sp
            x = x + v * dt
            ang = np.linalg.norm(om) * dt
            if ang > 1e-9:
                R = np.array(Quaternion(Vector(om), ang).to_matrix()) @ R
                u_, _, vt_ = np.linalg.svd(R)
                R = u_ @ vt_
        A = Matrix(R.tolist()).to_4x4()
        A.translation = Vector(x - R @ mid)
        out.append(A)
    # it comes to rest: the last trembling is taken out
    speed = [(out[i].translation - out[i - 1].translation).length * 1000 + math.degrees(out[i].to_quaternion().rotation_difference(out[i - 1].to_quaternion()).angle) for i in range(k0 + 2, n)]
    still = next((i + k0 + 2 for i in range(len(speed)) if max(speed[i:]) < .8), n - 1)
    end = out[still]
    for i in range(still, n):
        out[i] = end.copy()
    for i in range(k0 + 1, n):                            # nothing sinks into the floor
        z = float((np.array(out[i].to_3x3()) @ (V + mid).T)[2].min() + out[i].translation.z)
        if z < 0 and (i < still or i == still):
            out[i].translation.z -= z
        elif i > still:
            out[i] = out[still].copy()
    end = out[still]
    if not talk:
        return still + 1, end, out
    print("FALL rests from frame", still + 1, "at", [round(c, 2) for c in end.translation], "leaning", round(math.degrees((end.to_3x3() @ Vector((0, 1, 0))).angle(UP))), "deg; lowest mm", round(float((np.array(end.to_3x3()) @ (V + mid).T)[2].min() + end.translation.z) * 1000))
    for i in range(k0, min(n, still + 1), 3):
        if out[i]:
            print("   fall", i + 1, "at", [round(c, 2) for c in out[i].translation], "up", [round(c, 2) for c in out[i].to_3x3() @ Vector((0, 1, 0))], "head", [round(c, 2) for c in path[i][0].translation])
    return out


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    res = dict(names=np.array(w["NAMES"]), moves=np.array(list(MOVES)))
    for m in MOVES:
        head, path = head_path(m)
        given = fall(path) if m == "Death" else None
        q, L, info = simulate(m, head, given)
        on = np.ones(len(head))
        if given:                                      # the hair springs back once the hat has left her head
            st = rest_step(B["DEF-hat"])
            off = np.array([0 if g is None else (g.translation - (h @ st).translation).length for g, h in zip(given, head)])
            on = 1 - np.clip((off - .05) / .10, 0, 1)
            print("   hat off her head cm", (off[FREE - 1:FREE + 30:2] * 100).round(1).tolist())
        res[m + "_q"], res[m + "_l"], res[m + "_on"] = q, L, on
        t = np.degrees(2 * np.arccos(np.clip(np.abs((q[1:] * q[:-1]).sum(-1)), 0, 1)))
        print("HAT", m, "frames", len(head), info, "fastest deg per frame", round(float(t.max()), 1))
    np.savez_compressed(a[0], **res)
