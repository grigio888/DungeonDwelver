"""Rough-hewn sample of cs_wall_2p3 (KIT.md contract; replaces the soft bevelled look of wear/wall).

    flatpak run org.blender.Blender -b --factory-startup --python <absolute path of this file>

Writes assets/models/castle_kit/stone/cs_wall_2p3.glb and, in this folder, the AO PNG and the .blend.
Reads the masonry albedo; edits no existing kit file.

Every block is a box cut by planes: 3-5 large tilted planes hew the face, one or two uneven planes break each
arris, then concave wedges chip it. All facets are flat, so edges stay hard without a normal map.
The odd courses have a block that runs over the cell boundary. It is built whole and cut there, so its facets
carry on in the next cell. Its shape comes from SEAM_SEED alone: later variants that keep it tile with this one.
"""

import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise

ROOT = "/var/home/ps5/Desktop/testing"
HERE = os.path.join(ROOT, "art-source/gothic_castle/stone/wall")
ALBEDO = os.path.join(ROOT, "art-source/gothic_castle/textures/castle_masonry_albedo.png")
OUT_DIR = os.path.join(ROOT, "assets/models/castle_kit/stone")
NAME = "cs_wall_2p3"
SEED, SEAM_SEED = 4107, 991
CRACKS = ((1, 1.8), (-1, 2.9))          # (face side, height), as in the worn v1
MAX_TRIS = 3000                         # with the 12 of the proxy

# kit dimensions (tools/build_castle_kit.py)
G, T, HW, TILE = 2.3, 0.55, 5.2, 2.3
MORT_Y, BLOCK_D, COURSE, JH = 0.47, 0.08, 5.2 / 10, 0.015

# hewing, in metres
FACE_DROP = (0.020, 0.044)              # how far a face facet falls by the block edge
FACE_MAX_DROP = 0.050                   # deepest the face may get (the mortar is at 0.08)
SEAT = 0.010                            # blocks sit up to this far back
ARRIS_W, ARRIS_D = (0.008, 0.028), (0.010, 0.026)
DEEPEST = -0.074                        # every cut stays in front of the mortar
OUTLINE = 0.014                         # the sides wander into the block by up to this
CORNER_P, CHIP_N = 0.24, 18
CRACK_W, CRACK_DEPTH = 0.018, 0.016

# shared wear spec (wear/wall)
MASK_SEED, DAMP_H = 1207, 1.6
AO_DIST, AO_SIZE, AO_SAMPLES = 0.4, 1024, 128

FACE, ARRIS, SIDE, HIDDEN, KNOCK, CHIP, CRACK = range(7)
EPS = 1e-6


def damp(co):
    """B mask, the same curve and noise as the worn kit; it tiles along x."""
    b = min(max(1.0 - co.z / DAMP_H, 0.0), 1.0) ** 1.3
    a, r = 2 * math.pi * co.x / G, G / (2 * math.pi)
    p = Vector((r * math.cos(a), r * math.sin(a), co.z + 1.7 * co.y))
    n = noise.noise(p * 3.1 + Vector((MASK_SEED * 0.013 + 19.0,) * 3))
    return min(max(b * (1.0 + 0.6 * n), 0.0), 1.0)


# ---------------------------------------------------------------- one block, in local space: face at y = 0, back at -BLOCK_D

def hull_mesh(points):
    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=list(bm.verts))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return bm


def cut(bm, co, no, kind):
    """Drop what lies beyond the plane and close the (convex) block with one facet."""
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    res = bmesh.ops.bisect_plane(bm, geom=geom, dist=EPS, plane_co=co, plane_no=no, clear_outer=True)
    edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge) and e.is_boundary]
    if len(edges) >= 3:
        for f in bmesh.ops.edgeloop_fill(bm, edges=edges)["faces"]:
            f.material_index = kind
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))     # the fill has no reliable winding


def plane3(a, b, c, out):
    n = (b - a).cross(c - a).normalized()
    return a, (n if n.dot(out) > 0 else -n)


class Block:
    def __init__(self, rect, side, rng):
        self.rect, self.side, self.rng = rect, side, rng
        x0, x1, z0, z1 = rect
        self.floor, self.top = z0 < EPS, z1 > HW - EPS
        self.span = x1 > G + EPS
        self.chips, self.crack = [], None
        self.planes = []                # face planes: (h0, gx, gz), y = h0 + gx x + gz z
        self.hew()

    def h(self, x, z):
        return min(h0 + gx * x + gz * z for h0, gx, gz in self.planes)

    def edge(self, e):
        """(start, tangent, inward, length) of edge e = bottom, right, top, left; 2D as (x, z)."""
        x0, x1, z0, z1 = self.rect
        c = [Vector((x0, z0)), Vector((x1, z0)), Vector((x1, z1)), Vector((x0, z1))]
        d = c[(e + 1) % 4] - c[e]
        t = d.normalized()
        return c[e], t, Vector((-t.y, t.x)), d.length

    def free_edges(self):
        return [e for e in range(4) if not (e == 0 and self.floor) and not (e == 2 and self.top)]

    def hew(self):
        r, (x0, x1, z0, z1) = self.rng, self.rect
        cx = (x0 + x1) / 2 + r.uniform(-0.16, 0.16) * (x1 - x0)
        cz = (z0 + z1) / 2 + r.uniform(-0.14, 0.14) * (z1 - z0)
        corners = [(x, z) for x in (x0, x1) for z in (z0, z1)]
        if self.top:                    # flush at 5.2 m along the whole top edge: no slit under what stands there
            gz = r.uniform(0.01, 0.035)
            self.planes.append((-gz * z1, 0.0, gz))
        else:
            gx, gz = r.uniform(-0.018, 0.018), r.uniform(-0.035, 0.035)
            seat = r.uniform(0.0, SEAT * (0.5 if self.span else 1.0))
            h0 = -max(gx * x + gz * z for x, z in corners) - seat * 0.5
            self.planes.append((h0, gx, gz))
        n = r.choice((3, 3, 4, 4))
        turn = r.uniform(0, 2 * math.pi)
        for i in range(n):
            a = turn + 2 * math.pi * (i + r.uniform(-0.28, 0.28)) / n
            ux, uz = math.cos(a), math.sin(a)
            reach = min(((x1 if ux > 0 else x0) - cx) / ux if abs(ux) > 1e-3 else 9.0,
                        ((z1 if uz > 0 else z0) - cz) / uz if abs(uz) > 1e-3 else 9.0)
            start = reach * r.uniform(0.12, 0.62)
            slope = min(r.uniform(*FACE_DROP) / (reach - start), 0.30)
            base = self.h(cx + ux * start, cz + uz * start)
            for _ in range(12):
                p = (base + slope * (ux * cx + uz * cz + start), -slope * ux, -slope * uz)
                if min(p[0] + p[1] * x + p[2] * z for x, z in corners) > -FACE_MAX_DROP:
                    break
                slope *= 0.85
            if self.top:                # move the facet down until it clears the top edge
                p = (p[0] + max(0.0, 1e-4 - min(p[0] + p[1] * x + p[2] * z1 for x in (x0, x1))), p[1], p[2])
            self.planes.append(p)

    def solid(self):
        r, (x0, x1, z0, z1) = self.rng, self.rect
        bm = hull_mesh([(x, y, z) for x in (x0, x1) for y in (-BLOCK_D, 0.02) for z in (z0, z1)])
        bmesh.ops.dissolve_limit(bm, angle_limit=0.01, verts=list(bm.verts), edges=list(bm.edges))
        for f in bm.faces:
            f.material_index = HIDDEN if f.normal.y < -0.5 else SIDE
        for h0, gx, gz in self.planes:
            cut(bm, Vector((0, h0, 0)), Vector((-gx, 1.0, -gz)).normalized(), FACE)

        out3 = lambda v2, y=0.0: Vector((v2.x, y, v2.y))
        for e in self.free_edges():     # wandering outline
            c, t, n, length = self.edge(e)
            a, b = (c + n * r.uniform(0, OUTLINE)), (c + t * length + n * r.uniform(0, OUTLINE))
            cut(bm, *plane3(out3(a), out3(b), out3(a, -1.0), -out3(n)), SIDE)
        for e in self.free_edges():     # broken arrises
            c, t, n, length = self.edge(e)
            parts = 2 if e in (0, 2) and r.random() < 0.4 else 1
            for k in range(parts):
                lo, hi = (0.0, length) if parts == 1 else ((0.0, length * 0.55), (length * 0.45, length))[k]
                pa, pb = c + t * lo, c + t * hi
                wa, wb = r.uniform(*ARRIS_W), r.uniform(*ARRIS_W)
                if parts == 2:          # each half falls away from the other
                    wa, wb = (max(wa, wb) + 0.010, min(wa, wb)) if k == 0 else (min(wa, wb), max(wa, wb) + 0.010)
                # anchored mid-edge: the face can peak there, so its ends must not set the plane's height
                rim = (pa + pb) / 2 + n * OUTLINE * 0.5
                inner = rim + n * (wa + wb) / 2
                rise = (self.h(pb.x, pb.y) - self.h(pa.x, pa.y)) / (hi - lo)
                along = t + n * (wb - wa) / (hi - lo)
                low = out3(rim, max(self.h(rim.x, rim.y) - r.uniform(*ARRIS_D), DEEPEST))
                cut(bm, *plane3(low, out3(inner, self.h(inner.x, inner.y)), low + out3(along, rise),
                                Vector((0, 1, 0)) - out3(n)), ARRIS)
        for e in range(4):              # knocked corners, between edge e - 1 and e
            if {e, (e - 1) % 4} - set(self.free_edges()) or r.random() > CORNER_P:
                continue
            c, t, n, _ = self.edge(e)
            a, b = c + t * r.uniform(0.05, 0.13), c + n * r.uniform(0.05, 0.11)
            deep = self.h(c.x, c.y) - r.uniform(0.035, 0.055)
            cut(bm, *plane3(out3(a, self.h(a.x, a.y)), out3(b, self.h(b.x, b.y)), out3(c, max(deep, DEEPEST)),
                            Vector((0, 1, 0)) - out3(t + n)), KNOCK)
        return bm

    def chip_cutter(self, e, s, left, right, inward, depth):
        """A wedge: two planes that meet in a valley running in from the edge."""
        c, t, n, _ = self.edge(e)

        def p(along, into, y):
            q = c + t * along + n * into
            return Vector((q.x, y, q.y))

        # measured from the broken arris, not the face above it, or only a thin spike of the wedge would bite
        h = self.h(*(c + t * s)) - 0.016
        skew = self.rng.uniform(-0.15, 0.15) * (left + right)
        v0, v1 = p(s, 0.0, max(h - depth, DEEPEST)), p(s + skew, inward, self.h(*(c + t * (s + skew) + n * inward)))
        lip_l, lip_r = p(s - left, 0.0, h), p(s + right, 0.0, h)
        d = v1 - v0
        out = -Vector((n.x, 0, n.y)) * 0.03
        a, b = v0 - d * 0.6, v1 + d * 0.5
        return hull_mesh([a, b, lip_l + (lip_l - v0) * 1.2 + out, lip_r + (lip_r - v0) * 1.2 + out])

    def crack_cutter(self):
        x0, x1, z0, z1 = self.rect
        bm, rows = bmesh.new(), []
        last = len(self.crack) - 1
        for i, (x, z) in enumerate(self.crack):
            h = self.h(x, min(max(z, z0), z1))
            deep = 0.045 if i in (0, last) else CRACK_DEPTH      # the ends must get through the arris
            up, half = 0.02, CRACK_W / 2
            wide = half * (up + CRACK_DEPTH) / CRACK_DEPTH
            rows.append([bm.verts.new((x, h - deep, z)), bm.verts.new((x - wide, h + up, z)),
                         bm.verts.new((x + wide, h + up, z))])
        for a, b in zip(rows, rows[1:]):
            for i in range(3):
                j = (i + 1) % 3
                bm.faces.new((a[i], a[j], b[j]))
                bm.faces.new((a[i], b[j], b[i]))
        bm.faces.new(rows[0])
        bm.faces.new(rows[-1])
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        return bm


SLOTS = []


def as_object(bm, kind=None):
    if kind is not None:
        for f in bm.faces:
            f.material_index = kind
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new("t")
    bm.to_mesh(me)
    bm.free()
    for m in SLOTS:
        me.materials.append(m)
    ob = bpy.data.objects.new("t", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def subtract(bm, cutter, kind):
    ob, tool = as_object(bm), as_object(cutter, kind)
    mod = ob.modifiers.new("b", "BOOLEAN")
    mod.operation, mod.object, mod.solver = "DIFFERENCE", tool, "EXACT"
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = bmesh.new()
    out.from_mesh(ev.data)
    for o in (ob, tool):
        me = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
    return out


def tidy(bm, label, merge_dist=0.0015):
    """Merge slivers, triangulate, and insist on a closed solid."""
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=merge_dist)
    bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-4)
    bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bad = [e for e in bm.edges if len(e.link_faces) != 2]
    if bad:
        raise RuntimeError(f"{label}: {len(bad)} open edges")
    if bm.calc_volume(signed=True) <= 0:
        raise RuntimeError(f"{label}: inside out")


# ---------------------------------------------------------------- the wall

def rects():
    for k in range(10):
        z0 = k * COURSE + (JH if k > 0 else 0.0)
        z1 = HW if k == 9 else (k + 1) * COURSE - JH
        if k % 2 == 0:
            yield JH, G / 2 - JH, z0, z1
            yield G / 2 + JH, G - JH, z0, z1
        else:
            yield G / 4 + JH, 3 * G / 4 - JH, z0, z1
            yield 3 * G / 4 + JH, 5 * G / 4 - JH, z0, z1


def plan():
    rng, seam_rng = random.Random(SEED), random.Random(SEAM_SEED)
    blocks = [Block(rect, side, seam_rng if rect[1] > G else rng) for side in (1, -1) for rect in rects()]
    for side, z in CRACKS:
        b = rng.choice([b for b in blocks if b.side == side and not b.span and not b.floor and not b.top
                        and abs((b.rect[2] + b.rect[3]) / 2 - z) < 0.5])
        x0, x1, z0, z1 = b.rect
        x = x0 + rng.uniform(0.3, 0.6) * (x1 - x0)
        hgt = z1 - z0
        b.crack = [(x, z0 - 0.01), (x + rng.uniform(0.05, 0.09), z0 + hgt * 0.34),
                   (x + rng.uniform(-0.03, 0.02), z0 + hgt * 0.64), (x + rng.uniform(0.07, 0.12), z1 + 0.01)]

    def chip(b, e, r):
        length = b.edge(e)[3]
        big, small = r.uniform(0.11, 0.19), r.uniform(0.06, 0.10)
        if e in (1, 3):
            big, small = big * 0.7, small * 0.8
        left, right = (big, small) if r.random() < 0.5 else (small, big)
        for _ in range(40):
            s = r.uniform(left + 0.07, length - right - 0.07)
            if not (b.span and e in (0, 2) and abs(b.rect[0] + (s if e == 0 else length - s) - G) < 0.22):
                break
        else:
            return
        b.chips.append((e, s, left, right, r.uniform(0.045, 0.080), r.uniform(0.022, 0.034)))

    for want_span, r, n in ((False, rng, round(CHIP_N * 0.75)), (True, seam_rng, CHIP_N - round(CHIP_N * 0.75))):
        spots = [(b, e) for b in blocks if b.span == want_span for e in b.free_edges()
                 if not (b.crack and e in (0, 2))]
        for b, e in r.sample(spots, n):
            chip(b, e, r)
    return blocks


def colour(face, loop):
    """COLOR_0: R edge wear, G cavity, B damp, with the values the worn kit uses."""
    k = face.material_index
    if k == CRACK:
        lip = any(f.material_index == FACE for f in loop.vert.link_faces)
        rg = (0.4, 0.35) if lip else (0.0, 1.0)
    elif k == CHIP:                     # the valley is dirtier than the lips
        lip = any(f.material_index not in (CHIP, SIDE) for f in loop.vert.link_faces)
        rg = (1.0, 0.2 if lip else 0.45)
    else:
        rg = {FACE: (0.0, 0.0), ARRIS: (0.5, 0.15), KNOCK: (0.8, 0.2), SIDE: (0.0, 0.7), HIDDEN: (0.0, 1.0)}[k]
    return rg


def merge(bm, main, col, hid, shift, side):
    def place(co):
        x = co.x - shift
        x = 0.0 if abs(x) < 1e-5 else G if abs(x - G) < 1e-5 else x
        return Vector((x, T + co.y if side > 0 else -co.y, co.z))

    vmap = {v: main.verts.new(place(v.co)) for v in bm.verts}
    for f in bm.faces:
        vs = [vmap[l.vert] for l in f.loops]
        cols = [colour(f, l) for l in f.loops]
        if side < 0:
            vs, cols = vs[::-1], cols[::-1]
        nf = main.faces.new(vs)
        nf[hid] = int(f.material_index == HIDDEN)
        for l, (r, g) in zip(nf.loops, cols):
            l[col] = (r, g, damp(l.vert.co), 1.0)


def add_block(b, main, col, hid):
    bm = b.solid()
    for c in b.chips:
        bm = subtract(bm, b.chip_cutter(*c), CHIP)
    if b.crack:
        bm = subtract(bm, b.crack_cutter(), CRACK)
    label = f"block {[round(v, 3) for v in b.rect]} side {b.side}"
    if not b.span:
        tidy(bm, label)
        merge(bm, main, col, hid, 0.0, b.side)
        bm.free()
        return
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0015)
    for sign, shift in ((1, 0.0), (-1, G)):
        half = bm.copy()
        cut(half, Vector((G, 0, 0)), Vector((sign, 0, 0)), HIDDEN)
        tidy(half, label, 1e-5)         # merging more could move the two sides of the cut apart
        merge(half, main, col, hid, shift, b.side)
        half.free()
    bm.free()


def mortar_bed(main, col, hid):
    """The recessed bed of the worn wall, with edge loops up to DAMP_H so B follows its curve."""
    ring = [(0.0, BLOCK_D), (G, BLOCK_D), (G, MORT_Y), (0.0, MORT_Y)]
    levels = [[main.verts.new((x, y, z)) for x, y in ring] for z in (0.0, COURSE, 2 * COURSE, DAMP_H, HW)]
    faces = [(levels[0][::-1], 1), (levels[-1], 0)]
    for lo, hi in zip(levels, levels[1:]):
        for i in range(4):
            j = (i + 1) % 4
            faces.append(([lo[i], lo[j], hi[j], hi[i]], 1 if i in (1, 3) else 0))
    for vs, hidden in faces:
        for tri in ((vs[0], vs[1], vs[2]), (vs[0], vs[2], vs[3])):
            f = main.faces.new(tri)
            f[hid] = hidden
            for l in f.loops:
                l[col] = (0.0, 0.0 if hidden else 1.0, damp(l.vert.co), 1.0)


# ---------------------------------------------------------------- UVs, material, AO, export (as wear/wall)

def box_uv(me):
    uv = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        ax = max(range(3), key=lambda i: abs(p.normal[i]))
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            u, w = (c.x, c.y) if ax == 2 else (c.y, c.z) if ax == 0 else (c.x, c.z)
            uv.data[li].uv = (u / TILE, w / TILE)


def ao_uv(obj):
    me = obj.data
    me.uv_layers.new(name="UV_AO")
    me.uv_layers.active = me.uv_layers["UV_AO"]
    hidden = [d.value for d in me.attributes["hidden"].data]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bm = bmesh.new()
    bm.from_mesh(me)
    for f in bm.faces:
        f.select_set(False)
    for f in bm.faces:
        if not hidden[f.index]:
            f.select_set(True)
    bm.to_mesh(me)
    bm.free()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")
    layer = me.uv_layers["UV_AO"].data
    for p in me.polygons:
        for li in p.loop_indices:
            u, w = layer[li].uv         # hidden faces share one flat texel block in the top-right corner
            layer[li].uv = (0.996, 0.996) if hidden[p.index] else (u * 0.985, w * 0.985)


def material(ao_img, albedo):
    m = bpy.data.materials.new("castle_wall")
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.92
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def tex(img, uvname):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img
        u = nt.nodes.new("ShaderNodeUVMap")
        u.uv_map = uvname
        nt.links.new(u.outputs["UV"], n.inputs["Vector"])
        return n

    nt.links.new(tex(albedo, "UVMap").outputs["Color"], bsdf.inputs["Base Color"])
    group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    group.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    gn = nt.nodes.new("ShaderNodeGroup")
    gn.node_tree = group
    ao = tex(ao_img, "UV_AO")
    nt.links.new(ao.outputs["Color"], gn.inputs["Occlusion"])
    nt.nodes.active = ao
    return m


def bake(obj):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = AO_SAMPLES
    sc.cycles.seed = MASK_SEED
    sc.world = bpy.data.worlds.new("w")
    sc.world.light_settings.distance = AO_DIST
    temp = []
    for dx in (-G, G):                  # neighbours, so the seam shades like a tiled run
        o = bpy.data.objects.new("nb", obj.data)
        o.location.x = dx
        temp.append(o)
    floor = bpy.data.meshes.new("floor")
    floor.from_pydata([(-G, -2, 0), (2 * G, -2, 0), (2 * G, T + 2, 0), (-G, T + 2, 0)], [], [(0, 1, 2, 3)])
    temp.append(bpy.data.objects.new("floor", floor))
    for o in temp:
        sc.collection.objects.link(o)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type="AO", margin=4, uv_layer="UV_AO", use_clear=True)
    for o in temp:
        bpy.data.objects.remove(o)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    SLOTS.extend(bpy.data.materials.new(f"kind{i}") for i in range(7))

    blocks = plan()
    bm = bmesh.new()
    col = bm.loops.layers.float_color.new("Col")
    hid = bm.faces.layers.int.new("hidden")
    mortar_bed(bm, col, hid)
    for b in blocks:
        add_block(b, bm, col, hid)
    me = bpy.data.meshes.new(NAME)
    bm.to_mesh(me)
    bm.free()
    for m in SLOTS:
        bpy.data.materials.remove(m)
    tris = len(me.polygons)
    print(f"REPORT visible_tris={tris} blocks={len(blocks)} chips={sum(len(b.chips) for b in blocks)} "
          f"cracks={sum(1 for b in blocks if b.crack)}")
    if tris + 12 > MAX_TRIS:
        raise RuntimeError(f"over budget: {tris} + 12 proxy")

    box_uv(me)
    obj = bpy.data.objects.new(NAME, me)
    sc.collection.objects.link(obj)
    me.color_attributes.active_color_index = 0
    me.color_attributes.render_color_index = 0
    ao_uv(obj)
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True

    ao = bpy.data.images.new(NAME + "_ao", AO_SIZE, AO_SIZE, alpha=False)
    ao.colorspace_settings.name = "Non-Color"
    me.materials.append(material(ao, bpy.data.images.load(ALBEDO)))
    bake(obj)
    px = np.empty(AO_SIZE * AO_SIZE * 4, dtype=np.float32)
    ao.pixels.foreach_get(px)
    px = px.reshape(AO_SIZE, AO_SIZE, 4)
    px[-8:, -8:, :3] = 0.85             # the flat texel block of the hidden faces
    ao.pixels.foreach_set(px.ravel())
    ao.filepath_raw = os.path.join(HERE, NAME + "_ao.png")
    ao.file_format = "PNG"
    ao.save()
    ao.pack()

    proxy = bpy.data.meshes.new(NAME + "-convcolonly")
    proxy.from_pydata(
        [(0, 0, 0), (G, 0, 0), (G, T, 0), (0, T, 0), (0, 0, HW), (G, 0, HW), (G, T, HW), (0, T, HW)], [],
        [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)])
    pobj = bpy.data.objects.new(NAME + "-convcolonly", proxy)
    sc.collection.objects.link(pobj)

    me.attributes.remove(me.attributes["hidden"])
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = obj
    path = os.path.join(OUT_DIR, NAME + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_image_format="JPEG", export_image_quality=92,
                              export_vertex_color="ACTIVE", export_texcoords=True)
    pobj.hide_render = True
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, NAME + "_stone.blend"))
    print("REPORT wrote", path, os.path.getsize(path))


main()
