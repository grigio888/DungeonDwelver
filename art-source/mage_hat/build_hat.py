"""Makes the mage's hat from the imported one: her size, about 3,000 triangles, white cloth, folds in a normal map.

blender -b --factory-startup --python build_hat.py
Writes hat.blend (mesh "Mage_Hat", already placed on her head in the rest pose), hat_color.png and hat_normal.png.
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Matrix, Vector

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_hat/"
SIZE, PLACE, TILT = .68, (0, 0, 1.467), -5     # width of the brim in metres, where it sits, tipped back (degrees)
BUDGET, TEX = 3000, 1024
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(HERE + "hat_original.blend") as (a, b):
    b.objects = ["wizard hat 3d model"]
sc = bpy.context.scene
src = b.objects[0]
sc.collection.objects.link(src)
M = Matrix.Translation(PLACE) @ Matrix.Rotation(math.radians(TILT), 4, "X") @ Matrix.Scale(SIZE, 4)
AXIS = Vector((0, .012, .30))                    # a point inside the crown, in the units of the imported hat


def tris(m):
    m.calc_loop_triangles()
    return len(m.loop_triangles)


bm = bmesh.new()
bm.from_mesh(src.data)
bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    f.smooth = True
high = bpy.data.meshes.new("high")
bm.to_mesh(high)
print("CLOSED open edges", sum(e.is_boundary for e in bm.edges), "bad", sum(not e.is_manifold for e in bm.edges))
bm.free()
src.data = high
n = np.array([v.normal for v in high.vertices])
co = np.array([v.co for v in high.vertices])

# ---- lighter: the inside of the crown, which nobody sees, gives up most of its detail
low = bpy.data.objects.new("Mage_Hat", high.copy())
sc.collection.objects.link(low)
r = co[:, :2] - np.array(AXIS[:2])
R = np.linalg.norm(r, axis=1)
inside = ((r / np.maximum(R, 1e-6)[:, None] * n[:, :2]).sum(1) + np.where(R < .1, -n[:, 2], 0) < 0) & (R < .235) & (co[:, 2] > .24) & (n[:, 2] < .2)
back = (co[:, 1] > .24) & (co[:, 2] > .32)          # the hanging tip is all outside
inside &= ~back
print("INSIDE points", int(inside.sum()), "of", len(co))


def cut(ob, target, group):
    d = ob.modifiers.new("d", "DECIMATE")
    d.use_collapse_triangulate = True
    d.vertex_group, d.vertex_group_factor = group, 1.0
    d.ratio = target / tris(ob.data)
    for _ in range(14):
        bpy.context.view_layer.update()
        m = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        if tris(m) <= target:
            break
        d.ratio *= .995 * target / tris(m)
    ob.modifiers.clear()
    return m


g = low.vertex_groups.new(name="g")
for i in range(len(co)):
    g.add([i], 1. if inside[i] else .12, "REPLACE")
m = cut(low, BUDGET, "g")
low.data = m
low.vertex_groups.clear()
c2, n2 = np.array([p.center for p in m.polygons]), np.array([p.normal for p in m.polygons])
print("TRIANGLES", tris(m), "of", tris(high))
bm = bmesh.new()
bm.from_mesh(m)
for f in bm.faces:
    f.smooth = True
for e in bm.edges:
    if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(75):
        e.smooth = False
print("LOW bad edges", sum(not e.is_manifold for e in bm.edges))
bm.to_mesh(m)
bm.free()
from mathutils.bvhtree import BVHTree
t = BVHTree.FromPolygons([v.co.copy() for v in m.vertices], [tuple(p.vertices) for p in m.polygons])
d = np.array([t.find_nearest(Vector(c))[3] for c in co]) * 1000 * SIZE
print("MOVED mm outside mean %.2f p99 %.2f max %.2f" % (d[~inside].mean(), np.percentile(d[~inside], 99), d[~inside].max()), "inside mean %.2f max %.2f" % (d[inside].mean(), d[inside].max()))
for o in (src, low):
    o.data.transform(M)
    o.data.update()

# ---- unwrap
for o in bpy.data.objects:
    o.select_set(o is low)
bpy.context.view_layer.objects.active = low
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.006, area_weight=.4)
bpy.ops.object.mode_set(mode="OBJECT")


# ---- paint
def srgb(*c):
    return tuple((x / 255 / 12.92 if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4) for x in c) + (1,)


mat = bpy.data.materials.new("_paint")
mat.use_nodes = True
T = mat.node_tree
T.nodes.clear()
N, L = T.nodes.new, T.links.new
out, em, geo, ao = N("ShaderNodeOutputMaterial"), N("ShaderNodeEmission"), N("ShaderNodeNewGeometry"), N("ShaderNodeAmbientOcclusion")
ao.samples, ao.inputs["Distance"].default_value = 24, .07


def ramp(fac, stops):
    k = N("ShaderNodeValToRGB")
    e = k.color_ramp.elements
    while len(e) < len(stops):
        e.new(.5)
    for i, (p, c) in enumerate(stops):
        e[i].position, e[i].color = p, c
    L(fac, k.inputs["Fac"])
    return k.outputs["Color"]


def mix(a, b, fac, how):
    x = N("ShaderNodeMix")
    x.data_type, x.blend_type = "RGBA", how
    s = [i for i in x.inputs if i.enabled]
    if isinstance(fac, float):
        s[0].default_value = fac
    else:
        L(fac, s[0])
    L(a, s[1]), L(b, s[2])
    return next(q for q in x.outputs if q.enabled)


tc, no = N("ShaderNodeTexCoord"), N("ShaderNodeTexNoise")
no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = 9, 3
L(tc.outputs["Object"], no.inputs["Vector"])
cloth = ramp(next(s for s in no.outputs if s.enabled and s.type == "VALUE"), [(.35, srgb(234, 223, 204)), (.65, srgb(243, 234, 217))])
sep = N("ShaderNodeSeparateXYZ")
L(geo.outputs["Normal"], sep.inputs[0])
under = ramp(sep.outputs["Z"], [(0., srgb(255, 255, 255)), (.02, srgb(255, 255, 255))])
ml = N("ShaderNodeMath")
ml.operation, ml.inputs[1].default_value, ml.inputs[2].default_value = "MULTIPLY_ADD", .5, .5
L(sep.outputs["Z"], ml.inputs[0])
c = mix(cloth, ramp(ml.outputs[0], [(.18, srgb(226, 214, 206)), (.62, srgb(255, 255, 255))]), 1., "MULTIPLY")
c = mix(c, ramp(ao.outputs["AO"], [(.10, srgb(176, 158, 146)), (.45, srgb(226, 214, 204)), (.80, srgb(255, 255, 255))]), 1., "MULTIPLY")
c = mix(c, ramp(geo.outputs["Pointiness"], [(.44, srgb(190, 172, 160)), (.492, srgb(255, 255, 255))]), .85, "MULTIPLY")
c = mix(c, ramp(geo.outputs["Pointiness"], [(.51, srgb(0, 0, 0)), (.57, srgb(255, 250, 240))]), .16, "ADD")
L(c, em.inputs["Color"])
L(em.outputs[0], out.inputs["Surface"])
high.materials.clear()
high.materials.append(mat)
new = low.data
new.name = "Mage_Hat"
new.materials.clear()
fin = bpy.data.materials.new("Mage_Hat")
fin.use_nodes = True
F = fin.node_tree
bsdf = next(x for x in F.nodes if x.type == "BSDF_PRINCIPLED")
new.materials.append(fin)
try:
    sc.render.engine = "CYCLES"
except TypeError as e:
    print(e)
sc.cycles.device, sc.cycles.samples = "CPU", 24
sc.view_settings.view_transform = "Standard"
pics = {}
for kind in ("color", "normal"):
    im = bpy.data.images.new("hat_" + kind, TEX, TEX, alpha=False)
    if kind == "normal":
        im.colorspace_settings.name = "Non-Color"
    x = F.nodes.new("ShaderNodeTexImage")
    x.image, x.location = im, (-640, 300 if kind == "color" else -100)
    pics[kind] = x
    F.nodes.active = x
    src.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    bpy.ops.object.bake(type="EMIT" if kind == "color" else "NORMAL", use_selected_to_active=True, cage_extrusion=.004, max_ray_distance=.009, margin=8, normal_space="TANGENT")
    im.filepath_raw, im.file_format = HERE + f"hat_{kind}.png", "PNG"
    im.save()
    im.pack()
F.links.new(pics["color"].outputs["Color"], bsdf.inputs["Base Color"])
nm = F.nodes.new("ShaderNodeNormalMap")
nm.location = (-320, -100)
F.links.new(pics["normal"].outputs["Color"], nm.inputs["Color"])
F.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
bsdf.inputs["Roughness"].default_value = .7
new.validate()
bpy.data.objects.remove(src)
bpy.data.materials.remove(mat)
bpy.data.orphans_purge(do_recursive=True)
a = np.array(pics["color"].image.pixels[:]).reshape(-1, 4)[:, :3]
print("DONE", tris(new), "triangles", [round(x, 3) for x in low.dimensions], "colour 5/50/95%", np.percentile(a[a.sum(1) > .1], [5, 50, 95], axis=0).round(2).tolist())
bpy.ops.wm.save_as_mainfile(filepath=HERE + "hat.blend", compress=True)
