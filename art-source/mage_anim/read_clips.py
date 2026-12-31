"""Reads the game character's animations and saves them for the mage's skeleton. Background Blender.

    blender -b --factory-startup mage.blend --python read_clips.py -- player.glb clips.json

For every frame (24 per second) it stores how each bone is turned from its rest pose, in body space, plus
where the hips are. That carries over between skeletons even when their bones are drawn differently.
"""
import json
import sys

import bpy
import numpy as np

SRC, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
CLIPS = ["idle", "jog", "attack", "Spell_Simple_Enter", "Spell_Simple_Idle_Loop", "Spell_Simple_Shoot", "Spell_Simple_Exit", "hurt", "Hit_Head", "Death01", "walk"]
sc = bpy.context.scene
sc.render.fps, sc.render.fps_base = 24, 1.
mage = bpy.data.objects["Mage_Rig"]
before = set(bpy.data.objects)
acts = set(bpy.data.actions)
bpy.ops.import_scene.gltf(filepath=SRC)
rig = next(o for o in bpy.data.objects if o not in before and o.type == "ARMATURE")
new = [a for a in bpy.data.actions if a not in acts]
print("RIG", rig.name, "scale", [round(x, 3) for x in rig.matrix_world.to_scale()], "rot", [round(x, 3) for x in rig.matrix_world.to_euler()], "bones", len(rig.data.bones), "actions", len(new))
both = [b.name for b in mage.data.bones if b.name in rig.data.bones]
print("MISSING on source", [b.name for b in mage.data.bones if b.name not in rig.data.bones and "hair" not in b.name], "| extra on source", [b.name for b in rig.data.bones if b.name not in mage.data.bones][:20])
off = []
for n in both:
    a, b = mage.data.bones[n], rig.data.bones[n]
    q = (mage.matrix_world.to_3x3().normalized() @ a.matrix_local.to_3x3()).to_quaternion().rotation_difference((rig.matrix_world.to_3x3().normalized() @ b.matrix_local.to_3x3()).to_quaternion())
    off.append((round(float(np.degrees(min(q.angle, 2 * np.pi - q.angle))), 1), n))
print("REST difference in degrees", sorted(off, reverse=True)[:16])
print("HIPS source", [round(x, 3) for x in rig.matrix_world @ rig.data.bones["DEF-hips"].head_local], "mage", [round(x, 3) for x in mage.data.bones["DEF-hips"].head_local])
out = {"rest_hip": list(rig.matrix_world @ rig.data.bones["DEF-hips"].head_local), "clips": {}}
W = rig.matrix_world.to_3x3().normalized()
if not rig.animation_data:
    rig.animation_data_create()
for t in rig.animation_data.nla_tracks:
    t.mute = True
for c in CLIPS:
    a = next((x for x in new if x.name == c or x.name.startswith(c + "_") and x.name[len(c) + 1:] in (rig.name, "Armature", "Rig")), None)
    if not a:
        print("NOT FOUND", c, [x.name for x in new if c.lower() in x.name.lower()])
        continue
    rig.animation_data.action = a
    if a.slots:
        rig.animation_data.action_slot = a.slots[0]
    f0, f1 = a.frame_range
    frames = list(range(int(round(f0)), int(round(f1)) + 1))
    rows = []
    for f in frames:
        sc.frame_set(f)
        row = {}
        for n in both:
            p = rig.pose.bones[n]
            q = (W @ p.matrix.to_3x3() @ p.bone.matrix_local.to_3x3().inverted() @ W.inverted()).to_quaternion()
            row[n] = [round(x, 5) for x in q]
        h = rig.matrix_world @ rig.pose.bones["DEF-hips"].matrix.translation
        rows.append({"hip": [round(x, 5) for x in h], "rot": row})
    out["clips"][c] = rows
    H = np.array([r["hip"] for r in rows])
    print("CLIP", c, "frames", len(rows), "hips from", H.min(0).round(2).tolist(), "to", H.max(0).round(2).tolist())
json.dump(out, open(OUT, "w"))
print("SAVED")
