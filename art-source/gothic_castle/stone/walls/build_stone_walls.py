"""The rest of the castle's walls, hewn like the approved sample (stone/wall/build_stone_wall.py).

    flatpak run org.blender.Blender -b --factory-startup --python <absolute path of this file> [-- piece ...]

Writes assets/models/castle_kit/stone/<piece>.glb and, in this folder, <piece>_ao.png and <piece>.blend.
The sample's functions are loaded from its script and its GLB is not rebuilt. The blocks that run over the cell
boundary come from its SEAM_SEED: walls replay them whole, the doorway replays the recorded cuts, so every piece has
the same section at a boundary and they tile in any order. Outlines and joints come from the kit and from
rebuild/doorway_pillar/build_doorway_pillar.py.
"""

import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = "/var/home/ps5/Desktop/testing"
HERE = os.path.join(ROOT, "art-source/gothic_castle/stone/walls")
OUT = os.path.join(ROOT, "assets/models/castle_kit/stone")
SAMPLE = os.path.join(ROOT, "art-source/gothic_castle/stone/wall/build_stone_wall.py")
SAMPLE_BLEND = os.path.join(ROOT, "art-source/gothic_castle/stone/wall/cs_wall_2p3_stone.blend")
DOOR = os.path.join(ROOT, "art-source/gothic_castle/rebuild/doorway_pillar/build_doorway_pillar.py")


def functions(path, drop=""):
    text = open(path).read()
    if drop:
        assert text.rstrip().endswith(drop)
        text = text.rstrip()[:-len(drop)]
    space = {"__name__": "loaded", "__file__": path}
    exec(compile(text, path, "exec"), space)
    return space


K = functions(SAMPLE, "main()")
DEFAULTS = dict(K)
G, T, HW, JH, MORT_Y, BLOCK_D, COURSE = (K[k] for k in ("G", "T", "HW", "JH", "MORT_Y", "BLOCK_D", "COURSE"))
FACE, ARRIS, SIDE, HIDDEN, KNOCK, CHIP, CRACK = range(7)
W = 2 * G
MAX_TRIS = 3000
MERGE = 0.0015


# ---------------------------------------------------------------- collecting solids into one mesh

class Piece:
    def __init__(self):
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.float_color.new("Col")
        self.hid = self.bm.faces.layers.int.new("hidden")

    def add(self, solid, place, flip=False, slot=0, lift=0.0, mask=None):
        """lift: height of this piece's z = 0 over the floor, for the damp mask."""
        vmap = {}
        for v in solid.verts:
            co = Vector(place(v.co))
            for edge in (0.0, G, W):
                if abs(co.x - edge) < 1e-5:
                    co.x = edge
            vmap[v] = self.bm.verts.new(co)
        for f in solid.faces:
            vs = [vmap[l.vert] for l in f.loops]
            cs = [mask or K["colour"](f, l) for l in f.loops]
            if flip:
                vs, cs = vs[::-1], cs[::-1]
            nf = self.bm.faces.new(vs)
            nf.material_index = slot
            nf[self.hid] = int(f.material_index == HIDDEN)
            for l, (r, g) in zip(nf.loops, cs):
                l[self.col] = (r, g, K["damp"](l.vert.co + Vector((0, 0, lift))), 1.0)

    def box(self, x0, x1, y0, y1, z0, z1, hidden=(), slot=0, lift=0.0, mask=(0.0, 1.0), slots=None, levels=()):
        """Closed mortar box; hidden, slots: by side "-x", "+x", "-y", "+y", "-z", "+z"."""
        zs = [z0] + [z for z in levels if z0 + 0.01 < z < z1 - 0.01] + [z1]
        rows = [[self.bm.verts.new(p) for p in ((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))] for z in zs]
        quads = [(rows[0][::-1], "-z"), (rows[-1], "+z")]
        for lo, hi in zip(rows, rows[1:]):
            for i, side in enumerate(("-y", "+x", "+y", "-x")):
                j = (i + 1) % 4
                quads.append(([lo[i], lo[j], hi[j], hi[i]], side))
        for vs, side in quads:
            for tri in ((vs[0], vs[1], vs[2]), (vs[0], vs[2], vs[3])):
                f = self.bm.faces.new(tri)
                f.material_index = (slots or {}).get(side, slot)
                f[self.hid] = int(side in hidden)
                m = (1.0, 1.0) if side in (slots or {}) else (0.0, 0.0) if side in hidden else mask
                for l in f.loops:
                    b = K["damp"](l.vert.co + Vector((0, 0, lift)))
                    # the soot slot is a plain material: Godot multiplies it by COLOR_0, so keep that white
                    l[self.col] = (1.0, 1.0, 1.0, 1.0) if side in (slots or {}) else (*m, b, 1.0)


def tidy(bm, label, keep_x=None):
    """The sample's tidy; points on the plane x = keep_x are not merged, or they could leave the shared section."""
    near = [v for v in bm.verts if keep_x is None or abs(v.co.x - keep_x) > 0.003]
    bmesh.ops.remove_doubles(bm, verts=near, dist=MERGE)
    K["tidy"](bm, label, 1e-5)


# ---------------------------------------------------------------- walls from the sample's own plan

def reset(**changes):
    K.update({k: DEFAULTS[k] for k in DEFAULTS if k.isupper() and k != "SLOTS"})
    K.update(changes)


def near_hole(b, chip, holes):
    e, s, left, right = chip[:4]
    c, t, n, _ = b.edge(e)
    for hx0, hx1, hz0, hz1 in holes:
        for at in (s - left, s, s + right):
            p = c + t * at + n * 0.04
            if hx0 - 0.12 < p.x < hx1 + 0.12 and hz0 - 0.12 < p.y < hz1 + 0.12:
                return True
    return False


def cut_hole(bm, b, hole, rng):
    """A square-cut opening through the block with a broken arris round it."""
    hx0, hx1, hz0, hz1 = hole
    x0, x1, z0, z1 = b.rect
    if hx1 <= x0 or hx0 >= x1 or hz1 <= z0 or hz0 >= z1:
        return bm
    box = [(x, y, z) for x in (hx0, hx1) for y in (-0.2, 0.1) for z in (hz0, hz1)]
    bm = K["subtract"](bm, K["hull_mesh"](box), SIDE)
    spots = [(min(max(x, x0), x1), min(max(z, z0), z1)) for x in (hx0, hx1) for z in (hz0, hz1)]
    h = sum(b.h(*p) for p in spots) / 4
    low, grow = h - rng.uniform(0.018, 0.026), lambda: rng.uniform(0.022, 0.050)
    flare = [(x, low, z) for x in (hx0, hx1) for z in (hz0, hz1)]
    a, c, d, e = grow(), grow(), grow(), grow()
    flare += [(x, 0.03, z) for x in (hx0 - a, hx1 + c) for z in (hz0 - d, hz1 + e)]
    return K["subtract"](bm, K["hull_mesh"](flare), ARRIS)


def finished_block(b, holes=(), rng=None):
    bm = b.solid()
    for c in b.chips:
        cutter = b.chip_cutter(*c)              # always built: it draws from the block's random stream
        if near_hole(b, c, holes):
            cutter.free()
        else:
            bm = K["subtract"](bm, cutter, CHIP)
    if b.crack:
        bm = K["subtract"](bm, b.crack_cutter(), CRACK)
    for hole in holes:
        bm = cut_hole(bm, b, hole, rng)
    return bm


def add_blocks(piece, blocks, place, holes=(), rng=None, slot=0, lift=0.0):
    """place(side) -> function from block space (face at y = 0) to the piece."""
    for b in blocks:
        bm = finished_block(b, holes, rng)
        label = f"block {[round(v, 2) for v in b.rect]} side {b.side}"
        where, flip = place(b.side), b.side < 0
        if not b.span:
            tidy(bm, label)
            piece.add(bm, where, flip, slot, lift)
            bm.free()
            continue
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=MERGE)      # before the cut, as the sample does
        for sign, shift in ((1, 0.0), (-1, G)):
            half = bm.copy()
            K["cut"](half, Vector((G, 0, 0)), Vector((sign, 0, 0)), HIDDEN)
            K["tidy"](half, label, 1e-5)
            piece.add(half, lambda co, s=shift: where(co - Vector((s, 0, 0))), flip, slot, lift)
            half.free()
        bm.free()


def wall_place(side):
    return (lambda co: (co.x, T + co.y, co.z)) if side > 0 else (lambda co: (co.x, -co.y, co.z))


HOLES = {"slit": (G / 2 - 0.125, G / 2 + 0.125, 2.4, 4.0), "niche": (0.75, 1.55, 2.0, 3.2)}   # spec_wall()
DAMP_LEVELS = (COURSE, 2 * COURSE, 1.6)


def wall(seed, cracks=(), hole=None):
    reset(SEED=seed, CRACKS=cracks)
    piece = Piece()
    holes = [HOLES[hole]] if hole else []
    add_blocks(piece, K["plan"](), wall_place, holes, random.Random(seed + 50))
    if not hole:
        piece.box(0, G, BLOCK_D, MORT_Y, 0, HW, ("-x", "+x", "-z"), levels=DAMP_LEVELS)
        return piece
    x0, x1, z0, z1 = holes[0]
    bed = lambda *a, **k: piece.box(*a[:2], BLOCK_D, MORT_Y, *a[2:], levels=DAMP_LEVELS, **k)
    # the bed round the opening: its inner sides are the reveal
    bed(0, G, 0, z0, hidden=("-x", "+x", "-z"))
    bed(0, G, z1, HW, hidden=("-x", "+x"))
    bed(0, x0, z0, z1, hidden=("-x", "-z", "+z"))
    bed(x1, G, z0, z1, hidden=("+x", "-z", "+z"))
    if hole == "niche":                         # its back, soot on the room side
        piece.box(x0, x1, BLOCK_D, 0.30, z0, z1, ("-x", "+x", "-z", "+z"), slots={"+y": 1}, mask=(0.0, 0.7))
    return piece


# ---------------------------------------------------------------- wall heads and the corridor's end

def rows_of_head():
    for k in range(4):
        z0, z1 = k * COURSE + (2 * JH if k == 0 else JH), (k + 1) * COURSE - JH
        yield k, z0, z1


def few_chips(blocks, count, rng, spans):
    """count chips on the free edges of these blocks, off the cell boundary."""
    spots = [(b, e) for b in blocks if b.span == spans for e in b.free_edges()]
    for b, e in rng.sample(spots, count):
        length = b.edge(e)[3]
        left, right = rng.uniform(0.08, 0.14), rng.uniform(0.06, 0.09)
        lo, hi = left + 0.05, length - right - 0.05
        s = rng.uniform(lo, lo + (hi - lo) * 0.28) if rng.random() < 0.5 else rng.uniform(hi - (hi - lo) * 0.28, hi)
        b.chips.append((e, s, left, right, rng.uniform(0.045, 0.075), rng.uniform(0.022, 0.032)))


def head():
    """cs_vault_head_2p3: the wall's courses over the spring line, the room's face only."""
    reset()
    rng, seam = random.Random(5207), random.Random(733)
    blocks = []
    for k, z0, z1 in rows_of_head():
        if k % 2 == 0:
            spans = [(JH, G / 2 - JH), (G / 2 + JH, G - JH)]
        else:
            spans = [(G / 4 + JH, 3 * G / 4 - JH), (3 * G / 4 + JH, 5 * G / 4 - JH)]
        blocks += [K["Block"]((a, b, z0, z1), 1, seam if b > G else rng) for a, b in spans]
    few_chips(blocks, 3, rng, False)
    few_chips(blocks, 1, seam, True)
    piece = Piece()
    add_blocks(piece, blocks, wall_place, lift=HW)
    piece.box(0, G, 0, MORT_Y, 0, 2.2, ("-x", "+x", "-y", "-z", "+z"), lift=HW)
    return piece


def corridor_end():
    """cs_vault_corridor_end: a thin panel, so the same hewing on a smaller scale."""
    front, bed = -0.055, -0.008                 # the old bed at -0.02 leaves too little joint for uneven faces
    reset(BLOCK_D=bed - front, DEEPEST=-0.040, FACE_DROP=(0.012, 0.025), FACE_MAX_DROP=0.028, SEAT=0.004,
          ARRIS_W=(0.008, 0.022), ARRIS_D=(0.007, 0.014), CORNER_P=0.0)
    rng = random.Random(6121)
    wide = (2 * G - 2 * T + 0.1) / 3
    blocks = []
    for k, z0, z1 in rows_of_head():
        n = 3 if k % 2 == 0 else 4
        z1 = min(z1, 1.98)
        for i in range(n):
            if k == 3 and i in (0, 3):
                continue                        # wholly over the barrel, as in build_vaults.py
            x = G - wide * n / 2
            rect = max(x + i * wide + JH, T - 0.09), min(x + (i + 1) * wide - JH, 2 * G - T + 0.09), z0, z1
            b = K["Block"](rect, -1, rng)
            b.span = False
            blocks.append(b)
    piece = Piece()
    add_blocks(piece, blocks, lambda side: lambda co: (co.x, front - co.y, co.z), lift=HW)
    piece.box(T - 0.1, 2 * G - T + 0.1, bed, 0.05, 0.0, 2.0, ("-x", "+x", "+y", "-z", "+z"), lift=HW)
    return piece


# ---------------------------------------------------------------- the sample's boundary blocks, as recorded cuts

def seam_blocks():
    """Course -> the room-side block over the boundary: rect, face planes, cuts [(co, no, kind, edges)], chips."""
    reset()
    log, out = [], {}
    plain = K["cut"]

    def logged(bm, co, no, kind):
        log.append((co.copy(), no.copy(), kind))
        plain(bm, co, no, kind)

    K["cut"] = logged
    try:
        for b in K["plan"]():
            if not b.span:                      # they draw from the other random stream
                continue
            log.clear()
            b.solid().free()
            chips = []
            for c in b.chips:
                m = b.chip_cutter(*c)
                chips.append((c, [v.co.copy() for v in m.verts]))
                m.free()
            cuts = []
            for co, no, kind in log:
                if kind == FACE:
                    edges = set()
                elif kind == KNOCK:
                    edges = {1 if no.x > 0 else 3, 2 if no.z > 0 else 0}
                else:
                    edges = {(1 if no.x > 0 else 3) if abs(no.x) > abs(no.z) else (2 if no.z > 0 else 0)}
                cuts.append((co, no, kind, edges))
            if b.side > 0:
                out[round((b.rect[2] - JH) / COURSE)] = (b, cuts, chips)
    finally:
        K["cut"] = plain
    assert sorted(out) == [1, 3, 5, 7, 9]
    return out


# ---------------------------------------------------------------- doorway

class Hewn:
    """One hewn face of a stone. Local (a, b) lies in the face, y points out of it: world = o + u a + n y + v b."""

    def __init__(self, o, u, v, n, poly, rng):
        self.o, self.u, self.v, self.n = (Vector(q) for q in (o, u, v, n))
        self.poly, self.rng, self.planes = [Vector(p) for p in poly], rng, []
        self.mid = sum(self.poly, Vector((0, 0))) / len(self.poly)

    def w(self, a, y, b):
        return self.o + self.u * a + self.n * y + self.v * b

    def h(self, a, b):
        return min(h0 + ga * a + gb * b for h0, ga, gb in self.planes)

    def reach(self, at, d):
        best = 9.0
        for p, q in zip(self.poly, self.poly[1:] + self.poly[:1]):
            e = q - p
            det = d.x * -e.y + d.y * e.x
            if abs(det) < 1e-9:
                continue
            r = p - at
            s, t = (r.x * -e.y + r.y * e.x) / det, (d.x * r.y - d.y * r.x) / det
            if s > 1e-6 and -1e-6 <= t <= 1 + 1e-6:
                best = min(best, s)
        return best

    def hew(self, count, drop=(0.016, 0.034), deepest=0.040, seat=0.008):
        r = self.rng
        size = [max(p[i] for p in self.poly) - min(p[i] for p in self.poly) for i in (0, 1)]
        c = self.mid + Vector((r.uniform(-0.13, 0.13) * size[0], r.uniform(-0.13, 0.13) * size[1]))
        ga, gb = r.uniform(-0.02, 0.02), r.uniform(-0.03, 0.03)
        self.planes.append((-max(ga * p.x + gb * p.y for p in self.poly) - r.uniform(0, seat), ga, gb))
        turn = r.uniform(0, 2 * math.pi)
        for i in range(count):
            d = turn + 2 * math.pi * (i + r.uniform(-0.25, 0.25)) / count
            d = Vector((math.cos(d), math.sin(d)))
            reach = self.reach(c, d)
            start = reach * r.uniform(0.10, 0.55)
            slope = min(r.uniform(*drop) / (reach - start), 0.30)
            base = self.h(*(c + d * start))
            for _ in range(14):
                p = (base + slope * (d.dot(c) + start), -slope * d.x, -slope * d.y)
                if min(p[0] + p[1] * q.x + p[2] * q.y for q in self.poly) > -deepest:
                    break
                slope *= 0.85
            self.planes.append(p)

    def cut(self, bm, co, no, kind):
        K["cut"](bm, self.w(*co), self.u * no.x + self.n * no.y + self.v * no.z, kind)

    def cut_faces(self, bm):
        for h0, ga, gb in self.planes:
            self.cut(bm, Vector((0, h0, 0)), Vector((-ga, 1.0, -gb)).normalized(), FACE)

    def edge(self, i):
        p, q = self.poly[i], self.poly[(i + 1) % len(self.poly)]
        t = (q - p).normalized()
        n = Vector((-t.y, t.x))
        return p, q, t, (n if n.dot(self.mid - p) > 0 else -n)

    def arris(self, bm, i, inset=0.0, wide=(0.008, 0.028), deep=(0.010, 0.026), lowest=-0.074):
        """The sample's broken arris on edge i; inset: how far the face beyond the edge has been hewn back."""
        r = self.rng
        p, q, t, n = self.edge(i)
        wa, wb = r.uniform(*wide), r.uniform(*wide)
        length = (q - p).length
        rim = (p + q) / 2 + n * (inset + 0.005)
        inner = rim + n * (wa + wb) / 2
        rise = (self.h(*q) - self.h(*p)) / length
        along = t + n * (wb - wa) / length
        low = Vector((rim.x, max(self.h(*rim) - r.uniform(*deep), lowest), rim.y))
        out = Vector((-n.x, 1.0, -n.y))
        self.cut(bm, *K["plane3"](low, Vector((inner.x, self.h(*inner), inner.y)),
                                  low + Vector((along.x, rise, along.y)), out), ARRIS)

    def chip(self, bm, i, where, inset=0.0, size=1.0):
        r = self.rng
        p, q, t, n = self.edge(i)
        length = (q - p).length
        left, right = r.uniform(0.08, 0.14) * size, r.uniform(0.05, 0.08) * size
        if r.random() < 0.5:
            left, right = right, left
        s = min(max(where * length, left + 0.03), length - right - 0.03)
        at = p + t * s + n * inset
        h = self.h(*at) - 0.016
        inward, depth = r.uniform(0.045, 0.075) * size, r.uniform(0.022, 0.034)
        skew = r.uniform(-0.15, 0.15) * (left + right)
        end = at + t * skew + n * inward
        lip = lambda d: Vector(((at + t * d).x, h, (at + t * d).y))
        v0, v1 = Vector((at.x, max(h - depth, -0.074), at.y)), Vector((end.x, self.h(*end), end.y))
        out = -Vector((n.x, 0, n.y)) * (0.03 + inset)
        a, b = lip(-left), lip(right)
        pts = [v0 - (v1 - v0) * 0.6, v1 + (v1 - v0) * 0.5, a + (a - v0) * 1.2 + out, b + (b - v0) * 1.2 + out]
        return K["subtract"](bm, K["hull_mesh"]([self.w(*c) for c in pts]), CHIP)

    def crack(self, bm, nodes):
        """nodes: [(a, b)] from one edge to the other, a little past both."""
        wide, deep = K["CRACK_W"], K["CRACK_DEPTH"]
        m, rows = bmesh.new(), []
        run = (Vector(nodes[-1]) - Vector(nodes[0])).normalized()
        side = Vector((run.y, -run.x))
        for i, node in enumerate(nodes):
            c = Vector(node)
            h = self.h(*c)
            d = 0.045 if i in (0, len(nodes) - 1) else deep
            half = wide / 2 * (0.02 + deep) / deep
            row = [(c.x, h - d, c.y)] + [((c + side * s * half).x, h + 0.02, (c + side * s * half).y) for s in (-1, 1)]
            rows.append([m.verts.new(self.w(*p)) for p in row])
        for a, b in zip(rows, rows[1:]):
            for i in range(3):
                j = (i + 1) % 3
                m.faces.new((a[i], a[j], b[j]))
                m.faces.new((a[i], b[j], b[i]))
        m.faces.new(rows[0])
        m.faces.new(rows[-1])
        bmesh.ops.recalc_face_normals(m, faces=list(m.faces))
        return K["subtract"](bm, m, CRACK)


def block(points, kind_of):
    bm = K["hull_mesh"](points)
    bmesh.ops.dissolve_limit(bm, angle_limit=0.01, verts=list(bm.verts), edges=list(bm.edges))
    bm.normal_update()
    for f in bm.faces:
        f.material_index = kind_of(f.normal, f.calc_center_median())
    return bm


def box_points(x0, x1, y0, y1, z0, z1):
    return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


def doorway(seed, cracked, seams):
    """Built as its left half (x from the cell edge to the opening's axis), the right half mirrored at the end."""
    reset()
    D = functions(DOOR)
    spring, ring, proud, rear, gap, axis = (D[k] for k in ("SPRING", "RING", "PROUD", "REAR", "VGAP", "XC"))
    x_ring = T - ring
    rows = D["KIT"]["course_rows"]()
    piece = Piece()
    WALL, TRIM = 0, 1

    def outline(bm, z0, z1, rng):
        """The joints above and below wander a little, as on the walls."""
        for z, s in ((z0, -1), (z1, 1)):
            if z < 1e-6 or z > HW - 1e-6:
                continue
            n = Vector((rng.uniform(-0.012, 0.012), 0.0, s)).normalized()
            K["cut"](bm, Vector((T / 2, 0, z - s * rng.uniform(0.004, K["OUTLINE"]))), n, SIDE)

    def put(bm, mirror, slot, label, seam=False):
        tidy(bm, label, 0.0 if seam else None)
        piece.add(bm, (lambda co: (W - co.x, co.y, co.z)) if mirror else (lambda co: co), mirror, slot)
        bm.free()

    def front_of(rect, y, rng):
        x0, x1, z0, z1 = rect
        return Hewn((0, y, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0), [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], rng)

    def reveal_of(z0, z1, y1, rng):
        return Hewn((T, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 0), [(0, z0), (y1, z0), (y1, z1), (0, z1)], rng)

    def replay(k, mirror):
        """The door's half of the boundary block of course k: planes and cuts moved into left-half space."""
        b, cuts, chips = seams[k]
        # left door jamb = right half of the block (x - G); right jamb = left half, mirrored (G - x)
        sign, far = (-1, 3) if mirror else (1, 1)
        move = lambda p: Vector((sign * (p.x - G), T + p.y, p.z))
        turn = lambda n: Vector((sign * n.x, n.y, n.z))
        planes = [(h0 + gx * G, sign * gx, gz) for h0, gx, gz in b.planes]
        return (planes, [(move(co), turn(no), kind, edges) for co, no, kind, edges in cuts if far not in edges],
                [[move(p) for p in pts] for c, pts in chips if c[0] != far])

    def jamb(k, r0, r1, mirror, rng):
        seam = k % 2 == 1
        x0 = 0.0 if seam else JH

        def kind_of(n, c):
            return HIDDEN if n.y < -0.5 or n.z < -0.5 and r0 < 1e-6 or n.x < -0.5 and seam else SIDE
        bm = block(box_points(x0, T + 0.02, 0.0, T + 0.02, r0, r1), kind_of)
        front, side = front_of((x0, T, r0, r1), T, rng), reveal_of(r0, r1, T, rng)
        side.hew(2, (0.012, 0.026), 0.032)
        chips = []
        if seam:
            front.planes, cuts, chips = replay(k, mirror)
            for co, no, kind, _ in cuts:
                K["cut"](bm, co, no, kind)
        else:
            front.hew(3, deepest=0.045)
            outline(bm, r0, r1, rng)
            front.cut_faces(bm)
        side.cut_faces(bm)
        if not seam:
            for i in (0, 2, 3):
                if not (i == 0 and r0 < 1e-6):
                    front.arris(bm, i)
        back = -side.h(T, (r0 + r1) / 2)
        front.arris(bm, 1, back, (0.012, 0.030))
        for i in (0, 2):
            if not (i == 0 and r0 < 1e-6):
                side.arris(bm, i, 0.008)
        for pts in chips:
            if max(p.x for p in pts if p.y < T) < T - 0.10:
                bm = K["subtract"](bm, K["hull_mesh"](pts), CHIP)
        if rng.random() < 0.45:
            bm = front.chip(bm, 1, rng.uniform(0.25, 0.75), back)
        elif not seam and rng.random() < 0.5:
            bm = front.chip(bm, rng.choice((2, 3)), rng.uniform(0.3, 0.7))
        if cracked and k == 3 and not mirror:
            bm = front.crack(bm, [(0.24, r0 - 0.01), (0.31, r0 + 0.17), (0.25, r0 + 0.31), (0.33, r1 + 0.01)])
        put(bm, mirror, WALL, f"jamb {k}", seam)

    def shoulder(r0, r1, mirror, rng):
        """Spring course: a narrow wall stone and the impost that carries the ring."""
        bm = block(box_points(JH, x_ring - JH, 0, T + 0.02, r0, r1), lambda n, c: HIDDEN if n.y < -0.5 else SIDE)
        front = front_of((JH, x_ring - JH, r0, r1), T, rng)
        front.hew(2)
        outline(bm, r0, r1, rng)
        front.cut_faces(bm)
        for i in range(4):
            front.arris(bm, i)
        put(bm, mirror, WALL, "spring stone")
        z1, y1 = spring - gap / 2, T + proud
        bm = block(box_points(x_ring + JH, T + 0.02, 0, y1 + 0.02, r0, z1), lambda n, c: HIDDEN if n.y < -0.5 else SIDE)
        front, side = front_of((x_ring + JH, T, r0, z1), y1, rng), reveal_of(r0, z1, y1, rng)
        front.hew(2)
        side.hew(2, (0.010, 0.022), 0.028)
        front.cut_faces(bm)
        side.cut_faces(bm)
        back = -side.h(y1, (r0 + z1) / 2)
        for i in range(4):
            front.arris(bm, i, back if i == 1 else 0.0)
        side.arris(bm, 0)
        side.arris(bm, 2)
        put(bm, mirror, TRIM, "impost")

    def top_stone(z0, mirror, rng):
        """The boundary block's section carried on to the back of the ring, flush at 5.2 m."""
        _, cuts, _ = replay(9, mirror)
        bm = block(box_points(0, 0.86, 0, T + 0.02, z0, HW),
                   lambda n, c: HIDDEN if n.y < -0.5 or n.x < -0.5 or n.z > 0.5 else SIDE)
        for co, no, kind, edges in cuts:        # same line at x = 0, no fall along x
            flat = Vector((0.0, no.y, no.z))
            if flat.length < 1e-3:
                continue
            foot = flat * (no.dot(co) / flat.length_squared)
            K["cut"](bm, foot, flat.normalized(), kind)

        def ring_back(grow):
            line = [p for p in D["offset_curve"](ring + gap + grow) if z0 - 0.09 < p[1] < HW + 0.09]
            pick = [line[round(i * (len(line) - 1) / 3)] for i in range(4)]
            return pick + [(axis, pick[0][1]), (axis, pick[-1][1])]
        bm = K["subtract"](bm, K["hull_mesh"]([(x, y, z) for x, z in ring_back(0) for y in (-0.1, T + 0.1)]), SIDE)
        flare = [(x, T - 0.045, z) for x, z in ring_back(0)] + [(x, T + 0.03, z) for x, z in ring_back(rng.uniform(0.030, 0.045))]
        bm = K["subtract"](bm, K["hull_mesh"](flare), ARRIS)
        put(bm, mirror, WALL, "top stone", True)

    marks = [D["length_at_x"](axis - D["HALF"] * (1 - 2 * i / D["ARC"])) for i in range(D["ARC"] // 2 + 1)]
    marks[0], marks[-1] = 0.0, D["CURVE"][-1][0]
    marks.insert(1, marks[1] * 0.45)

    def voussoir(i, mirror, rng):
        s0, s1 = marks[i] + gap / 2, marks[i + 1] - gap / 2
        last = i == len(marks) - 2
        inner, outer = [], []
        for j in range(3):
            x, z, nx, nz = D["at_length"](s0 + (s1 - s0) * j / 2)
            inner.append(Vector((x, z)))
            outer.append(Vector((x if last and j == 2 else x + nx * ring, z + nz * ring)))
        a, b = inner[0], inner[2]               # the soffit is one flat: still outside the collider's chord
        t = (b - a).normalized()
        r = Vector((-t.y, t.x))
        o = (a + b) / 2
        loc = lambda p: ((p - o).dot(t), (p - o).dot(r))
        poly = [loc(a), loc(b), loc(outer[2]), loc(outer[0])]
        u, v = Vector((t.x, 0, t.y)), Vector((r.x, 0, r.y))
        y0, y1 = -rear, T + proud
        drop = lambda p, q: p + (p - q).normalized() * 0.02     # reach past the soffit, along the joint
        flat = [drop(a, outer[0]), drop(b, outer[2])] + outer
        bm = block([(p.x, y, p.y) for p in flat for y in (y0 - 0.02, y1 + 0.02)], lambda n, c: SIDE)
        o3 = lambda y: (o.x, y, o.y)
        front = Hewn(o3(y1), u, v, (0, 1, 0), poly, rng)
        back = Hewn(o3(y0), u, v, (0, -1, 0), poly, rng)
        half = (b - a).length / 2
        soffit = Hewn(o3(0), u, (0, 1, 0), -v, [(-half, y0), (half, y0), (half, y1), (-half, y1)], rng)
        front.hew(2, (0.012, 0.026), 0.030, 0.005)
        back.hew(1, (0.010, 0.020), 0.024, 0.004)
        soffit.hew(1, (0.008, 0.018), 0.022, 0.004)
        for f in (front, back, soffit):
            f.cut_faces(bm)
        small = dict(wide=(0.008, 0.020), deep=(0.008, 0.018))
        front.arris(bm, 0, -soffit.h(0, y1), **small)
        back.arris(bm, 0, -soffit.h(0, y0), **small)
        for e in (1, 2, 3):
            front.arris(bm, e, **small)
        for e in (1, 3):
            back.arris(bm, e, **small)
            soffit.arris(bm, e, **small)
        if cracked and i == 3 and mirror:
            bm = front.crack(bm, [(-0.03, -0.02), (0.02, 0.10), (-0.025, 0.20), (0.03, ring + 0.02)])
        elif rng.random() < 0.55:
            bm = front.chip(bm, rng.choice((0, 0, 2)), rng.uniform(0.3, 0.7), size=0.75)
        put(bm, mirror, TRIM, f"voussoir {i}")

    for mirror in (False, True):
        rng = random.Random(seed + (500 if mirror else 0))
        for k, (r0, r1) in enumerate(rows[:-2]):
            jamb(k, r0, r1, mirror, rng)
        shoulder(*rows[-2], mirror, rng)
        top_stone(rows[-1][0], mirror, rng)
        for i in range(len(marks) - 1):
            voussoir(i, mirror, rng)
        # mortar behind the jambs' joints and in the ring, as the worn doorway
        x0, x1 = (0.001, T - 0.08) if not mirror else (W - T + 0.08, W - 0.001)
        piece.box(x0, x1, 0.08, T - 0.08, 0.01, HW - 0.05, ("-y", "-z", "+z", "+x" if mirror else "-x"), levels=(1.04, 1.6))
        n, lo, hi = 4, [], []
        for j in range(n + 1):
            x, z, nx, nz = D["at_length"](D["CURVE"][-1][0] * (j / n) ** 2)
            if j == n:
                nx, nz, x = 0.0, 1.0, x - 0.002
            lo.append((x + nx * 0.05, z + nz * 0.05))
            hi.append((x + nx * (ring + 0.06), min(z + nz * (ring + 0.06), 5.51)))
        m = bmesh.new()
        D["KIT"]["extrude_poly_y"](m, lo + hi[::-1], 0.08, T - 0.085, 0)
        bmesh.ops.recalc_face_normals(m, faces=list(m.faces))
        for f in m.faces:
            f.material_index = SIDE
        K["tidy"](m, "ring mortar", 1e-5)
        piece.add(m, (lambda co: (W - co.x, co.y, co.z)) if mirror else (lambda co: co), mirror, WALL, mask=(0.0, 1.0))
        m.free()
    return piece


# ---------------------------------------------------------------- finish: UVs, materials, AO, export

def make_material(slot, roughness, ao, albedo, group):
    m = bpy.data.materials.new(slot)
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    nt.nodes.clear()
    out, bsdf = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def tex(img, layer):
        t, u = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeUVMap")
        t.image, u.uv_map = img, layer
        nt.links.new(u.outputs["UV"], t.inputs["Vector"])
        return t
    target = tex(ao, "UV_AO")
    nt.nodes.active = target
    if slot == "castle_soot":                   # flat colour as in the kit; the AO node is only the bake target
        bsdf.inputs["Base Color"].default_value = (0.03, 0.025, 0.02, 1.0)
        return m
    nt.links.new(tex(albedo, "UVMap").outputs["Color"], bsdf.inputs["Base Color"])
    g = nt.nodes.new("ShaderNodeGroup")
    g.node_tree = group
    nt.links.new(target.outputs["Color"], g.inputs["Occlusion"])
    return m


def plain_box(name, x0, x1, y0, y1, z0, z1):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
                   [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def finish(name, piece, slots, repeat=None, around=(), collider=False, walls=()):
    """What shades it in the AO: repeat, copies of itself at this distance; around, boxes; walls, the sample wall at x."""
    sc = bpy.context.scene
    me = bpy.data.meshes.new(name)
    piece.bm.to_mesh(me)
    piece.bm.free()
    tris = len(me.polygons)
    if tris + 12 * collider > MAX_TRIS:
        raise RuntimeError(f"{name}: {tris} triangles")
    K["box_uv"](me)
    obj = bpy.data.objects.new(name, me)
    sc.collection.objects.link(obj)
    me.color_attributes.active_color_index = 0
    me.color_attributes.render_color_index = 0
    index = [p.material_index for p in me.polygons]
    K["ao_uv"](obj)
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True

    size = K["AO_SIZE"]
    ao = bpy.data.images.new(name + "_ao", size, size, alpha=False)
    ao.colorspace_settings.name = "Non-Color"
    albedo = bpy.data.images.load(K["ALBEDO"])
    albedo.name = "castle_masonry_albedo"
    group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    group.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    for slot, rough in slots:
        me.materials.append(make_material(slot, rough, ao, albedo, group))
    me.polygons.foreach_set("material_index", index)

    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples, sc.cycles.seed = K["AO_SAMPLES"], K["MASK_SEED"]
    sc.world = bpy.data.worlds.new("w")
    sc.world.light_settings.distance = K["AO_DIST"]
    temp = [plain_box("around", *b) for b in around]
    for dx in (-repeat, repeat) if repeat else ():
        o = bpy.data.objects.new("beside", me)
        o.location.x = dx
        sc.collection.objects.link(o)
        temp.append(o)
    if walls:                                   # a flat box would darken the hewn faces it stands proud of
        with bpy.data.libraries.load(SAMPLE_BLEND) as (_, into):
            into.meshes = ["cs_wall_2p3"]
        beside = into.meshes[0]
        beside.materials.clear()
        for x in walls:
            o = bpy.data.objects.new("beside", beside)
            o.location.x = x
            sc.collection.objects.link(o)
            temp.append(o)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type="AO", margin=4, uv_layer="UV_AO", use_clear=True)
    for o in temp:
        bpy.data.objects.remove(o)
    bpy.data.orphans_purge(do_recursive=True)
    px = np.empty(size * size * 4, dtype=np.float32)
    ao.pixels.foreach_get(px)
    px = px.reshape(size, size, 4)
    px[-8:, -8:, :3] = 0.85
    ao.pixels.foreach_set(px.ravel())
    ao.filepath_raw = os.path.join(HERE, name + "_ao.png")
    ao.file_format = "PNG"
    ao.save()
    ao.pack()

    if collider:
        plain_box(name + "-convcolonly", 0, G, 0, T, 0, HW).hide_render = True
    me.attributes.remove(me.attributes["hidden"])
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = obj
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_image_format="JPEG", export_image_quality=92, export_vertex_color="ACTIVE",
                              export_texcoords=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, name + ".blend"))
    print(f"REPORT {name}: {tris} triangles{' + 12 collider' if collider else ''}, {os.path.getsize(path)} bytes")


STONE, SOOT, TRIM, VAULT = ("castle_wall", 0.92), ("castle_soot", 0.95), ("castle_trim", 0.90), ("castle_vault", 0.95)
FLOOR = (-G, 2 * G, -2, T + 2, -0.1, 0.0)
WALL_BAKE = dict(slots=[STONE], repeat=G, around=[FLOOR], collider=True)
DOOR_BAKE = dict(slots=[STONE, TRIM], walls=(-G, W), around=[
    (-G, W + G, -3, 3, -0.2, 0.0), (0, T - 0.001, -2, -0.001, 0, HW),
    (W - T + 0.001, W, -2, -0.001, 0, HW), (-G, W + G, 0, T - 0.001, HW, HW + 2)])     # floor, corridor walls, masonry above
PIECES = {
    "cs_wall_2p3_v2": (lambda: wall(4211, ((1, 3.4), (-1, 1.3))), WALL_BAKE),
    "cs_wall_2p3_v3": (lambda: wall(4319), WALL_BAKE),
    "cs_wall_2p3_slit": (lambda: wall(4423, hole="slit"), WALL_BAKE),
    "cs_wall_2p3_niche": (lambda: wall(4537, hole="niche"), dict(WALL_BAKE, slots=[STONE, SOOT])),
    "cs_wall_2G_doorway": (lambda: doorway(7001, True, seam_blocks()), DOOR_BAKE),
    "cs_wall_2G_doorway_v2": (lambda: doorway(7103, False, seam_blocks()), DOOR_BAKE),
    "cs_vault_head_2p3": (head, dict(slots=[VAULT], repeat=G, around=[(-G, 2 * G, 0, T, -1, 0)])),
    "cs_vault_corridor_end": (corridor_end, dict(slots=[VAULT])),
}


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    os.makedirs(OUT, exist_ok=True)
    for name in args or PIECES:
        make, how = PIECES[name]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K["SLOTS"][:] = [bpy.data.materials.new(f"kind{i}") for i in range(7)]
        piece = make()
        for m in K["SLOTS"]:
            bpy.data.materials.remove(m)
        reset()
        finish(name, piece, **how)


main()
