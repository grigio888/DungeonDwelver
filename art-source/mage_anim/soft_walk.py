"""Turns the mage's test walk into a softer, more feminine one. Runs inside Blender.

    g = {}; exec(open(".../soft_walk.py").read(), g); g["build"]()

Reads the action "Mage_WalkTest" (never changed) and writes "Mage_Walk_Soft": same length, same
32-frame step cycle, same still pose at the start so the cloth can settle.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

SRC, DST = "Mage_WalkTest", "Mage_Walk_Soft"
CYCLE, FIRST = 32, 60                   # frames per two steps; a clean cycle starts here
MID_L = 58.5                            # the left foot carries her weight at this frame
BLEND = (20, 44)                        # still pose -> walk

STYLE = dict(
    hip_sway=.026, hip_roll=6.5, hip_yaw=6.0, hip_height=.837, hip_bob=.45,
    chest_pitch=4.0, chest_roll=2.4, chest_yaw=.55, head_pitch=1.5, head_tilt=1.2,
    foot_x=.054, pass_out=.022, stride=.76, stride_centre=.045, lift=.55, foot_pitch=.85, toe_out=3.0,
    arm_out=3.5, arm_swing=.60, arm_forward=1.5, elbow=17.0, elbow_swing=4.0, fore_out=15.0, wrist=10.0,
)

CURL = dict(index=.18, middle=.30, ring=.36, pinky=.30, thumb=.45)    # how much of the old fist is left
rad = math.radians
rot = lambda deg, axis: Matrix.Rotation(rad(deg), 3, axis)


def curves(action, rig):
    slot = rig.animation_data.action_slot
    strip = action.layers[0].strips[0]
    bag = strip.channelbag(slot) if slot else None
    return (bag or strip.channelbags[0]).fcurves


def bone_of(c):
    return c.data_path.split('"')[1], c.data_path.rsplit(".", 1)[-1]


def local_pose(fc, f):
    d = {}
    for c in fc:
        b, k = bone_of(c)
        d.setdefault(b, {}).setdefault(k, {})[c.array_index] = c.evaluate(f)
    out = {}
    for b, v in d.items():
        q, t = v.get("rotation_quaternion"), v.get("location")
        out[b] = (Quaternion([q[i] for i in range(4)]).normalized() if q else Quaternion(), Vector([t.get(i, 0) for i in range(3)]) if t else Vector())
    return out


def rest_step(b):
    return b.parent.matrix_local.inverted() @ b.matrix_local if b.parent else b.matrix_local.copy()


def forward(bones, loc):
    m = {}
    for b in bones:
        q, t = loc.get(b.name, (Quaternion(), Vector()))
        base = m[b.parent.name] @ rest_step(b) if b.parent else rest_step(b)
        m[b.name] = base @ Matrix.Translation(t) @ q.to_matrix().to_4x4()
    return m


def align(a, b):
    return a.normalized().rotation_difference(b.normalized()).to_matrix()


def turn(m, rest):
    """How far a bone is rotated from its rest pose, in body space."""
    return m.to_3x3() @ rest.matrix_local.to_3x3().inverted()


def blend(a, b, t):
    return a.to_quaternion().slerp(b.to_quaternion(), t).to_matrix()


def soften(bones, old, f, s, info):
    """One frame of the new walk as local rotations, from the old frame's bone matrices."""
    B = {b.name: b for b in bones}
    ph = 2 * math.pi * (f - MID_L) / CYCLE
    new = {}

    def put(name, r=None, at=None, amount=1):
        """Place a bone: r is its rotation from rest in body space; None keeps the old local rotation."""
        b = B[name]
        base = new[b.parent.name] @ rest_step(b) if b.parent else rest_step(b)
        if r is None:
            keep = (old[b.parent.name] @ rest_step(b)).inverted() @ old[name] if b.parent else base.inverted() @ old[name]
            new[name] = base @ Quaternion().slerp(keep.to_quaternion(), amount).to_matrix().to_4x4()
        else:
            new[name] = Matrix.Translation(at if at is not None else base.translation) @ (r @ b.matrix_local.to_3x3()).to_4x4()

    put("root")
    # hips: over the standing foot, that side up, the stepping side turned forward
    hip_old = old["DEF-hips"].translation
    hips = rot(-s["hip_yaw"] * math.cos(ph + 2 * math.pi * 6.5 / CYCLE), "Z") @ rot(-s["hip_roll"] * math.cos(ph + .15), "Y")
    at = Vector((s["hip_sway"] * math.cos(ph - .2), hip_old.y, s["hip_height"] + s["hip_bob"] * (hip_old.z - .845)))
    put("DEF-hips", hips, at)
    # back: upright, shoulders gently countering the hips
    co = turn(old["DEF-spine.003"], B["DEF-spine.003"]).to_euler("XYZ")
    chest = rot(s["chest_yaw"] * math.degrees(co.z), "Z") @ rot(s["chest_roll"] * math.cos(ph - .1), "Y") @ rot(s["chest_pitch"] + .25 * (math.degrees(co.x) - 18), "X")
    put("DEF-spine.001", blend(hips, chest, .30))
    put("DEF-spine.002", blend(hips, chest, .68))
    put("DEF-spine.003", chest)
    head = rot(.2 * math.degrees(co.z), "Z") @ rot(-s["head_tilt"] * math.cos(ph - .5), "Y") @ rot(s["head_pitch"] + .8 * math.cos(2 * ph), "X")
    put("DEF-neck", blend(chest, head, .5))
    put("DEF-head", head)

    for side, sg in (("L", 1), ("R", -1)):
        n = lambda k: f"DEF-{k}.{side}"
        # ---- arms
        put(n("shoulder"))
        up = old[n("forearm")].translation - old[n("upper_arm")].translation
        out = math.degrees(math.atan2(sg * up.x, math.hypot(up.y, up.z)))
        swing = math.degrees(math.atan2(-up.y, -up.z))
        info.setdefault("swing" + side, []).append(swing)
        info.setdefault("out" + side, []).append(out)
        mean = info["mean" + side]
        sw = s["arm_forward"] + s["arm_swing"] * (swing - mean)
        o = rad(out + s["arm_out"])
        d_up = Vector((sg * math.sin(o), -math.sin(rad(sw)) * math.cos(o), -math.cos(rad(sw)) * math.cos(o)))
        put(n("upper_arm"), align(up, d_up) @ turn(old[n("upper_arm")], B[n("upper_arm")]))
        fore = old[n("hand")].translation - old[n("forearm")].translation
        fs = sw + s["elbow"] + s["elbow_swing"] * (swing - mean) / 20
        fo = rad(s["fore_out"])
        d_fo = Vector((sg * math.sin(fo), -math.sin(rad(fs)) * math.cos(fo), -math.cos(rad(fs)) * math.cos(fo)))
        turn_f = align(fore, d_fo)
        put(n("forearm"), turn_f @ turn(old[n("forearm")], B[n("forearm")]))
        # hand trails the arm a little, fingers slightly up and away from the body
        axis = d_fo.cross(Vector((sg * .8, -.35, .5))).normalized()
        lag = s["wrist"] - .35 * (swing - mean)
        put(n("hand"), Matrix.Rotation(rad(lag), 3, axis) @ turn_f @ turn(old[n("hand")], B[n("hand")]))
        for b in bones:
            k = next((k for k in CURL if k in b.name), None)
            if k and b.name.endswith("." + side):
                put(b.name, amount=CURL[k])
        # ---- legs: decide where the ball of the foot goes, then bend the leg to reach it
        ball = old[n("toe")].translation
        ground = B[n("toe")].head_local.z
        lifted = min(1, max(0, ball.z - .02) / .12)              # the stepping foot swings around the standing one
        tgt = Vector((sg * (s["foot_x"] + s["pass_out"] * lifted) + .3 * (ball.x - sg * .112), 0, 0))
        tgt.y = s["stride_centre"] + s["stride"] * (ball.y + .12 - s["stride_centre"]) - .12
        tgt.z = ground + max(0, ball.z - ground) * s["lift"]
        fr = turn(old[n("foot")], B[n("foot")]).to_euler("XYZ")
        foot = rot(sg * s["toe_out"], "Z") @ rot(math.degrees(fr.x) * s["foot_pitch"], "X")
        ankle = tgt - foot @ (B[n("toe")].head_local - B[n("foot")].head_local)
        heel = ankle + foot @ (Vector((B[n("foot")].head_local.x, .078, .002)) - B[n("foot")].head_local)
        ankle.z += max(0, .002 - heel.z)                         # and the heel out of the floor
        th, sh = B[n("shin")].head_local - B[n("thigh")].head_local, B[n("foot")].head_local - B[n("shin")].head_local
        h = (new["DEF-hips"] @ rest_step(B[n("thigh")])).translation
        l1, l2, v = th.length, sh.length, ankle - h
        info.setdefault("reach", []).append(v.length / (l1 + l2))
        dist = min(v.length, (l1 + l2) * .9985)
        u = v.normalized()
        c = (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)
        pole = Vector((sg * .05, -1, 0))
        pole = (pole - u * pole.dot(u)).normalized()
        knee = h + u * (l1 * c) + pole * (l1 * math.sqrt(max(0, 1 - c * c)))
        put(n("thigh"), align(th, knee - h))
        put(n("shin"), align(sh, h + u * dist - knee))
        put(n("foot"), foot)
        toe = turn(old[n("toe")], B[n("toe")]).to_euler("XYZ")
        pitch = math.degrees(toe.x) * s["foot_pitch"]
        room = new[n("foot")] @ rest_step(B[n("toe")])          # keep the toe tip out of the floor
        dip = math.degrees(math.asin(min(1, max(0, room.translation.z - .010) / B[n("toe")].length)))
        put(n("toe"), rot(sg * s["toe_out"], "Z") @ rot(min(pitch, dip), "X"))
        info.setdefault("ball" + side, []).append(tuple(new[n("toe")].translation))
        info.setdefault("ankle" + side, []).append(tuple(new[n("foot")].translation))

    loc = {}
    for b in bones:
        base = new[b.parent.name] @ rest_step(b) if b.parent else rest_step(b)
        m = base.inverted() @ new[b.name]
        loc[b.name] = (m.to_quaternion(), m.translation if b.name == "DEF-hips" else Vector())
    return loc


def build(**changes):
    s = {**STYLE, **changes}
    rig = bpy.data.objects["Mage_Rig"]
    bones = list(rig.data.bones)
    src = curves(bpy.data.actions[SRC], rig)
    old = [forward(bones, local_pose(src, FIRST + i)) for i in range(CYCLE)]
    info = {}
    for side in "LR":
        a = [m[f"DEF-forearm.{side}"].translation - m[f"DEF-upper_arm.{side}"].translation for m in old]
        info["mean" + side] = float(np.mean([math.degrees(math.atan2(-v.y, -v.z)) for v in a]))
    cyc = [soften(bones, m, FIRST + i, s, info) for i, m in enumerate(old)]

    dst = bpy.data.actions.get(DST)
    if not dst:
        dst = bpy.data.actions[SRC].copy()
        dst.name = DST
        dst.use_fake_user = True
    fc = curves(dst, rig)
    frames = [k.co.x for k in fc[0].keyframe_points]
    still = local_pose(src, 1)
    vals, last = [], {}
    for f in frames:
        w = min(1, max(0, (f - BLEND[0]) / (BLEND[1] - BLEND[0])))
        w = w * w * (3 - 2 * w)
        walk, row = cyc[int(round(f - FIRST)) % CYCLE], {}
        for b, (q0, t0) in still.items():
            q1, t1 = walk[b]
            q = q0.slerp(q1, w)
            if b in last and last[b].dot(q) < 0:
                q = -q
            last[b] = q
            row[b] = (q, t0.lerp(t1, w))
        vals.append(row)
    for c in fc:
        b, k = bone_of(c)
        if b not in vals[0]:             # hair: made by hair_motion.py
            continue
        y = [(r[b][0] if k == "rotation_quaternion" else r[b][1])[c.array_index] for r in vals]
        n = len(y)
        c.keyframe_points.foreach_set("co", np.array([v for p in zip(frames, y) for v in p], np.float32))
        for p in c.keyframe_points:
            p.interpolation = "LINEAR"
        c.update()
    slot = rig.animation_data.action_slot
    rig.animation_data.action = dst
    if slot and rig.animation_data.action_slot is None:
        rig.animation_data.action_slot = dst.slots[0]
    return info
