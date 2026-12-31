"""Makes the mage's boots from the imported pair: her size, about 3,000 triangles, brown leather, dark laces.

blender -b --factory-startup --python build_boots.py
Writes boots.blend (mesh "Mage_Boots", already round her feet in the rest pose, soles LIFT below the old floor),
boots_color.png and boots_normal.png. The left boot is built; the right one is its mirror and shares the picture.
"""
import bpy, bmesh, collections, math
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_boots/"
SIZE, LIFT = .285, .045                            # length in metres; how much taller she stands in them
PLACE = Vector((.032, -.037, -LIFT))
BUDGET = dict(main=900, loop=44, lace=552)          # triangles of one boot
TEX = 1024
SOLE = [(-.52, .150), (-.45, .135), (-.30, .110), (-.15, .094), (0, .110), (.10, .130), (.20, .150), (.52, .150)]      # height of the groove above the sole, along the boot
M = Matrix.Translation(PLACE) @ Matrix.Scale(SIZE, 4)
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(HERE + "boots_original.blend") as (a, b):
    b.objects = ["brown leather boots 3d model"]
sc = bpy.context.scene
me = b.objects[0].data


def tris(m):
    m.calc_loop_triangles()
    return len(m.loop_triangles)


# ---- take the left boot apart
near = collections.defaultdict(list)
for e in me.edges:
    x, y = e.vertices
    near[x].append(y), near[y].append(x)
left, parts = {v.index for v in me.vertices if v.co.x > 0}, []
while left:
    st = [left.pop()]
    c = [st[0]]
    while st:
        for j in near[st.pop()]:
            if j in left:
                left.remove(j), st.append(j), c.append(j)
    parts.append(c)
parts.sort(key=len, reverse=True)
who = {v: ("main" if i == 0 else "loop" if min(me.vertices[k].co.y for k in p) > .35 else "lace") for i, p in enumerate(parts) for v in p}


def piece(kind):
    keep = sorted(v for v in who if who[v] == kind)
    at = {v: i for i, v in enumerate(keep)}
    m = bpy.data.meshes.new(kind)
    m.from_pydata([me.vertices[v].co.copy() for v in keep], [], [tuple(at[v] for v in p.vertices) for p in me.polygons if p.vertices[0] in at])
    bm = bmesh.new()
    bm.from_mesh(m)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(m)
    bm.free()
    return m


def link(name, m):
    o = bpy.data.objects.new(name, m)
    sc.collection.objects.link(o)
    return o


high = {k: link("high_" + k, piece(k)) for k in BUDGET}


def hollow(m):
    """Drops the faces deep inside the boot, where only her foot is."""
    t = BVHTree.FromPolygons([v.co.copy() for v in m.vertices], [tuple(p.vertices) for p in m.polygons])
    eyes = [Vector((.262, y, z)) for y in (.10, .20, .30) for z in (.24, .32, .40, .50, .58)]
    bm = bmesh.new()
    bm.from_mesh(m)
    bm.faces.ensure_lookup_table()
    gone = []
    for f in bm.faces:
        c = f.calc_center_median()
        if max(v.co.z for v in f.verts) > .47:
            continue
        for e in eyes:
            h = t.ray_cast(e, (c - e).normalized())
            if h[2] is not None and (h[2] == f.index or (h[0] - c).length < .012 and h[1].dot(f.normal) > .5):
                gone.append(f)
                break
    n = len(gone)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.to_mesh(m)
    bm.free()
    return n


def cut(m, target):
    o = link("_cut", m)
    d = o.modifiers.new("d", "DECIMATE")
    d.use_collapse_triangulate = True
    d.ratio = target / tris(m)
    for _ in range(16):
        bpy.context.view_layer.update()
        n = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        if tris(n) <= target:
            break
        d.ratio *= .995 * target / tris(n)
    bpy.data.objects.remove(o)
    return n


low = bmesh.new()
kinds = low.faces.layers.int.new("kind")
for i, (k, o) in enumerate(high.items()):
    m = o.data.copy()
    before = tris(m)
    inside = hollow(m) if k == "main" else 0
    n = cut(m, BUDGET[k])
    t = BVHTree.FromPolygons([v.co.copy() for v in n.vertices], [tuple(p.vertices) for p in n.polygons])
    d = np.array([t.find_nearest(v.co)[3] for v in m.vertices]) * SIZE * 1000
    print("PIECE", k, before, "triangles, hidden inside", inside, "->", tris(n), "moved mm mean %.2f max %.2f" % (d.mean(), d.max()))
    s = len(low.faces)
    low.from_mesh(n)
    low.faces.ensure_lookup_table()
    for f in low.faces[s:]:
        f[kinds], f.smooth, f.material_index = i, True, int(k == "lace")
for e in low.edges:
    if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(50):
        e.smooth = False
boot = bpy.data.meshes.new("boot")
low.to_mesh(boot)
low.free()
for o in high.values():
    o.data.transform(M)
boot.transform(M)
one = link("boot", boot)
for o in bpy.data.objects:
    o.select_set(o is one)
bpy.context.view_layer.objects.active = one
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=.005, area_weight=.3)
bpy.ops.object.mode_set(mode="OBJECT")


# ---- paint
def srgb(*c):
    return tuple((x / 255 / 12.92 if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4) for x in c) + (1,)


def paint(kind):
    mat = bpy.data.materials.new("_paint")
    mat.use_nodes = True
    T = mat.node_tree
    T.nodes.clear()
    N, L = T.nodes.new, T.links.new

    def ramp(fac, stops):
        k = N("ShaderNodeValToRGB")
        e = k.color_ramp.elements
        while len(e) < len(stops):
            e.new(.5)
        for i, (p, c) in enumerate(stops):
            e[i].position, e[i].color = p, c if isinstance(c, tuple) else (c, c, c, 1)
        L(fac, k.inputs["Fac"])
        return k.outputs["Color"]

    def math_(op, *v):
        x = N("ShaderNodeMath")
        x.operation = op
        for i, q in enumerate(v):
            if isinstance(q, (int, float)):
                x.inputs[i].default_value = q
            else:
                L(q, x.inputs[i])
        return x.outputs[0]

    def mix(a, b, fac, how="MIX"):
        x = N("ShaderNodeMix")
        x.data_type, x.blend_type = "RGBA", how
        s = [i for i in x.inputs if i.enabled]
        if isinstance(fac, float):
            s[0].default_value = fac
        else:
            L(fac, s[0])
        for q, i in ((a, s[1]), (b, s[2])):
            if isinstance(q, tuple):
                i.default_value = q
            else:
                L(q, i)
        return next(q for q in x.outputs if q.enabled)

    def noise(scale, detail):
        c, n = N("ShaderNodeTexCoord"), N("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        L(c.outputs["Object"], n.inputs["Vector"])
        return next(s for s in n.outputs if s.enabled and s.type == "VALUE")
    geo, ao = N("ShaderNodeNewGeometry"), N("ShaderNodeAmbientOcclusion")
    ao.samples, ao.inputs["Distance"].default_value = 24, .022
    pos, nor = N("ShaderNodeSeparateXYZ"), N("ShaderNodeSeparateXYZ")
    L(geo.outputs["Position"], pos.inputs[0]), L(geo.outputs["Normal"], nor.inputs[0])
    if kind == "lace":
        c = ramp(noise(120, 2), [(.35, srgb(66, 41, 28)), (.65, srgb(86, 56, 38))])
    elif kind == "loop":
        c = ramp(noise(60, 3), [(.35, srgb(94, 60, 41)), (.65, srgb(110, 72, 50))])
    else:
        leather = mix(ramp(noise(26, 4), [(.32, srgb(121, 79, 55)), (.68, srgb(147, 101, 72))]), ramp(noise(210, 2), [(.35, .86), (.6, 1.)]), 1., "MULTIPLY")
        up = math_("DIVIDE", math_("SUBTRACT", pos.outputs["Z"], PLACE.z), SIZE)                      # back to the units of the model
        along = math_("DIVIDE", math_("SUBTRACT", pos.outputs["Y"], PLACE.y), SIZE)
        groove = ramp(math_("ADD", math_("MULTIPLY", along, .9), .5), [(y * .9 + .5, h) for y, h in SOLE])
        sole = ramp(math_("SUBTRACT", up, groove), [(0., 1.), (.004, 0.)])
        rubber = mix(ramp(noise(40, 3), [(.35, srgb(84, 66, 54)), (.65, srgb(104, 82, 67))]), ramp(nor.outputs["Z"], [(0., 1.), (.6, 1.12)]), 1., "MULTIPLY")
        # the lining: faces that look at the middle of the leg
        toward = math_("ADD", math_("MULTIPLY", math_("SUBTRACT", pos.outputs["X"], .262 * SIZE + PLACE.x), nor.outputs["X"]), math_("MULTIPLY", math_("SUBTRACT", pos.outputs["Y"], .22 * SIZE + PLACE.y), nor.outputs["Y"]))
        lining = math_("MULTIPLY", math_("LESS_THAN", toward, -.018), math_("GREATER_THAN", up, .30))
        c = mix(mix(leather, srgb(92, 62, 45), lining), rubber, sole)
    c = mix(c, ramp(ao.outputs["AO"], [(.12, srgb(92, 72, 66)), (.50, srgb(196, 178, 170)), (.85, 1.)]), 1., "MULTIPLY")
    c = mix(c, ramp(geo.outputs["Pointiness"], [(.43, srgb(110, 86, 78)), (.49, 1.)]), .8, "MULTIPLY")
    c = mix(c, ramp(geo.outputs["Pointiness"], [(.52, 0.), (.62, srgb(190, 150, 120))]), .22, "ADD")            # worn edges
    out, em = N("ShaderNodeOutputMaterial"), N("ShaderNodeEmission")
    L(c, em.inputs["Color"]), L(em.outputs[0], out.inputs["Surface"])
    return mat


for k, o in high.items():
    o.data.materials.append(paint(k))
fin = bpy.data.materials.new("Mage_Boots")
fin.use_nodes = True
F = fin.node_tree
bsdf = next(x for x in F.nodes if x.type == "BSDF_PRINCIPLED")
kind_of = [d.value for d in boot.attributes["kind"].data]


def only(i, name):
    """The part of the low boot that belongs to one piece, with the same UVs."""
    bm = bmesh.new()
    bm.from_mesh(boot)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if kind_of[f.index] != i], context="FACES")
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m)
    bm.free()
    m.materials.clear()
    m.materials.append(fin)
    for p in m.polygons:
        p.material_index = 0
    return link(name, m)


lows = {k: only(i, "low_" + k) for i, k in enumerate(BUDGET)}
one.hide_render = True
try:
    sc.render.engine = "CYCLES"
except TypeError as e:
    print(e)
sc.cycles.device, sc.cycles.samples = "CPU", 24
sc.view_settings.view_transform = "Standard"
pics = {}
for what in ("color", "normal"):
    im = bpy.data.images.new("boots_" + what, TEX, TEX, alpha=False)
    if what == "normal":
        im.colorspace_settings.name = "Non-Color"
        im.generated_color = (.5, .5, 1, 1)
    x = F.nodes.new("ShaderNodeTexImage")
    x.image, x.location = im, (-640, 300 if what == "color" else -100)
    pics[what] = x
    F.nodes.active = x
    for k in lows:                                   # one piece at a time, so the laces are not printed on the tongue
        for o in bpy.data.objects:
            o.select_set(o in (high[k], lows[k]))
        for q in lows:
            lows[q].hide_render = q != k
        bpy.context.view_layer.objects.active = lows[k]
        bpy.ops.object.bake(type="EMIT" if what == "color" else "NORMAL", use_selected_to_active=True, cage_extrusion=.003, max_ray_distance=.007, margin=5, use_clear=False, normal_space="TANGENT")
    im.filepath_raw, im.file_format = HERE + f"boots_{what}.png", "PNG"
    im.save()
    im.pack()
F.links.new(pics["color"].outputs["Color"], bsdf.inputs["Base Color"])
nm = F.nodes.new("ShaderNodeNormalMap")
nm.location = (-320, -100)
F.links.new(pics["normal"].outputs["Color"], nm.inputs["Color"])
F.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
bsdf.inputs["Roughness"].default_value = .55

# ---- the pair
bm = bmesh.new()
bm.from_mesh(boot)
n = len(bm.faces)
bm.from_mesh(boot)
bm.faces.ensure_lookup_table()
right = bm.faces[n:]
for v in {v for f in right for v in f.verts}:
    v.co.x *= -1
bmesh.ops.reverse_faces(bm, faces=right)
for f in bm.faces:
    f.material_index = 0
new = bpy.data.meshes.new("Mage_Boots")
bm.to_mesh(new)
bm.free()
new.attributes.remove(new.attributes["kind"])
new.materials.append(fin)
new.validate()
o = link("Mage_Boots", new)
for x in [x for x in bpy.data.objects if x is not o]:
    bpy.data.objects.remove(x)
bpy.data.orphans_purge(do_recursive=True)
a = np.array(pics["color"].image.pixels[:]).reshape(-1, 4)[:, :3]
print("DONE", tris(new), "triangles", [round(x, 3) for x in o.dimensions], "colour 5/50/95%", (np.percentile(a[a.sum(1) > .05], [5, 50, 95], axis=0) * 255).round().tolist())
bpy.ops.wm.save_as_mainfile(filepath=HERE + "boots.blend", compress=True)
