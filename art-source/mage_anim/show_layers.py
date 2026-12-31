"""Colours the robe's layers: grey = outside, green = lining kept, red = lining hidden, blue tint = seen from behind."""
import sys

import bpy
import numpy as np

args = sys.argv[sys.argv.index("--") + 1:]
g = {}
exec(open(args[1]).read(), g)
print("FIX", g["fix"]())
o = bpy.data.objects[g["ROBE"]]
me = o.data
co, polys, inner = g["lining"](o, bpy.data.objects["Mage_Rig"])
H = np.zeros(len(polys), bool)
me.attributes[g["MARK"]].data.foreach_get("value", H)
at = me.color_attributes.new("_dbg", "FLOAT_COLOR", "CORNER")
for p in me.polygons:
    c = (.6, .6, .6, 1) if not inner[p.index] else ((.9, .05, .05, 1) if H[p.index] else (.05, .7, .1, 1))
    for l in p.loop_indices:
        at.data[l].color = c
m = bpy.data.materials.new("_dbg")
m.use_nodes = True
t = m.node_tree
b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
a = t.nodes.new("ShaderNodeVertexColor")
a.layer_name = "_dbg"
geo, mix = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeMix")
mix.data_type = "RGBA"
cs = [s for s in mix.inputs if s.type == "RGBA"]
mul = t.nodes.new("ShaderNodeMath")
mul.operation = "MULTIPLY"
mul.inputs[1].default_value = .8
t.links.new(geo.outputs["Backfacing"], mul.inputs[0])
t.links.new(mul.outputs[0], next(s for s in mix.inputs if s.type == "VALUE"))
t.links.new(a.outputs["Color"], cs[0])
cs[1].default_value = (1, 0, 1, 1)
t.links.new(next(s for s in mix.outputs if s.type == "RGBA"), b.inputs["Base Color"])
me.materials.clear()
me.materials.append(m)
if len(args) > 6 and args[6] == "all":
    o.modifiers.remove(o.modifiers[g["MOD"]])
sys.argv = sys.argv[:sys.argv.index("--")] + ["--", args[0], args[2], "plain", args[3], args[4]]
exec(open(args[5]).read())
