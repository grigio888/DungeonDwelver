"""Gothic castle vaults, rebuilt for the shapes in scripts/dungeon/castle/castle_builder.gd.

Run headless, from the project root:
    flatpak run org.blender.Blender -b --factory-startup \
        --python "$PWD"/art-source/gothic_castle/rebuild/vault/build_vaults.py

Writes assets/models/castle_kit/rebuild/cs_room_vault_*.glb and report.json next to this file; with "-- all"
the wall head and corridor pieces too, with "-- open" only the _open room vaults.
Placement and the reasons behind the split are in README.md.

Frames. Vault pieces have z = 0 at the spring line (floor + 5.2 m).
Room vaults: origin at the room's -X -Z corner (Godot), so in Blender the room
covers x 0..X, y -Z..0. That is the "room_vault" slot transform, unchanged.
Heads and corridor pieces keep the KIT.md pivots.
"""

import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import glb_jpeg  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
OUT = os.path.join(ROOT, "assets/models/castle_kit/rebuild")
TEX = os.path.join(ROOT, "art-source/gothic_castle/textures/castle_masonry_albedo.png")

# castle_builder.gd / castle.tres. Change here if they change there.
G = 2.3
WALL_T = 0.55
GROIN_RISE = 2.0
VAULT_POINT = 0.3
BARREL_RISE = 1.85
LEVEL_H = 8.0
WALL_H = 5.2
STAIR_RUN = 8
ROOM_CELLS = range(6, 13)       # room_cells, both ends
RADIUS = (7.5, 13.5)            # chamber_radius_min_m, chamber_radius_max_m
# Sizes as castle_generator.gd _size() allows them.
ROOMS = [(x, z) for x in ROOM_CELLS for z in ROOM_CELLS if RADIUS[0] <= math.sqrt(x * z / math.pi) * G <= RADIUS[1]]

EMBED = 0.30         # the slab ends this far in from the room outline, inside the wall head
SLAB = 0.15
HEAD_H = 2.2         # wall head: above the vault slab (2.15), below the upper floor's flags (2.3)
TILE = 2.3
VAULT, TRIM = 0, 1
SLOTS = [("castle_vault", 0.95), ("castle_trim", 0.90)]


# ---------------------------------------------------------------- builder's formulas

def profile(u):
    """castle_builder.gd _profile()."""
    u = abs(u)
    if u > 0.9999:
        return 0.0
    cut = VAULT_POINT / (1 + VAULT_POINT)
    at = (u + VAULT_POINT) / (1 + VAULT_POINT)
    return math.sqrt((1 - at * at) / (1 - cut * cut))


def slope(u):
    """d profile / du for u >= 0."""
    cut = VAULT_POINT / (1 + VAULT_POINT)
    at = (u + VAULT_POINT) / (1 + VAULT_POINT)
    return -at / (1 + VAULT_POINT) / math.sqrt(max(1e-9, (1 - at * at) * (1 - cut * cut)))


def height(ax, ay, x, y):
    """castle_builder.gd _vault(); x, y from the room's middle, ax, ay its half sizes."""
    return max(profile(x / ax), profile(y / ay)) * GROIN_RISE


def arch(off, half, rise):
    """castle_builder.gd _arch()."""
    r = (half * half + rise * rise) / (2 * half)
    o = min(abs(off), half) + r - half
    return math.sqrt(max(0.0, r * r - o * o))


# ---------------------------------------------------------------- mesh collector

class Build:
    """Closed solids as shared vertices, faces with a slot and one normal per corner."""

    def __init__(self):
        self.v, self.f, self.m, self.n = [], [], [], []

    def add(self, verts, faces, slot, normals=None, smooth=38.0):
        """normals: per face list of corner normals, or None: averaged within `smooth` degrees."""
        base = len(self.v)
        vs = [Vector(p) for p in verts]
        fn = []
        for f in faces:
            n = Vector()
            for i in range(len(f)):          # Newell
                a, b = vs[f[i]], vs[f[(i + 1) % len(f)]]
                n += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
            fn.append(n)                     # length = twice the area
        if normals is None:
            at = {}
            for i, f in enumerate(faces):
                for k in f:
                    at.setdefault(k, []).append(i)
            lim = math.cos(math.radians(smooth))
            normals = []
            for i, f in enumerate(faces):
                me = fn[i].normalized()
                row = []
                for k in f:
                    s = Vector()
                    for j in at[k]:
                        if fn[j].normalized().dot(me) > lim:
                            s += fn[j]
                    row.append(s.normalized() if s.length > 1e-12 else me)
                normals.append(row)
        self.v += vs
        for i, f in enumerate(faces):
            if fn[i].length < 1e-10:
                continue
            self.f.append([base + k for k in f])
            self.m.append(slot)
            self.n.append([normals[i][c] if normals[i] is not None else fn[i].normalized() for c in range(len(f))])

    def add_bm(self, bm, slot, smooth=38.0):
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.verts.index_update()
        self.add([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces], slot, None, smooth)
        bm.free()

    def tris(self):
        return sum(len(f) - 2 for f in self.f)


def orient(verts, faces):
    """Turn a closed solid's faces outward."""
    vol = 0.0
    for f in faces:
        a = Vector(verts[f[0]])
        for i in range(1, len(f) - 1):
            vol += a.dot(Vector(verts[f[i]]).cross(Vector(verts[f[i + 1]])))
    return faces if vol > 0 else [f[::-1] for f in faces]


def sweep(b, rings, slot, smooth=38.0):
    """Closed solid through rings of equally many points, capped at both ends."""
    n = len(rings[0])
    verts = [p for r in rings for p in r]
    faces = []
    for i in range(len(rings) - 1):
        for k in range(n):
            kk = (k + 1) % n
            faces.append([i * n + k, i * n + kk, (i + 1) * n + kk, (i + 1) * n + k])
    faces.append(list(range(n))[::-1])
    faces.append([(len(rings) - 1) * n + k for k in range(n)])
    b.add(verts, orient(verts, faces), slot, None, smooth)


def rib(b, path, section, slot=TRIM):
    """section: (across, up) points, swept along path; across is horizontal."""
    rings = []
    for i, p in enumerate(path):
        t = (Vector(path[min(i + 1, len(path) - 1)]) - Vector(path[max(i - 1, 0)])).normalized()
        side = Vector((t.y, -t.x, 0)).normalized()
        up = side.cross(t)
        rings.append([Vector(p) + side * q + up * w for q, w in section])
    sweep(b, rings, slot)


def lathe(b, at, prof, seg, slot=TRIM, turn=0.0):
    rings = [[Vector(at) + Vector((r * math.cos(turn + math.tau * k / seg), r * math.sin(turn + math.tau * k / seg), z))
              for k in range(seg)] for r, z in prof]
    sweep(b, rings, slot, 42.0)


# ---------------------------------------------------------------- room vault

def strips(a):
    """Strips of web per cell; every cell line is one's edge. All spans rise the same 2 m, so a wide one bends less
    from strip to strip: with 2, and one more at the wall, it is no coarser than a small one with 3
    (check_vaults.py measures it)."""
    return 3 if a < 8.5 * G / 2 else 2


def axis_samples(a, every):
    """Distances from the ridge as shares of the half axis a, one per `every` strips."""
    step = G / strips(a)
    ds = [k * step for k in range(1, math.ceil(a / step - 1e-6)) if k * step > WALL_T and k % every == 0]
    if every == 1 and strips(a) == 2:
        ds.append(step / 2 + 0.05)          # it bends most at the wall
    return [0.0] + sorted((a - d) / a for d in ds)


def smoothness(cells):
    """Of a span of so many cells, inside the room: how far strips cut the true curve (m), and the largest angle
    between two of them (degrees)."""
    a = cells * G / 2
    h = lambda t: profile(t) * GROIN_RISE
    ts = axis_samples(a, 1) + [1 - EMBED / a]
    sag, angles = 0.0, []
    for t0, t1 in zip(ts, ts[1:]):
        for k in range(1, 20):
            t = t0 + (t1 - t0) * k / 20
            if (1 - t) * a >= WALL_T:
                sag = max(sag, h(t) - (h(t0) + (h(t1) - h(t0)) * k / 20))
        angles.append(math.degrees(math.atan2(h(t1) - h(t0), (t1 - t0) * a)))
    return sag, max(abs(p - q) for p, q, t in zip(angles, angles[1:], ts[1:]) if (1 - t) * a >= WALL_T)


def web(b, ax, ay, top):
    """One face of the slab: eight ruled pieces of barrel meeting on the diagonals.
    The back, which nobody sees, has one strip per cell.

    The diagonal carries the strips of both neighbours as vertices, so it has no cracks."""
    tx, ty = 1 - EMBED / ax, 1 - EMBED / ay
    tm = min(tx, ty)
    lift = SLAB if top else 0.0
    sets = [[t for t in axis_samples(a, strips(a) if top else 1) if t < tm - 0.004] + [tm] for a in (ax, ay)]
    chain = []                              # the diagonal
    for a, s in zip((ax, ay), sets):
        chain += [t for t in s if not any(abs(t - c) * a < 0.012 for c in chain)]
    chain.sort()
    verts, keys, faces, normals = [], {}, [], []

    def vert(p):
        k = tuple(round(c, 4) for c in p)
        if k not in keys:
            keys[k] = len(verts)
            verts.append(Vector(p))
        return keys[k]

    for axis in (0, 1):                     # the axis the height depends on
        a, o = (ax, ay) if axis == 0 else (ay, ax)
        out = tx if axis == 1 else ty       # where the barrel runs into the wall
        s = sets[axis]
        near = [min(range(len(chain)), key=lambda i: abs(chain[i] - t)) for t in s]
        for sa in (1, -1):
            for so in (1, -1):
                def point(t, u):
                    p, z = (sa * t * a, so * u * o), profile(t) * GROIN_RISE + lift
                    return (p[0], p[1], z) if axis == 0 else (p[1], p[0], z)
                for i in range(len(s) - 1):
                    poly = [(vert(point(s[i], out)), s[i])]
                    poly += [(vert(point(c, c)), c) for c in chain[near[i]:near[i + 1] + 1]]
                    end = (vert(point(s[i + 1], out)), s[i + 1])
                    if end[0] != poly[-1][0]:
                        poly.append(end)
                    for k in range(1, len(poly) - 1):   # fan from the wall end
                        tri = [poly[0], poly[k], poly[k + 1]]
                        p, q, w = (verts[c[0]] for c in tri)
                        if ((q - p).cross(w - p).z > 0) != top:
                            tri.reverse()
                        faces.append([c[0] for c in tri])
                        row = []
                        for _, t in tri:
                            g = sa * slope(min(t, 0.985)) * GROIN_RISE / a
                            v = Vector((-g, 0, 1) if axis == 0 else (0, -g, 1)).normalized()
                            row.append(v if top else -v)
                        normals.append(row)
    return verts, faces, normals


def slab(b, ax, ay):
    """The closed web slab."""
    bv, bf, bn = web(b, ax, ay, False)
    tv, tf, tn = web(b, ax, ay, True)
    verts = bv + tv
    base = len(bv)
    faces = bf + [[i + base for i in f] for f in tf]
    normals = bn + tn
    ex, ey = ax - EMBED, ay - EMBED
    for axis, val in ((0, ex), (0, -ex), (1, ey), (1, -ey)):
        o = 1 - axis
        low = sorted((i for i, p in enumerate(bv) if abs(p[axis] - val) < 1e-4), key=lambda i: bv[i][o])
        high = sorted((i + base for i, p in enumerate(tv) if abs(p[axis] - val) < 1e-4), key=lambda i: verts[i][o])
        turn = (val > 0) == (axis == 0)
        i = j = 0
        while i < len(low) - 1 or j < len(high) - 1:
            if j == len(high) - 1 or (i < len(low) - 1 and verts[low[i + 1]][o] <= verts[high[j + 1]][o]):
                tri = [low[i], low[i + 1], high[j]]
                i += 1
            else:
                tri = [low[i], high[j + 1], high[j]]
                j += 1
            # By the order along the strip, not by the triangle's own normal: a folded one keeps its neighbours' turn.
            faces.append(tri if turn else tri[::-1])
            normals.append(None)
    b.add(verts, faces, VAULT, normals)


DIAGONAL = [(-0.14, 0.10), (-0.14, -0.10), (-0.105, -0.155), (-0.05, -0.24),
            (0.05, -0.24), (0.105, -0.155), (0.14, -0.10), (0.14, 0.10)]
RIDGE = [(-0.10, 0.07), (-0.10, -0.07), (0.0, -0.16), (0.10, -0.07), (0.10, 0.07)]
TIERCERON = [(-0.09, 0.10), (-0.09, -0.07), (0.0, -0.155), (0.09, -0.07), (0.09, 0.10)]
# Across: into the room. The long hidden side runs through the corner of wall and vault.
WALL_RIB = [(-0.07, -0.17), (0.06, -0.17), (0.12, -0.10), (0.12, 0.09)]
BOSS = [(0.08, -0.42), (0.22, -0.34), (0.31, -0.19), (0.31, -0.02), (0.20, 0.06)]
CORBEL = [(0.05, -0.60), (0.15, -0.34), (0.26, -0.13), (0.26, 0.0)]


RIDGE_AT = 0.52      # where the tiercerons meet the ridge ribs, from the boss to the wall


def room_vault(nx, nz, boss=True):
    """The whole vault, its middle at the origin (moved to the slot's corner by finish())."""
    ax, ay = nx * G / 2, nz * G / 2
    b = Build()
    slab(b, ax, ay)
    small = min(ax, ay)
    t_wall = 1 - WALL_T / small             # where the groins come out of the wall
    t_in = 1 - 0.33 / small
    corners = []
    for sx in (1, -1):
        for sy in (1, -1):
            steps = 6
            path = []
            for i in range(steps + 1):
                # Shorter steps where it bends most, at the wall.
                t = 0.02 + (t_in - 0.02) * math.sin(math.pi / 2 * i / steps) ** 0.9
                path.append((sx * t * ax, sy * t * ay, profile(t) * GROIN_RISE))
            rib(b, path, DIAGONAL)
            z = profile(t_wall) * GROIN_RISE
            corners.append((sx * t_wall * ax, sy * t_wall * ay, z - 0.20))
    for axis in (0, 1):                     # wall ribs: along `axis`, on the two walls across it
        a, o = (ax, ay) if axis == 0 else (ay, ax)
        reach = min(t_wall, 1 - WALL_T / a)
        for side in (1, -1):
            for half in (1, -1):
                steps = 4
                path = []
                for i in range(steps + 1):
                    t = reach * math.sin(math.pi / 2 * i / steps) ** 0.9 if i else 0.0
                    path.append((half * t * a, t))
                flip = side * half
                rings = []
                for i, (s, t) in enumerate(path):
                    q0 = o - WALL_T
                    lo, hi = path[max(i - 1, 0)], path[min(i + 1, steps)]
                    if i == 0:
                        tilt = Vector((0, 1))    # mitre with the other half at the ridge
                    else:
                        ds, dz = hi[0] - lo[0], (profile(hi[1]) - profile(lo[1])) * GROIN_RISE
                        l = math.hypot(ds, dz)
                        tilt = Vector((-dz / l, ds / l)) * (1 if ds > 0 else -1)
                    ring = []
                    for q, w in WALL_RIB:
                        c = (s + tilt.x * w, side * (q0 - q), profile(t) * GROIN_RISE + tilt.y * w)
                        ring.append(Vector(c if axis == 0 else (c[1], c[0], c[2])))
                    rings.append(ring)
                sweep(b, rings, TRIM)
    for axis in (0, 1):                     # tiercerons: from the corbels to the middle of each ridge
        a, o = (ax, ay) if axis == 0 else (ay, ax)
        for sa in (1, -1):
            for so in (1, -1):
                steps = 4
                path = []
                for i in range(steps + 1):
                    t = t_wall * math.sin(math.pi / 2 * i / steps) ** 0.9 if i else 0.0
                    u = RIDGE_AT + (t_wall - RIDGE_AT) * t / t_wall
                    p = (sa * t * a, so * u * o)
                    path.append((*(p if axis == 0 else p[::-1]), profile(t) * GROIN_RISE))
                rib(b, path, TIERCERON)
    for axis in (0, 1):                     # ridge ribs
        a = (ax, ay)[axis]
        for s in (1, -1):
            ends = [s * 0.05, s * (a - WALL_T + 0.05)]
            rib(b, [(e, 0, GROIN_RISE) if axis == 0 else (0, e, GROIN_RISE) for e in ends], RIDGE)
    if boss:
        lathe(b, (0, 0, GROIN_RISE), BOSS, 10)
    for c in corners:
        lathe(b, c, CORBEL, 8, turn=math.pi / 8)
    return b


# ---------------------------------------------------------------- curbs round a balcony opening

def curb(b, ax, ay, a, d):
    """Curb and shaft lining inside a cell's edge: a = its start (from the room's middle), d = edge direction,
    inward = left of d. Closed. Reaches from under the vault up to the floor above."""
    a, d = Vector(a), Vector(d)
    inw = Vector((-d.y, d.x))
    cuts = {0.0, G}
    for k in range(1, 3):
        cuts.add(k * G / 3)
    # Where the edge crosses a groin the vault has a crease.
    for sx in (1, -1):
        den = d.x / ax - sx * d.y / ay
        if abs(den) > 1e-9:
            s = -(a.x / ax - sx * a.y / ay) / den
            if 0.03 < s < G - 0.03:
                cuts.add(s)
    top = LEVEL_H - WALL_H - 0.01
    rings = []
    for s in sorted(cuts):
        p = a + d * s
        h = height(ax, ay, p.x, p.y)
        rings.append([Vector((*(p + inw * q), z)) for q, z in (
            (-0.02, h - 0.27), (0.09, h - 0.27), (0.15, h - 0.21), (0.15, h + 0.10), (0.05, h + 0.17), (0.05, top),
            (-0.02, top))])
    sweep(b, rings, TRIM)


# ---------------------------------------------------------------- wall heads and corridors

def bevel_block(b, x0, x1, y0, y1, z0, z1, front, slot, keep=(), width=0.03):
    """Kit ashlar: a box, the edges of its face at y = front bevelled, but for those on x in keep."""
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                  (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]]
    for f in ([0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [0, 4, 7, 3], [1, 2, 6, 5]):
        bm.faces.new([v[i] for i in f])
    es = []
    for e in bm.edges:
        p, q = (w.co for w in e.verts)
        if abs(p.y - front) > 1e-7 or abs(q.y - front) > 1e-7:
            continue
        if any(abs(p.x - k) < 1e-7 and abs(q.x - k) < 1e-7 for k in keep):
            continue
        es.append(e)
    bmesh.ops.bevel(bm, geom=es, offset=width, offset_type="OFFSET", segments=2, profile=0.5, affect="EDGES",
                    clamp_overlap=True)
    b.add_bm(bm, slot, 50.0)


def box(b, x0, x1, y0, y1, z0, z1, slot):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    b.add(v, orient(v, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [0, 4, 7, 3], [1, 2, 6, 5]]), slot)


def head():
    """The wall from the spring line to over the vault: the kit wall's courses go on (0.52 m, joints 0.03 m)."""
    b = Build()
    j, c = 0.015, 0.52
    box(b, 0, G, 0, 0.47, 0, HEAD_H, VAULT)
    for k in range(4):
        z0, z1 = k * c + (2 * j if k == 0 else j), (k + 1) * c - j
        if k % 2 == 0:
            spans = [(j, G / 2 - j), (G / 2 + j, G - j)]
        else:
            spans = [(0.0, G / 4 - j), (G / 4 + j, 3 * G / 4 - j), (3 * G / 4 + j, G)]
        for x0, x1 in spans:
            bevel_block(b, x0, x1, 0.40, WALL_T, z0, z1, WALL_T, VAULT, (0.0, G))
    return b


def corridor_end():
    """The masonry over a doorway as the corridor sees it: a thin panel on the outer face of two heads."""
    b = Build()
    j, c = 0.015, 0.52
    box(b, WALL_T - 0.1, 2 * G - WALL_T + 0.1, -0.02, 0.05, 0.0, 2.0, VAULT)
    for k in range(4):
        z0, z1 = k * c + (2 * j if k == 0 else j), min((k + 1) * c - j, 1.98)
        n = 3 if k % 2 == 0 else 4
        w = (2 * G - 2 * WALL_T + 0.1) / 3
        x = G - w * n / 2
        for i in range(n):
            x0, x1 = max(x + i * w + j, WALL_T - 0.09), min(x + (i + 1) * w - j, 2 * G - WALL_T + 0.09)
            half = min(abs(x0 - G), abs(x1 - G)) if (x0 - G) * (x1 - G) > 0 else 0.0
            if arch(half, G - WALL_T, BARREL_RISE) < z0 or half > G - WALL_T:
                continue                    # wholly over the barrel
            bevel_block(b, x0, x1, -0.055, 0.0, z0, z1, -0.055, VAULT, (), 0.025)
    return b


def corridor(rise):
    """One cell of the corridor's pointed barrel, x along it, climbing `rise` over the cell (sheared, as the builder does)."""
    b = Build()
    half = G - WALL_T
    r = (half * half + BARREL_RISE ** 2) / (2 * half)
    span = math.atan2(BARREL_RISE, r - half)    # each side is an arc of this angle about (half - r, 0)
    count = 8                                   # strips a side

    def at(phi, rad):
        return (rad * math.cos(phi) + half - r, rad * math.sin(phi))
    phi = [span * k / count for k in range(count + 1)]
    under = [(-q, z) for q, z in (at(p, r) for p in phi)] + [at(p, r) for p in phi[-2::-1]]
    phi = phi + phi[-2::-1]
    n = len(under)
    # The back, coarser; its feet go down into the wall tops, so no line of light at the spring.
    back = [(half + 0.2, -0.05)] + [at(span * k / 4, r + SLAB) for k in range(1, 4)] + [(0.0, BARREL_RISE + 0.2)]
    back = back + [(-q, z) for q, z in back[-2::-1]]
    ring = under + back                         # one closed outline
    sh = lambda x: rise * x / G
    verts = [(x, G + q, z + sh(x)) for x in (0.0, G) for q, z in ring]
    m = len(ring)
    faces, normals = [], []
    for i in range(m):
        k = (i + 1) % m
        f = [i, k, m + k, m + i]
        p = [Vector(verts[c]) for c in f]
        nor = (p[1] - p[0]).cross(p[3] - p[0])
        inner = i < n - 1
        mid = (p[0] + p[1]) / 2
        want = Vector((0, G - mid.y, 0.3 - mid.z)) if inner else Vector((0, mid.y - G, mid.z + 0.1 if i != n - 1 and i != m - 1 else -9))
        if nor.dot(want) < 0:
            f.reverse()
        faces.append(f)
        if inner:
            row = []
            for c in f:
                c %= m
                s = -1 if under[c][0] < 0 or (under[c][0] == 0 and i < n // 2) else 1
                v = Vector((0, -s * math.cos(phi[c]), -math.sin(phi[c])))
                v.x = -v.z * rise / G           # sheared surface: x' = x, z' = z + kx
                row.append(v.normalized())
            normals.append(row)
        else:
            normals.append(None)
    # End faces: a strip between the two outlines, zipped by angle round the arch.
    ang = lambda p: math.atan2(p[1] + 1.0, p[0])
    for base, sign in ((0, -1), (m, 1)):
        i, j = 0, 0
        inner = list(range(n))
        outer = list(range(m - 1, n - 1, -1))
        while i < n - 1 or j < len(outer) - 1:
            if j == len(outer) - 1 or (i < n - 1 and ang(ring[inner[i + 1]]) >= ang(ring[outer[j + 1]])):
                tri = [inner[i], inner[i + 1], outer[j]]
                i += 1
            else:
                tri = [inner[i], outer[j + 1], outer[j]]
                j += 1
            tri = [c + base for c in tri]
            faces.append(tri if sign > 0 else tri[::-1])
            normals.append(None)
    b.add(verts, faces, VAULT, normals)
    # Half a transverse rib at each end: neighbours make a whole one.
    steps = 9
    pts = [(-q, z, p) for q, z, p in ((*at(span * k / steps, r), span * k / steps) for k in range(steps + 1))]
    pts += [(-q, z, math.pi - p) for q, z, p in pts[-2::-1]]
    for x0, s in ((0.0, 1), (G, -1)):
        rings = []
        for i, (q, z, p) in enumerate(pts):
            out = Vector((0, -math.cos(p), math.sin(p))) if i != steps else Vector((0, 0, 1 / math.sin(span)))
            row = []
            for along, down in ((0.0, 0.10), (0.0, -0.17), (0.055, -0.17), (0.12, -0.09), (0.12, 0.10)):
                x = x0 + s * along
                row.append(Vector((x, G + q, z + sh(x))) + out * down)
            rings.append(row)
        # Small corbels: the ends taper into the wall below the spring line.
        for ring in (rings[0], rings[-1]):
            into = Vector((0, 1 if ring[1].y < G else -1, 0))
            foot = []
            for v in ring:
                reach = (v.y - G) * -into.y - half     # > 0 inside the wall
                foot.append(Vector((x0 + (v.x - x0) * 0.6, v.y - into.y * max(0.0, -reach - 0.02), v.z - 0.34)))
            if ring is rings[0]:
                first = foot
            else:
                last = foot
        rings = [first] + rings + [last]
        sweep(b, rings, TRIM)
    return b


# ---------------------------------------------------------------- to Blender, to GLB

def materials():
    img = bpy.data.images.load(TEX)
    out = []
    for name, rough in SLOTS:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = 0.0
        m.use_backface_culling = True
        out.append(m)
    return out


def to_bmesh(b, move=(0, 0, 0)):
    """With the corner normals in a loop layer that survives cutting."""
    bm = bmesh.new()
    lay = bm.loops.layers.float_vector.new("nrm")
    vs = [bm.verts.new(Vector(p) + Vector(move)) for p in b.v]
    for f, m, n in zip(b.f, b.m, b.n):
        face = bm.faces.new([vs[i] for i in f])
        face.material_index = m
        for l, k in zip(face.loops, n):
            l[lay] = k
    return bm


def finish(bm, name, mats, keep=None):
    """A mesh object from bm (or its faces in keep): box UVs in metres, corner normals."""
    bm.normal_update()
    lay = bm.loops.layers.float_vector["nrm"]
    verts, index, faces, slots, nor, uvs = [], {}, [], [], [], []
    for f in (bm.faces if keep is None else keep):
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]) + (0.15 if i == 2 else 0.0))
        row = []
        for l in f.loops:
            if l.vert not in index:
                index[l.vert] = len(verts)
                verts.append(l.vert.co.copy())
            row.append(index[l.vert])
            nor.append(Vector(l[lay]).normalized())
            p = l.vert.co
            uvs.append(((p.y if ax == 0 else p.x) / TILE, (p.y if ax == 2 else p.z) / TILE))
        faces.append(row)
        slots.append(f.material_index)
    used = sorted(set(slots))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for s in used:
        me.materials.append(mats[s])
    me.polygons.foreach_set("material_index", [used.index(s) for s in slots])
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate(uvs):
        uv.data[i].uv = c
    me.normals_split_custom_set(nor)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def tri_count(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def export(objects, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_image_format="JPEG", export_animations=False)
    glb_jpeg.strip(path)
    return os.path.getsize(path)


def bounds(objects):
    ps = [v.co for o in objects for v in o.data.vertices]
    return [[round(min(p[i] for p in ps), 3) for i in range(3)], [round(max(p[i] for p in ps), 3) for i in range(3)]]


def boss_parts(bm, nx, nz):
    """The boss, cut along the cell lines, each piece closed: it hangs lower than the curb of an opening beside it.
    Adds them to bm. Returns {(x, z): faces}."""
    middle = Vector((nx * G / 2, -nz * G / 2, 0))
    out = {}
    lay = bm.loops.layers.float_vector["nrm"]
    for x in {math.floor(nx / 2 - 0.1), math.floor(nx / 2 + 0.1)}:
        for z in {math.floor(nz / 2 - 0.1), math.floor(nz / 2 + 0.1)}:
            b = Build()
            lathe(b, (0, 0, GROIN_RISE), BOSS, 10)
            part = to_bmesh(b, middle)
            nrm = part.loops.layers.float_vector["nrm"]
            for axis, n, k, sgn in ((0, nx, x, 1), (1, nz, z, -1)):
                if n % 2:
                    continue
                co, no = Vector((0, 0, 0)), Vector((0, 0, 0))
                co[axis] = middle[axis]
                no[axis] = sgn * (1 if k < n / 2 else -1)       # away from the cell
                cut = bmesh.ops.bisect_plane(part, geom=list(part.verts) + list(part.edges) + list(part.faces), dist=1e-4,
                                             plane_co=co, plane_no=no, clear_outer=True)["geom_cut"]
                for f in bmesh.ops.edgeloop_fill(part, edges=[e for e in cut if isinstance(e, bmesh.types.BMEdge)])["faces"]:
                    f.normal_update()
                    if f.normal.dot(no) < 0:
                        f.normal_flip()
                    f.material_index = TRIM
                    for l in f.loops:
                        l[nrm] = no
            vs = {v: bm.verts.new(v.co) for v in part.verts}
            out[(x, z)] = []
            for f in part.faces:
                g = bm.faces.new([vs[v] for v in f.verts])
                g.material_index = f.material_index
                for l, k in zip(g.loops, f.loops):
                    l[lay] = k[nrm]
                out[(x, z)].append(g)
            part.free()
    return out


def open_parts(nx, nz, mats):
    """The same vault cut along the cell lines ("ring", "cell_x_z") and a curb for every side an opening may have."""
    ax, ay = nx * G / 2, nz * G / 2
    bm = to_bmesh(room_vault(nx, nz, False), (ax, -ay, 0))
    for axis, n, sgn in ((0, nx, 1), (1, nz, -1)):
        for k in range(1, n):
            co, no = Vector((0, 0, 0)), Vector((0, 0, 0))
            co[axis], no[axis] = sgn * k * G, 1
            bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-4,
                                   plane_co=co, plane_no=no)
    parts = {}
    for f in bm.faces:
        if f.calc_area() < 1e-9:
            continue
        c = f.calc_center_median()
        x, z = int(c.x // G), int(-c.y // G)
        inner = 0 < x < nx - 1 and 0 < z < nz - 1
        parts.setdefault("cell_%d_%d" % (x, z) if inner else "ring", []).append(f)
    for at, faces in boss_parts(bm, nx, nz).items():
        parts["cell_%d_%d" % at] += faces
    out = [finish(bm, k, mats, parts[k]) for k in sorted(parts)]
    bm.free()
    # Generator.DIRS: 0 +X, 1 +Z, 2 -X, 3 -Z.
    for x in range(1, nx - 1):
        for z in range(1, nz - 1):
            x0, x1, y1, y0 = x * G - ax, (x + 1) * G - ax, ay - z * G, ay - (z + 1) * G
            for d, (a, along) in enumerate((((x1, y0), (0, 1)), ((x0, y0), (1, 0)), ((x0, y1), (0, -1)), ((x1, y1), (-1, 0)))):
                c = Build()
                curb(c, ax, ay, a, along)
                cb = to_bmesh(c, (ax, -ay, 0))
                out.append(finish(cb, "curb_%d_%d_%d" % (x, z, d), mats))
                cb.free()
    return out


def clear():
    for o in list(bpy.data.objects):
        me = o.data
        bpy.data.objects.remove(o)
        if isinstance(me, bpy.types.Mesh):
            bpy.data.meshes.remove(me)


def simple_pieces():
    return {"cs_vault_head_2p3": head, "cs_vault_corridor_end": corridor_end, "cs_vault_corridor_2p3": lambda: corridor(0.0)}


def main():
    clear()
    os.makedirs(OUT, exist_ok=True)
    mats = materials()
    path = os.path.join(HERE, "report.json")
    report = {}
    if os.path.exists(path):
        with open(path) as f:
            report = {k: v for k, v in json.load(f).items() if "open" in sys.argv or not k.startswith("cs_room_vault")}
    if "all" in sys.argv:
        for name, make in simple_pieces().items():
            bm = to_bmesh(make())
            o = finish(bm, name, mats)
            bm.free()
            report[name] = {"tris": tri_count(o), "bounds_blender": bounds([o]), "bytes": export([o], name)}
            clear()
    for nx, nz in ROOMS:
        name = "cs_room_vault_%dx%d" % (nx, nz)
        if "open" not in sys.argv:
            bm = to_bmesh(room_vault(nx, nz), (nx * G / 2, -nz * G / 2, 0))
            o = finish(bm, name, mats)
            bm.free()
            report[name] = {"tris": tri_count(o), "bounds_blender": bounds([o]), "bytes": export([o], name)}
            clear()
        parts = open_parts(nx, nz, mats)
        cut = [p for p in parts if not p.name.startswith("curb")]
        curbs = [p for p in parts if p.name.startswith("curb")]
        report[name + "_open"] = {"tris_all_cells": sum(map(tri_count, cut)), "tris_per_curb_max": max(map(tri_count, curbs)),
                                  "nodes": len(parts), "bytes": export(parts, name + "_open")}
        clear()
    with open(path, "w") as f:
        json.dump(report, f, indent=1)
    for k, v in report.items():
        print("PIECE", k, {a: c for a, c in v.items()})


if __name__ == "__main__" and "--no-build" not in sys.argv:
    main()
