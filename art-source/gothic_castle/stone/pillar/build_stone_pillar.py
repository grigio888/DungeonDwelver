"""Rough-hewn stone pillars, one per height castle_generator.gd can ask for: <name> cracked, <name>_v2 not.

    flatpak run org.blender.Blender -b --factory-startup --python <this file> [-- NAME ...]

NAME, e.g. cs_pillar_round_6p68_v2, builds only those. Heights are read from the generator's rules and castle.tres
at build time: re-run after changing room_cells, the radius limits or the vault, and update castle_stone_kit.gd.
Writes assets/models/castle_kit/stone/<name>.glb, and here <name>.blend, <name>_ao.png and pillars.json.
Sizes, joints, materials, masks, UVs and AO setup are those of rebuild/doorway_pillar/build_worn.py, whose
functions are reused (nothing it writes is touched).

Each drum is a separate block cut by planes: uneven sides, long tapered dressing cuts that run out along the
ridges, a hand-cut arris, knocked corners, chisel bites. Every facet is planar and flat shaded: no noise anywhere.
Drum joints are at multiples of 1.04 m: castle_stone.gdshader gives each such band its own tone, so no drum may cross
6.24 m. Pillars under 7 m have a shorter last drum, those over it a taller bell.
Drum corners stand up to 18 mm outside the clean round shaft and the flats inside it, so the shaft looks as thick.
"""

import json
import math
import os
import random
import re
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import intersect_point_line

ROOT = "/var/home/ps5/Desktop/testing"
HERE = os.path.join(ROOT, "art-source/gothic_castle/stone/pillar")
OUT = os.path.join(ROOT, "assets/models/castle_kit/stone")
WORN_PY = os.path.join(ROOT, "art-source/gothic_castle/rebuild/doorway_pillar/build_worn.py")
SEED, SEED_V2 = 1207, 2311
BUDGET = 3000

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "art-source/gothic_castle/rebuild/vault"))
import glb_jpeg  # noqa: E402

source = open(WORN_PY).read()
assert source.rstrip().endswith("\nmain()")
W = {"__name__": "worn", "__file__": WORN_PY}
exec(compile(source.rstrip()[:-len("main()")], WORN_PY, "exec"), W)
B, Stone, clamp, seeded_noise, damp = W["B"], W["Stone"], W["clamp"], W["seeded_noise"], W["damp"]
HW, JH, G = W["HW"], W["JH"], W["G"]
FACE, CHAMFER, JOINT, MORTAR, CHIP, CRACK, HIDDEN = (W[k] for k in ("FACE", "CHAMFER", "JOINT", "MORTAR", "CHIP", "CRACK", "HIDDEN"))
KNOCK, BITE, STOP, CAP, RIM = 20, 21, 22, 23, 24        # broken corner, chisel bite, its end wall, bed joint, moulding's rim
MASK = {**W["MASK"], KNOCK: (0.7, 0.05), BITE: (0.45, 0.05), STOP: (0.7, 0.35), CAP: (0.0, 0.9), RIM: (0.5, 0.0)}
WALL, TRIM = W["WALL"], W["TRIM"]
CAP_AO = 0.3                                           # bed faces share one dark patch of the AO image

rng = W["rng"] = random.Random(SEED)
U = rng.uniform


def reseed(seed):
    rng.seed(seed)                                     # the same object everywhere, U included


# ---------------------------------------------------------------- heights

def pillar_lines(side):
    """castle_generator.gd pillar_lines()."""
    gaps = math.ceil((side - 4) / PILLAR_SPACING)
    return [2 + math.floor((side - 4) * i / max(gaps, 1) + 0.5) for i in range(gaps + 1)]


gen = open(os.path.join(ROOT, "scripts/dungeon/castle/castle_generator.gd")).read()
PILLAR_SPACING = int(re.search(r"^const PILLAR_SPACING_CELLS := (\d+)", gen, re.M).group(1))
CENTRE_CLEAR = float(re.search(r"distance_to\(p_room\[\"center\"\]\) < ([\d.]+)", gen).group(1))
CELL, RISE, REACH = B["G"], B["C"]["GROIN_RISE"], B["ABACUS"]
SHARE = 0.02                                           # heights this close get one piece


def vault(nx, nz, x, z):
    """castle_builder.gd _vault() over the floor; x, z in cells from the room's corner."""
    return HW + max(B["profile"](x / (nx / 2) - 1), B["profile"](z / (nz / 2) - 1)) * RISE


def pillars():
    """{name: {"heights", "height" (lowest of them), "top", "places": [(nx, nz, x, z)]}}"""
    found = {}
    lo, hi = B["ROOM_CELLS"]
    for nx in range(lo, hi + 1):
        for nz in range(lo, hi + 1):
            if not B["TYPE"]["chamber_radius_min_m"] <= math.sqrt(nx * nz / math.pi) * CELL <= B["TYPE"]["chamber_radius_max_m"]:
                continue
            for x in pillar_lines(nx):
                for z in pillar_lines(nz):
                    if math.hypot(x - nx / 2, z - nz / 2) * CELL >= CENTRE_CLEAR:
                        found.setdefault(round(vault(nx, nz, x, z), 4), []).append((nx, nz, x, z))
    out, last = {}, None
    for h in sorted(found):
        if last and h - last["height"] <= SHARE:
            last["heights"].append(h)
            last["places"] += found[h]
        else:
            last = {"heights": [h], "height": h, "places": found[h]}
            out["cs_pillar_round_" + f"{h:.2f}".replace(".", "p")] = last
    for p in out.values():
        reach = [(i / 8 * REACH / CELL, j / 8 * REACH / CELL) for i in range(-8, 9) for j in range(-8, 9)]
        p["top"] = round(max(vault(nx, nz, x + a, z + b) for nx, nz, x, z in p["places"] for a, b in reach) + 0.018, 4)      # over the vault's inside, under its outside
    return out


def radial(a, pitch=0.0):
    return Vector((math.cos(a) * math.cos(pitch), math.sin(a) * math.cos(pitch), math.sin(pitch)))


# ---------------------------------------------------------------- cutting

def block(z0, z1, material, name, low=CAP, high=CAP, half=0.7):
    s = Stone(material, False, name)
    v = [s.bm.verts.new((x * half, y * half, z)) for z in (z0, z1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for q, cls in (((0, 3, 2, 1), low), ((4, 5, 6, 7), high), ((0, 1, 5, 4), FACE), ((1, 2, 6, 5), FACE),
                   ((2, 3, 7, 6), FACE), ((3, 0, 4, 7), FACE)):
        s.bm.faces.new([v[i] for i in q])[s.cls] = cls
    s.bm.normal_update()
    return s


def cut(s, point, normal, cls):
    """Saw off everything beyond a plane; the block stays closed and convex."""
    bm = s.bm
    made = bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-5,
                                  plane_co=point, plane_no=normal, clear_outer=True)["geom_cut"]
    edges = [e for e in made if isinstance(e, bmesh.types.BMEdge) and len(e.link_faces) == 1]
    if len(edges) < 3:
        return
    for f in bmesh.ops.contextual_create(bm, geom=edges)["faces"]:
        f[s.cls] = cls
        f.normal_update()
        if f.normal.dot(normal) < 0:
            f.normal_flip()


def tidy(s, dist):
    """Weld the slivers left where three cuts nearly meet."""
    bmesh.ops.dissolve_degenerate(s.bm, dist=dist, edges=list(s.bm.edges))
    s.bm.normal_update()


def sound(s, shortest):
    return all(len(e.link_faces) == 2 for e in s.bm.edges) and all(len(v.link_edges) > 2 for v in s.bm.verts) \
        and min(e.calc_length() for e in s.bm.edges) > shortest


def fit(s, r):
    widest = max(math.hypot(v.co.x, v.co.y) for v in s.bm.verts)
    for v in s.bm.verts:
        v.co.x *= r / widest
        v.co.y *= r / widest
    s.bm.normal_update()


def full_height(s):
    """Dressed faces with a chippable arris at both beds."""
    strips = arris_strips(s, 0.12)
    return [f for f in s.bm.faces if f[s.cls] == FACE and sum(any(f in e.link_faces for e in t[1:]) for t in strips) == 2]


def drum(z0, z1, n, r, name, tapers, knocks, whole=None):
    """whole: azimuth of a side left in one piece from bed to bed, for a crack."""
    for _ in range(1500):
        s = block(z0, z1, WALL, name)
        phase, mid = U(0, math.tau) if whole is None else whole, (z0 + z1) / 2
        flat = r * math.cos(math.pi / n)
        azimuth = [phase + math.tau * (k + U(-0.24, 0.24)) / n for k in range(n)]
        tall = z1 - z0
        if whole is not None:
            azimuth[0] = whole
        for a in azimuth:                              # most sides were worked from both beds and never quite meet
            at = Vector((0, 0, mid + tall * U(-0.24, 0.24)))
            both = rng.random() < 0.7 and a != whole
            for up in ((-1, 1) if both else (rng.choice((-1, 1)),)):
                b, pitch = a + (up * U(0.03, 0.17) * rng.choice((-1, 1)) if both else 0), up * math.radians(U(0.5, 1.9))
                cut(s, radial(b) * (flat - U(0, 0.006)) + at, radial(b, pitch), FACE)
        # dressing cuts: deep at one bed, run out along the ridge
        for i, k in enumerate(rng.sample(range(n), tapers)):
            a = (azimuth[k] + (azimuth[k + 1] if k + 1 < n else azimuth[0] + math.tau)) / 2 + U(-0.06, 0.06)
            up = 1 if i % 2 else -1
            deep, run = U(0.018, 0.028), tall * U(0.3, 0.6)
            end = z1 if up > 0 else z0
            cut(s, radial(a) * (r - deep) + Vector((0, 0, end)), radial(a, up * math.atan2(deep, run)), FACE)
        for up, end in ((-1, z0), (1, z1)):
            for a in azimuth:
                cut(s, radial(a) * (flat - U(0.018, 0.032)) + Vector((0, 0, end)),
                    radial(a, up * math.radians(U(36, 52))), CHAMFER)
        for i in range(knocks):
            up, end = ((1, z1), (-1, z0))[i % 2]
            cut(s, (q := radial(U(0, math.tau))) * (r - U(0.04, 0.058)) + Vector((0, 0, end)),
                radial(math.atan2(q.y, q.x), up * math.radians(U(24, 40))), KNOCK)
        tidy(s, 0.008)
        fit(s, r)
        if sound(s, 0.006) and (whole is None or any(f.normal.dot(radial(whole)) > 0.99 for f in full_height(s))):
            return s
        s.bm.free()
    raise RuntimeError(name + ": no clean cut found")


def ring_stone(profile, n, material, name):
    """Moulding cut as flat facets round uneven corners. profile: [(r, z, class of the band above)]."""
    s = Stone(material, False, name)
    phase = U(0, math.tau)
    corner = [phase + math.tau * (k + U(-0.13, 0.13)) / n for k in range(n)]
    rings = [[s.bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for a in corner] for r, z, _ in profile]
    for i in range(len(rings) - 1):
        for k in range(n):
            j = (k + 1) % n
            s.bm.faces.new([rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]])[s.cls] = profile[i][2]
    s.bm.faces.new(rings[0][::-1])[s.cls] = HIDDEN
    s.bm.faces.new(rings[-1])[s.cls] = HIDDEN
    s.bm.normal_update()
    return s


# ---------------------------------------------------------------- chisel work

def room_in(face, p, clear):
    """p lies on the face with `clear` metres to its whole outline."""
    n = face.normal
    ax = max(range(3), key=lambda i: abs(n[i]))
    i, j = [k for k in range(3) if k != ax]
    inside, vs = False, [v.co for v in face.verts]
    for a, b in zip(vs, vs[1:] + vs[:1]):
        near, t = intersect_point_line(p, a, b)
        near = a if t < 0 else b if t > 1 else near
        if (near - p).length < clear:
            return False
        if (a[j] > p[j]) != (b[j] > p[j]) and p[i] < (b[i] - a[i]) * (p[j] - a[j]) / (b[j] - a[j]) + a[i]:
            inside = not inside
    return inside


def bite(s, edge, length, widths, at=None, flip=None):
    """One chisel stroke across a ridge: a long flat floor stopping at a short wall. Returns the floor's two far points."""
    bm = s.bm
    fa, fb = edge.link_faces
    a, b = edge.verts
    if rng.random() < 0.5 if flip is None else flip:
        a, b = b, a
    span = edge.calc_length()
    if span < length + 0.05:
        return None
    along = (b.co - a.co) / span
    t0 = U(0.025, span - length - 0.025) if at is None else at * span - length / 2
    p0, p2 = a.co + along * t0, a.co + along * (t0 + length)
    turn = p2 - along * length * U(0.14, 0.26)
    qs = []
    for f, w in zip((fa, fb), widths):
        q = turn + W["into"](f, edge) * w + along * length * U(-0.10, 0.06)
        if not room_in(f, q, 0.012):
            return None
        qs.append(q)
    vp0, vp2, qa, qb = (bm.verts.new(p) for p in (p0, p2, *qs))
    for f, q in ((fa, qa), (fb, qb)):
        vs = list(f.verts)
        i = vs.index(a)
        new = vs[:i + 1] + [vp0, q, vp2] + vs[i + 1:] if vs[(i + 1) % len(vs)] is b else vs[:i] + [vp2, q, vp0] + vs[i:]
        kept = bm.faces.new(new)
        kept[s.cls] = f[s.cls]
        bm.faces.remove(f)
    bm.edges.remove(edge)
    outward = (s_mid(vp0, vp2) - s_mid(qa, qb)).normalized()
    for tri, cls in (((vp0, qa, qb), BITE), ((vp2, qa, qb), STOP)):
        f = bm.faces.new(tri)
        f[s.cls] = cls
        f.normal_update()
        if f.normal.dot(outward) < 0:
            f.normal_flip()
    bm.normal_update()
    return qa, qb


def s_mid(a, b):
    return (a.co + b.co) / 2


def ridges(s, usable):
    """Edges between two dressed faces, standing up."""
    return [e for e in s.bm.edges if all(f[s.cls] in (FACE, RIM) for f in e.link_faces) and usable(e)
            and e.calc_face_angle(0) > math.radians(14) and e.is_convex]


def strokes(s, count, length, width, usable=lambda e: True):
    done = tries = 0
    while done < count and tries < 300:
        tries += 1
        options = ridges(s, usable)
        if not options:
            break
        done += bite(s, rng.choice(options), U(*length), (U(*width), U(*width))) is not None
    return done


def arris_strips(s, shortest):
    """Arris faces a chip can be knocked out of, as build_worn's chip() wants them."""
    out = []
    for f in s.bm.faces:
        if f[s.cls] != CHAMFER or len(f.verts) != 4:
            continue
        e = list(f.edges)
        pair = max(((e[0], e[2]), (e[1], e[3])), key=lambda p: p[0].calc_length() + p[1].calc_length())
        if min(x.calc_length() for x in pair) >= shortest and all(g[s.cls] in (FACE, CAP, HIDDEN) for x in pair for g in x.link_faces if g is not f):
            out.append((f, *pair))
    return out


def chips(s, count, shortest=0.12):
    for _ in range(count):
        strips = arris_strips(s, shortest)
        if strips:
            W["chip"](s, rng.choice(strips))


def level(s, z):
    """A row of points so the damp mask can follow its curve; the surface does not change."""
    bmesh.ops.bisect_plane(s.bm, geom=list(s.bm.verts) + list(s.bm.edges) + list(s.bm.faces), dist=1e-4,
                           plane_co=(0, 0, z), plane_no=(0, 0, 1))
    s.bm.normal_update()


# ---------------------------------------------------------------- the pillar

def flat_stone(s, width, keep):
    """Chamfer of a dressed trim stone: narrow and single, so the edge stays hard."""
    edges = [e for e in s.bm.edges if keep(e)]
    for f in bmesh.ops.bevel(s.bm, geom=edges, offset=width, offset_type="OFFSET", segments=1, profile=0.5,
                             affect="EDGES", clamp_overlap=True)["faces"]:
        f[s.cls] = CHAMFER
    s.bm.normal_update()


def crack_between(s, face_of, count, wander):
    """Crack down one face, from a chip on its upper arris to one on its lower arris (or to its foot)."""
    face = face_of()
    mine = [t for t in arris_strips(s, 0.12) if any(face in e.link_faces for e in t[1:])]
    mine.sort(key=lambda t: t[0].calc_center_median().z)
    ends = []
    for t, where in zip(mine, (0.42, 0.58)):
        ends.append(W["chip"](s, t, where, 0.045)[face])
    if len(ends) == 1:
        foot = min(face.edges, key=lambda e: e.calc_length() and (e.verts[0].co.z + e.verts[1].co.z))
        ends.append(W["split_edge"](foot, foot.verts[0], [foot.calc_length() * 0.45])[0])
    W["crack"](s, face, ends[0], ends[1], count, wander)


CAPITAL = 6.9951 - 0.34 - 12 * HW / 10                 # necking to abacus, as on the approved 7.00 m pillar


def stone_pillar(height, top, cracked):
    r, shaft_r, abacus = B["C"]["PILLAR_R"], B["SHAFT_R"], B["ABACUS"]
    course = HW / 10
    under = height - 0.34
    neck = min(12 * course, under - CAPITAL)           # never over 6.24 m, see the top
    tall = (under - neck) / CAPITAL

    # plinth: the same octagon, sides dressed a little out of true
    for _ in range(100):
        plinth = block(-0.04, 0.28, TRIM, "plinth", HIDDEN, FACE)
        for k in range(8):
            a = k * math.pi / 4 + U(-0.03, 0.03)
            cut(plinth, radial(a) * (r * math.cos(math.pi / 8) - U(0, 0.006)) + Vector((0, 0, 0.0)),
                radial(a, math.radians(U(0.0, 2.2))), FACE)
        fit(plinth, r)
        if sound(plinth, 0.05):
            break
    flat_stone(plinth, 0.02, lambda e: min(v.co.z for v in e.verts) > 0.2)
    if cracked:
        crack_between(plinth, lambda: max((f for f in plinth.bm.faces if f[plinth.cls] == FACE and abs(f.normal.z) < 0.5),
                                          key=lambda f: f.normal.y), 2, 0.02)
    chips(plinth, 3)
    strokes(plinth, 5, (0.10, 0.17), (0.03, 0.055), lambda e: max(v.co.z for v in e.verts) < 0.279)

    # abacus: square, running into the vault
    cap = block(under, top, TRIM, "abacus", FACE, HIDDEN, abacus)
    flat_stone(cap, 0.022, lambda e: min(v.co.z for v in e.verts) < top - 1e-6)
    chips(cap, 5)

    # mouldings: the clean pillar's outline in flat cuts
    base = ring_stone([(0.375, 0.27, JOINT), (0.380, 0.300, FACE), (0.412, 0.325, RIM), (0.412, 0.372, FACE), (0.345, 0.440, FACE)], 12, TRIM, "base")
    necking = ring_stone([(0.345, neck - 0.012, FACE), (0.413, neck + 0.022, RIM), (0.413, neck + 0.056, FACE), (0.345, neck + 0.095, FACE)], 12, TRIM, "necking")
    bell = ring_stone([(0.372, neck + 0.04, FACE), (0.385, neck + 0.20 * tall, FACE), (0.412, neck + 0.31 * tall, FACE), (0.44, under - 0.02, JOINT), (0.44, under + 0.01, JOINT)], 12, TRIM, "bell")
    upright = lambda e: abs(e.verts[0].co.z - e.verts[1].co.z) > 0.09
    strokes(bell, 4, (0.05, 0.09), (0.03, 0.05), upright)
    around = lambda e: abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4
    strokes(base, 5, (0.08, 0.13), (0.014, 0.03), around)
    strokes(necking, 3, (0.08, 0.13), (0.014, 0.02), around)

    # shaft: one block per drum, joints where they were
    joints = [2 * k * course for k in range(1, 6)]
    beds = [(0.41, joints[0] - JH)] + [(a + JH, b - JH) for a, b in zip(joints, joints[1:])] + [(joints[-1] + JH, neck + 0.05)]
    drums = []
    for i, ((z0, z1), n, size) in enumerate(zip(beds, (11, 10, 12, 11, 10, 11), (0.398, 0.396, 0.398, 0.394, 0.398, 0.395))):
        d = drum(z0, z1, n, size, f"drum{i}", 3, 2, math.pi / 4 if cracked and i == 1 else None)
        if cracked and i == 1:                         # the sample's cracked drum, 1.04 to 2.08 m
            crack_between(d, lambda: max(full_height(d), key=lambda f: f.normal.dot(radial(math.pi / 4))), 5, 0.036)
        chips(d, 2)
        d.made = strokes(d, 5, (0.13, 0.28), (0.045, 0.08), upright)
        if i == 0:
            level(d, 0.72)
        if i == 1:
            level(d, W["DAMP_H"])
        drums.append(d)

    # mortar core seen in the joints
    core = ring_stone([(0.328, z, MORTAR) for z in (0.42, joints[0] - 0.03, joints[0] + 0.03, W["DAMP_H"], neck + 0.04)], 12, WALL, "core")
    return [plinth, cap, base, necking, bell, core] + drums


# ---------------------------------------------------------------- assemble

def collect(stones):
    """build_worn's collect() for flat facets: same masks, the face's own normal everywhere."""
    out = {"co": [], "tri": [], "mi": [], "cls": [], "no": [], "col": []}
    for s in stones:
        bm = s.bm
        bm.normal_update()
        bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        if bm.calc_volume(signed=True) < 0:
            bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
        bm.normal_update()
        bad = sum(1 for e in bm.edges if len(e.link_faces) != 2)
        thin = sum(1 for f in bm.faces if f.calc_area() < 1e-7)
        if bad or thin:
            raise RuntimeError(f"{s.name}: {bad} open edges, {thin} empty triangles")
        print(f"STONE {s.name} tris {len(bm.faces)}", f"bites {s.made}" if hasattr(s, "made") else "")
        index = {}
        for v in bm.verts:
            index[v] = len(out["co"])
            out["co"].append(v.co.copy())
        for f in bm.faces:
            cls = f[s.cls]
            out["tri"].append([index[v] for v in f.verts])
            out["mi"].append(s.mi)
            out["cls"].append(cls)
            for v in f.verts:
                wr, wg = MASK[cls]
                if v in s.ov and cls in (CHAMFER, CHIP, CRACK):
                    wr, wg = s.ov[v]
                wr *= clamp(0.75 + 0.5 * seeded_noise(v.co, 7.0, 3.0)) if cls != CHIP else 1.0
                wg += max(0.0, seeded_noise(v.co, 2.6, 11.0)) * 0.18
                out["col"].append((clamp(wr), clamp(wg), damp(v.co, False), 1.0))
                out["no"].append(f.normal.copy())
        bm.free()
    return out


def build(NAME, height, top, cracked, seed):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    reseed(seed)
    data = collect(stone_pillar(height, top, cracked))
    tris = len(data["tri"])
    print(f"BUILT {NAME} tris {tris}")
    assert tris <= BUDGET, tris

    obj = W["to_object"](NAME, data)
    me = obj.data
    W["ao_uv"](obj, [c in (HIDDEN, CAP) for c in data["cls"]])
    layer = me.uv_layers["UV_AO"].data
    for p in me.polygons:
        if data["cls"][p.index] == CAP:
            for li in p.loop_indices:
                layer[li].uv = (0.996, 0.9)
    size = W["AO_SIZE"]
    ao = bpy.data.images.new(NAME + "_ao", size, size, alpha=False)
    ao.colorspace_settings.name = "Non-Color"
    albedo = bpy.data.images.load(B["TEXTURE"])
    albedo.name = "castle_masonry_albedo"
    group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    group.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    for slot, roughness in (("castle_wall", 0.92), ("castle_trim", 0.90)):
        me.materials.append(W["material"](slot, roughness, ao, albedo, group))
    me.polygons.foreach_set("material_index", data["mi"])
    me.normals_split_custom_set(data["no"])

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = W["AO_SAMPLES"]
    sc.cycles.seed = SEED
    sc.world = bpy.data.worlds.new("w")
    sc.world.light_settings.distance = 0.5
    near = [W["box"](-2, 2, -2, 2, -0.2, 0.0), W["box"](-2, 2, -2, 2, top - 0.02, top + 0.1)]
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type="AO", margin=6, uv_layer="UV_AO", use_clear=True)
    for o in near:
        bpy.data.objects.remove(o)
    px = np.empty(size * size * 4, dtype=np.float32)
    ao.pixels.foreach_get(px)
    px = px.reshape(size, size, 4)
    px[-8:, -8:, :3] = 0.85
    row = int(0.9 * size)
    px[row - 5:row + 6, -8:, :3] = CAP_AO
    ao.pixels.foreach_set(px.ravel())
    ao.filepath_raw = os.path.join(HERE, NAME + "_ao.png")
    ao.file_format = "PNG"
    ao.save()
    ao.pack()
    path = os.path.join(OUT, NAME + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_image_format="JPEG", export_image_quality=92, export_vertex_color="ACTIVE",
                              export_texcoords=True)
    glb_jpeg.strip(path)                               # or Godot gets no colour texture, see that file
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, NAME + ".blend"))
    print("WROTE", path, os.path.getsize(path))
    return tris


def main():
    os.makedirs(OUT, exist_ok=True)
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    found = pillars()
    with open(os.path.join(HERE, "pillars.json"), "w") as f:
        json.dump(found, f, indent=1)
    for i, (name, p) in enumerate(found.items()):
        print("PILLAR", name, p["heights"], "top", p["top"], "places", len(p["places"]))
        shift = 0 if name.endswith("7p00") else 10 * (i + 1)      # the approved pillar keeps its seed; the rest differ
        for suffix, cracked, seed in (("", True, SEED), ("_v2", False, SEED_V2)):
            if not only or name + suffix in only:
                build(name + suffix, p["height"], p["top"], cracked, seed + shift)


main()
