"""Worn floor flags: cs_floor_flag_2p3, _cracked, and variants _v2, _v3.

Run:  blender -b --factory-startup --python <absolute path to this file> [-- --previews]
(absolute path: the flatpak Blender does not start in the repo).
Reads the original GLBs (material and collision proxy are reused as they are).
Writes only: assets/models/castle_kit/worn/*.glb and this folder (AO PNGs, .blend, previews).

Cell-boundary rule: the outer sides of a flag are never sunk or raised. Chips cut them inwards only
(user decision), so nothing crosses the 0.015 m inset and flags stay solid to -0.5.
Damp (B) is DAMP_BASE on every outer side, so variants and rotations meet without a mask seam.
"""

import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

ROOT = "/var/home/ps5/Desktop/testing"
SRC_GLB = os.path.join(ROOT, "assets/models/castle_kit")
OUT_DIR = os.path.join(SRC_GLB, "worn")
HERE = os.path.join(ROOT, "art-source/gothic_castle/wear/floor")
PREV = os.path.join(HERE, "preview")

SEED = 1207
G = 2.3
JH = 0.015
BEV = 0.03
N = 10                 # top grid segments per flag side
BOT = -0.5
MAX_SINK = 0.03
AO_SIZE = 1024
CHIP_MAX = 0.03        # deepest cut, measured square to the face it cuts
DAMP_BASE = 0.25       # floor damp weight (mask B) along cell boundaries

# Per piece. sunk: {flag: depth at the inner (cell centre) corner}. flat: uniformly sunk flags (from the source).
# cracks: (flag, axis, start fraction, end fraction, pos at start, pos at end, depth)
PIECES = {
    "cs_floor_flag_2p3": dict(
        source="cs_floor_flag_2p3", seed=SEED,
        sunk={(1, 1): 0.024, (0, 0): 0.012}, flat={},
        cracks=[((0, 1), "h", 0.12, 1.0, 0.38, 0.57, 0.016)]),
    "cs_floor_flag_2p3_cracked": dict(
        source="cs_floor_flag_2p3_cracked", seed=SEED,
        sunk={(0, 1): 0.018}, flat={(1, 0): 0.03},
        cracks=[((1, 0), "h", 0.0, 0.93, 0.47, 0.66, 0.022),
                ((0, 0), "h", 0.22, 1.0, 0.31, 0.47, 0.018)]),
    "cs_floor_flag_2p3_v2": dict(
        source="cs_floor_flag_2p3", seed=SEED + 1,
        sunk={(1, 0): 0.026, (0, 1): 0.011}, flat={}, cracks=[]),
    "cs_floor_flag_2p3_v3": dict(
        source="cs_floor_flag_2p3", seed=SEED + 2,
        sunk={(0, 0): 0.022, (1, 1): 0.014}, flat={},
        cracks=[((1, 1), "h", 0.0, 0.55, 0.64, 0.74, 0.012)]),
}
SPANS = [(JH, G / 2 - JH), (G / 2 + JH, G - JH)]
SIDES = ("S", "E", "N", "W")


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


class Noise:
    """Value noise, periodic over one cell so masks and heights tile."""

    def __init__(self, seed, cells):
        r = random.Random(seed)
        self.n = cells
        self.g = [[r.random() for _ in range(cells)] for _ in range(cells)]

    def __call__(self, x, y):
        n = self.n
        u, v = x / G * n, y / G * n
        i, j = math.floor(u), math.floor(v)
        fu, fv = smooth(u - i), smooth(v - j)
        g = self.g
        a = g[i % n][j % n] * (1 - fu) + g[(i + 1) % n][j % n] * fu
        b = g[i % n][(j + 1) % n] * (1 - fu) + g[(i + 1) % n][(j + 1) % n] * fu
        return a * (1 - fv) + b * fv


def outer_sides(i, j):
    return {"W" if i == 0 else "E", "S" if j == 0 else "N"}


def pick_chips(rng):
    """6 of the 16 top edges (37.5%): 3 on cell-boundary sides, 3 on joint sides."""
    keys = [((i, j), s) for i in range(2) for j in range(2) for s in SIDES]
    outer = [k for k in keys if k[1] in outer_sides(*k[0])]
    inner = [k for k in keys if k not in outer]
    chips = {}
    for key in rng.sample(outer, 3) + rng.sample(inner, 3):
        chips[key] = dict(t=rng.uniform(0.3, 0.7), half=rng.uniform(0.24, 0.38),
                          jag=[rng.uniform(0.75, 1.0) for _ in range(N + 1)])
    return chips


def build_flag(i, j, cfg, chips, rng, hn, dn, out):
    x0, x1 = SPANS[i]
    y0, y1 = SPANS[j]
    ix0, ix1, iy0, iy1 = x0 + BEV, x1 - BEV, y0 + BEV, y1 - BEV
    outer = outer_sides(i, j)
    xs = [ix0 + (ix1 - ix0) * k / N for k in range(N + 1)]
    ys = [iy0 + (iy1 - iy0) * k / N for k in range(N + 1)]
    pos = [[[xs[a], ys[b]] for b in range(N + 1)] for a in range(N + 1)]
    crack_depth = [[0.0] * (N + 1) for _ in range(N + 1)]
    crack_near = [[0.0] * (N + 1) for _ in range(N + 1)]

    for flag, _axis, s0, s1, p0, p1, depth in cfg["cracks"]:
        if flag != (i, j):
            continue
        for a in range(N + 1):
            f = a / N
            c = p0 + (p1 - p0) * f
            if 0 < a < N:
                c += rng.uniform(-0.055, 0.055)
            c = iy0 + (iy1 - iy0) * c
            w = rng.uniform(0.010, 0.016)
            for b in range(N + 1):
                if b <= 4:
                    y = iy0 + (c - w - iy0) * b / 4
                elif b == 5:
                    y = c
                else:
                    y = c + w + (iy1 - c - w) * (b - 6) / 4
                pos[a][b][1] = y
            # fade out where the crack dies inside the stone, and before a cell-boundary side
            taper = 1.0
            if s0 > 0:
                taper *= smooth((f - s0) / 0.3)
            if s1 < 1:
                taper *= smooth((s1 - f) / 0.3)
            if "W" in outer:
                taper *= smooth(f / 0.3)
            if "E" in outer:
                taper *= smooth((1 - f) / 0.3)
            crack_depth[a][5] = depth * taper
            for b in (4, 5, 6):
                crack_near[a][b] = taper

    sink = cfg["sunk"].get((i, j), 0.0)
    flat = cfg["flat"].get((i, j), 0.0)

    def surface(x, y):
        wx = (x - ix0) / (ix1 - ix0)
        wy = (y - iy0) / (iy1 - iy0)
        wx = wx if i == 0 else 1 - wx
        wy = wy if j == 0 else 1 - wy
        wx, wy = min(max(wx, 0), 1), min(max(wy, 0), 1)
        dist = []
        for s in outer:
            dist.append({"W": x - ix0, "E": ix1 - x, "S": y - iy0, "N": iy1 - y}[s])
        fade = smooth(min(dist) / 0.22)
        bump = (hn(x, y) - 0.5) * 2 * 0.010 * fade
        if flat:
            bump = max(bump, 0.0)
        z = -flat - sink * wx * wy + bump
        return min(max(z, -MAX_SINK), 0.010)

    top = [[None] * (N + 1) for _ in range(N + 1)]

    def add(co, mask):
        out["co"].append(co)
        out["col"].append(mask)
        return len(out["co"]) - 1

    def masks(x, y, z, edge, chip, crack_lip, crack_core):
        low = min(max(-z / MAX_SINK, 0.0), 1.0)
        joint = 1.0 if edge else 0.0
        r = min(1.0, 0.35 * joint + 0.65 * chip + 0.6 * crack_lip)
        d_out = min({"W": x - ix0, "E": ix1 - x, "S": y - iy0, "N": iy1 - y}[s] for s in outer)
        away = smooth(d_out / 0.3)      # 0 on a cell-boundary side
        g = min(1.0, 0.9 * crack_core + 0.45 * joint + 0.35 * chip + 0.25 * low + 0.2 * max(dn(y, x) - 0.5, 0) * away)
        damp = smooth((dn(x, y) - 0.42) / 0.38)
        b = min(1.0, DAMP_BASE + away * (damp * (0.2 + 0.3 * joint + 0.4 * crack_core) + 0.3 * low))
        return (r, g, b, 1.0)

    # perimeter in CCW order, with the side each edge belongs to
    per = [(a, 0, "S", a / N) for a in range(N)] + [(N, b, "E", b / N) for b in range(N)] \
        + [(a, N, "N", a / N) for a in range(N, 0, -1)] + [(0, b, "W", b / N) for b in range(N, 0, -1)]

    def chip_at(a, b):
        """Chip strength 0..1 and its depth at a perimeter vertex (corners stay whole)."""
        if a in (0, N) and b in (0, N):
            return 0.0
        side = "S" if b == 0 else "N" if b == N else "W" if a == 0 else "E"
        ch = chips.get(((i, j), side))
        if not ch:
            return 0.0
        k = a if side in "SN" else b
        length = (ix1 - ix0) if side in "SN" else (iy1 - iy0)
        d = abs(k / N - ch["t"]) * length
        f = smooth(1.6 * (1 - d / ch["half"]))
        return f * ch["jag"][k]

    for a in range(N + 1):
        for b in range(N + 1):
            x, y = pos[a][b]
            edge = a in (0, N) or b in (0, N)
            z = surface(x, y)
            f = chip_at(a, b) if edge else 0.0
            zz = z - crack_depth[a][b] - 0.55 * CHIP_MAX * f
            px, py = x, y
            if f:
                pull = CHIP_MAX * f
                if b == 0:
                    py += pull
                elif b == N:
                    py -= pull
                if a == 0:
                    px += pull
                elif a == N:
                    px -= pull
            core = 1.0 if crack_depth[a][b] > 0.002 else 0.0
            lip = crack_near[a][b] if b in (4, 6) else 0.0
            top[a][b] = add((px, py, zz), masks(x, y, z, edge, f, lip, core * min(1, crack_depth[a][b] / 0.012)))

    # rings: bevel middle, bevel foot, bottom
    rings = [[top[a][b] for a, b, _s, _t in per]]
    for level in (1, 2, 3):
        ring = []
        for a, b, _s, _t in per:
            x, y = pos[a][b]
            ins = {1: BEV * (1 - math.sin(math.pi / 4)), 2: 0.0, 3: 0.0}[level]
            px = x0 + ins if a == 0 else x1 - ins if a == N else x
            py = y0 + ins if b == 0 else y1 - ins if b == N else y
            z = surface(x, y)
            f = chip_at(a, b)
            cut = CHIP_MAX * f / math.sqrt(2)      # 45 degree bevel
            if level == 1:
                zz = z - BEV * (1 - math.cos(math.pi / 4)) - crack_depth[a][b] - cut
                pull = cut
            elif level == 2:
                zz = z - BEV - crack_depth[a][b] - CHIP_MAX * f
                pull = 0.15 * CHIP_MAX * f
            else:
                zz, pull = BOT, 0.0
            if pull:
                if b == 0:
                    py += pull
                elif b == N:
                    py -= pull
                if a == 0:
                    px += pull
                elif a == N:
                    px -= pull
            if level == 3:
                mask = (0.0, 1.0, 0.0, 1.0)
            else:
                core = min(1, crack_depth[a][b] / 0.012)
                r, g, bb, al = masks(x, y, z, True, f, 0.0, core)
                if level == 1:
                    r = min(1.0, r + 0.25)
                else:
                    g = min(1.0, g + 0.3)
                mask = (r, g, bb, al)
            ring.append(add((px, py, zz), mask))
        rings.append(ring)

    faces = out["faces"]
    lay = out["lay"]          # per face: (kind, flag index, side)
    fi = i * 2 + j
    for a in range(N):
        for b in range(N):
            faces.append([top[a][b], top[a + 1][b], top[a + 1][b + 1], top[a][b + 1]])
            lay.append(("top", fi, None))
    n = len(per)
    for level in range(3):
        for k in range(n):
            kk = (k + 1) % n
            faces.append([rings[level + 1][k], rings[level + 1][kk], rings[level][kk], rings[level][k]])
            lay.append(("top", fi, None) if level < 2 else ("side", fi, per[k][2]))
    faces.append(rings[3][::-1])
    lay.append(("bottom", fi, None))


def ao_uv(kind, fi, side, co):
    """Own UV set: tops and bevels as one plan view, side walls as strips, bottoms in a small corner."""
    x, y, z = co
    if kind == "top":
        return (0.008 + x / G * 0.73, 0.008 + y / G * 0.73)
    i, j = fi // 2, fi % 2
    if kind == "bottom":
        return (0.76 + (x / G) * 0.2, 0.01 + (y / G) * 0.2)
    k = SIDES.index(side)
    span = SPANS[i] if side in "SN" else SPANS[j]
    t = ((x if side in "SN" else y) - span[0]) / (span[1] - span[0])
    u = 0.004 + k * 0.25 + t * 0.242
    v = 0.755 + fi * 0.061 + (z - BOT) / 0.52 * 0.052
    return (u, v)


def make_mesh(name, cfg, material):
    rng = random.Random(f"{cfg['seed']}:{name}")
    chips = pick_chips(rng)
    hn, dn = Noise(cfg["seed"], 6), Noise(cfg["seed"] + 31, 4)
    out = dict(co=[], col=[], faces=[], lay=[])
    for i in range(2):
        for j in range(2):
            build_flag(i, j, cfg, chips, rng, hn, dn, out)
    me = bpy.data.meshes.new(name)
    me.from_pydata(out["co"], [], out["faces"])
    me.materials.append(material)
    uv0 = me.uv_layers.new(name="UVMap")
    uv1 = me.uv_layers.new(name="UVMap_AO")
    col = me.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="POINT")
    for k, c in enumerate(out["col"]):
        col.data[k].color = c
    me.color_attributes.active_color = col
    me.color_attributes.render_color_index = 0
    me.update()
    for p, (kind, fi, side) in zip(me.polygons, out["lay"]):
        nrm = p.normal
        ax = max(range(3), key=lambda a: abs(nrm[a]))
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            u, v = (co.x, co.y) if ax == 2 else (co.y, co.z) if ax == 0 else (co.x, co.z)
            me.uv_layers["UVMap"].data[li].uv = (u / G, v / G)      # same box projection as the source
            me.uv_layers["UVMap_AO"].data[li].uv = ao_uv(kind, fi, side, co)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(40))
    me.uv_layers.active_index = 0
    uv0 = me.uv_layers["UVMap"]
    uv0.active_render = True
    return me


def setup_cycles(samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.seed = SEED
    if sc.world is None:
        sc.world = bpy.data.worlds.new("w")
    return sc


def bake_ao(obj, name):
    sc = setup_cycles(128)
    sc.world.light_settings.distance = 0.25
    img = bpy.data.images.new(name + "_ao", AO_SIZE, AO_SIZE, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    nt = obj.data.materials[0].node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap_AO"
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    for n in nt.nodes:
        n.select = False
    tex.select = True
    nt.nodes.active = tex
    # temporary neighbours so the boundary joints are occluded like the inner ones
    neigh = []
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx or dy:
                o = bpy.data.objects.new("n", obj.data)
                o.location = (dx * G, dy * G, 0)
                sc.collection.objects.link(o)
                neigh.append(o)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    obj.data.uv_layers.active_index = 1
    bpy.ops.object.bake(type="AO", margin=6, use_clear=True, uv_layer="UVMap_AO")
    obj.data.uv_layers.active_index = 0
    for o in neigh:
        bpy.data.objects.remove(o)
    img.filepath_raw = os.path.join(HERE, name + "_ao.png")
    img.file_format = "PNG"
    img.save()
    img.pack()
    # glTF occlusion slot
    group = bpy.data.node_groups.get("glTF Material Output")
    if group is None:
        group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        group.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    gn = nt.nodes.new("ShaderNodeGroup")
    gn.node_tree = group
    nt.links.new(tex.outputs["Color"], gn.inputs["Occlusion"])
    return img


def build(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    source = PIECES[name]["source"]
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC_GLB, source + ".glb"))
    old = bpy.data.objects[source]
    proxy = bpy.data.objects[source + "-convcolonly"]
    proxy_before = sorted(tuple(round(c, 5) for c in proxy.matrix_world @ v.co) for v in proxy.data.vertices)
    material = old.data.materials[0]
    assert material.name == "castle_floor", material.name
    old_mesh = old.data
    bpy.data.objects.remove(old)
    bpy.data.meshes.remove(old_mesh)
    proxy.name = proxy.data.name = name + "-convcolonly"
    me = make_mesh(name, PIECES[name], material)
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    proxy.hide_render = True
    bake_ao(obj, name)
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    proxy.select_set(True)
    path = os.path.join(OUT_DIR, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_image_format="AUTO", export_vertex_color="ACTIVE",
                              export_active_vertex_color_when_no_material=True, export_all_vertex_colors=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, name + "_worn.blend"))

    # verify from the exported file
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    v = bpy.data.objects[name]
    p = bpy.data.objects[name + "-convcolonly"]
    after = sorted(tuple(round(c, 5) for c in p.matrix_world @ q.co) for q in p.data.vertices)
    co = [q.co for q in v.data.vertices]
    print("REPORT", name,
          "tris", sum(len(f.vertices) - 2 for f in v.data.polygons),
          "proxy_tris", sum(len(f.vertices) - 2 for f in p.data.polygons),
          "proxy_unchanged", after == proxy_before,
          "bbox", [(round(min(c[a] for c in co), 4), round(max(c[a] for c in co), 4)) for a in range(3)],
          "slots", [m.name for m in v.data.materials],
          "uvs", [u.name for u in v.data.uv_layers],
          "colors", [c.name for c in v.data.color_attributes])
    cols = np.array([d.color[:] for d in v.data.color_attributes[0].data])
    print("REPORT mask max/mean", cols.max(0).round(2), cols.mean(0).round(2))


# ---------------------------------------------------------------- previews


def preview_material(albedo, ao, mode, uv_names):
    m = bpy.data.materials.new(mode)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.95
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    if mode == "mask":
        a = nt.nodes.new("ShaderNodeVertexColor")
        nt.links.new(a.outputs["Color"], bsdf.inputs["Base Color"])
        return m
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = albedo
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = uv_names[0]
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    if ao is None:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        return m
    t2 = nt.nodes.new("ShaderNodeTexImage")
    t2.image = ao
    u2 = nt.nodes.new("ShaderNodeUVMap")
    u2.uv_map = uv_names[1]
    nt.links.new(u2.outputs["UV"], t2.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeVectorMath")
    mix.operation = "MULTIPLY"
    nt.links.new(tex.outputs["Color"], mix.inputs[0])
    nt.links.new(t2.outputs["Color"], mix.inputs[1])
    nt.links.new(mix.outputs[0], bsdf.inputs["Base Color"])
    return m


def render(tag, name, folder, mode):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    loaded = name if folder == OUT_DIR else PIECES[name]["source"]
    bpy.ops.import_scene.gltf(filepath=os.path.join(folder, loaded + ".glb"))
    obj = bpy.data.objects[loaded]
    bpy.data.objects[loaded + "-convcolonly"].hide_render = True
    mat = obj.data.materials[0]
    albedo = next(n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and "_ao" not in n.image.name)
    ao = None
    if folder == OUT_DIR:
        ao = bpy.data.images.load(os.path.join(HERE, name + "_ao.png"))
        ao.colorspace_settings.name = "Non-Color"
    obj.data.materials[0] = preview_material(albedo, ao, mode, [u.name for u in obj.data.uv_layers])
    sc = setup_cycles(48)
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.35, 0.37, 0.42, 1)
    bg.inputs["Strength"].default_value = 1.0 if mode == "mask" else 0.35
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx or dy:
                o = bpy.data.objects.new("t", obj.data)
                o.location = (dx * G, dy * G, 0)
                sc.collection.objects.link(o)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 0.0 if mode == "mask" else 4.5
    sun.data.angle = math.radians(1.5)
    sun.rotation_euler = (math.radians(76), 0, math.radians(58))     # raking, 14 degrees above the floor
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 1200, 900
    views = {"close": ((1.15, -1.25, 2.35), (1.15, 1.15, 0.0), 40),
             "tiled": ((1.15, -4.6, 5.6), (1.15, 1.0, 0.0), 38)}
    for view, (loc, at, lens) in views.items():
        if mode == "mask" and view == "tiled":
            continue
        cam.location = loc
        cam.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        path = os.path.join(PREV, f"{name}_{tag}_{view}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(path)
        px = np.array(img.pixels[:]).reshape(-1, 4)[:, :3]
        print("REPORT render", os.path.basename(path), "mean", round(float(px.mean()), 3), "std", round(float(px.std()), 3))


def render_mixed():
    """5x5 floor mixing the four pieces and their quarter turns (seed 1207), raking sun."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = setup_cycles(48)
    meshes = {}
    for name in PIECES:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_DIR, name + ".glb"))
        new = [o for o in bpy.data.objects if o not in before]
        obj = next(o for o in new if "-convcolonly" not in o.name)
        ao = bpy.data.images.load(os.path.join(HERE, name + "_ao.png"))
        ao.colorspace_settings.name = "Non-Color"
        mat = obj.data.materials[0]
        albedo = next(n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and "_ao" not in n.image.name)
        obj.data.materials[0] = preview_material(albedo, ao, "lit", [u.name for u in obj.data.uv_layers])
        meshes[name] = obj.data
        for o in new:
            bpy.data.objects.remove(o)
    rng = random.Random(SEED)
    names = list(PIECES)
    for i in range(5):
        for j in range(5):
            name = rng.choices(names, weights=[0.25, 0.15, 0.35, 0.25])[0]
            turn = rng.randrange(4)
            o = bpy.data.objects.new(f"c{i}{j}", meshes[name])
            o.rotation_euler = (0, 0, turn * math.pi / 2)
            off = [(0, 0), (G, 0), (G, G), (0, G)][turn]      # keep the turned piece in its cell
            o.location = (i * G + off[0], j * G + off[1], 0)
            sc.collection.objects.link(o)
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.35, 0.37, 0.42, 1)
    bg.inputs["Strength"].default_value = 0.35
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle = 4.5, math.radians(1.5)
    sun.rotation_euler = (math.radians(76), 0, math.radians(58))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1200
    for view, loc, at, lens in (("wide", (5.75, -4.5, 9.5), (5.75, 5.2, 0.0), 35),
                                ("near", (4.6, 0.2, 3.0), (4.6, 4.0, 0.0), 35)):
        cam.location, cam.data.lens = loc, lens
        cam.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        path = os.path.join(PREV, f"mixed_{view}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(path)
        px = np.array(img.pixels[:]).reshape(-1, 4)[:, :3]
        print("REPORT render", os.path.basename(path), "mean", round(float(px.mean()), 3), "std", round(float(px.std()), 3))


os.makedirs(PREV, exist_ok=True)
for piece in PIECES:
    if "--previews" not in sys.argv:
        build(piece)
    render("before", piece, SRC_GLB, "lit")
    render("after", piece, OUT_DIR, "lit")
    render("masks", piece, OUT_DIR, "mask")
render_mixed()
