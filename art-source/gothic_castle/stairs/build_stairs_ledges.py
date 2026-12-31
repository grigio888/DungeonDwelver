"""Stair flights and drop ledges for the gothic castle kit.

blender -b --factory-startup --python build_stairs_ledges.py -- [--no-render] [--only PIECE...]
--only exports just those GLBs: no other piece, no previews, stairs_ledges.blend left as it is.

Contract: ../KIT.md section 5 (levels are 8.0 m apart). Blender Z up, +Y is up-stairs / towards the drop (Godot -Z).
Pivot: SW corner of the footprint at floor level. Units: metres.
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
GLB_DIR = os.path.join(ROOT, "assets", "models", "castle_kit")
PREVIEW_DIR = os.path.join(HERE, "previews")
RENDER = "--no-render" not in sys.argv
ONLY = [a for a in sys.argv[sys.argv.index("--only") + 1:] if not a.startswith("--")] if "--only" in sys.argv else None
if ONLY == []:
    raise SystemExit("--only needs a piece name")

G = 2.3
OUTER, CLEAR = 2 * G, 3.5
CURB = (OUTER - CLEAR) / 2  # 0.55
LEVEL = 8.0                    # dungeon_type.gd level_height_m
RUN_CELLS = 8                  # dungeon_type.gd stair_run_cells
RISE = LEVEL / RUN_CELLS       # 1.0 m per 2.3 m cell: 23.50 degrees
STEPS = 6                      # per cell
RISER, TREAD = RISE / STEPS, G / STEPS
SPRING = 5.2                   # owner A wall height / vault spring
ARCH_A, ARCH_H = 1.75, 1.85    # owner A corridor barrel (build_castle_kit.py)
TEXTURE = os.path.join(HERE, "..", "textures", "castle_masonry_albedo.png")

# name: (sRGB grey, metallic, roughness)
MATS = {
    "castle_wall": ((0.34, 0.34, 0.36), 0.0, 0.92),
    "castle_floor": ((0.42, 0.41, 0.41), 0.0, 0.95),
    "castle_vault": ((0.40, 0.40, 0.42), 0.0, 0.95),
    "castle_trim": ((0.56, 0.55, 0.54), 0.0, 0.90),
    "castle_metal": ((0.17, 0.16, 0.17), 0.0, 0.85),
}


TINTS = {"castle_wall": 1.0, "castle_floor": 0.85, "castle_vault": 1.0, "castle_trim": 1.0}


def linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def material(name):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    rgb, metal, rough = MATS[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = [linear(c) for c in rgb] + [1.0]
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if name in TINTS and os.path.exists(TEXTURE):
        tree = mat.node_tree
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(TEXTURE, check_existing=True)
        mix = tree.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        mix.inputs[7].default_value = [linear(TINTS[name])] * 3 + [1.0]
        tree.links.new(tex.outputs["Color"], mix.inputs[6])
        tree.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mat


# ---------------------------------------------------------------- primitives

def new_object(name, verts, faces, mat=None, bevel=0.0, segments=1):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0:
        sharp = [e for e in bm.edges
                 if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(25)]
        bmesh.ops.bevel(bm, geom=sharp, offset=bevel, segments=segments,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(me)
    bm.free()
    if mat:
        me.materials.append(material(mat))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def prism(name, loop_a, loop_b, mat=None, bevel=0.0, segments=1, caps=True, skip=()):
    """Loft two matching point loops. `skip` lists hidden side indices to drop."""
    n = len(loop_a)
    verts = list(loop_a) + list(loop_b)
    faces = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n) if i not in skip]
    if caps:
        faces += [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    return new_object(name, verts, faces, mat, bevel, segments)


def box(name, x0, x1, y0, y1, z0, z1, mat=None, bevel=0.0, segments=1):
    return prism(name,
                 [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],
                 [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
                 mat, bevel, segments)


def side_prism(name, x0, x1, profile, mat=None, bevel=0.0, segments=1):
    """Extrude a (y, z) profile across X."""
    return prism(name, [(x0, y, z) for y, z in profile],
                 [(x1, y, z) for y, z in profile], mat, bevel, segments)


def bar(name, p0, p1, radius, mat="castle_metal", sides=6):
    p0, p1 = Vector(p0), Vector(p1)
    axis = (p1 - p0).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    ring = [u * math.cos(t) * radius + v * math.sin(t) * radius
            for t in (math.tau * i / sides for i in range(sides))]
    return prism(name, [p0 + r for r in ring], [p1 + r for r in ring], mat)


def project(co, n):
    axis = max(range(3), key=lambda i: abs(n[i]))
    return (co.y, co.z) if axis == 0 else (co.x, co.z) if axis == 1 else (co.x, co.y)


# ---------------------------------------------------------------- stairs

def post(parts, cx, cy, base, height, size=0.46):
    """Square newel: shaft, cap, pyramid finial."""
    h, s = size / 2, size / 2 - 0.06
    parts.append(box("shaft", cx - s, cx + s, cy - s, cy + s, base,
                     base + height, "castle_wall", 0.03))
    parts.append(box("cap", cx - h, cx + h, cy - h, cy + h, base + height - 0.01,
                     base + height + 0.10, "castle_trim", 0.025))
    z = base + height + 0.09
    low = [(cx - s, cy - s, z), (cx + s, cy - s, z), (cx + s, cy + s, z), (cx - s, cy + s, z)]
    top = [(cx + dx * 0.02, cy + dy * 0.02, z + 0.14)
           for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    parts.append(prism("finial", low, top, "castle_trim"))


def flight_parts(parts, col, at_y=0.0, at_z=0.0, plinths=True, under=True):
    """One cell of flight: 6 steps, raking soffit, two 0.55 m side plinths whose
    flat top (z = RISE) carries owner A's walls. First riser half a tread in, so
    the line z = y * RISE / G cuts every step at mid height (+-0.083 m)."""
    half = CLEAR / 2
    prof = [(0.0, 0.0, "castle_floor")]
    for i in range(1, STEPS + 1):
        y = (i - 0.5) * TREAD
        z0, z1 = (i - 1) * RISER, i * RISER
        ry = y + 0.025
        prof += [(ry, z0, "castle_wall"), (ry, z1 - 0.05, "castle_trim"),
                 (y, z1 - 0.042, "castle_trim"), (y, z1 - 0.012, "castle_trim"),
                 (y + 0.012, z1, "castle_floor")]
    prof.append((G, RISE, "castle_wall"))
    n = len(prof)
    verts = [(x, y + at_y, z + at_z) for x in (-half, half) for y, z, _ in prof]
    body = new_object("flight", verts, [(j, j + 1, j + 1 + n, j + n) for j in range(n - 1)])
    if sum(p.normal.z for p in body.data.polygons) < 0:
        body.data.flip_normals()
    slots = ["castle_wall", "castle_floor", "castle_trim"]
    for slot in slots:
        body.data.materials.append(material(slot))
    for j, poly in enumerate(body.data.polygons):
        poly.material_index = slots.index(prof[j][2])
    parts.append(body)

    def move(profile):
        return [(y + at_y, z + at_z) for y, z in profile]

    soffit = new_object("soffit", [(-half, at_y, at_z - 0.5), (half, at_y, at_z - 0.5),
                                   (half, at_y + G, at_z + RISE - 0.5),
                                   (-half, at_y + G, at_z + RISE - 0.5)],
                        [(0, 1, 2, 3)], "castle_wall")
    if soffit.data.polygons[0].normal.z > 0:
        soffit.data.flip_normals()
    if under:
        parts.append(soffit)
    else:
        bpy.data.objects.remove(soffit)
    if not plinths:
        return
    for side in (-1, 1):
        x0, x1 = sorted((side * half, side * OUTER / 2))
        body_top = RISE - 0.14
        parts.append(side_prism("plinth", x0, x1,
                                move([(0, -0.5), (G, RISE - 0.5), (G, body_top), (0, body_top)]),
                                "castle_wall", 0.025))
        parts.append(side_prism("coping", x0, x1,
                                move([(0, body_top), (G, body_top), (G, RISE), (0, RISE)]),
                                "castle_trim", 0.025))
        col.append(side_prism("plinthcol", x0, x1,
                              move([(0, -0.5), (G, RISE - 0.5), (G, RISE), (0, RISE)])))


def stair(name, cells):
    parts, col = [], []
    for k in range(cells):
        flight_parts(parts, col, k * G, k * RISE)
    return finish(name, parts, col, dict(cells=cells, steps=cells * STEPS, rise=cells * RISE,
                                         run=round(cells * G, 2),
                                         angle=round(math.degrees(math.atan2(RISE, G)), 2)))


LIFT = 0.35          # open stringer top above the ramp line
COPING = 0.16
PROUD = 0.07         # block face in front of the mortar face


def clip(poly, a, b, c):
    """Keep the part of a (y, z) polygon where a*y + b*z <= c."""
    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        dp, dq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if dp <= 0:
            out.append(p)
        if dp * dq < 0:
            t = dp / (dp - dq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def face_block(parts, side, poly):
    """A chamfered stone front only (no hidden faces): about 10 triangles."""
    area = 0.5 * abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1])))
    if len(poly) < 3 or area < 0.04:
        return
    cy, cz = (sum(v[i] for v in poly) / len(poly) for i in (0, 1))

    def shrink(d):
        out = []
        for y, z in poly:
            length = math.hypot(y - cy, z - cz)
            k = max(0.0, 1 - d / length)
            out.append((cy + (y - cy) * k, cz + (z - cz) * k))
        return out

    n = len(poly)
    x_back, x_front = side * (OUTER / 2 - PROUD), side * OUTER / 2
    verts = [(x_back, y, z) for y, z in shrink(0.012)] + [(x_front, y, z) for y, z in shrink(0.07)]
    faces = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)] + [tuple(range(n, 2 * n))]
    ob = new_object("sideblock", verts, faces, "castle_wall")
    front = ob.data.polygons[-1]
    if front.normal.x * side < 0:
        ob.data.flip_normals()
    parts.append(ob)


def open_sides(parts, col, cells, grounded):
    """Stringer walls with coursed stone outer faces and a raking coping.
    `grounded`: solid down to the floor (whole flight); otherwise a raking
    band that follows the soffit (stackable module)."""
    run, slope, half = cells * G, RISE / G, CLEAR / 2
    top = LIFT - COPING                      # masonry top line: z = slope*y + top
    for side in (-1, 1):
        x0, x1 = sorted((side * half, side * (OUTER / 2 - PROUD)))
        low = [(0, -0.5), (run, -0.5)] if grounded else [(0, -0.5), (run, run * slope - 0.5)]
        parts.append(side_prism("stringer", x0, x1,
                                low + [(run, run * slope + top), (0, top)], "castle_wall"))
        if grounded:
            row, z = 0, -0.5
            while z < run * slope + top:
                z1 = z + (0.5 if row == 0 else 0.575)
                y = 0.0 if row % 2 == 0 else -0.6
                while y < run:
                    rect = [(max(y, 0), z), (min(y + 1.2, run), z),
                            (min(y + 1.2, run), z1), (max(y, 0), z1)]
                    if rect[1][0] - rect[0][0] > 0.15:
                        face_block(parts, side, clip(rect, -slope, 1, top))
                    y += 1.2
                row, z = row + 1, z1
        else:
            mid = (top - 0.5) / 2                # two staggered raking courses
            for lo, hi, cuts in ((-0.5, mid, (0, 0.33, 0.67, 1)), (mid, top, (0, 0.17, 0.5, 0.83, 1))):
                for fa, fb in zip(cuts, cuts[1:]):
                    a, b = fa * run, fb * run
                    face_block(parts, side, [(a, a * slope + lo), (b, b * slope + lo),
                                             (b, b * slope + hi), (a, a * slope + hi)])
        cx0, cx1 = sorted((side * half, side * OUTER / 2))
        count = max(2, round(run / 1.53))
        for k in range(count):
            a, b = run * k / count + 0.006, run * (k + 1) / count - 0.006
            parts.append(side_prism("coping", cx0, cx1,
                                    [(a, a * slope + top - 0.01), (b, b * slope + top - 0.01),
                                     (b, b * slope + LIFT), (a, a * slope + LIFT)],
                                    "castle_trim", 0.035))
        bottom = [(0, -0.5), (run, -0.5 if grounded else run * slope - 0.5)]
        col.append(side_prism("parapetcol", cx0, cx1,
                              bottom + [(run, run * slope + 1.1), (0, 1.1)]))
    if grounded:
        cx = half + CURB / 2
        for side in (-1, 1):
            post(parts, side * cx, 0.23, 0.0, 0.92)
            post(parts, side * cx, run - 0.23, run * slope - 0.05, 0.97)
        back = new_object("back", [(-half, run, -0.5), (half, run, -0.5),
                                   (half, run, run * slope), (-half, run, run * slope)],
                          [(0, 1, 2, 3)], "castle_wall")
        if back.data.polygons[0].normal.y < 0:
            back.data.flip_normals()
        parts.append(back)


def stair_open(name, cells, grounded):
    parts, col = [], []
    for k in range(cells):
        flight_parts(parts, col, k * G, k * RISE, plinths=False, under=not grounded)
    open_sides(parts, col, cells, grounded)
    return finish(name, parts, col, dict(cells=cells, steps=cells * STEPS, rise=cells * RISE,
                                         run=round(cells * G, 2), grounded=grounded))


def arch(u):
    """Owner A's two-centre pointed arch above the spring line."""
    r = (ARCH_A ** 2 + ARCH_H ** 2) / (2 * ARCH_A)
    cx = ARCH_A - r
    return math.sqrt(max(0.0, r * r - (abs(u) - cx) ** 2))


def vault_riser(name):
    """Fills the lunette between two barrel bays RISE apart. Origin: cell SW
    corner on the boundary plane, z = floor height at that boundary."""
    parts = []
    blocks = 8
    for k in range(blocks):
        ua, ub = (-ARCH_A + 2 * ARCH_A * j / blocks for j in (k, k + 1))
        um = (ua + ub) / 2
        low = [(ua + 0.006, SPRING + arch(ua)), (um, SPRING + arch(um)), (ub - 0.006, SPRING + arch(ub))]
        loop = low + [(u, z + RISE + 0.15) for u, z in reversed(low)]
        parts.append(prism("voussoir", [(u, -0.09, z) for u, z in loop],
                           [(u, 0.09, z) for u, z in loop], "castle_vault", 0.02))
    # The 12 mm joints go right through: a strip inside each, 75 mm behind the
    # faces, closes them. Its ends stay behind the two bays' 0.15 m shells.
    for k in range(1, blocks):
        u = -ARCH_A + 2 * ARCH_A * k / blocks
        z = SPRING + arch(u)
        parts.append(box("backing", u - 0.02, u + 0.02, -0.015, 0.015, z + 0.04, z + RISE + 0.10, "castle_vault"))
    # The same for the 6 mm at each wall, into it past its mortar lines (0.08 m deep).
    for x0, x1 in ((-ARCH_A - 0.10, -ARCH_A + 0.03), (ARCH_A - 0.03, ARCH_A + 0.10)):
        parts.append(box("backing", x0, x1, -0.015, 0.015, SPRING + 0.14, SPRING + RISE + 0.20, "castle_vault"))
    return finish(name, parts, [], dict(height=RISE))


# ---------------------------------------------------------------- ledges
# Footprint width W x one cell (2.3 m); the drop is the +Y edge.

LIP = 0.12
DEPTH = G - LIP          # face of the slab; the rim overhangs to y = G
RAIL_Y = DEPTH - 0.24
POST = 0.36
GAP = 1.6


def flagstones(parts, x0, x1, y0, y1, cols, rows, rng, z=0.0):
    g = 0.008
    dy = (y1 - y0) / rows
    for r in range(rows):
        cuts = [x0]
        for c in range(1, cols):
            cuts.append(x0 + (x1 - x0) * (c + (0.18 if r % 2 else -0.18) + rng.uniform(-0.08, 0.08)) / cols)
        cuts.append(x1)
        for a, b in zip(cuts, cuts[1:]):
            parts.append(box("flag", a + g, b - g, y0 + r * dy + g, y0 + (r + 1) * dy - g,
                             z - 0.09, z - rng.uniform(0, 0.008), "castle_floor", 0.018))


def corbel(parts, x, edge_y):
    prof = [(edge_y - 0.75, -0.45), (edge_y - 0.06, -0.45), (edge_y - 0.06, -0.6),
            (edge_y - 0.3, -0.72), (edge_y - 0.4, -0.92), (edge_y - 0.75, -1.12)]
    parts.append(side_prism("corbel", x - 0.17, x + 0.17, prof, "castle_wall", 0.035))


def rail(parts, xa, xb, y):
    for z, r in ((0.98, 0.045), (0.22, 0.028)):
        parts.append(bar("rail", (xa, y, z), (xb, y, z), r, sides=5))
    count = max(1, int((xb - xa) / 0.3))
    for k in range(1, count):
        x = xa + (xb - xa) * k / count
        parts.append(bar("baluster", (x, y, 0.04), (x, y, 0.98), 0.022, sides=4))


def rim(parts, width, blocks):
    for k in range(blocks):
        a, b = -width / 2 + width * k / blocks, -width / 2 + width * (k + 1) / blocks
        parts.append(box("rim", a + 0.008, b - 0.008, DEPTH - 0.4, G, -0.2, 0.025,
                                   "castle_trim", 0.045))


def balcony(name, width, gap):
    rng = random.Random(11)
    cells = round(width / G)
    parts = [box("core", -width / 2 + 0.004, width / 2 - 0.004, 0, DEPTH - 0.06, -0.5, -0.07,
                 "castle_wall", 0.02)]
    flagstones(parts, -width / 2, width / 2, 0, DEPTH - 0.41, 2 * cells, 2, rng)
    rim(parts, width, 3 * cells)
    parts.append(box("moulding", -width / 2, width / 2, DEPTH - 0.2, DEPTH + 0.01, -0.36, -0.19,
                     "castle_trim", 0.03))
    for k in range(cells):
        for off in (0.55, 1.75):
            corbel(parts, -width / 2 + k * G + off, DEPTH)
    end = width / 2 - POST / 2
    col = [box("floorcol", -width / 2, width / 2, 0, G, -0.5, 0)]
    inner = GAP / 2 + POST / 2
    if not gap:
        spans = [(-end, end)]
    elif cells == 2:
        spans = [(-end, -inner), (inner, end)]
    else:                                  # one cell: two posts, open between
        spans = [(-end, -end), (end, end)]
    for x in sorted({x for s in spans for x in s}):
        post(parts, x, RAIL_Y, 0.0, 0.98, POST)
    for a, b in spans:
        if b > a:
            rail(parts, a + 0.1, b - 0.1, RAIL_Y)
        col.append(box("railcol", a - POST / 2, b + POST / 2, RAIL_Y - 0.12, RAIL_Y + 0.12, 0, 1.1))
    opening = 0 if not gap else (GAP if cells == 2 else round(2 * end - POST, 2))
    return finish(name, parts, col, dict(width=width, gap=opening))


def broken(name, width):
    """Collapsed floor: ragged pale lip, fractured core, snapped rails."""
    rng = random.Random(29)
    cells = round(width / G)
    parts = []
    if cells == 2:
        xs = [-2.3, -1.72, -1.18, -0.78, -0.26, 0.3, 0.8, 1.22, 1.74, 2.3]
        edge = [2.2, 2.3, 2.13, 1.9, 1.76, 1.88, 1.8, 2.12, 2.26, 2.18]
    else:
        xs = [-1.15, -0.66, -0.2, 0.28, 0.72, 1.15]
        edge = [2.2, 2.02, 1.78, 1.86, 2.1, 2.24]
    for i in range(len(xs) - 1):
        a, b, ya, yb = xs[i], xs[i + 1], edge[i], edge[i + 1]
        g = 0.008
        mid = ((a + b) / 2 + rng.uniform(-0.1, 0.1), min(G, (ya + yb) / 2 + rng.uniform(-0.05, 0.1)), 0.012)
        top = [(a + g, ya - 0.45, 0.012), (b - g, yb - 0.45, 0.012), (b - g, yb, 0.012),
               mid, (a + g, ya, 0.012)]
        bottom = [(x, y - (0.08 if k >= 2 else 0), -0.2 - rng.uniform(0, 0.08))
                  for k, (x, y, _) in enumerate(top)]
        parts.append(prism("rim", bottom, top, "castle_trim", 0.03))
        ca, cb = ya - 0.32, yb - 0.32
        low = [-0.5 - rng.uniform(0, 0.35) for _ in range(3)]
        parts.append(prism("core",
                           [(a, 0, -0.5), (b, 0, -0.5), (b, cb - 0.2, low[0]), (a, ca - 0.2, low[1])],
                           [(a, 0, -0.09), (b, 0, -0.09), (b, cb + 0.2, -0.16), (a, ca + 0.2, -0.16)],
                           "castle_wall", 0.03))
    flagstones(parts, -width / 2, width / 2, 0, min(edge) - 0.45, 2 * cells, 1, rng)
    y = 1.56
    col = [prism("floorcol",
                 [(x, e, -0.5) for x, e in zip(xs, edge)] + [(width / 2, 0, -0.5), (-width / 2, 0, -0.5)],
                 [(x, e, 0) for x, e in zip(xs, edge)] + [(width / 2, 0, 0), (-width / 2, 0, 0)])]
    end = width / 2 - POST / 2
    chunks = ((-1.35, 1.36, 0.14), (1.42, 1.34, 0.11)) if cells == 2 else ((-0.45, 1.2, 0.1),)
    for cx, cy, size in chunks:
        ang = rng.uniform(0, 1.5)
        base = [(cx + math.cos(ang + math.tau * k / 5) * size * rng.uniform(0.8, 1.3),
                 cy + math.sin(ang + math.tau * k / 5) * size * rng.uniform(0.8, 1.3)) for k in range(5)]
        parts.append(prism("chunk", [(x, yy, -0.01) for x, yy in base],
                           [(cx + (x - cx) * 0.65, cy + (yy - cy) * 0.65, size * rng.uniform(0.6, 1.0))
                            for x, yy in base], "castle_wall", 0.02))
    for side in (-1, 1):
        post(parts, side * end, y, 0.0, 0.98, POST)
        if cells == 2:
            inner = side * 1.0
            post(parts, inner, y, 0.0, 0.98, POST)
            rail(parts, *sorted((side * (end - 0.1), inner + side * 0.1)), y)
            x0, x1 = sorted((side * end, inner))
        else:
            x0 = x1 = side * end
        col.append(box("railcol", x0 - POST / 2, x1 + POST / 2, y - 0.12, y + 0.12, 0, 1.1))
    # snapped, drooping rail stubs into the gap
    sx = 0.9 if cells == 2 else end - 0.1
    parts.append(bar("stub", (-sx, y, 0.98), (-sx + 0.45, y + 0.1, 0.72), 0.042, sides=5))
    parts.append(bar("stub", (sx, y, 0.22), (sx - 0.35, y + 0.18, 0.05), 0.028, sides=5))
    opening = 2.0 - POST if cells == 2 else 2 * end - POST
    return finish(name, parts, col, dict(width=width, gap=round(opening, 2)))


def ledge_face(name, under):
    """Masonry face of one full 8 m level drop. Footprint 2.3 x 0.55, z = 0 is
    the upper floor. `under`: stops below the ledge slab, no rim, for use under
    a ledge_balcony_* / ledge_broken_* cell."""
    front = CURB - 0.09
    top = -0.5 if under else -0.2
    parts = [box("backing", -G / 2 + 0.004, G / 2 - 0.004, 0.012, front - 0.08,
                 -LEVEL + 0.004, top + 0.04, "castle_wall")]
    base = -LEVEL + 0.3
    rows = 10
    h = (top - base) / rows
    band = round((-LEVEL + SPRING - base) / h)     # trim course at the spring line
    for row in range(rows):
        cuts = [-G / 2, 0.06, G / 2] if row % 2 == 0 else [-G / 2, -0.55, 0.62, G / 2]
        z = base + row * h
        if row == band:
            parts.append(box("band", -G / 2, G / 2, front - 0.14, CURB - 0.02, z + 0.007,
                             z + h * 0.45, "castle_trim", 0.035))
            z, height = z + h * 0.45, h * 0.55
        else:
            height = h
        for a, b in zip(cuts, cuts[1:]):
            parts.append(box("block", a + 0.007, b - 0.007, front - 0.14, front, z + 0.007,
                             z + height - 0.007, "castle_wall", 0.035))
    parts.append(box("plinth", -G / 2, G / 2, 0.1, CURB, -LEVEL, base, "castle_trim", 0.035))
    if not under:
        for a, b in ((-G / 2, 0.0), (0.0, G / 2)):
            parts.append(box("rim", a + 0.008, b - 0.008, 0.0, CURB, -0.2, 0.025,
                             "castle_trim", 0.045))
    col = [box("facecol", -G / 2, G / 2, 0, CURB, -LEVEL, top if under else 0)]
    return finish(name, parts, col, dict(width=G, drop=LEVEL))


def shaft(name, cells):
    """Broken floor opening above a vaulted lower room: ragged rim at the upper
    floor, masonry lining down to the lower room's spring line (z = -2.8)."""
    rng = random.Random(41 + cells)
    size, bottom = cells * G, SPRING - LEVEL
    h = size / 2
    parts, col = [], []
    for quarter in range(4):
        turn = Matrix.Rotation(quarter * math.pi / 2, 3, "Z")

        def world(u, v, z):          # u along the side, v inwards from the cell edge
            p = turn @ Vector((u, -h + v, 0))
            return (p.x, p.y + h, z)

        def block(label, u0, u1, v0, va, vb, z0, z1, mat, bevel):
            loop = [(u0, v0), (u1, v0), (u1 - (vb if u1 >= h - 0.01 else 0), vb),
                    (u0 + (va if u0 <= -h + 0.01 else 0), va)]
            parts.append(prism(label, [world(u, v, z0) for u, v in loop],
                               [world(u, v, z1) for u, v in loop], mat, bevel))

        # rim stones, mitred at the corners, ragged inner edge
        count = 2 * cells + 1
        for k in range(count):
            a, b = -h + size * k / count, -h + size * (k + 1) / count
            block("rim", a + 0.006, b - 0.006, 0.0, rng.uniform(0.22, 0.36),
                  rng.uniform(0.22, 0.36), -0.24 - rng.uniform(0, 0.12), 0.012 + rng.uniform(0, 0.012),
                  "castle_trim", 0.035)
        rows = 3
        rh = (-0.22 - bottom) / rows
        for row in range(rows):
            half_step = row % 2
            cuts = [-h] + [-h + size * (k + 0.5 * half_step) / (cells + 1)
                           for k in range(1 - half_step, cells + 1)] + [h]
            for a, b in zip(cuts, cuts[1:]):
                block("lining", a + 0.006, b - 0.006, 0.0, 0.16, 0.16,
                      bottom + row * rh + 0.006, bottom + (row + 1) * rh - 0.006,
                      "castle_wall", 0.025)
        for v, z0, z1 in ((0.3, -0.4, 0.0), (0.16, bottom, -0.4)):
            corners = [world(u, w, 0) for u, w in ((-h, 0), (h, 0), (h - v, v), (-h + v, v))]
            col.append(prism("shaftcol", [(x, y, z0) for x, y, _ in corners],
                             [(x, y, z1) for x, y, _ in corners]))
    return finish(name, parts, col, dict(width=size, opening=round(size - 0.6, 2), depth=-bottom))


# ---------------------------------------------------------------- finishing

def box_uv(me):
    """World box projection in metres / 2.3 (KIT section 7)."""
    for layer in list(me.uv_layers):
        me.uv_layers.remove(layer)
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            u, v = project(me.vertices[me.loops[li].vertex_index].co, poly.normal)
            uv.data[li].uv = (u / G, v / G)


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = ob.data.name = name
    return ob


def tri_count(me):
    me.calc_loop_triangles()
    return len(me.loop_triangles)


def finish(name, parts, col_parts, info):
    vis = join(parts, name)
    me = vis.data
    width = info.get("width", OUTER)
    shift = Matrix.Translation((width / 2, 0, 0))     # pivot to SW corner
    me.transform(shift)
    box_uv(me)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(50))
    mod = vis.modifiers.new("wn", "WEIGHTED_NORMAL")
    mod.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    col = None
    if col_parts:
        col = join(col_parts, name + "-colonly")
        col.data.transform(shift)
        col.data.materials.clear()
        col.display_type = "WIRE"
        col.hide_render = True

    bpy.ops.object.select_all(action="DESELECT")
    vis.select_set(True)
    if col:
        col.select_set(True)
    path = os.path.join(GLB_DIR, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_yup=True, export_apply=True)
    co = [v.co for v in vis.data.vertices]
    lo = [round(min(c[i] for c in co), 2) for i in range(3)]
    hi = [round(max(c[i] for c in co), 2) for i in range(3)]
    info.update(name=name, tris=tri_count(vis.data), col_tris=tri_count(col.data) if col else 0,
                mats=[m.name for m in vis.data.materials], lo=lo, hi=hi,
                kb=os.path.getsize(path) // 1024)
    return vis, col, info


# ---------------------------------------------------------------- preview

def aim(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()


def render(vis, others, info, suffix="", view=None, show_col=False):
    scene = bpy.context.scene
    for ob in others:
        ob.hide_render = True
    lo, hi = Vector(info["lo"]), Vector(info["hi"])
    centre = (lo + hi) / 2
    size = (hi - lo).length
    cam = scene.camera
    direction = Vector(view or (-0.75, -0.9, 0.65)).normalized()
    cam.location = centre + direction * size * (2.6 if hi.z - lo.z > 6 and hi.y < 1 else 1.55)
    aim(cam, centre)
    vis.hide_render = False
    scene.render.filepath = os.path.join(PREVIEW_DIR, info["name"] + suffix + ".png")
    bpy.ops.render.render(write_still=True)
    vis.hide_render = True


def setup_render():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 960, 720
    world = bpy.data.worlds.new("w")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.55, 0.57, 0.62, 1)
    bg.inputs["Strength"].default_value = 0.55
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 60
    scene.collection.objects.link(cam)
    scene.camera = cam
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.data.angle = math.radians(12)
    sun.rotation_euler = (math.radians(48), 0, math.radians(-18))
    scene.collection.objects.link(sun)


def main():
    for d in (GLB_DIR, PREVIEW_DIR):
        os.makedirs(d, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    pieces = [
        (stair, "stair_flight_2p3", 1),
        (stair, "stair_flight_8m", RUN_CELLS),
        (stair_open, "stair_flight_2p3_open", 1, False),
        (stair_open, "stair_flight_8m_open", RUN_CELLS, True),
        (vault_riser, "stair_vault_riser"),
        (balcony, "ledge_balcony_2p3", G, False),
        (balcony, "ledge_balcony_2p3_gap", G, True),
        (balcony, "ledge_balcony_4p6_gap", OUTER, True),
        (broken, "ledge_broken_2p3", G),
        (broken, "ledge_broken_4p6_gap", OUTER),
        (ledge_face, "ledge_face_2p3_8m", False),
        (ledge_face, "ledge_face_2p3_under", True),
        (shaft, "ledge_shaft_2p3", 1),
        (shaft, "ledge_shaft_4p6", 2),
    ]
    names = [args[0] for _, *args in pieces]
    if set(ONLY or names) - set(names):
        raise SystemExit("no such piece: %s" % sorted(set(ONLY) - set(names)))
    built = [make(*args) for make, *args in pieces if args[0] in (ONLY or names)]
    byname = {info["name"]: (v, c, info) for v, c, info in built}
    for _, _, info in built:
        print("PIECE", info)
    if ONLY:
        return
    every = [o for v, c, _ in built for o in (v, c) if o]
    setup_render()
    if RENDER:
        for vis, col, info in built:
            front = (0.6, 0.9, 0.35) if info["name"].startswith("ledge_face") else None
            render(vis, every, info, view=front)

        def extra(key, suffix, view):
            v, _, info = byname[key]
            render(v, every, info, suffix, view)

        extra("ledge_balcony_4p6_gap", "_below", (0.55, 1.0, -0.12))
        extra("stair_flight_8m_open", "_side", (-1.0, 0.0, 0.08))
        extra("stair_flight_2p3_open", "_side", (-1.0, -0.2, 0.15))
    # lay the pieces out side by side in the source file
    x = 0.0
    for vis, col, _ in built:
        vis.location.x = x
        if col:
            col.location.x = x
        vis.hide_render = False
        x += 6.0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "stairs_ledges.blend"))


main()
