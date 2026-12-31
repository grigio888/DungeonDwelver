"""Worn variant of cs_pillar_round (shared wear spec, seed 1207).

    blender -b --factory-startup --python build_worn_pillar.py            # cs_pillar_round (seed 1207)
    blender -b --factory-startup --python build_worn_pillar.py -- v2      # cs_pillar_round_v2 (seed 2311, no shaft crack)

Reads assets/models/castle_kit/cs_pillar_round.glb (materials, texture and collision proxy are reused),
writes assets/models/castle_kit/worn/cs_pillar_round.glb and, next to this script, the .blend and AO PNG.
"""

import math
import os
import random
import sys

import bmesh
import bpy
import mathutils.geometry
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

ROOT = "/var/home/ps5/Desktop/testing"
V2 = "v2" in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else False
SRC_NAME = "cs_pillar_round"
NAME = SRC_NAME + ("_v2" if V2 else "")
SRC_GLB = os.path.join(ROOT, "assets/models/castle_kit", SRC_NAME + ".glb")
OUT_GLB = os.path.join(ROOT, "assets/models/castle_kit/worn", NAME + ".glb")
HERE = os.path.join(ROOT, "art-source/gothic_castle/wear/pillar")
AO_PNG = os.path.join(HERE, NAME + "_ao.png")
BLEND = os.path.join(HERE, NAME + "_worn.blend")

SEED = 2311 if V2 else 1207
TILE = 2.3
HW = 5.2
UNEVEN = 0.01
CHIP_MIN, CHIP_MAX = 0.01, 0.03
BEVEL = 0.035
DAMP_HEIGHT = 1.6   # B mask: 1 at the floor, 0 at this height
MI_WALL, MI_TRIM, MI_CHIP, MI_CRACK = 0, 1, 2, 3

rng = random.Random(SEED)

# ------------------------------------------------------------------ scene and source

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC_GLB)
orig = bpy.data.objects[SRC_NAME]
proxy = bpy.data.objects[SRC_NAME + "-convcolonly"]
orig.name = NAME                      # kit convention: node name = file name
proxy.name = NAME + "-convcolonly"
slot_mats = [m for m in orig.data.materials]
slot_names = [m.name for m in slot_mats]
assert slot_names == ["castle_wall", "castle_trim"], slot_names
dummy = [bpy.data.materials.new("_chip"), bpy.data.materials.new("_crack")]
col = bpy.context.scene.collection


def to_obj(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in slot_mats + dummy:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    return o


def smooth_noise(p, freq, offset=0.0):
    return noise.noise(Vector(p) * freq + Vector((SEED * 0.013 + offset,) * 3))


# ------------------------------------------------------------------ base solids


def grid_box(h, zs, mi):
    """Bevelled box [-h, h]^2 x zs with support loops (they carry the vertex masks and the unevenness)."""
    xs = [-h, -h + 0.1, 0.0, h - 0.1, h]
    bm = bmesh.new()
    cache = {}

    def v(x, y, z):
        k = (round(x, 6), round(y, 6), round(z, 6))
        if k not in cache:
            cache[k] = bm.verts.new((x, y, z))
        return cache[k]

    def face(us, vs, fn, flip):
        for i in range(len(us) - 1):
            for j in range(len(vs) - 1):
                q = [fn(us[i], vs[j]), fn(us[i + 1], vs[j]), fn(us[i + 1], vs[j + 1]), fn(us[i], vs[j + 1])]
                bm.faces.new([v(*p) for p in (q[::-1] if flip else q)]).material_index = mi

    face(xs, xs, lambda a, b: (a, b, zs[0]), True)
    face(xs, xs, lambda a, b: (a, b, zs[-1]), False)
    face(xs, zs, lambda a, b: (a, -h, b), False)
    face(xs, zs, lambda a, b: (a, h, b), True)
    face(xs, zs, lambda a, b: (-h, a, b), True)
    face(xs, zs, lambda a, b: (h, a, b), False)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.normal_update()
    sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle() > math.radians(60)]
    bmesh.ops.bevel(bm, geom=sharp, offset=BEVEL, offset_type="OFFSET", segments=2, profile=0.5,
                    affect="EDGES", clamp_overlap=True)
    return bm


def shaft_solid(seg=16):
    # original profile: (0.40, 0.28) (0.36, 0.36) (0.36, 4.70) (0.42, 4.80) (0.42, 4.90); ends sink into the boxes
    prof = [(0.40, 0.265), (0.40, 0.29), (0.36, 0.36)]
    prof += [(0.36, z) for z in (0.55, 0.80, 1.10, 1.40, 1.75, 2.15, 2.60, 3.10, 3.65, 4.20)]
    prof += [(0.36, 4.70), (0.42, 4.80), (0.42, 4.915)]
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z))
              for k in range(seg)] for r, z in prof]
    for i in range(len(rings) - 1):
        for k in range(seg):
            kk = (k + 1) % seg
            bm.faces.new([rings[i][k], rings[i][kk], rings[i + 1][kk], rings[i + 1][k]]).material_index = MI_WALL
    bm.faces.new(rings[0][::-1]).material_index = MI_WALL
    bm.faces.new(rings[-1]).material_index = MI_WALL
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return bm


def roughen(bm, pinned):
    """Inward-only displacement, 0..UNEVEN, so nothing grows past the original envelope."""
    bm.normal_update()
    moves = []
    for v in bm.verts:
        if pinned(v.co):
            continue
        n = smooth_noise(v.co, 4.3) + 0.5 * smooth_noise(v.co, 11.0, 7.0)
        d = UNEVEN * min(1.0, max(0.0, 0.5 + 0.8 * n))
        move = -v.normal * d
        if v.co.z < 1e-6 or v.co.z > HW - 1e-6:
            move.z = 0.0
        moves.append((v, move))
    for v, m in moves:
        v.co += m


plinth_bm = grid_box(0.45, [0.0, 0.08, 0.20, 0.28], MI_TRIM)
abacus_bm = grid_box(0.46, [4.90, 4.98, 5.12, HW], MI_TRIM)
shaft_bm = shaft_solid()


def face_mid(h):
    """Pin one vertex per side face so the bounding box stays exact."""
    return lambda c: (min(abs(c.x), abs(c.y)) < 1e-6 and max(abs(c.x), abs(c.y)) > h - 1e-6)


roughen(plinth_bm, face_mid(0.45))
roughen(abacus_bm, face_mid(0.46))
roughen(shaft_bm, lambda c: c.z < 0.3 or c.z > 4.89)
plinth = to_obj(plinth_bm, "plinth")
abacus = to_obj(abacus_bm, "abacus")
shaft = to_obj(shaft_bm, "shaft")

# ------------------------------------------------------------------ chips


def block_edges(h, z0, z1):
    """12 block edges as (start, end, outward diagonal)."""
    out = []
    for z, sz in ((z0, -1), (z1, 1)):
        for ax, s in ((0, -1), (0, 1), (1, -1), (1, 1)):
            a, b, d = [0, 0, z], [0, 0, z], [0, 0, sz]
            a[ax] = b[ax] = s * h
            a[1 - ax], b[1 - ax] = -h, h
            d[ax] = s
            out.append((Vector(a), Vector(b), Vector(d).normalized()))
    for sx in (-1, 1):
        for sy in (-1, 1):
            out.append((Vector((sx * h, sy * h, z0)), Vector((sx * h, sy * h, z1)), Vector((sx, sy, 0)).normalized()))
    return out


def chip_cutter(a, b, out, depth, length, t):
    """Jagged lump whose innermost point sits `depth` behind the bevel surface."""
    edge = (b - a).normalized()
    side = edge.cross(out).normalized()
    inset = BEVEL * (math.sqrt(2) - 1)          # sharp corner to bevel arc, along the diagonal
    rad = depth * 1.6 + 0.02                    # cutter half-size along the diagonal
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    for v in bm.verts:
        j = 1.0 + rng.uniform(-0.22, 0.22)
        p = v.co * j
        v.co = edge * (p.x * length / 2) + side * (p.y * rad * 2.0) + out * (p.z * rad)
    bm.normal_update()
    reach = BVHTree.FromBMesh(bm).ray_cast(Vector((0, 0, 0)), -out)[3]
    bmesh.ops.translate(bm, verts=list(bm.verts), vec=a.lerp(b, t) + out * (reach - inset - depth))
    on_edge = a.lerp(b, t)
    for v in bm.verts:                          # no part of the lump may reach deeper than CHIP_MAX
        d = (on_edge - v.co).dot(out) - inset
        if d > CHIP_MAX:
            v.co += out * (d - CHIP_MAX)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.material_index = MI_CHIP
    return to_obj(bm, "chip")


targets = []  # (solid, edge)
for solid, h, z0, z1 in ((plinth, 0.45, 0.0, 0.28), (abacus, 0.46, 4.90, HW)):
    for e in block_edges(h, z0, z1):
        targets.append((solid, e))
total_edges = len(targets)
# floor edges and the top of the abacus (hidden under the vault) are never picked
visible = [t for t in targets
           if not ((t[1][0].z < 1e-6 and t[1][1].z < 1e-6) or (t[1][0].z > HW - 1e-6 and t[1][1].z > HW - 1e-6))]
chosen = rng.sample(visible, round(0.35 * total_edges))
cutters = {plinth: [], abacus: [], shaft: []}
chip_log = []
for solid, (a, b, out) in chosen:
    vertical = abs(b.z - a.z) > 1e-6
    depth = rng.uniform(CHIP_MAX - 0.004, CHIP_MAX)
    length = rng.uniform(0.15, 0.21) if vertical else rng.uniform(0.24, 0.38)
    t = rng.uniform(0.35, 0.65) if vertical else rng.uniform(0.22, 0.78)
    cutters[solid].append(chip_cutter(a, b, out, depth, length, t))
    chip_log.append((solid.name, round(depth, 3), round(length, 3)))

# ------------------------------------------------------------------ cracks


def crack_cutter(points, normals, width, depth):
    """Triangular groove along a polyline on the surface; tapers to nothing at both ends."""
    bm = bmesh.new()
    n = len(points)
    rings = []
    for i, (p, nrm) in enumerate(zip(points, normals)):
        tan = (points[min(i + 1, n - 1)] - points[max(i - 1, 0)]).normalized()
        side = tan.cross(nrm).normalized()
        k = 0.15 + 0.85 * math.sin(math.pi * i / (n - 1)) ** 0.6
        rings.append([bm.verts.new(p + side * width * k + nrm * 0.02),
                      bm.verts.new(p - nrm * (depth * k)),
                      bm.verts.new(p - side * width * k + nrm * 0.02)])
    for i in range(n - 1):
        for j in range(3):
            jj = (j + 1) % 3
            bm.faces.new([rings[i][j], rings[i][jj], rings[i + 1][jj], rings[i + 1][j]])
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.material_index = MI_CRACK
    return to_obj(bm, "crack")


shaft_tree = BVHTree.FromObject(shaft, bpy.context.evaluated_depsgraph_get())


def shaft_point(angle, z):
    d = Vector((math.cos(angle), math.sin(angle), 0))
    hit, _, _, _ = shaft_tree.ray_cast(Vector((0, 0, z)) + d * 1.0, -d)
    return hit, d


if not V2:
    # crack 1: shaft, eye height, on the +X/+Y quadrant
    pts, nrms = [], []
    ang = math.radians(52)
    for i in range(11):
        z = 1.15 + i * 0.125 + (rng.uniform(-0.025, 0.025) if 0 < i < 10 else 0.0)
        ang += rng.uniform(-0.05, 0.085) * (1 if i % 2 else -0.6)
        p, d = shaft_point(ang, z)
        pts.append(p)
        nrms.append(d)
    cutters[shaft].append(crack_cutter(pts, nrms, 0.011, 0.016))

# crack 2: plinth, +Y face, from the top edge down towards the floor
pts = [Vector((x, 0.45 - 0.004, z)) for x, z in
       ((0.17, 0.285), (0.19, 0.235), (0.165, 0.19), (0.195, 0.135), (0.19, 0.08), (0.22, 0.035))]
face_normal = Vector((0, 1, 0))
if V2:  # the single v2 crack sits on the -X face, mirrored along the edge
    pts = [Vector((-p.y, -p.x * 0.9, p.z)) for p in pts]
    face_normal = Vector((-1, 0, 0))
cutters[plinth].append(crack_cutter(pts, [face_normal] * len(pts), 0.008, 0.012))

# ------------------------------------------------------------------ booleans and merge


def apply_cutters(solid, cs):
    for c in cs:
        m = solid.modifiers.new("cut", "BOOLEAN")
        m.operation = "DIFFERENCE"
        m.solver = "MANIFOLD"
        m.material_mode = "INDEX"
        m.object = c
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(solid.evaluated_get(dg))
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    return bm


main = bmesh.new()
for solid, base_mi in ((plinth, MI_TRIM), (shaft, MI_WALL), (abacus, MI_TRIM)):
    bm = apply_cutters(solid, cutters[solid])
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0005)
    bmesh.ops.dissolve_degenerate(bm, dist=0.0005, edges=list(bm.edges))
    bad = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    print(f"SOLID {solid.name}: non-manifold edges {bad}")
    vmap = {v: main.verts.new(v.co) for v in bm.verts}
    for f in bm.faces:
        nf = main.faces.new([vmap[v] for v in f.verts])
        # keep the chip/crack tag for now; remember which stone slot it belongs to
        nf.material_index = f.material_index if f.material_index >= MI_CHIP else base_mi
        nf.smooth = False
    bm.free()
for o in [plinth, abacus, shaft] + [c for cs in cutters.values() for c in cs]:
    bpy.data.objects.remove(o)

def dupes():
    seen, n = set(), 0
    for f in main.faces:
        k = frozenset(f.verts)
        n += k in seen
        seen.add(k)
    return n


def open_edges():
    return sum(1 for e in main.edges if len(e.link_faces) != 2)


print("BEFORE TRI dupes", dupes(), "nonmanifold", open_edges())
main.normal_update()
# Boolean output has concave n-gons. Triangulate them one at a time: where the tessellation would reuse an
# existing edge as a diagonal (which folds faces onto each other), fan the face from its centre instead.
poked = 0
for f in [f for f in main.faces if len(f.verts) > 3]:
    vs = list(f.verts)
    mi = f.material_index
    tess = mathutils.geometry.tessellate_polygon([[v.co for v in vs]])
    sides = {frozenset((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))}
    diags = {frozenset((vs[t[i]], vs[t[(i + 1) % 3]])) for t in tess for i in range(3)} - sides
    if len(tess) != len(vs) - 2 or any(main.edges.get(tuple(d)) is not None for d in diags):
        bmesh.ops.poke(main, faces=[f])
        poked += 1
        continue
    normal = f.normal.copy()
    main.faces.remove(f)
    for t in tess:
        nf = main.faces.new([vs[i] for i in t])
        nf.material_index = mi
        nf.normal_update()
        if nf.normal.dot(normal) < 0:
            nf.normal_flip()
print("POKED", poked)
print("AFTER TRI dupes", dupes(), "nonmanifold", open_edges())
for e in main.edges:
    if len(e.link_faces) != 2:
        print("BADEDGE", len(e.link_faces), [tuple(round(c, 4) for c in v.co) for v in e.verts])
main.normal_update()
main.verts.index_update()

# ------------------------------------------------------------------ vertex masks

tree = BVHTree.FromBMesh(main)
dirs = []
for i in range(96):  # fixed sphere samples
    z = 1 - 2 * (i + 0.5) / 96
    r = math.sqrt(1 - z * z)
    a = i * math.pi * (3 - math.sqrt(5))
    dirs.append(Vector((r * math.cos(a), r * math.sin(a), z)))


def occlusion(v):
    n = v.normal
    origin = v.co + n * 0.004
    hits = tot = 0
    for d in dirs:
        if d.dot(n) <= 0.15:
            continue
        tot += 1
        floor = d.z < 0 and origin.z / -d.z < 0.2
        if floor or tree.ray_cast(origin, d, 0.2)[0] is not None:
            hits += 1
    return hits / max(tot, 1)


def clamp(x):
    return min(1.0, max(0.0, x))


vert_masks = []
for v in main.verts:
    stone = all(f.material_index < MI_CHIP for f in v.link_faces)
    convex = max((e.calc_face_angle_signed(0.0) for e in v.link_edges if len(e.link_faces) == 2), default=0.0)
    r = clamp((math.degrees(convex) - 29.0) / 14.0) * clamp(0.75 + 0.5 * smooth_noise(v.co, 7.0, 3.0))
    g = clamp((occlusion(v) - 0.12) * 1.3) if stone else 0.0
    g = clamp(g + max(0.0, smooth_noise(v.co, 2.6, 11.0)) * 0.18)
    b = clamp(1.0 - v.co.z / DAMP_HEIGHT) ** 1.3
    b = clamp(b * (1.0 + 0.6 * smooth_noise(v.co, 3.1, 19.0)))
    vert_masks.append((r, g, b, 1.0))

masks = []  # one per loop, in face order
for f in main.faces:
    for l in f.loops:
        r, g, b, a = vert_masks[l.vert.index]
        if f.material_index == MI_CHIP:
            r, g = 1.0, max(g, 0.25)
        elif f.material_index == MI_CRACK:
            r, g = 0.1, 1.0
        elif any(q.material_index == MI_CRACK for q in l.vert.link_faces):
            r = 0.0  # the crack rim is not worn edge; a value here would smear across the long facet
        masks.append((r, g, b, a))

# chip and crack faces go back to their stone slot
for f in main.faces:
    if f.material_index >= MI_CHIP:
        z = f.calc_center_median().z
        f.material_index = MI_TRIM if (z < 0.281 or z > 4.899) else MI_WALL

# UV0: world box projection, same as the original kit
uv0 = main.loops.layers.uv.new("UVMap")
main.loops.layers.uv.new("UVAO")
main.normal_update()
for f in main.faces:
    ax = max(range(3), key=lambda i: abs(f.normal[i]))
    for l in f.loops:
        p = l.vert.co
        u, w = (p.x, p.y) if ax == 2 else ((p.y, p.z) if ax == 0 else (p.x, p.z))
        l[uv0].uv = (u / TILE, w / TILE)

me = bpy.data.meshes.new(NAME + "_worn")
main.to_mesh(me)
main.free()
print("VALIDATE changed", me.validate(verbose=True), len(me.vertices), len(masks))
for m in slot_mats:
    me.materials.append(m)
attr = me.color_attributes.new("wear_masks", "FLOAT_COLOR", "CORNER")
# smooth the gentle unevenness, keep the 16-sided shaft facets and chip rims sharp
for poly in me.polygons:
    poly.use_smooth = True
me.set_sharp_from_angle(angle=math.radians(17))
# the unevenness can flatten a facet edge below the threshold: keep all 16 shaft meridians sharp


def meridian(co):
    step = math.degrees(math.atan2(co.y, co.x)) / 22.5
    return abs(step - round(step)) * 22.5 < 0.4 and 0.34 < math.hypot(co.x, co.y) < 0.425


for e in me.edges:
    p0, p1 = (me.vertices[i].co for i in e.vertices)
    if meridian(p0) and meridian(p1) and abs(math.atan2(p0.y, p0.x) - math.atan2(p1.y, p1.x)) < 0.02:
        if abs(p0.z - p1.z) > 0.02:
            e.use_edge_sharp = True
for i, c in enumerate(masks):
    attr.data[i].color = c
me.color_attributes.active_color = attr
me.color_attributes.render_color_index = 0

old_mesh = orig.data
orig.data = me
bpy.data.meshes.remove(old_mesh)
obj = orig
assert obj.name == NAME

# ------------------------------------------------------------------ UV1 and AO bake

bpy.ops.object.select_all(action="DESELECT")
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
me.uv_layers.active = me.uv_layers["UVAO"]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.006, scale_to_bounds=False)
bpy.ops.object.mode_set(mode="OBJECT")
me.uv_layers.active = me.uv_layers["UVMap"]
me.uv_layers["UVMap"].active_render = True

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 128
scene.cycles.seed = SEED
world = bpy.data.worlds.new("w")
scene.world = world
world.light_settings.distance = 0.5
proxy.hide_render = True
fm = bpy.data.meshes.new("floor")
fm.from_pydata([(-2, -2, -0.001), (2, -2, -0.001), (2, 2, -0.001), (-2, 2, -0.001)], [], [(0, 1, 2, 3)])
floor = bpy.data.objects.new("bake_floor", fm)
col.objects.link(floor)

ao = bpy.data.images.new(NAME + "_ao", 1024, 1024, alpha=False)
ao.colorspace_settings.name = "Non-Color"
ao_nodes = []
for m in slot_mats:
    nt = m.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = ao
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVAO"
    nt.links.new(uvn.outputs["UV"], tex.inputs["Vector"])
    for n in nt.nodes:
        n.select = False
    tex.select = True
    nt.nodes.active = tex
    ao_nodes.append((nt, tex))
bpy.ops.object.bake(type="AO", margin=8, uv_layer="UVAO")
ao.filepath_raw = AO_PNG
ao.file_format = "PNG"
ao.save()
bpy.data.objects.remove(floor)

# glTF occlusionTexture: the exporter reads the "Occlusion" input of a group with this name
grp = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
grp.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
for nt, tex in ao_nodes:
    g = nt.nodes.new("ShaderNodeGroup")
    g.node_tree = grp
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], g.inputs["Occlusion"])

# ------------------------------------------------------------------ export

os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
bpy.ops.object.select_all(action="DESELECT")
obj.select_set(True)
proxy.select_set(True)
bpy.context.view_layer.objects.active = obj
bpy.ops.export_scene.gltf(filepath=OUT_GLB, export_format="GLB", use_selection=True, export_yup=True,
                          export_image_format="AUTO", export_vertex_color="ACTIVE",
                          export_all_vertex_colors=False, export_active_vertex_color_when_no_material=False)
for d in dummy:
    bpy.data.materials.remove(d)
ao.pack()
bpy.ops.wm.save_as_mainfile(filepath=BLEND)

tris = len(me.polygons)
ptris = sum(len(p.vertices) - 2 for p in proxy.data.polygons)
cs = [v.co for v in me.vertices]
print("CHIPS", len(chip_log), "of", total_edges, "block edges", chip_log)
print("TRIS visible", tris, "proxy", ptris, "total", tris + ptris)
print("BBOX", [round(min(c[i] for c in cs), 4) for i in range(3)], [round(max(c[i] for c in cs), 4) for i in range(3)])
assert tris + ptris <= 2000
