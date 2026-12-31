"""Saves the rest shape of the two cloth cages. Background Blender on v15. args: out.npz"""
import sys
import bpy
import numpy as np
d = {}
rig = bpy.data.objects["Mage_Rig"]
for k, n in (("skirt", "Cloth_Skirt"), ("cape", "Cloth_Cape")):
    o = bpy.data.objects[n]
    M = np.array(rig.matrix_world.inverted() @ o.matrix_world)
    c = np.array([v.co for v in o.data.vertices]) @ M[:3, :3].T + M[:3, 3]
    d[k], d[k + "_edges"] = c, np.array([e.vertices[:] for e in o.data.edges])
    pin = o.vertex_groups["pin"].index
    d[k + "_pin"] = np.array([sum(g.weight for g in v.groups if g.group == pin) for v in o.data.vertices])
    print("CAGE", k, len(c), "z", c[:, 2].min().round(2), c[:, 2].max().round(2), "x", c[:, 0].min().round(2), c[:, 0].max().round(2), "groups", [g.name for g in o.vertex_groups], "pinned", int((d[k + "_pin"] > .5).sum()))
d["bones"] = np.array([b.name for b in rig.data.bones])
d["rest"] = np.array([b.matrix_local for b in rig.data.bones])
np.savez(sys.argv[-1], **d)
