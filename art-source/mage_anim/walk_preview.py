"""Plays the scene from frame 1 (so the cloth is right) and renders the chosen frames. Runs inside Blender.

    g = {}; exec(open(".../walk_preview.py").read(), g); g["walk"]("tag", range(80, 109, 4), views)
"""
import time

import bpy

ROOT = "/var/home/ps5/Desktop/testing/art-source/"


def walk(tag, frames, views, res=420, limit=36, check=None):
    p = {}
    exec(open(ROOT + "mage_hair/preview.py").read(), p)
    sc, t0, frames = bpy.context.scene, time.time(), set(frames)
    for f in range(1, max(frames) + 1):
        sc.frame_set(f)
        if f in frames:
            dg, copies = bpy.context.evaluated_depsgraph_get(), {}
            for n in p["MAGE"]:
                e = bpy.data.objects[n].evaluated_get(dg)
                c = bpy.data.objects.new("_w_" + n[:8], bpy.data.meshes.new_from_object(e, depsgraph=dg))
                c.matrix_world = e.matrix_world.copy()
                copies[n] = c
            if check:
                check(f, {n: c.data for n, c in copies.items()})
            if views:
                p["shots"](f"{tag}{f}", views, objs=[c.name for c in copies.values()], res=res)
            for c in copies.values():
                m = c.data
                bpy.data.objects.remove(c)
                bpy.data.meshes.remove(m)
        if time.time() - t0 > limit:
            print("stopped early at frame", f)
            break
    sc.frame_set(1)
    print("took", round(time.time() - t0, 1), "s")
