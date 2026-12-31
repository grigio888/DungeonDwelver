"""Worn doorway and pillars: the shared wear spec of art-source/gothic_castle/wear/ on the rebuilt pieces.

    flatpak run org.blender.Blender -b --factory-startup --python <this file>

Writes assets/models/castle_kit/rebuild/worn/<name>.glb and, in worn/ here, <name>_ao.png and <name>.blend.
<name> has cracks (geometry seed 1207), <name>_v2 none (seed 2311, as the pillar sample). Visual only: no colliders.

Same stones, joints and outline as build_doorway_pillar.py. As in the worn wall, bevels are one chamfer instead of
two segments: that pays for the chips within 2,000 triangles. Chips and cracks are cut into the mesh directly
(edges split, points pushed in), so each stone stays a closed solid and nothing grows past the clean piece.
COLOR_0 (linear): R edge wear, G cavity, B damp, 1 at the floor to 0 at 1.6 m, power 1.3.
"""

import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise

ROOT = "/var/home/ps5/Desktop/testing"
HERE = os.path.join(ROOT, "art-source/gothic_castle/rebuild/doorway_pillar")
SRC = os.path.join(HERE, "worn")
OUT = os.path.join(ROOT, "assets/models/castle_kit/rebuild/worn")
BASE_PY = os.path.join(HERE, "build_doorway_pillar.py")
B = {"__name__": "clean", "__file__": BASE_PY}
exec(compile(open(BASE_PY).read(), BASE_PY, "exec"), B)
G, T, HW, W, XC, HALF = B["G"], B["T"], B["HW"], B["W"], B["XC"], B["HALF"]
SPRING, ARC, RING, PROUD, REAR, VGAP = B["SPRING"], B["ARC"], B["RING"], B["PROUD"], B["REAR"], B["VGAP"]
JH, RECESS, BEV = B["JH"], B["RECESS"], B["BEV"]

# shared wear spec (wear/wall, wear/pillar)
SEED, SEED_V2 = 1207, 2311
CHIP_FRACTION = 0.35
CHIP_DEPTH = (0.02, 0.03)
CHIP_HALF = (0.07, 0.15)
UNEVEN = 0.01
CRACK_W, CRACK_DEPTH = 0.016, 0.014
DAMP_H = 1.6
AO_SIZE, AO_SAMPLES = 1024, 128
BUDGET = 2000

FACE, CHAMFER, JOINT, MORTAR, CHIP, CRACK, HIDDEN, TURNED = range(8)
MASK = {FACE: (0.0, 0.0), CHAMFER: (0.5, 0.15), JOINT: (0.0, 0.7), MORTAR: (0.0, 1.0), CHIP: (1.0, 0.3),
        CRACK: (0.0, 1.0), HIDDEN: (0.0, 0.7)}
WALL, TRIM = 0, 1

rng = random.Random(SEED)


def clamp(x):
    return min(1.0, max(0.0, x))


def seeded_noise(p, freq, offset):
    return noise.noise(Vector(p) * freq + Vector((SEED * 0.013 + offset,) * 3))


def damp(co, tiles):
    """B. The doorway uses the worn wall's own function, so moss runs on across the cell edge."""
    b = clamp(1.0 - co.z / DAMP_H) ** 1.3
    if tiles:
        a, r = 2 * math.pi * co.x / G, G / (2 * math.pi)
        n = seeded_noise((r * math.cos(a), r * math.sin(a), co.z + 1.7 * co.y), 3.1, 19.0)
    else:
        n = seeded_noise(co, 3.1, 19.0)
    return clamp(b * (1.0 + 0.6 * n))


# ---------------------------------------------------------------- one stone

class Stone:
    """A closed solid. cls: what each face is; ov: mask values of single points on chips and cracks,
    ring: those of a lathe's rings."""

    def __init__(self, material, mirror=False, name=""):
        self.bm = bmesh.new()
        self.cls = self.bm.faces.layers.int.new("cls")
        self.band = self.bm.faces.layers.int.new("band")
        self.mi, self.mirror, self.name = material, mirror, name
        self.ov, self.ring, self.bands = {}, {}, []

    def strips(self, usable):
        """Chamfers that can carry a chip: [(face, edge on side A, edge on side B)]."""
        out = []
        for f in self.bm.faces:
            if f[self.cls] != CHAMFER or len(f.verts) != 4:
                continue
            e = list(f.edges)
            pair = (e[0], e[2]) if e[0].calc_length() + e[2].calc_length() > e[1].calc_length() + e[3].calc_length() else (e[1], e[3])
            if min(x.calc_length() for x in pair) < 0.19 or not usable(f.calc_center_median()):
                continue
            out.append((f, *pair))
        return out


def prism(pts, y0, y1, material, classify, bevel, width, mirror=False, name=""):
    """Polygon in XZ run from y0 to y1; bevel(a, b) picks the edges to chamfer."""
    s = Stone(material, mirror, name)
    bm = s.bm
    a = [bm.verts.new((x, y0, z)) for x, z in pts]
    b = [bm.verts.new((x, y1, z)) for x, z in pts]
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        bm.faces.new([a[i], a[j], b[j], b[i]])
    chamfer(s, classify, bevel, width)
    return s


def chamfer(s, classify, bevel, width):
    bm = s.bm
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.normal_update()
    for f in bm.faces:
        f[s.cls] = classify(f.normal, f.calc_center_median())
    edges = [e for e in bm.edges if bevel(e.verts[0].co, e.verts[1].co)]
    if edges:
        made = bmesh.ops.bevel(bm, geom=edges, offset=width, offset_type="OFFSET", segments=1, profile=0.5,
                               affect="EDGES", clamp_overlap=True)["faces"]
        for f in made:
            f[s.cls] = CHAMFER
    bm.normal_update()


def roughen(s, pinned):
    """Faces only sink, up to UNEVEN; points on the piece's edges stay."""
    done = set()
    for f in list(s.bm.faces):
        if f[s.cls] != FACE:
            continue
        n = f.normal.copy()
        for v in f.verts:
            if v not in done and not pinned(v.co) and any(g[s.cls] == CHAMFER for g in v.link_faces):
                v.co -= n * rng.uniform(0.0, UNEVEN)
                done.add(v)
    s.bm.normal_update()


def split_edge(edge, start, distances):
    """New points along edge at the given distances from start, in that order."""
    out, v, at, end = [], start, 0.0, edge.other_vert(start)
    for d in distances:
        e = next(x for x in v.link_edges if x.other_vert(v) is end)
        _, new = bmesh.utils.edge_split(e, v, (d - at) / e.calc_length())
        out.append(new)
        v, at = new, d
    return out


def into(face, edge):
    """Direction in the face, square to its edge, away from it."""
    loop = next(l for l in edge.link_loops if l.face is face)
    along = (loop.link_loop_next.vert.co - loop.vert.co).normalized()
    return face.normal.cross(along).normalized()


def chip(s, strip, where=None, half=None):
    """Knock a piece out of a chamfer. Returns {side face: its innermost point}."""
    f, ea, eb = strip
    sides = [next(g for g in e.link_faces if g is not f) for e in (ea, eb)]
    dirs = [into(g, e) for g, e in zip(sides, (ea, eb))]
    a0 = ea.verts[0]
    b0 = next(e.other_vert(a0) for e in a0.link_edges if e in f.edges and e is not ea)
    la, lb = ea.calc_length(), eb.calc_length()
    length = min(la, lb)
    half = half or min(rng.uniform(*CHIP_HALF), length * 0.36)
    margin = half + 0.02
    t = rng.uniform(margin, length - margin) if where is None else where * length
    skew = rng.uniform(-0.5, 0.5) * half
    push = rng.uniform(*CHIP_DEPTH) * math.sqrt(2)
    at = [t - half, t + skew, t + half]
    va = split_edge(ea, a0, [x + (la - length) / 2 for x in at])
    vb = split_edge(eb, b0, [x + (lb - length) / 2 for x in at])
    va[1].co += dirs[0] * push
    vb[1].co += dirs[1] * push
    rest = f
    pieces = []
    for p, q in zip(va, vb):
        new, _ = bmesh.utils.face_split(rest, p, q)
        # the part holding the start corner is finished, the other one goes on
        first, rest = (rest, new) if a0 in rest.verts or (pieces and pieces[-1] in rest.verts) else (new, rest)
        if p is not va[0]:
            first[s.cls] = CHIP
        pieces.append(p)
    for v in (va[0], vb[0], va[2], vb[2]):
        s.ov[v] = (1.0, 0.2)
    s.ov[va[1]] = s.ov[vb[1]] = (1.0, 0.45)
    s.bm.normal_update()
    return {sides[0]: va[1], sides[1]: vb[1]}


def crack(s, face, start, end, count=3, wander=0.03):
    """An open crack across a face from one point of its outline to another."""
    n = face.normal.copy()
    run = end.co - start.co
    side = n.cross(run).normalized()
    loop = list(face.verts)
    i, j = loop.index(start), loop.index(end)
    one = loop[i:j + 1] if i < j else loop[i:] + loop[:j + 1]     # start .. end
    two = loop[j:i + 1] if j < i else loop[j:] + loop[:i + 1]     # end .. start
    left = sum((v.co - start.co).dot(side) for v in one) > sum((v.co - start.co).dot(side) for v in two)
    band = face[s.band]
    rows, sway = [], rng.choice((-1, 1))
    for k in range(1, count + 1):
        p = start.co + run * ((k + rng.uniform(-0.15, 0.15)) / (count + 1)) + side * sway * rng.uniform(0.4, 1.0) * wander
        sway = -sway
        w = CRACK_W / 2 * (1.0 if 1 < k < count else 0.8)
        deep = CRACK_DEPTH * (1.0 if 1 < k < count else 0.8)
        row = [s.bm.verts.new(p + side * w), s.bm.verts.new(p - n * deep), s.bm.verts.new(p - side * w)]
        s.ov[row[0]] = s.ov[row[2]] = (0.4, 0.35)
        s.ov[row[1]] = (0.0, 1.0)
        rows.append(row)
    s.bm.faces.remove(face)

    def add(verts, cls):
        f = s.bm.faces.new(verts)
        f[s.cls], f[s.band] = cls, band
        f.normal_update()
        if f.normal.dot(n) < 0:
            f.normal_flip()
    a, b = (0, 2) if left else (2, 0)
    whole = TURNED if band else FACE
    add(one + [r[a] for r in rows[::-1]], whole)
    add(two + [r[b] for r in rows], whole)
    for q in (0, 2):
        add([start, rows[0][1], rows[0][q]], CRACK)
        add([end, rows[-1][1], rows[-1][q]], CRACK)
        for r0, r1 in zip(rows, rows[1:]):
            add([r0[1], r0[q], r1[q], r1[1]], CRACK)
    s.bm.normal_update()


# ---------------------------------------------------------------- doorway

def doorway_stones():
    on = B["on"]
    rows = B["KIT"]["course_rows"]()
    x_ring = T - RING
    stones, usable = [], []

    def jamb_class(x_in, front, left):
        def classify(n, c):
            if n.y > 0.9 or n.x > 0.9:
                return FACE
            if n.y < -0.9 or (n.x < -0.9 and left < 1e-6) or c.z < 1e-6:
                return HIDDEN
            return JOINT
        return classify

    def add(s, allow):
        stones.append(s)
        usable.append(allow)

    def edges(x_in, front):
        reveal = on(0, x_in) if x_in is not None else (lambda a, b: False)
        face, edge_x, top, floor = on(1, front), on(0, 0.0), on(2, HW), on(2, 0.0)
        butt = on(1, 0.0)                              # against the corridor's wall: never seen, left square
        return lambda a, b: (reveal(a, b) or face(a, b)) and not (edge_x(a, b) or top(a, b) or floor(a, b) or butt(a, b))

    z0 = rows[-1][0]
    cut = [p for p in B["offset_curve"](RING + VGAP) if z0 <= p[1] <= HW]
    pick = [cut[round(i * (len(cut) - 1) / 3)] for i in range(4)]
    pick[0], pick[-1] = (pick[0][0], z0), (pick[-1][0], HW)
    in_front = lambda c: c.y > 0.05                    # not the arris against the corridor's wall
    marks = [B["length_at_x"](XC - HALF * (1 - 2 * i / ARC)) for i in range(ARC // 2 + 1)]
    marks[0], marks[-1] = 0.0, B["CURVE"][-1][0]
    marks.insert(1, marks[1] * 0.45)

    for mirror in (False, True):
        tag = "R" if mirror else "L"
        for k, (r0, r1) in enumerate(rows[:-1]):
            left = JH if k % 2 == 0 else 0.0
            if k < len(rows) - 2:
                add(prism(B["rect"](left, T, r0, r1), 0.0, T, WALL, jamb_class(T, T, left), edges(T, T), BEV, mirror,
                          f"jamb{k}{tag}"), in_front)
            else:
                add(prism(B["rect"](left, x_ring - JH, r0, r1), 0.0, T, WALL,
                          lambda n, c: FACE if n.y > 0.9 else HIDDEN if n.y < -0.9 else JOINT, edges(None, T), BEV, mirror), in_front)
                add(prism(B["rect"](x_ring + JH, T, r0, SPRING - VGAP / 2), 0.0, T + PROUD, TRIM,
                          jamb_class(T, T + PROUD, 1.0), edges(T, T + PROUD), BEV, mirror), in_front)
        add(prism([(0.0, z0)] + pick + [(0.0, HW)], 0.0, T, WALL,
                  lambda n, c: FACE if n.y > 0.9 else JOINT if n.z < -0.2 or n.x > 0.2 else HIDDEN, edges(None, T), BEV, mirror), in_front)

        # jamb mortar, with levels so damp can follow its curve
        core = Stone(WALL, mirror)
        x1 = T - RECESS
        ring = [(0.001, RECESS), (x1, RECESS), (x1, x1), (0.001, x1)]
        levels = [[core.bm.verts.new((x, y, z)) for x, y in ring] for z in (0.01, 1.04, DAMP_H, HW - 0.05)]
        core.bm.faces.new(levels[0][::-1])[core.cls] = HIDDEN
        core.bm.faces.new(levels[-1])[core.cls] = HIDDEN
        for lo, hi in zip(levels, levels[1:]):
            for i in range(4):
                core.bm.faces.new([lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]])[core.cls] = MORTAR if i in (1, 2) else HIDDEN
        add(core, None)

        for i in range(len(marks) - 1):
            subs = 2 if i < 2 else 1
            s0, s1 = marks[i] + VGAP / 2, marks[i + 1] - VGAP / 2
            inner, outer = [], []
            for j in range(subs + 1):
                x, z, nx, nz = B["at_length"](s0 + (s1 - s0) * j / subs)
                inner.append((x, z))
                outer.append((x if i == len(marks) - 2 and j == subs else x + nx * RING, z + nz * RING))
            normals = [Vector((q[1] - p[1], 0, p[0] - q[0])).normalized() for p, q in zip(inner, inner[1:])]
            front, rear, ends = on(1, T + PROUD), on(1, -REAR), (inner[0], inner[-1])

            def soffit(n, c, normals=normals):
                return FACE if abs(n.y) > 0.9 or any(n.dot(m) > 0.99 for m in normals) else JOINT

            def bevel(a, b, front=front, rear=rear, ends=ends):
                joint = abs(a.x - b.x) < 1e-6 and abs(a.z - b.z) < 1e-6 \
                    and any(abs(a.x - e[0]) < 1e-6 and abs(a.z - e[1]) < 1e-6 for e in ends)
                return front(a, b) or rear(a, b) or joint
            add(prism(inner + outer[::-1], -REAR, T + PROUD, TRIM, soffit, bevel, 0.02, mirror, f"voussoir{i}{tag}"),
                lambda c: True)

        n = 4
        lo, hi = [], []
        for j in range(n + 1):
            x, z, nx, nz = B["at_length"](B["CURVE"][-1][0] * (j / n) ** 2)      # close together where the arch turns most
            if j == n:
                nx, nz, x = 0.0, 1.0, x - 0.002
            lo.append((x + nx * 0.05, z + nz * 0.05))
            hi.append((x + nx * (RING + 0.06), z + nz * (RING + 0.06)))
        add(prism(lo + hi[::-1], RECESS, T - RECESS - 0.005, WALL, lambda n, c: MORTAR, lambda a, b: False, 0, mirror), None)
    return stones, usable


def worn_doorway(cracked):
    stones, usable = doorway_stones()
    for s in stones:
        roughen(s, lambda c: c.x < 1e-5 or c.z < 1e-5 or c.z > HW - 1e-5)
    strips = [(s, t) for s, allow in zip(stones, usable) if allow for t in s.strips(allow)]
    total = len(strips)
    want = round(CHIP_FRACTION * total)
    if cracked:
        for name, side in (("jamb3L", Vector((0, 1, 0))), ("voussoir3R", Vector((0, 1, 0)))):
            s = next(q for q in stones if q.name == name)
            face = next(f for f in s.bm.faces if f[s.cls] == FACE and f.normal.dot(side) > 0.9)
            mine = [t for q, t in strips if q is s and face in {g for e in t[1:] for g in e.link_faces}]
            mine.sort(key=lambda t: t[0].calc_center_median().z)
            ends = [chip(s, t, where, 0.07)[face] for t, where in ((mine[0], 0.42), (mine[-1], 0.55))]
            used = {t[0] for t in (mine[0], mine[-1])}
            strips = [(q, t) for q, t in strips if t[0] not in used]
            want -= 2
            crack(s, face, *ends)
    for s, t in rng.sample(strips, want):
        chip(s, t)
    return stones, (round(CHIP_FRACTION * total), total)


# ---------------------------------------------------------------- pillar

SEG = B["SEG"]


def turned(profile, material, soft, noise_rings=()):
    """Closed lathe. profile: [(r, z, R mask, G mask)]; bands meeting at less than 35 degrees are shaded as one."""
    s = Stone(material)
    rings = []
    for r, z, wr, wg in profile:
        ring = []
        for k in range(SEG):
            a = 2 * math.pi * k / SEG
            d = soft * clamp(0.5 + 0.8 * seeded_noise((math.cos(a) * r, math.sin(a) * r, z), 4.3, rng.random() * 0.01))
            v = s.bm.verts.new(((r - d) * math.cos(a), (r - d) * math.sin(a), z))
            s.ring[v] = (wr, wg)
            ring.append(v)
        rings.append(ring)
    slopes = []
    for p, q in zip(profile, profile[1:]):
        slopes.append(Vector((q[1] - p[1], p[0] - q[0])).normalized())
    grid = []
    s.bands.append(None)                               # band 0: not turned
    for i in range(len(rings) - 1):
        lo = hi = slopes[i]
        if i and slopes[i - 1].dot(lo) > math.cos(math.radians(35)):
            lo = (lo + slopes[i - 1]).normalized()
        if i + 1 < len(slopes) and slopes[i + 1].dot(hi) > math.cos(math.radians(35)):
            hi = (hi + slopes[i + 1]).normalized()
        s.bands.append((profile[i][1], lo, profile[i + 1][1], hi))
        row = []
        for k in range(SEG):
            kk = (k + 1) % SEG
            f = s.bm.faces.new([rings[i][k], rings[i][kk], rings[i + 1][kk], rings[i + 1][k]])
            f[s.cls], f[s.band] = TURNED, i + 1
            row.append(f)
        grid.append(row)
    s.bm.faces.new(rings[0][::-1])[s.cls] = HIDDEN
    s.bm.faces.new(rings[-1])[s.cls] = HIDDEN
    s.bm.normal_update()
    return s, rings, grid


def arris_chip(s, arris, inner, k, up):
    """Chip on a drum's edge round point k: the edge is pushed up or down the shaft."""
    push = rng.uniform(0.045, 0.09)                    # 0.021 .. 0.027 deep, square to the broken face
    cols = [(arris[k], arris[(k - 1) % SEG], inner[(k - 1) % SEG], [rng.uniform(0.07, 0.10)], [0.0]),
            (arris[k], arris[(k + 1) % SEG], inner[(k + 1) % SEG], [rng.uniform(0.03, 0.045), rng.uniform(0.075, 0.105)],
             [rng.uniform(0.35, 0.8), 0.0])]
    for corner, other, inner_other, distances, shares in cols:
        edge = next(e for e in corner.link_edges if e.other_vert(corner) is other)
        strip = next(f for f in edge.link_faces if inner_other in f.verts)
        band = strip[s.band]
        new = split_edge(edge, corner, distances)
        broken, _ = bmesh.utils.face_split(strip, new[-1], inner[k])
        if corner not in broken.verts or inner_other in broken.verts:
            broken = strip
        broken[s.cls], broken[s.band] = CHIP, 0
        for v, share in zip(new, shares):
            v.co.z += push * share * up
            s.ov[v] = (1.0, 0.45 if share else 0.2)
    arris[k].co.z += push * up
    s.ov[arris[k]] = (1.0, 0.45)


def facet_chip(s, arris, inner, k, up):
    """Small chip in the middle of one facet, where a crack ends. Returns its innermost point."""
    a, b = arris[k], arris[(k + 1) % SEG]
    edge = next(e for e in a.link_edges if e.other_vert(a) is b)
    strip = next(f for f in edge.link_faces if inner[k] in f.verts)
    length = edge.calc_length()
    new = split_edge(edge, a, [length * 0.12, length * rng.uniform(0.4, 0.6), length * 0.88])
    kept = strip[s.band]
    rest = strip
    for p, q in ((new[0], inner[k]), (new[2], inner[(k + 1) % SEG])):
        piece, _ = bmesh.utils.face_split(rest, p, q)
        rest = piece if new[1] in piece.verts else rest
    rest[s.cls], rest[s.band] = CHIP, 0
    new[1].co.z += 0.05 * up
    for v, g in zip(new, (0.2, 0.45, 0.2)):
        s.ov[v] = (1.0, g)
    s.bm.normal_update()
    return new[1]


def worn_pillar(height, top, cracked):
    r = B["C"]["PILLAR_R"]
    shaft_r, abacus = B["SHAFT_R"], B["ABACUS"]
    course = HW / 10
    neck, under = 12 * course, height - 0.34

    # plinth
    plinth = Stone(TRIM)
    ring = [(r * math.cos(math.pi / 8 + k * math.pi / 4), r * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)]
    low = [plinth.bm.verts.new((x, y, -0.04)) for x, y in ring]
    high = [plinth.bm.verts.new((x, y, 0.28)) for x, y in ring]
    plinth.bm.faces.new(low[::-1])
    plinth.bm.faces.new(high)
    for k in range(8):
        plinth.bm.faces.new([low[k], low[(k + 1) % 8], high[(k + 1) % 8], high[k]])
    chamfer(plinth, lambda n, c: HIDDEN if n.z < -0.9 else FACE, lambda a, b: a.z > 0 and b.z > 0, 0.03)
    # abacus
    block = Stone(TRIM)
    B["KIT"]["add_box"](block.bm, -abacus, abacus, -abacus, abacus, under, top)
    chamfer(block, lambda n, c: HIDDEN if n.z > 0.9 else FACE, lambda a, b: not (a.z > top - 1e-6 and b.z > top - 1e-6), 0.035)
    flat = [plinth, block]
    for s in flat:
        roughen(s, lambda c: c.z < 1e-5 or c.z > top - 1e-5)

    # mouldings: same outlines as the clean pillar
    base, _, _ = turned([(0.38, 0.27, 0, 0.9), (0.38, 0.30, 0, 0.7), (0.405, 0.325, 0.3, 0.2), (0.412, 0.36, 0.5, 0.0),
                         (0.38, 0.42, 0.1, 0.6), (0.36, 0.44, 0, 0.9)], TRIM, 0.004)
    necking, _, _ = turned([(0.36, neck - 0.01, 0, 0.9), (0.395, neck, 0.2, 0.3), (0.415, neck + 0.03, 0.5, 0.0),
                            (0.395, neck + 0.08, 0.2, 0.3), (0.36, neck + 0.09, 0, 0.9)], TRIM, 0.004)
    bell = [(shaft_r, neck + 0.04, 0, 0.3)]
    for k in range(1, 5):
        a = k / 4
        bell.append((shaft_r + 0.06 * a * a, neck + 0.04 + (under - 0.03 - neck - 0.04) * a, 0, 0.3 if k == 4 else 0.0))
    bell, _, _ = turned(bell + [(0.44, under + 0.01, 0, 0.8)], TRIM, 0.003)

    # shaft: drums; extra rings let damp follow its curve
    pts, arris = [(shaft_r, 0.41, 0, 0.0), (shaft_r, 0.72, 0, 0.0)], []   # no grime at the ends: it would smear over a drum
    for k in range(1, 6):
        z = 2 * k * course
        i = len(pts)
        pts += [(shaft_r, z - JH - 0.02, 0, 0.0), (shaft_r - 0.035, z - JH, 0, 0.9), (shaft_r - 0.035, z + JH, 0, 0.9),
                (shaft_r, z + JH + 0.02, 0, 0.0)]
        arris += [(i, i + 1, -1), (i + 3, i + 2, 1)]   # ring at the drum's edge, ring in the joint, away from the joint
        if k == 1:
            pts.append((shaft_r, DAMP_H, 0, 0.0))
    pts.append((shaft_r, neck + 0.05, 0, 0.0))
    shaft, rings, grid = turned(pts, WALL, UNEVEN * 0.8)
    for i, j, _ in arris:                              # chamfers: worn arris, matching the flat stones'
        for row in (grid[min(i, j)],):
            for f in row:
                f[shaft.cls] = CHAMFER

    slots = [("arris", a, q) for a in range(len(arris)) for q in range(4)]
    strips = [("strip", s, t) for s in flat for t in s.strips(lambda c: True)]
    total = len(slots) + len(strips)
    want = round(CHIP_FRACTION * total)
    column = 2                                         # facet at 45 degrees, as the sample's shaft crack
    if cracked:
        lower, upper = arris[1], arris[2]              # the drum from 1.04 to 2.08 m
        start = facet_chip(shaft, rings[lower[0]], rings[lower[1]], column, lower[2])
        end = facet_chip(shaft, rings[upper[0]], rings[upper[1]], column, upper[2])
        face = bmesh.utils.face_join([grid[i][column] for i in range(lower[0], upper[0])])
        shaft.bm.normal_update()
        crack(shaft, face, start, end, 5, 0.022)
        t = next(t for _, s, t in strips if s is plinth and any(f.normal.y > 0.9 for e in t[1:] for f in e.link_faces))
        face = next(f for e in t[1:] for f in e.link_faces if f.normal.y > 0.9)
        begin = chip(plinth, t, 0.6, 0.07)[face]
        foot = next(e for e in face.edges if all(v.co.z < 0 for v in e.verts))
        crack(plinth, face, begin, split_edge(foot, foot.verts[0], [foot.calc_length() * 0.45])[0], 2, 0.02)
        strips = [q for q in strips if q[2][0] is not t[0]]
        want -= 3
    for kind, a, q in rng.sample(slots + strips, want):
        if kind == "strip":
            chip(a, q)
            continue
        i, j, up = arris[a]
        k = q * SEG // 4 + rng.choice((1, 2, 3))
        if cracked and a in (1, 2) and k in (column, column + 1):
            k = column + 3
        arris_chip(shaft, rings[i], rings[j], k, up)
    return flat + [base, necking, bell, shaft], (round(CHIP_FRACTION * total), total)


# ---------------------------------------------------------------- assemble

def collect(stones, tiles):
    """All stones as plain lists: points, triangles, slots, hidden flags, and per corner normal and masks."""
    out = {"co": [], "tri": [], "mi": [], "hidden": [], "no": [], "col": []}
    for s in stones:
        bm = s.bm
        bm.normal_update()
        bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        if bm.calc_volume(signed=True) < 0:
            bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
        bm.normal_update()
        bad = sum(1 for e in bm.edges if len(e.link_faces) != 2)
        if bad:
            raise RuntimeError(f"{s.name}: {bad} open edges")
        index = {}
        for v in bm.verts:
            index[v] = len(out["co"])
            out["co"].append(Vector((W - v.co.x, v.co.y, v.co.z)) if s.mirror else v.co.copy())
        for f in bm.faces:
            cls, band = f[s.cls], s.bands[f[s.band]] if s.bands else None
            corners = list(f.verts)[::-1] if s.mirror else list(f.verts)
            n = Vector((-f.normal.x, f.normal.y, f.normal.z)) if s.mirror else f.normal.copy()
            out["tri"].append([index[v] for v in corners])
            out["mi"].append(s.mi)
            out["hidden"].append(cls == HIDDEN)
            for v in corners:
                co = out["co"][index[v]]
                wr, wg = MASK.get(cls, (0.0, 0.0))
                if s.bands and cls in (TURNED, CHAMFER):
                    wr, wg = s.ring.get(v, (0.0, 0.0))
                    if cls == CHAMFER and wg < 0.5:    # the drum's edge, not the bottom of the joint
                        wr, wg = MASK[CHAMFER]
                if v in s.ov and cls in (CHAMFER, CHIP, CRACK):
                    wr, wg = s.ov[v]
                wr *= clamp(0.75 + 0.5 * seeded_noise(co, 7.0, 3.0)) if cls != CHIP else 1.0
                if not tiles:                          # the pillar sample's patchy grime; the walls have none
                    wg += max(0.0, seeded_noise(co, 2.6, 11.0)) * 0.18
                out["col"].append((clamp(wr), clamp(wg), damp(co, tiles), 1.0))
                if band and cls in (TURNED, CHAMFER):
                    z0, lo, z1, hi = band
                    q = lo if abs(co.z - z0) < abs(co.z - z1) else hi
                    out_dir = Vector((co.x, co.y, 0)).normalized()
                    wobble = Vector((seeded_noise(co, 5.0, 31.0), seeded_noise(co, 5.0, 37.0), seeded_noise(co, 5.0, 41.0)))
                    out["no"].append((out_dir * q.x + Vector((0, 0, q.y)) + wobble * 0.12).normalized())
                else:
                    out["no"].append(n)
        bm.free()
    return out


def to_object(name, data):
    me = bpy.data.meshes.new(name)
    me.from_pydata(data["co"], [], data["tri"])
    if me.validate(verbose=True):
        raise RuntimeError(f"{name}: invalid mesh")
    me.polygons.foreach_set("material_index", data["mi"])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    uv = me.uv_layers.new(name="UVMap").data
    for p in me.polygons:                              # the kit's box projection
        ax = max(range(3), key=lambda i: abs(p.normal[i]))
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            u, w = (c.x, c.y) if ax == 2 else (c.y, c.z) if ax == 0 else (c.x, c.z)
            uv[li].uv = (u / G, w / G)
    col = me.color_attributes.new("wear_masks", "FLOAT_COLOR", "CORNER")
    for i, c in enumerate(data["col"]):
        col.data[i].color = c
    me.color_attributes.active_color = col
    me.color_attributes.render_color_index = 0
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def ao_uv(obj, hidden):
    me = obj.data
    me.uv_layers.new(name="UV_AO")
    me.uv_layers.active = me.uv_layers["UV_AO"]
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    me.polygons.foreach_set("select", [not h for h in hidden])
    points, lines = set(), set()
    for p in me.polygons:
        if p.select:
            points.update(p.vertices)
            lines.update(p.edge_keys)
    for v in me.vertices:
        v.select = v.index in points
    for e in me.edges:
        e.select = e.key in lines
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    layer = me.uv_layers["UV_AO"].data
    for p in me.polygons:
        for li in p.loop_indices:                      # hidden faces share a flat corner of the image
            u, w = layer[li].uv
            layer[li].uv = (0.996, 0.996) if hidden[p.index] else (u * 0.985, w * 0.985)
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True


def material(slot, roughness, ao, albedo, group):
    m = bpy.data.materials.new(slot)
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nodes = []
    for img, layer in ((albedo, "UVMap"), (ao, "UV_AO")):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        u = nt.nodes.new("ShaderNodeUVMap")
        u.uv_map = layer
        nt.links.new(u.outputs["UV"], tex.inputs["Vector"])
        nodes.append(tex)
    nt.links.new(nodes[0].outputs["Color"], bsdf.inputs["Base Color"])
    g = nt.nodes.new("ShaderNodeGroup")
    g.node_tree = group
    nt.links.new(nodes[1].outputs["Color"], g.inputs["Occlusion"])
    nt.nodes.active = nodes[1]
    return m


def box(x0, x1, y0, y1, z0, z1):
    me = bpy.data.meshes.new("around")
    me.from_pydata([(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], [],
                   [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    o = bpy.data.objects.new("around", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def build(name, stones, chips, tiles, around, distance):
    data = collect(stones, tiles)
    tris = len(data["tri"])
    print(f"BUILT {name} tris {tris} chips {chips[0]} of {chips[1]} edges")
    if tris > BUDGET:
        raise RuntimeError(f"{name}: {tris} triangles, over {BUDGET}")
    obj = to_object(name, data)
    me = obj.data
    ao_uv(obj, data["hidden"])
    ao = bpy.data.images.new(name + "_ao", AO_SIZE, AO_SIZE, alpha=False)
    ao.colorspace_settings.name = "Non-Color"
    albedo = bpy.data.images.load(B["TEXTURE"])
    albedo.name = "castle_masonry_albedo"
    group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    group.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    for slot, roughness in (("castle_wall", 0.92), ("castle_trim", 0.90)):
        me.materials.append(material(slot, roughness, ao, albedo, group))
    me.polygons.foreach_set("material_index", data["mi"])
    me.normals_split_custom_set(data["no"])

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = AO_SAMPLES
    sc.cycles.seed = SEED
    sc.world = bpy.data.worlds.new("w")
    sc.world.light_settings.distance = distance
    neighbours = [box(*b) for b in around]
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type="AO", margin=6, uv_layer="UV_AO", use_clear=True)
    for o in neighbours:
        bpy.data.objects.remove(o)
    px = np.empty(AO_SIZE * AO_SIZE * 4, dtype=np.float32)
    ao.pixels.foreach_get(px)
    px = px.reshape(AO_SIZE, AO_SIZE, 4)
    px[-8:, -8:, :3] = 0.85
    ao.pixels.foreach_set(px.ravel())
    ao.filepath_raw = os.path.join(SRC, name + "_ao.png")
    ao.file_format = "PNG"
    ao.save()
    ao.pack()
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_image_format="JPEG", export_image_quality=92, export_vertex_color="ACTIVE",
                              export_texcoords=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SRC, name + ".blend"))
    print("WROTE", path, os.path.getsize(path))


def main():
    global rng
    os.makedirs(SRC, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    for suffix, seed in (("", SEED), ("_v2", SEED_V2)):
        cracked = suffix == ""
        bpy.ops.wm.read_factory_settings(use_empty=True)
        rng = random.Random(seed)
        # floor, the walls each side, the corridor's walls and the masonry above
        around = [(-G, W + G, -3, 3, -0.2, 0.0), (-G, 0, 0, T, 0, HW), (W, W + G, 0, T, 0, HW),
                  (0, T - 0.001, -2, -0.001, 0, HW), (W - T + 0.001, W, -2, -0.001, 0, HW),
                  (-G, W + G, 0, T - 0.001, HW, HW + 2)]
        build("cs_wall_2G_doorway" + suffix, *worn_doorway(cracked), True, around, 0.4)
        for h, sizes in B["pillar_heights"]().items():
            bpy.ops.wm.read_factory_settings(use_empty=True)
            rng = random.Random(seed)
            top = h + B["vault_spread"](sizes, B["ABACUS"])[1] + 0.02
            name = "cs_pillar_round_" + f"{h:.2f}".replace(".", "p") + suffix
            around = [(-2, 2, -2, 2, -0.2, 0.0), (-2, 2, -2, 2, top - 0.02, top + 0.1)]
            build(name, *worn_pillar(h, top, cracked), False, around, 0.5)


main()
