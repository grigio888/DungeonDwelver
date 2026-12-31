"""Puts the staff in the mage's right hand. Runs inside Blender.

    g = {}; exec(open(".../hold.py").read(), g); g["attach"]()
"""
import bpy, json
import numpy as np
from mathutils import Matrix, Vector

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_anim/"
STAFF, BONE = "magic crystal staff 3d model", "Staff"
MESH = "/var/home/ps5/Desktop/testing/art-source/mage_staff/staff.blend"


def new_mesh():
    """Swaps in the newest shape and paint of the staff."""
    o = bpy.data.objects[STAFF]
    old = o.data
    with bpy.data.libraries.load(MESH) as (a, b):
        b.meshes = ["Mage_Staff"]
    o.data = b.meshes[0]
    mats, pics = [m for m in old.materials if m], []
    for m in mats:
        pics += [n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
    if not old.users:
        bpy.data.meshes.remove(old)
    for k, box in ((mats, bpy.data.materials), (set(pics), bpy.data.images)):
        for x in k:
            if not x.users:
                box.remove(x)
    for i, m in enumerate(o.data.materials):
        m.name = ("Staff_Wood_Vines", "Staff_Crystal")[i]
    return len(o.data.polygons)


def bone(rig):
    """A bone in the palm that the staff hangs on; the game can use it for any weapon."""
    grip = json.load(open("/var/home/ps5/Desktop/testing/art-source/mage_staff/grip.json"))
    active, mode = bpy.context.view_layer.objects.active, rig.mode
    if active and active.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    e = rig.data.edit_bones
    b = e.get(BONE) or e.new(BONE)
    b.head = Vector(grip["point"])
    b.tail = b.head + Vector(grip["axis"]) * .12
    b.align_roll(Vector((-1, 0, 0)))
    b.parent, b.use_connect, b.use_deform = e["DEF-hand.R"], False, False
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.pose.bones[BONE].rotation_mode = "QUATERNION"
    bpy.context.view_layer.objects.active = active
    if mode != "OBJECT" and active == rig:
        bpy.ops.object.mode_set(mode=mode)


def keys(rig):
    """Replaces the right arm's keys in the movements that hold the staff."""
    d = np.load(HERE + "hold_keys.npz")
    for m in d["moves"]:
        a, Q = bpy.data.actions["Mage_" + str(m)], d[str(m) + "_q"].copy()
        for i in range(1, len(Q)):
            Q[i] *= np.where((Q[i] * Q[i - 1]).sum(-1, keepdims=True) < 0, -1, 1)
        Q = np.concatenate([Q, Q[:1] * np.sign((Q[:1] * Q[-1:]).sum(-1, keepdims=True))])
        fc = {(c.data_path, c.array_index): c for c in a.layers[0].strips[0].channelbags[0].fcurves}
        for j, b in enumerate(d["names"]):
            for i in range(4):
                c = fc[f'pose.bones["{b}"].rotation_quaternion', i]
                assert len(c.keyframe_points) == len(Q), (len(c.keyframe_points), len(Q))
                c.keyframe_points.foreach_set("co", np.stack([np.arange(1, len(Q) + 1), Q[:, j, i]], 1).astype(np.float32).ravel())
                c.update()
    return d["staff"]


def all_moves(path=HERE + "staff_keys.npz"):
    """Arms and staff in every animation (made by staff_moves.py), and the face that goes with them."""
    rig, d = bpy.data.objects["Mage_Rig"], np.load(path)
    h = {}
    exec(open(HERE + "fix_hand.py").read(), h)
    print("hands", h["once"]("R"), h["once"]("L"))
    rig.pose.bones[BONE].rotation_mode = "QUATERNION"
    done = {}
    for m in ("Idle", "Walk", "Jog", "Attack", "Spell", "Hurt", "Death"):
        a, loop = bpy.data.actions["Mage_" + m], m != "Death"
        bag = a.layers[0].strips[0].channelbags[0]
        fc = {(c.data_path, c.array_index): c for c in bag.fcurves}

        def write(path, i, y):
            c = fc.get((path, i))
            if c is None:
                c = bag.fcurves.new(path, index=i)
                if loop:
                    c.modifiers.new("CYCLES")
            if len(c.keyframe_points) != len(y):
                c.keyframe_points.clear()
                c.keyframe_points.add(len(y))
            c.keyframe_points.foreach_set("co", np.stack([np.arange(1, len(y) + 1), y], 1).astype(np.float32).ravel())
            for p in c.keyframe_points:
                p.interpolation = "LINEAR"
            c.update()
        if m not in d["moves"]:
            for i, v in enumerate((1., 0, 0, 0)):
                write(f'pose.bones["{BONE}"].rotation_quaternion', i, np.array([v]))
            for i in range(3):
                write(f'pose.bones["{BONE}"].location', i, np.array([0.]))
            continue
        Q, S = d[m + "_q"].copy(), d[m + "_staff"].copy()
        Q = np.concatenate([Q, S[:, None, 3:]], 1)
        for i in range(1, len(Q)):
            Q[i] *= np.where((Q[i] * Q[i - 1]).sum(-1, keepdims=True) < 0, -1, 1)
        L = S[:, :3]
        if loop:
            Q = np.concatenate([Q, Q[:1] * np.where((Q[:1] * Q[-1:]).sum(-1, keepdims=True) < 0, -1, 1)])
            L = np.concatenate([L, L[:1]])
        for j, b in enumerate([*d["names"], BONE]):
            for i in range(4):
                write(f'pose.bones["{b}"].rotation_quaternion', i, Q[:, j, i])
        for i in range(3):
            write(f'pose.bones["{BONE}"].location', i, L[:, i])
        done[m] = len(Q)
    g = {}
    exec(open(HERE + "install_moves.py").read(), g)
    for m in ("Jog",):                                # the face of a movement can change without making it anew
        a = bpy.data.actions["Mage_" + m]
        n = int(a.frame_end)
        for c in a.layers[0].strips[0].channelbags[0].fcurves:
            k = next((k for k in ("Eyes", "Brows", "Mouth") if c.data_path.endswith(f'["{k}"]')), None)
            if k:
                x = g["FACE"][m].get(k, [(1, 0)])
                x = x + [(n, x[0][1])]
                c.keyframe_points.clear()
                c.keyframe_points.add(len(x))
                c.keyframe_points.foreach_set("co", np.array(x, np.float32).ravel())
                for p in c.keyframe_points:
                    p.interpolation = "CONSTANT"
                c.update()
    return done


def attach(mesh=True):
    rig, o = bpy.data.objects["Mage_Rig"], bpy.data.objects[STAFF]
    if mesh:
        new_mesh()
    h = {}
    exec(open(HERE + "fix_hand.py").read(), h)
    print("right hand", h["once"]("R"))
    bone(rig)
    stand = Matrix(keys(rig).tolist())
    a = bpy.data.actions["Mage_Idle"]
    rig.animation_data.action, rig.animation_data.action_slot = a, a.slots[0]
    sc = bpy.context.scene
    sc.frame_set(1)
    # where the solver thinks the hand is, against where it really is (her shoulders were moved by hand a little)
    grip = json.load(open("/var/home/ps5/Desktop/testing/art-source/mage_staff/grip.json"))
    off = rig.pose.bones[BONE].head - stand @ Vector(grip["shaft_point"])
    off.z = 0
    o.parent, o.parent_type, o.parent_bone = rig, "BONE", BONE
    bpy.context.view_layer.update()
    o.matrix_world = rig.matrix_world @ Matrix.Translation(off) @ stand
    bpy.context.view_layer.update()
    return dict(hand_offset_mm=[round(x * 1000, 1) for x in off], staff_at=[round(x, 3) for x in o.matrix_world.translation], bones=len(rig.data.bones))
