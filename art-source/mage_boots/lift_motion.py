"""Works out how much her boots raise her in every frame, and what has to follow. Background Blender on a copy of the
mage whose movements do NOT have the lift yet (v22):   blender -b --factory-startup v22.blend --python lift_motion.py -- lift.npz

Loops: her hips go up by what the soles need. The staff still stands on the ground, so it slides down in her hand.
Death: the lift fades while she drops to her knees; from then on her shins lift the boots clear of the floor.
"""
import bpy, json, math, sys
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_boots/"
OUT = sys.argv[sys.argv.index("--") + 1]
MOVES = ("Idle", "Walk", "Jog", "Attack", "Spell", "Hurt", "Death")
KNEES = 24                                          # frame of Death by which the lift is gone
g = {}
exec(open(HERE + "wear_boots.py").read(), g)
g["wear"]()
rig, sc = bpy.data.objects["Mage_Rig"], bpy.context.scene
B, P = rig.data.bones, rig.pose.bones
staff, boots = bpy.data.objects["magic crystal staff 3d model"], bpy.data.objects["Mage_Boots"]
grip = Vector(json.load(open(HERE + "../mage_staff/grip.json"))["shaft_point"])
low = min((v.co for v in staff.data.vertices), key=lambda c: c.z)
sole = Vector((grip.x, grip.y, low.z))              # end of the shaft


def skin(side):
    names = [v.name for v in boots.vertex_groups]
    vs = [v for v in boots.data.vertices if (v.co.x > 0) == (side == "L")]
    W = np.zeros((len(vs), len(names)))
    for i, v in enumerate(vs):
        for q in v.groups:
            W[i, q.group] = q.weight
    use = [j for j in range(len(names)) if W[:, j].sum() > 0]
    W = W[:, use] / W[:, use].sum(1, keepdims=True)
    return np.array([[*v.co, 1] for v in vs]), W, [names[j] for j in use]


SK = {s: skin(s) for s in "LR"}
REST = {b.name: np.array(b.matrix_local.inverted()) for b in B}


def lowest(side, pose):
    X, W, N = SK[side]
    M = np.array([np.array(pose[n]) @ REST[n] for n in N])
    return float(np.einsum("ij,jkl,il->ik", W, M, X)[:, 2].min())


def local(name, parent, m):
    """Rotation key that puts a bone in this place, its parent being there."""
    q = (parent @ B[B[name].parent.name].matrix_local.inverted() @ B[name].matrix_local).inverted() @ m
    return q.to_quaternion()


def smooth(y, s, loop):
    k = np.arange(-8, 9)
    w = np.exp(-.5 * (k / s) ** 2)
    return np.convolve(np.pad(y, 8, mode="wrap" if loop else "edge"), w / w.sum(), "valid")


def at(m, q):
    n = q.to_matrix().to_4x4()
    n.translation = m
    return n


def leg(side, pose, L, up, knee):
    """Her leg with the hips L higher and the ankle `up` higher. knee 1: the knee gives way, 0: only the shin turns."""
    T, S, F, E = (pose[f"DEF-{n}.{side}"] for n in ("thigh", "shin", "foot", "toe"))
    lift = Vector((0, 0, L))
    H, K, A = T.translation + lift, S.translation + lift, F.translation + Vector((0, 0, up))
    axis = (S.translation - T.translation).cross(F.translation - S.translation).normalized()
    a, b = (S.translation - T.translation).length, (F.translation - S.translation).length
    # two bones to the new ankle, in the plane of the old leg
    d = A - H
    r = min(d.length, (a + b) * .9995)
    u = d.normalized()
    side_ = u.cross(axis).normalized()
    if side_.dot(K - H) < 0:
        side_ = -side_
    x = (a * a - b * b + r * r) / (2 * r)
    K1 = H + u * x + side_ * math.sqrt(max(a * a - x * x, 0))
    turn = Quaternion().slerp((K - H).rotation_difference(K1 - H), knee)
    T1 = at(H, turn @ T.to_quaternion())
    K2 = H + turn @ (K - H)
    if knee > .999:
        A2 = H + u * r
    else:                                            # the shin turns about the knee until the ankle is high enough
        s = K2 + (turn @ (F.translation - S.translation)) - K2
        best = min((abs((Quaternion(axis, t) @ s).z + K2.z - A.z) + abs(t) * 1e-4, t) for t in np.linspace(-1.2, 1.2, 4801))
        A2 = K2 + Quaternion(axis, best[1]) @ s
    S1 = at(K2, (S.to_quaternion() @ Vector((0, 1, 0))).rotation_difference(S.to_quaternion() @ Vector((0, 1, 0))) @ ((F.translation - S.translation).rotation_difference(A2 - K2) @ S.to_quaternion()))
    F1 = at(A2, F.to_quaternion())
    E1 = F1 @ F.inverted() @ E
    return {f"DEF-{n}.{side}": m for n, m in (("thigh", T1), ("shin", S1), ("foot", F1), ("toe", E1))}


out = {}
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_viewport = o is not staff
for m in MOVES:
    act, loop = bpy.data.actions["Mage_" + m], m != "Death"
    rig.animation_data.action, rig.animation_data.action_slot = act, act.slots[0]
    n = int(act.frame_end) - loop
    poses, need, rods = [], [], []
    for f in range(1, n + 1):
        sc.frame_set(f)
        poses.append({p.name: p.matrix.copy() for p in P if p.name.startswith("DEF-") or p.name == "Staff"})
        need.append([-lowest(s, poses[-1]) for s in "LR"])
        rods.append(rig.matrix_world.inverted() @ staff.matrix_world)
    need = np.array(need)
    if loop:
        L = smooth(need.max(1), 1.3, True)
    else:
        t = np.clip((np.arange(n) - 11) / (KNEES - 12), 0, 1)               # up on her feet until they give way
        L = smooth(np.where(np.arange(n) < 13, need.max(1), need.max(1)[12]), 1., False) * (1 - t * t * (3 - 2 * t))
        up = np.stack([smooth(np.array([max(need[max(i - 1, 0):i + 2, j].max(), 0) for i in range(n)]), 1., False) for j in range(2)], 1)
        t = np.clip((np.arange(n) - 10) / 3, 0, 1)[:, None]
        up = L[:, None] * (1 - t) + up * t
        legs = {k: [] for s in "LR" for k in (f"DEF-thigh.{s}", f"DEF-shin.{s}", f"DEF-foot.{s}")}
    q, l, foot, sink, slid = [], [], [], [], []
    for i, (p, rod) in enumerate(zip(poses, rods)):
        lift = Vector((0, 0, L[i]))
        new = {k: Matrix.Translation(lift) @ v for k, v in p.items()}
        if not loop:
            knee = 1 - np.clip((i + 1 - 13) / 7, 0, 1)
            for j, s in enumerate("LR"):
                if i < 100:
                    new.update(leg(s, p, L[i], up[i, j], float(knee)))
                for k, par in (("thigh", "DEF-hips"), ("shin", f"DEF-thigh.{s}"), ("foot", f"DEF-shin.{s}")):
                    legs[f"DEF-{k}.{s}"].append(local(f"DEF-{k}.{s}", new[par], new[f"DEF-{k}.{s}"]))
        sink.append([lowest(s, new) * 1000 for s in "LR"])
        # the staff: its end stays as high as it was near the ground, and goes up with her when she carries it
        end, hold = rod @ sole, rod @ grip
        a = np.clip((end.z - .07) / .25, 0, 1) if loop else 0.
        end2, hold2 = end + lift * (a * a * (3 - 2 * a)), hold + lift
        turn = (hold - end).rotation_difference(hold2 - end2) if L[i] > 1e-5 else Quaternion()
        old = p["Staff"]
        S = at(end2 + turn @ (old.translation - end), turn @ old.to_quaternion())
        basis = (new["DEF-hand.R"] @ B["DEF-hand.R"].matrix_local.inverted() @ B["Staff"].matrix_local).inverted() @ S
        q.append(basis.to_quaternion()), l.append(basis.translation)
        foot.append(end2.z * 1000), slid.append((math.degrees(turn.angle), ((hold2 - end2).length - (hold - end).length) * 1000))
    out[m], out[m + "_staff_q"], out[m + "_staff_l"] = L, np.array(q), np.array(l)
    if not loop:
        out["legs"] = np.array(list(legs))
        out["legs_q"] = np.array([legs[k] for k in legs])
    sink, slid, z = np.array(sink), np.array(slid), max(1, n // 16)
    print("LIFT", m, "mm", (L[::z] * 1000).round().astype(int).tolist(), "| lowest sole", sink.min(1).min().round(1), "to", sink.min(1).max().round(1), "| staff end", round(min(foot), 1), "slides mm", slid[:, 1].max().round(), "turns deg", slid[:, 0].max().round(1))
    if not loop:
        print("SOLE L", sink[:60:2, 0].round().astype(int).tolist()), print("SOLE R", sink[:60:2, 1].round().astype(int).tolist()), print("ANKLE UP", (up[:60:2, 0] * 1000).round().astype(int).tolist())
        x = out["legs_q"]
        dq = np.degrees(2 * np.arccos(np.clip(np.abs((x[:, 1:] * x[:, :-1]).sum(-1)), 0, 1)))
        print("TURN per frame", {k: (round(float(v.max())), int(v.argmax()) + 1) for k, v in zip(legs, dq)})
np.savez(OUT, moves=np.array(MOVES), **out)
