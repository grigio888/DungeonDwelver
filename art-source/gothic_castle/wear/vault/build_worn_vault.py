"""Worn cs_vault_cross_2p3 and its crack-free variant _v2. Headless:
    blender -b --factory-startup --python art-source/gothic_castle/wear/vault/build_worn_vault.py
Writes the GLB, AO PNG, source .blend and previews. Reads (never edits) tools/build_castle_kit.py.
Vertex colour "wear": R = edge wear, G = cavity/grime, B = damp/moss weight (linear).
B is 0 everywhere: damp falls from 1 at the floor to 0 at 1.6 m and the vault starts at 4.96 m;
no moss weighting is painted.
"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
BASE = "cs_vault_cross_2p3"
SEED = 1207
ORIG = os.path.join(ROOT, "assets/models/castle_kit", BASE + ".glb")
PREV = os.path.join(HERE, "preview")

kit = {"__name__": "kit"}
src = os.path.join(ROOT, "art-source/gothic_castle/tools/build_castle_kit.py")
exec(compile(open(src).read(), src, "exec"), kit)
G, HW, RISE, THICK = kit["G"], kit["HW"], kit["ROOM_RISE"], kit["VAULT_T"]
A = G / 2
rng = random.Random(SEED)          # reseeded per variant


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def noise(x, y, waves):
    """Periodic over G, so neighbouring cells agree. Range about -1..1."""
    return sum(math.sin(2 * math.pi * (i * x + j * y) / G + p) for i, j, p in waves) / len(waves)


def waves(n):
    return [(rng.randint(-3, 3), rng.randint(1, 3), rng.uniform(0, 6.28)) for _ in range(n)]


# shared by both variants, so grime matches across a boundary between them
W_GRIME = waves(5)


def zf(x, y):
    # snap float32 Vector coordinates back onto the far planes (the arch is steep there)
    x, y = (G if abs(v - G) < 1e-5 else v for v in (x, y))
    return HW + min(kit["arch_rise"](x - A, A, RISE), kit["arch_rise"](y - A, A, RISE))


def uneven(x, y):
    """Vertical offset, max 0.01 m. Zero on cell boundaries and at the crown (keeps bbox)."""
    edge = smooth(min(x, G - x, y, G - y) / 0.35)
    crown = smooth(math.hypot(x - A, y - A) / 0.35)
    return 0.01 * max(-1.0, min(1.0, 1.6 * noise(x, y, W_UNEVEN))) * edge * crown


def rib_dist(x, y):
    return min(abs(x - y), abs(x + y - G)) / math.sqrt(2)


def masks(x, y, z, edge=0.0, cavity=0.0):
    grime = cavity + 0.10 + 0.20 * noise(x, y, W_GRIME)
    return tuple(max(0.0, min(1.0, v)) for v in (edge, grime, 0.0)) + (1.0,)


# ---------------------------------------------------------------- slab (closed, 0.15 m, cracks)

N = 16
CRACK_PATHS = [
    [(5, 1), (6, 2), (6, 3), (7, 4), (7, 5), (8, 6)],
    [(15, 10), (14, 9), (13, 9), (12, 8), (11, 8)],
]
VARIANTS = {BASE: (SEED, CRACK_PATHS), BASE + "_v2": (SEED + 1, [])}


def build_slab(bm, col):
    main_verts = {}
    xy = {(i, j): Vector((G * i / N, G * j / N)) for i in range(N + 1) for j in range(N + 1)}
    for path in CRACKS:
        for k in path[1:-1]:
            xy[k] += Vector((rng.uniform(-0.035, 0.035), rng.uniform(-0.035, 0.035)))

    def vert(key, p, dz, edge=0.0, cavity=0.0):
        if key not in main_verts:
            z = zf(p.x, p.y) + uneven(p.x, p.y) + dz
            v = bm.verts.new((p.x, p.y, z))
            main_verts[key] = v
            col[v] = masks(p.x, p.y, z, edge, cavity)
        return main_verts[key]

    def bot_key(k):
        p = xy[k]
        junction = 0.55 * (1.0 - smooth((rib_dist(p.x, p.y) - 0.09) / 0.2))
        return vert(("b",) + k, p, 0.0, cavity=junction)

    def top_key(k):
        return vert(("t",) + k, xy[k], THICK)

    # underside faces, split along the crack diagonals
    steps = [(a, b) for path in CRACKS for a, b in zip(path, path[1:])]
    diag = {frozenset(s) for s in steps if s[0][0] != s[1][0] and s[0][1] != s[1][1]}
    faces = []
    for i in range(N):
        for j in range(N):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if frozenset((q[0], q[2])) in diag:
                faces += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
            elif frozenset((q[1], q[3])) in diag:
                faces += [[q[0], q[1], q[3]], [q[1], q[2], q[3]]]
            else:
                faces.append(q)

    # open each crack: left and right lips plus a centre line pushed up into the slab
    lip = {}                                  # (face index, grid key) -> vertex
    groove = []
    for path in CRACKS:
        L, C, R = {}, {}, {}
        for n, k in enumerate(path):
            if n in (0, len(path) - 1):
                L[k] = C[k] = R[k] = bot_key(k)
                continue
            p, prev, nxt = xy[k], xy[path[n - 1]], xy[path[n + 1]]
            t = (nxt - prev).normalized()
            side = Vector((-t.y, t.x))
            half = rng.uniform(0.006, 0.010)
            L[k] = vert(("L",) + k, p + side * half, 0.0, edge=0.7, cavity=0.35)
            R[k] = vert(("R",) + k, p - side * half, 0.0, edge=0.7, cavity=0.35)
            C[k] = vert(("C",) + k, p, rng.uniform(0.013, 0.022), cavity=1.0)
            ang = lambda d: math.atan2(d.y, d.x) % (2 * math.pi)
            a_next = ang(nxt - p)
            span = (ang(prev - p) - a_next) % (2 * math.pi)
            for fi, f in enumerate(faces):
                if k in f:
                    cen = sum((xy[v] for v in f), Vector((0, 0))) / len(f)
                    left = (ang(cen - p) - a_next) % (2 * math.pi) < span
                    lip[(fi, k)] = L[k] if left else R[k]
        for a, b in zip(path, path[1:]):
            for side_a, side_b in ((L, C), (C, R)):
                quad = [side_a[a], side_a[b], side_b[b], side_b[a]]
                groove.append(list(dict.fromkeys(quad)))

    out = [bm.faces.new([lip.get((fi, k)) or bot_key(k) for k in f]) for fi, f in enumerate(faces)]
    out += [bm.faces.new(g) for g in groove]
    for i in range(N):
        for j in range(N):
            out.append(bm.faces.new([top_key(k) for k in ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))]))
    ring = ([(i, 0) for i in range(N)] + [(N, j) for j in range(N)]
            + [(N - i, N) for i in range(N)] + [(0, N - j) for j in range(N)])
    for a, b in zip(ring, ring[1:] + ring[:1]):
        out.append(bm.faces.new([bot_key(a), bot_key(b), top_key(b), top_key(a)]))
    bmesh.ops.recalc_face_normals(bm, faces=out)


# ---------------------------------------------------------------- ribs (chamfered, chipped)

RIB_W, RIB_D, RIB_N, CHAMFER = 0.18, 0.24, 24, 0.012


def pick_chips():
    """12 long chips on the 4 visible rib edges: ten span 2 stations (3 segments, about 0.6 m),
    two span 1, so 34 of 96 edge segments (35 %). Depth 0.024-0.030 m below the base chamfer.
    Stations 0, 1, 23, 24 (cell corners) and 11-13 (rib crossing) stay whole."""
    allowed = set(range(2, 23)) - {11, 12, 13}
    chips = {}
    for row, lengths in enumerate(([2, 2, 2], [2, 2, 2], [2, 2, 1], [2, 2, 1])):
        while True:
            order = rng.sample(lengths, len(lengths))
            runs = sorted((rng.randint(2, 22), n) for n in order)
            if (all(set(range(k, k + n)) <= allowed for k, n in runs)
                    and all(b[0] > a[0] + a[1] for a, b in zip(runs, runs[1:]))):
                break
        for k, n in runs:
            for i in range(n):
                chips[(row // 2, row % 2, k + i)] = rng.uniform(0.024, 0.030)
    deepest = rng.choice(sorted(chips))
    chips[deepest] = 0.030
    return chips


def build_rib(bm, col, rib, sgn):
    rings = []
    for k in range(RIB_N + 1):
        t = -1 + 2 * k / RIB_N
        P = Vector((A + t * A, A + sgn * t * A, HW + kit["arch_rise"](t * A, A, RISE)))
        P.z += uneven(P.x, P.y)
        d = Vector((1, sgn, 0)).normalized()
        L = Vector((d.y, -d.x, 0))
        legs, edge = [], []
        for s in (0, 1):
            depth = CHIPS.get((rib, s, k))
            if depth is None:
                legs.append((CHAMFER, CHAMFER))
                edge.append(0.3)
            else:
                e = depth * math.sqrt(2)          # neither end recedes more than depth
                f = [1.0, rng.uniform(0.7, 1.0)]
                rng.shuffle(f)
                legs.append((CHAMFER + e * f[0], CHAMFER + e * f[1]))
                edge.append(1.0)
        (s0, b0), (s1, b1) = legs
        w = RIB_W / 2
        pts = [  # (lateral, down, edge wear, cavity)
            (w, -0.04, 0.0, 0.9),
            (w, RIB_D - s0, edge[0], 0.0),
            (w - b0, RIB_D, edge[0], 0.0),
            (-w + b1, RIB_D, edge[1], 0.0),
            (-w, RIB_D - s1, edge[1], 0.0),
            (-w, -0.04, 0.0, 0.9),
        ]
        ring = []
        for lat, down, e, cav in pts:
            p = P + L * lat + Vector((0, 0, -down))
            v = bm.verts.new(p)
            col[v] = masks(p.x, p.y, p.z, e, cav)
            ring.append(v)
        rings.append(ring)
    faces = []
    for i in range(RIB_N):
        for k in range(6):
            kk = (k + 1) % 6
            f = bm.faces.new([rings[i][k], rings[i][kk], rings[i + 1][kk], rings[i + 1][k]])
            f.material_index = 1
            faces.append(f)
    faces += [bm.faces.new(rings[0]), bm.faces.new(rings[-1])]   # caps stay slot 0, as the original
    bmesh.ops.recalc_face_normals(bm, faces=faces)


# ---------------------------------------------------------------- mesh, checks, bake, export


def new_material(name, rough, albedo, ao=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = albedo
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = 0.0
    m.use_backface_culling = True
    return m


def add_occlusion(m, image):
    """glTF occlusionTexture on TEXCOORD_1, through the exporter's output group."""
    nt = m.node_tree
    grp = bpy.data.node_groups.get("glTF Material Output")
    if grp is None:
        grp = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        grp.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    node = nt.nodes.new("ShaderNodeGroup")
    node.node_tree = grp
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVAO"
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], node.inputs["Occlusion"])


def only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def build():
    bm = bmesh.new()
    col = {}
    build_slab(bm, col)
    build_rib(bm, col, 0, 1.0)
    build_rib(bm, col, 1, -1.0)
    bad = [e for e in bm.edges if len(e.link_faces) != 2]
    assert not bad, f"not closed: {len(bad)} edges"
    colours = [col[v] for f in bm.faces for v in f.verts]
    kit["box_uv"](bm)
    me = bpy.data.meshes.new(NAME)
    bm.to_mesh(me)
    bm.free()
    attr = me.color_attributes.new("wear", "FLOAT_COLOR", "CORNER")
    for d, c in zip(attr.data, colours):
        d.color = c
    me.color_attributes.active_color = attr
    obj = bpy.data.objects.new(NAME, me)
    bpy.context.scene.collection.objects.link(obj)

    albedo = bpy.data.images.load(kit["TEX_PATH"])
    albedo.name = "castle_masonry_albedo"
    mats = [new_material("castle_vault", 0.95, albedo), new_material("castle_trim", 0.90, albedo)]
    for m in mats:
        me.materials.append(m)

    # second UV set for AO
    base = me.uv_layers[0].name
    me.uv_layers.new(name="UVAO", do_init=False)
    me.uv_layers.active = me.uv_layers["UVAO"]
    only(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")

    ao = bpy.data.images.new(NAME + "_ao", 1024, 1024, alpha=False)
    ao.colorspace_settings.name = "Non-Color"
    for m in mats:
        node = m.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = ao
        m.node_tree.nodes.active = node
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 128
    scene.cycles.seed = SEED
    scene.world = scene.world or bpy.data.worlds.new("w")
    scene.world.light_settings.distance = 0.5
    bpy.ops.object.bake(type="AO", margin=6)
    ao.filepath_raw = AO_PNG
    ao.file_format = "PNG"
    ao.save()
    me.uv_layers.active = me.uv_layers[base]
    me.uv_layers[base].active_render = True
    for m in mats:
        add_occlusion(m, ao)
    return obj


def export(obj):
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    only(obj)
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True,
                              export_image_format="JPEG", export_vertex_color="ACTIVE",
                              export_all_vertex_colors=False)


# ---------------------------------------------------------------- previews


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in set(bpy.data.objects) - before if o.type == "MESH"][0]


def preview_material(vertex_colour=False):
    m = bpy.data.materials.new("preview")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.95
    bsdf.inputs["Base Color"].default_value = (0.22, 0.21, 0.2, 1)
    if vertex_colour:
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_name = vertex_colour
        e = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(a.outputs["Color"], e.inputs["Color"])
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        nt.links.new(e.outputs["Emission"], out.inputs["Surface"])
    return m


def render(path, cam_loc, target, lens):
    scene = bpy.context.scene
    cam = scene.camera
    cam.location = cam_loc
    cam.rotation_euler = (Vector(target) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = np.array(img.pixels[:]).reshape(-1, 4)[:, :3]
    print(f"RENDER {os.path.basename(path)} mean={px.mean():.3f} std={px.std():.3f}")
    assert px.std() > 0.03, "blank render"


def previews():
    os.makedirs(PREV, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.render.resolution_x, scene.render.resolution_y = 1200, 900
    scene.world = bpy.data.worlds.new("w")
    scene.world.use_nodes = True
    bg = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.3, 0.33, 0.4, 1)
    bg.inputs["Strength"].default_value = 0.25
    scene.camera = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(scene.camera)
    light = bpy.data.objects.new("rake", bpy.data.lights.new("rake", "AREA"))
    light.data.size = 0.12
    light.data.energy = 25
    light.location = (0.12, 0.75, 5.35)
    light.rotation_euler = Vector((1.0, 0.25, 0.55)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(light)
    objs = {"before": import_glb(ORIG)}
    for label, name in (("after", BASE), ("after_v2", BASE + "_v2")):
        objs[label] = import_glb(out_path(name))
    clay = preview_material()
    for o in objs.values():
        for i in range(len(o.data.materials)):
            o.data.materials[i] = clay
    for label, o in objs.items():
        for other in objs.values():
            other.hide_render = other != o
        render(os.path.join(PREV, f"{label}_underside.png"), (1.3, 0.1, 3.0), (1.1, 1.3, 6.5), 22)
        render(os.path.join(PREV, f"{label}_close.png"), (1.45, 0.35, 5.0), (1.3, 0.75, 6.2), 24)
    scene.view_settings.view_transform = "Standard"
    for label in ("after", "after_v2"):
        o = objs[label]
        m = preview_material(o.data.color_attributes[0].name)
        for i in range(len(o.data.materials)):
            o.data.materials[i] = m
        for other in objs.values():
            other.hide_render = other != o
        render(os.path.join(PREV, f"{label}_masks_rgb.png"), (1.3, 0.1, 3.0), (1.1, 1.3, 6.5), 22)

    # measured checks against the original
    def info(o):
        co = np.array([o.matrix_world @ v.co for v in o.data.vertices])
        return co, sum(len(p.vertices) - 2 for p in o.data.polygons)

    c0, t0 = info(objs["before"])
    on = lambda c: c[(np.abs(c[:, 0]) < 1e-5) | (np.abs(c[:, 0] - G) < 1e-5)
                     | (np.abs(c[:, 1]) < 1e-5) | (np.abs(c[:, 1] - G) < 1e-5)]
    print("TRIS before", t0, "BBOX", c0.min(0).round(4), c0.max(0).round(4))
    for label in ("after", "after_v2"):
        o = objs[label]
        c1, t1 = info(o)
        assert t1 <= 2000
        col = np.array([d.color[:] for d in o.data.color_attributes[0].data])
        moved = max(np.linalg.norm(c1 - p, axis=1).min() for p in on(c0))
        print("TRIS", label, t1, "BBOX", c1.min(0).round(4), c1.max(0).round(4))
        print("BOUNDARY", label, float(moved), "MAX_RGB", col[:, :3].max(0).round(3),
              "slots", len(o.data.materials), "uvs", len(o.data.uv_layers))


def out_path(name):
    return os.path.join(ROOT, "assets/models/castle_kit/worn", name + ".glb")


for name, (seed, cracks) in VARIANTS.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    NAME, CRACKS, OUT = name, cracks, out_path(name)
    AO_PNG = os.path.join(HERE, name + "_ao.png")
    rng = random.Random(seed)
    W_UNEVEN = waves(4)
    CHIPS = pick_chips()
    export(build())
    blend = "worn_vault_cross" + name[len(BASE):] + ".blend"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, blend), compress=True)
    print("DONE", name, "seed", seed, "chipped stations", len(CHIPS), "max depth", max(CHIPS.values()),
          "cracks", len(CRACKS))
previews()
