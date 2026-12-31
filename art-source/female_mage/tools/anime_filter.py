"""Switchable anime look. The mesh is never changed: only shading and an outline shell react.

Switch: Head object > Object Properties > Custom Properties > "anime_filter" (checkbox).
On  = flat two-tone colour from a fixed light direction, plus the ink outline.
Off = normal lit 3D shading, no outline.
"""
import bpy

GROUP = "AnimeFilter"


def lin(hexa):
    c = [int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1.0,)


def filter_group():
    g = bpy.data.node_groups.get(GROUP)
    if g:
        return g
    g = bpy.data.node_groups.new(GROUP, "ShaderNodeTree")
    i = g.interface
    for n in ("Light", "Shade"):
        i.new_socket(n, in_out="INPUT", socket_type="NodeSocketColor")
    i.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    N, L = g.nodes, g.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    lit = N.new("ShaderNodeBsdfPrincipled")
    lit.inputs["Roughness"].default_value = .6
    L.new(gi.outputs["Light"], lit.inputs["Base Color"])
    geo = N.new("ShaderNodeNewGeometry")
    dot = N.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (-.22, -.80, .56)      # key light: front, above, a little to the viewer's left
    # shading normal = toon_normal where the mesh stores one, the real normal elsewhere
    tn = N.new("ShaderNodeAttribute")
    tn.attribute_name = "toon_normal"
    tc = N.new("ShaderNodeTexCoord")
    sx, cx_ = N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeCombineXYZ")
    sg = N.new("ShaderNodeMath")
    sg.operation = "SIGN"
    cx_.inputs[1].default_value = cx_.inputs[2].default_value = 1
    L.new(tc.outputs["Object"], sx.inputs[0])
    L.new(sx.outputs[0], sg.inputs[0])
    L.new(sg.outputs[0], cx_.inputs[0])
    vm = {}
    for key, op in (("flip", "MULTIPLY"), ("len", "LENGTH"), ("scale", "SCALE"), ("add", "ADD")):
        vm[key] = N.new("ShaderNodeVectorMath")
        vm[key].operation = op
    L.new(tn.outputs["Vector"], vm["flip"].inputs[0])
    L.new(cx_.outputs[0], vm["flip"].inputs[1])
    vt = N.new("ShaderNodeVectorTransform")
    vt.vector_type, vt.convert_from, vt.convert_to = "VECTOR", "OBJECT", "WORLD"
    L.new(vm["flip"].outputs[0], next(i for i in vt.inputs if i.type == "VECTOR"))  # 5.3 has a new first socket
    L.new(tn.outputs["Vector"], vm["len"].inputs[0])
    inv = N.new("ShaderNodeMath")
    inv.operation, inv.use_clamp = "SUBTRACT", True
    inv.inputs[0].default_value = 1
    L.new(vm["len"].outputs["Value"], inv.inputs[1])
    L.new(geo.outputs["Normal"], vm["scale"].inputs[0])
    L.new(inv.outputs[0], next(i for i in vm["scale"].inputs if i.type == "VALUE"))
    L.new(vm["scale"].outputs[0], vm["add"].inputs[0])
    L.new(vt.outputs[0], vm["add"].inputs[1])
    L.new(vm["add"].outputs[0], dot.inputs[0])
    step = N.new("ShaderNodeMapRange")                   # nearly hard edge, just enough to stay clean
    step.inputs["From Min"].default_value = -.215
    step.inputs["From Max"].default_value = -.185
    att = N.new("ShaderNodeAttribute")                   # painted shadow (0 where a mesh has none)
    att.attribute_name = "shade_bias"
    sub = N.new("ShaderNodeMath")
    sub.operation = "MULTIPLY_ADD"
    sub.inputs[1].default_value = -2.0
    L.new(att.outputs["Fac"], sub.inputs[0])
    L.new(dot.outputs["Value"], sub.inputs[2])
    L.new(sub.outputs[0], step.inputs["Value"])
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    col = [s for s in mix.inputs if s.type == "RGBA"]
    fac = next(s for s in mix.inputs if s.type == "VALUE")
    L.new(step.outputs["Result"], fac)
    L.new(gi.outputs["Shade"], col[0])
    L.new(gi.outputs["Light"], col[1])
    flat = N.new("ShaderNodeEmission")
    L.new(next(s for s in mix.outputs if s.type == "RGBA"), flat.inputs["Color"])
    sw = N.new("ShaderNodeValue")
    sw.name = sw.label = "FILTER_SWITCH"
    out = N.new("ShaderNodeMixShader")
    L.new(sw.outputs[0], out.inputs[0])
    L.new(lit.outputs[0], out.inputs[1])
    L.new(flat.outputs[0], out.inputs[2])
    L.new(out.outputs[0], go.inputs[0])
    for k, n in enumerate((gi, geo, dot, step, mix, lit, flat, sw, out, go)):
        n.location = (k * 200 - 900, 0)
    return g


def toon(name, light, shade):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    g = t.nodes.new("ShaderNodeGroup")
    g.node_tree = filter_group()
    g.inputs["Light"].default_value = lin(light)
    g.inputs["Shade"].default_value = lin(shade)
    o = t.nodes.new("ShaderNodeOutputMaterial")
    o.location = (250, 0)
    t.links.new(g.outputs[0], o.inputs["Surface"])
    m.diffuse_color = lin(light)
    return m


def outline_material():
    m = bpy.data.materials.get("Anime_Outline") or bpy.data.materials.new("Anime_Outline")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    e = t.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = lin("5A2F22")
    o = t.nodes.new("ShaderNodeOutputMaterial")
    t.links.new(e.outputs[0], o.inputs["Surface"])
    m.use_backface_culling = True
    m.use_backface_culling_shadow = True
    m.diffuse_color = lin("5A2F22")
    return m


def drive(owner, path, head):
    owner.driver_remove(path)
    d = owner.driver_add(path).driver
    d.type = "AVERAGE"                                    # no Python expression: works with auto-run disabled
    v = d.variables.new()
    v.targets[0].id = head
    v.targets[0].data_path = '["anime_filter"]'


def setup_filter(head, objects):
    head["anime_filter"] = True
    head.id_properties_ui("anime_filter").update(description="On: flat anime look with outline. Off: normal 3D shading")
    g = filter_group()
    drive(next(n for n in g.nodes if n.name == "FILTER_SWITCH").outputs[0], "default_value", head)
    slot = len(head.data.materials)
    head.data.materials.append(outline_material())
    s = head.modifiers.new("Anime_Outline", "SOLIDIFY")
    s.thickness = .0016
    s.offset = 1
    s.use_flip_normals = True
    s.use_rim = False
    s.vertex_group = "Outline"
    s.thickness_vertex_group = 0
    s.material_offset = slot
    for p in ("show_viewport", "show_render"):
        drive(s, p, head)


M_SKIN = toon("Skin", "F7DCC4", "E3AE94")
M_MOUTH = toon("Mouth", "5A2F22", "5A2F22")
M_WHITE = toon("Eye_White", "F8F5F2", "DCD3D0")
M_IRIS = toon("Iris", "5A3A32", "5A3A32")
M_IRIS_LOW = toon("Iris_Low", "A37562", "A37562")
M_PUPIL = toon("Pupil", "2C1613", "2C1613")
M_SHINE = toon("Eye_Shine", "FFFFFF", "FFFFFF")
M_LASH = toon("Lash_Brow", "3B1C15", "3B1C15")
