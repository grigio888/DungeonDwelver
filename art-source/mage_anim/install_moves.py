"""Puts the finished animations on the mage. Runs inside Blender.

    g = {}; exec(open(".../install_moves.py").read(), g); g["install"]()

Reads mage_moves.npz (made by make_keys.py). The robe then moves with bones, so the cloth simulation is switched
off (not deleted). Loops repeat forever by themselves; Mage_Death plays once.
"""
import bpy
import numpy as np
from mathutils import Vector

KEYS = "/var/home/ps5/Desktop/testing/art-source/mage_anim/mage_moves.npz"
ONCE = {"Death"}
OLD = ("Mage_WalkTest", "Mage_Walk_Soft")
# face pictures by frame. Eyes: 1 half 2 closed 4 angry 5 hurt; brows: 2 angry 3 hurt; mouth: 3 hurt 4 "ah" 5 "oh". 0 = whatever Mage_Face is set to
FACE = dict(
    Idle=dict(Eyes=[(1, 0), (39, 1), (40, 2), (42, 1), (43, 0)]),
    Walk={}, Jog=dict(Eyes=[(1, 5)]),
    Attack=dict(Brows=[(1, 0), (6, 2), (23, 0)], Mouth=[(1, 0), (11, 4), (18, 0)]),
    Spell=dict(Eyes=[(1, 0), (10, 1), (11, 2), (28, 1), (30, 0)], Brows=[(1, 0), (31, 2), (52, 0)], Mouth=[(1, 0), (33, 5), (38, 4), (48, 0)]),
    Hurt=dict(Eyes=[(1, 0), (3, 5), (16, 1), (18, 0)], Brows=[(1, 0), (3, 3), (22, 0)], Mouth=[(1, 0), (3, 4), (8, 3), (20, 0)]),
    Death=dict(Eyes=[(1, 0), (3, 1), (5, 2), (9, 1), (19, 2), (24, 1), (48, 2)], Brows=[(1, 0), (3, 3), (62, 0)], Mouth=[(1, 0), (3, 4), (10, 3), (56, 0)]),
)


def bones(rig, d):
    active, mode = bpy.context.view_layer.objects.active, rig.mode
    if active and active.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    e = rig.data.edit_bones
    for b in [b for b in e if b.name.startswith("DEF-robe_")]:
        e.remove(b)
    for n, p, h, t, z in zip(d["robe_names"], d["robe_parents"], d["robe_head"], d["robe_tail"], d["robe_z"]):
        b = e.new(str(n))
        b.head, b.tail, b.parent, b.use_connect = Vector(h), Vector(t), e[str(p)], False
        b.align_roll(Vector(z))
    bpy.ops.object.mode_set(mode="OBJECT")
    for n in d["robe_names"]:
        rig.pose.bones[str(n)].rotation_mode = "QUATERNION"
    if active:
        bpy.context.view_layer.objects.active = active
    if mode != "OBJECT" and active == rig:
        bpy.ops.object.mode_set(mode=mode)


def weights(d):
    """The two hidden cloth cages follow the bones; the robe follows the cages as before."""
    robe = [str(n) for n in d["robe_names"]]
    for kind, name in (("skirt", "Cloth_Skirt"), ("cape", "Cloth_Cape")):
        o = bpy.data.objects[name]
        o.vertex_groups.clear()
        W = d[kind + "_w"]
        for n, w in zip([n for n in robe if kind in n] + [str(n) for n in d[kind + "_fixed"]], W.T):
            g = o.vertex_groups.new(name=n)
            for i in np.nonzero(w > .001)[0]:
                g.add([int(i)], float(w[i]), "REPLACE")
    for o in bpy.data.objects:
        for m in o.modifiers:
            if m.type in {"CLOTH", "COLLISION"}:
                m.show_viewport = m.show_render = False
            if m.type == "COLLISION" and o.collision:
                o.collision.use = False


def face(rig):
    """The face pictures listen to the head bone first (animations), then to the sliders on Mage_Face."""
    p = rig.pose.bones["DEF-head"]
    for k in ("Eyes", "Brows", "Mouth"):
        if k not in p:
            p[k] = 0
    for m in bpy.data.objects["Mage_Face"].data.materials:
        for f in m.node_tree.animation_data.drivers:
            v = next((v for v in f.driver.variables if v.name == "e"), None)
            k = v and v.targets[0].data_path[2:-2]
            if k not in ("Eyes", "Brows", "Mouth") or any(v.name == "a" for v in f.driver.variables):
                continue
            a = f.driver.variables.new()
            a.name = "a"
            a.targets[0].id = rig
            a.targets[0].data_path = f'pose.bones["DEF-head"]["{k}"]'
            f.driver.expression = f.driver.expression.replace("floor(e/4)", "floor((a or e)/4)").replace("(e-4", "((a or e)-4")


def action(rig, d, move):
    name = "Mage_" + move
    a = bpy.data.actions.get(name)
    if a:
        bpy.data.actions.remove(a)
    a = bpy.data.actions.new(name)
    a.use_fake_user = True
    slot = a.slots.new(id_type="OBJECT", name="Mage_Rig")
    bag = a.layers.new("Layer").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
    Q, L, loop = d[move + "_q"], d[move + "_l"], move not in ONCE
    n = len(Q)
    if loop:                             # the last key is the first one again
        Q = np.concatenate([Q, Q[:1] * np.sign((Q[:1] * Q[-1:]).sum(-1, keepdims=True))])
        L = np.concatenate([L, L[:1]])
    frames = np.arange(1, len(Q) + 1)

    def curve(path, i, y, x=frames, how="LINEAR", group=None):
        c = bag.fcurves.new(path, index=i)
        c.keyframe_points.add(len(x))
        c.keyframe_points.foreach_set("co", np.stack([x, y], 1).astype(np.float32).ravel())
        for p in c.keyframe_points:
            p.interpolation = how
        if loop:
            c.modifiers.new("CYCLES")
        c.update()

    for j, b in enumerate(d["names"]):
        for i in range(4):
            curve(f'pose.bones["{b}"].rotation_quaternion', i, Q[:, j, i])
        if b == "DEF-hips" or str(b).startswith("DEF-robe_"):
            for i in range(3):
                curve(f'pose.bones["{b}"].location', i, L[:, j, i])
    for k in ("Eyes", "Brows", "Mouth"):
        x = FACE[move].get(k, [(1, 0)])
        x = x + ([(n + 1, x[0][1])] if loop else [])
        curve(f'pose.bones["DEF-head"]["{k}"]', 0, [v for _, v in x], [f for f, _ in x], "CONSTANT")
    a.use_frame_range, a.frame_start, a.frame_end, a.use_cyclic = True, 1, n + (1 if loop else 0), loop
    return a, slot, n


def show(move):
    rig = bpy.data.objects["Mage_Rig"]
    a = bpy.data.actions["Mage_" + move]
    rig.animation_data.action = a
    rig.animation_data.action_slot = a.slots[0]


def install(first="Idle"):
    rig, d = bpy.data.objects["Mage_Rig"], np.load(KEYS)
    bones(rig, d)
    weights(d)
    face(rig)
    made = {str(m): action(rig, d, str(m))[2] for m in d["moves"]}
    show(first)
    for n in OLD:
        if n in bpy.data.actions:
            bpy.data.actions.remove(bpy.data.actions[n])
    sc = bpy.context.scene
    sc.use_preview_range = False
    sc.frame_start, sc.frame_end = 1, 128
    sc.frame_set(1)
    return made
