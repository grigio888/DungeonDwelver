"""Rebuild of cs_wall_2G_doorway and cs_pillar_round for the current castle code (visual only, no colliders).

    flatpak run org.blender.Blender -b --factory-startup --python <this file>

Every dimension comes from scripts/dungeon/castle/castle_builder.gd, castle_generator.gd and
resources/dungeon/castle.tres, read at build time: re-run this after changing them.
Blender axes as KIT.md: +Y is the room side (Godot -Z), +Z up, 1 unit = 1 m.

Doorway: jambs, impost stones and voussoirs are through-stones, so the reveal shows real joints. The opening
is the builder's: _profile() from DOOR_SPRING to DOOR_APEX, voussoir joints on the points of its ARC polyline.
Pillar: one file per height the generator can ask for (it depends on the shorter side of the room only).
"""

import json
import math
import os
import re

import bmesh
import bpy

ROOT = "/var/home/ps5/Desktop/testing"
HERE = os.path.join(ROOT, "art-source/gothic_castle/rebuild/doorway_pillar")
OUT = os.path.join(ROOT, "assets/models/castle_kit/rebuild")
KIT_PY = os.path.join(ROOT, "art-source/gothic_castle/tools/build_castle_kit.py")
TEXTURE = os.path.join(ROOT, "art-source/gothic_castle/textures/castle_masonry_albedo.png")


def constants(path, names, pattern):
    text = open(os.path.join(ROOT, path)).read()
    out = {}
    for name in names:
        found = re.search(pattern % name, text, re.M)
        if not found:
            raise RuntimeError(f"{name} not found in {path}")
        out[name] = found.group(1)
    return out


C = {k: float(v) for k, v in constants(
    "scripts/dungeon/castle/castle_builder.gd",
    ["WALL_T", "WALL_H", "GROIN_RISE", "BARREL_RISE", "VAULT_POINT", "VAULT_STEPS", "DOOR_SPRING", "DOOR_APEX", "ARC"],
    r"^const %s := ([\d.]+)").items()}
C["PILLAR_R"] = float(constants("scripts/dungeon/castle/castle_generator.gd", ["PILLAR_RADIUS_M"],
                                r"^const %s := ([\d.]+)")["PILLAR_RADIUS_M"])
TYPE = {k: float(v) for k, v in constants(
    "resources/dungeon/castle.tres", ["cell_m", "chamber_radius_min_m", "chamber_radius_max_m"], r"^%s = ([\d.]+)").items()}
ROOM_CELLS = tuple(int(v) for v in constants("resources/dungeon/castle.tres", ["room_cells"],
                                             r"^%s = Vector2i\(([^)]*)\)")["room_cells"].split(","))

G, T, HW = TYPE["cell_m"], C["WALL_T"], C["WALL_H"]
SPRING, APEX, ARC = C["DOOR_SPRING"], C["DOOR_APEX"], int(C["ARC"])
W = 2 * G
XC = G
HALF = G - T                 # half of the clear opening

JH = 0.015                   # half a masonry joint, as the kit
RECESS = 0.08                # mortar behind the stone faces, as the kit
RING = 0.30                  # voussoir depth, radial
PROUD = 0.06                 # voussoirs in front of the wall face, as the kit
REAR = 0.10                  # and on the corridor side, where the panel over the door is 0.055 m proud itself
VGAP = 0.02                  # joint between voussoirs
BEV = 0.03


def profile(off):
    """castle_builder.gd _profile()."""
    u = abs(off)
    if u > 0.9999:
        return 0.0
    p = C["VAULT_POINT"]
    cut = p / (1 + p)
    at = (u + p) / (1 + p)
    return math.sqrt((1 - at * at) / (1 - cut * cut))


# ---------------------------------------------------------------- kit helpers (functions only, nothing it writes)

KIT = {"__name__": "castle_kit", "__file__": KIT_PY}
exec(compile(open(KIT_PY).read(), KIT_PY, "exec"), KIT)
assert abs(KIT["G"] - G) < 1e-6 and abs(KIT["T"] - T) < 1e-6 and abs(KIT["HW"] - HW) < 1e-6


def load_texture():
    """The kit's own texture, read as it is (the kit script would paint and save it again)."""
    img = bpy.data.images.load(TEXTURE)
    img.name = "castle_masonry_albedo"
    return img


KIT["make_masonry_texture"] = load_texture


def bevel_where(bm, test, width=BEV, segs=2):
    edges = [e for e in bm.edges if test(e.verts[0].co, e.verts[1].co)]
    if edges:
        bmesh.ops.bevel(bm, geom=edges, offset=width, offset_type="OFFSET", segments=segs, profile=0.5,
                        affect="EDGES", clamp_overlap=True)


def on(axis, value):
    return lambda a, b: abs(a[axis] - value) < 1e-6 and abs(b[axis] - value) < 1e-6


def solid_poly(main, pts, y0, y1, mi, bevel=None, mirror=False):
    """Closed XZ polygon extruded from y0 to y1. bevel works on the unmirrored left half."""
    t = bmesh.new()
    KIT["extrude_poly_y"](t, pts, y0, y1, mi)
    bmesh.ops.recalc_face_normals(t, faces=list(t.faces))
    if bevel:
        bevel(t)
    if mirror:
        for v in t.verts:
            v.co.x = W - v.co.x
        bmesh.ops.reverse_faces(t, faces=list(t.faces))
        t.normal_update()
    KIT["finish_solid"](t, main)


def rect(x0, x1, z0, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


# ---------------------------------------------------------------- doorway

def arch_curve(n=2000):
    """Left half of the opening's arch, spring to apex: [(arc length, x, z)], dense at the spring."""
    p = C["VAULT_POINT"]
    first, last = 0.0, math.acos(p / (1 + p))
    out, length = [], 0.0
    for i in range(n + 1):
        at = math.cos(first + (last - first) * i / n)
        u = at * (1 + p) - p
        if i and u > 0.9999:                       # _profile() is flat here: no step inwards at the spring
            continue
        x, z = XC - u * HALF, SPRING + (profile(u) if i else 0.0) * (APEX - SPRING)
        if out:
            length += math.hypot(x - out[-1][1], z - out[-1][2])
        out.append((length, x, z))
    return out


CURVE = arch_curve()


def at_length(s):
    s = min(max(s, 0.0), CURVE[-1][0])
    lo, hi = 0, len(CURVE) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if CURVE[mid][0] <= s else (lo, mid)
    a, b = CURVE[lo], CURVE[hi]
    t = (s - a[0]) / (b[0] - a[0])
    dx, dz = b[1] - a[1], b[2] - a[2]
    k = math.hypot(dx, dz)
    return a[1] + dx * t, a[2] + dz * t, -dz / k, dx / k     # point, normal away from the opening


def length_at_x(x):
    return min(CURVE, key=lambda c: abs(c[1] - x))[0]


def offset_curve(depth, n=400):
    out = []
    for i in range(n + 1):
        x, z, nx, nz = at_length(CURVE[-1][0] * i / n)
        out.append((x + nx * depth, z + nz * depth))
    return out


def build_doorway():
    main = bmesh.new()
    wall, trim = 0, 1
    x_ring = T - RING                              # outer edge of the ring at the spring
    rows = KIT["course_rows"]()
    spring_row = next(k for k, r in enumerate(rows) if r[0] < SPRING < r[1])
    assert spring_row == len(rows) - 2, "the spring line moved to another course: revise the stones round it"

    def jamb_bevel(bm, x_in, front):
        reveal, face = on(0, x_in), on(1, front)
        edge_x, edge_top = on(0, 0.0), on(2, HW)
        floor = on(2, 0.0)
        bevel_where(bm, lambda a, b: (reveal(a, b) or face(a, b)) and not (edge_x(a, b) or edge_top(a, b) or floor(a, b)))

    def face_bevel(bm):
        face, edge_x, edge_top = on(1, T), on(0, 0.0), on(2, HW)
        bevel_where(bm, lambda a, b: face(a, b) and not (edge_x(a, b) or edge_top(a, b)))

    # last course: a stone each side, cut to the back of the ring
    z0 = rows[-1][0]
    back = offset_curve(RING + VGAP)
    cut = [p for p in back if z0 <= p[1] <= HW]
    pick = [cut[round(i * (len(cut) - 1) / 4)] for i in range(5)]
    pick[0], pick[-1] = (pick[0][0], z0), (pick[-1][0], HW)

    for mirror in (False, True):
        for k, (r0, r1) in enumerate(rows[:-1]):
            left = JH if k % 2 == 0 else 0.0       # the walls' joints: at the cell edge on even courses
            if k < spring_row:
                solid_poly(main, rect(left, T, r0, r1), 0.0, T, wall, lambda bm: jamb_bevel(bm, T, T), mirror)
            else:
                solid_poly(main, rect(left, x_ring - JH, r0, r1), 0.0, T, wall, face_bevel, mirror)
                # impost: carries the ring, as proud as it
                solid_poly(main, rect(x_ring + JH, T, r0, SPRING - VGAP / 2), 0.0, T + PROUD, trim,
                           lambda bm: jamb_bevel(bm, T, T + PROUD), mirror)
        solid_poly(main, [(0.0, z0)] + pick + [(0.0, HW)], 0.0, T, wall, face_bevel, mirror)
        # mortar behind the joints, level with the walls' mortar bed
        solid_poly(main, rect(0.001, T - RECESS, 0.01, HW - 0.05), RECESS, T - RECESS, wall, None, mirror)

    # voussoirs: joints on the builder's arc points; the long one at each shoulder is split in two
    marks = [length_at_x(XC - HALF * (1 - 2 * i / ARC)) for i in range(ARC // 2 + 1)]
    marks[0], marks[-1] = 0.0, CURVE[-1][0]
    marks.insert(1, marks[1] * 0.45)
    front, rear = on(1, T + PROUD), on(1, -REAR)
    for i in range(len(marks) - 1):
        subs = 3 if i < 2 else 1
        s0, s1 = marks[i] + VGAP / 2, marks[i + 1] - VGAP / 2
        inner, outer = [], []
        for j in range(subs + 1):
            x, z, nx, nz = at_length(s0 + (s1 - s0) * j / subs)
            inner.append((x, z))
            outer.append((x if i == len(marks) - 2 and j == subs else x + nx * RING, z + nz * RING))
        ends = [inner[0], inner[-1]]

        def voussoir_bevel(bm, ends=ends):
            def joint(a, b):                       # the joint's edges along the soffit
                return any(abs(p.x - e[0]) < 1e-6 and abs(p.z - e[1]) < 1e-6 for e in ends for p in [a]) \
                    and abs(a.x - b.x) < 1e-6 and abs(a.z - b.z) < 1e-6
            bevel_where(bm, lambda a, b: front(a, b) or rear(a, b) or joint(a, b), 0.02, 1)

        for mirror in (False, True):
            solid_poly(main, inner + outer[::-1], -REAR, T + PROUD, trim, voussoir_bevel, mirror)

    # mortar in the ring, reaching behind the joint to the stones outside it
    for mirror in (False, True):
        n = 10
        lo, hi = [], []
        for j in range(n + 1):
            x, z, nx, nz = at_length(CURVE[-1][0] * j / n)
            if j == n:
                nx, nz, x = 0.0, 1.0, x - 0.002    # the halves must not share an edge
            lo.append((x + nx * 0.05, z + nz * 0.05))
            hi.append((x + nx * (RING + 0.06), z + nz * (RING + 0.06)))
        solid_poly(main, lo + hi[::-1], RECESS, T - RECESS - 0.005, wall, None, mirror)
    return main


# ---------------------------------------------------------------- pillar

def pillar_heights():
    """{height: [room sizes]} for every room size and pillar place of castle_generator.gd."""
    found = {}
    for nx in range(ROOM_CELLS[0], ROOM_CELLS[1] + 1):
        for nz in range(ROOM_CELLS[0], ROOM_CELLS[1] + 1):
            radius = math.sqrt(nx * nz / math.pi) * G
            if min(nx, nz) < 5 or not TYPE["chamber_radius_min_m"] <= radius <= TYPE["chamber_radius_max_m"]:
                continue
            for x in (2, nx - 2):
                for z in (2, nz - 2):
                    h = HW + max(profile(x / (nx / 2) - 1), profile(z / (nz / 2) - 1)) * C["GROIN_RISE"]
                    found.setdefault(round(h, 4), set()).add((nx, nz))
    return {h: sorted(s) for h, s in sorted(found.items())}


def vault_spread(sizes, reach):
    """Lowest and highest the vault gets over the abacus (half side `reach`), against its height at the centre."""
    low = high = 0.0
    for nx, nz in sizes:
        def vault(x, z):
            return max(profile(x / (nx * G / 2) - 1), profile(z / (nz * G / 2) - 1)) * C["GROIN_RISE"]
        for px in (2, nx - 2):
            for pz in (2, nz - 2):
                mid = vault(px * G, pz * G)
                for i in range(-4, 5):
                    for j in range(-4, 5):
                        d = vault(px * G + reach * i / 4, pz * G + reach * j / 4) - mid
                        low, high = min(low, d), max(high, d)
    return low, high


ABACUS = 0.46                # half side, as the kit
SHAFT_R = 0.38
SEG = 20


def lathe(main, points, mi):
    """Closed lathe, smooth round the column, sharp at the profile's corners."""
    t = bmesh.new()
    KIT["lathe"](t, points, SEG, lambda i: mi, mi)
    bmesh.ops.recalc_face_normals(t, faces=list(t.faces))
    start = len(main.faces)
    KIT["merge_into"](main, t)
    main.faces.ensure_lookup_table()
    fresh = main.faces[start:]
    for f in fresh:
        f.smooth = True
        f.normal_update()
    for e in {e for f in fresh for e in f.edges}:
        e.smooth = e.calc_face_angle(0.0) < math.radians(30)


def build_pillar(height, top):
    main = bmesh.new()
    wall, trim = 0, 1
    r = C["PILLAR_R"]
    # octagonal plinth inside the collision radius, sunk a little into the flags
    t = bmesh.new()
    ring = [(r * math.cos(math.pi / 8 + k * math.pi / 4), r * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)]
    low = [t.verts.new((x, y, -0.04)) for x, y in ring]
    high = [t.verts.new((x, y, 0.28)) for x, y in ring]
    t.faces.new(low[::-1]).material_index = trim
    t.faces.new(high).material_index = trim
    for k in range(8):
        t.faces.new([low[k], low[(k + 1) % 8], high[(k + 1) % 8], high[k]]).material_index = trim
    bevel_where(t, lambda a, b: a.z > 0.0 and b.z > 0.0, 0.03, 2)
    KIT["finish_solid"](t, main)
    # base moulding
    lathe(main, [(0.38, 0.27), (0.38, 0.30), (0.405, 0.325), (0.412, 0.36), (0.405, 0.395), (0.38, 0.42), (0.36, 0.44)], trim)

    # shaft: drums two wall courses high, on the walls' bed joints
    course = HW / 10
    neck = 12 * course                             # 6.24 m
    pts = [(SHAFT_R, 0.41)]
    for k in range(1, 6):
        z = 2 * k * course
        pts += [(SHAFT_R, z - JH - 0.02), (SHAFT_R - 0.035, z - JH), (SHAFT_R - 0.035, z + JH), (SHAFT_R, z + JH + 0.02)]
    pts.append((SHAFT_R, neck + 0.05))
    lathe(main, pts, wall)

    # capital: necking ring, bell, square abacus running into the vault
    under = height - 0.34                          # under the room vault's ribs, which end on the abacus
    lathe(main, [(0.36, neck - 0.01), (0.395, neck), (0.415, neck + 0.03), (0.415, neck + 0.05), (0.395, neck + 0.08),
                 (0.36, neck + 0.09)], trim)
    bell = [(SHAFT_R, neck + 0.04)]
    for k in range(1, 6):
        a = k / 5
        bell.append((SHAFT_R + 0.06 * a * a, neck + 0.04 + (under - 0.03 - neck - 0.04) * a))
    lathe(main, bell + [(0.44, under + 0.01)], trim)
    t = bmesh.new()
    KIT["add_box"](t, -ABACUS, ABACUS, -ABACUS, ABACUS, under, top, trim)
    bevel_where(t, lambda a, b: not (a.z > top - 1e-6 and b.z > top - 1e-6), 0.035, 2)
    KIT["finish_solid"](t, main)
    return main


# ---------------------------------------------------------------- build and export

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    KIT["build_textures_and_materials"]()
    os.makedirs(OUT, exist_ok=True)
    col = bpy.context.scene.collection
    built = {"cs_wall_2G_doorway": build_doorway()}
    heights = {}
    for h, sizes in pillar_heights().items():
        low, high = vault_spread(sizes, ABACUS)
        name = "cs_pillar_round_" + f"{h:.2f}".replace(".", "p")
        assert name not in built, "two heights share a name"
        top = h + high + 0.02
        built[name] = build_pillar(h, top)
        heights[name] = {"height": h, "rooms": sizes, "top": round(top, 4),
                         "vault_over_abacus": [round(h + low, 4), round(h + high, 4)]}
    for name, bm in built.items():
        KIT["box_uv"](bm)
        obj = KIT["bm_to_object"](bm, name, col, ["castle_wall", "castle_trim"])
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        KIT["_export_selected"](os.path.join(OUT, name + ".glb"))
        print("BUILT", name, "tris", KIT["tri_count"](obj))
    with open(os.path.join(HERE, "dimensions.json"), "w") as f:
        json.dump({"code": {**C, **TYPE}, "pillars": heights}, f, indent=1)
    print("PILLARS", json.dumps(heights))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "doorway_pillar.blend"))


if __name__ == "__main__":     # build_worn.py reuses the dimensions and the arch
    main()
