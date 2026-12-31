"""Checks and preview renders of the exported vault GLBs, placed as README.md says.

    flatpak run org.blender.Blender -b --factory-startup --python "$PWD"/art-source/gothic_castle/rebuild/vault/check_vaults.py -- [check] [render]

check:  closed solids, fit to castle_builder.gd's formula, light tightness by rays. Writes check.json.
render: preview/*.png (Cycles, CPU), and fails on a blank one.
"""

import json
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.argv.append("--no-build")
import build_vaults as bv  # noqa: E402

G, WALL_H = bv.G, bv.WALL_H
KIT = os.path.join(bv.ROOT, "assets/models/castle_kit")
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
cache = {}


def load(path):
    """name -> mesh of a GLB, in Blender's axes, collision proxies left out."""
    if path in cache:
        return cache[path]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    out = {}
    for o in [o for o in bpy.data.objects if o not in before]:
        if o.type == "MESH" and "colonly" not in o.name:
            me = o.data
            me.transform(o.matrix_world)
            out[o.name.split(".")[0]] = me
        bpy.data.objects.remove(o)
    cache[path] = out
    return out


def mesh(name):
    p = os.path.join(bv.OUT, name + ".glb")
    return load(p)[name]


def kit(name):
    return load(os.path.join(KIT, name + ".glb"))[name]


def gd(m):
    """A Godot basis+origin given as (yaw, (x, y, z)) to a Blender matrix."""
    yaw, (x, y, z) = m
    return Matrix.Translation((x, -z, y)) @ Matrix.Rotation(yaw, 4, "Z")


def wall_slots(nx, nz):
    """(cell x, cell z, dir, yaw, origin at the floor) as castle_builder.gd _slot_cell() gives cs_wall_2p3."""
    dirs = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    for d, (dx, dz) in enumerate(dirs):
        for k in range(nz if d % 2 == 0 else nx):
            x, z = ((nx - 1 if d == 0 else 0), k) if d % 2 == 0 else (k, (nz - 1 if d == 1 else 0))
            yaw = math.atan2(dx, dz)
            c, s = math.cos(yaw), math.sin(yaw)
            ox, oz = -G / 2, G / 2
            yield x, z, d, yaw, ((x + 0.5) * G + c * ox + s * oz, 0.0, (z + 0.5) * G - s * ox + c * oz)


def room(nx, nz, door=None, opening=None, art=False):
    """[(mesh, matrix)]; the room's -X -Z corner at the origin, floor at 0. door: (dir, lane); opening: set of cells."""
    out = []
    up = Matrix.Translation((0, 0, WALL_H))
    name = "cs_room_vault_%dx%d" % (nx, nz)
    if opening:
        parts = load(os.path.join(bv.OUT, name + "_open.glb"))
        dirs = [(1, 0), (0, 1), (-1, 0), (0, -1)]
        for n, me in parts.items():
            w = n.split("_")
            if w[0] == "cell" and (int(w[1]), int(w[2])) in opening:
                continue
            if w[0] == "curb":
                x, z, d = map(int, w[1:])
                if (x, z) not in opening or (x + dirs[d][0], z + dirs[d][1]) in opening:
                    continue
            out.append((me, up))
    else:
        out.append((mesh(name), up))
    for x, z, d, yaw, at in wall_slots(nx, nz):
        m = gd((yaw, at))
        out.append((mesh("cs_vault_head_2p3"), up @ m))
        lane = z if d % 2 == 0 else x
        if door and d == door[0] and lane in (door[1], door[1] + 1):
            continue
        out.append((kit("cs_wall_2p3"), m))
    for x in range(nx):
        for z in range(nz):
            out.append((kit("cs_floor_flag_2p3"), gd((0.0, (x * G, 0, (z + 1) * G)))))
    if door:
        d, lane = door
        dx, dz = [(1, 0), (0, 1), (-1, 0), (0, -1)][d]
        yaw = math.atan2(dx, dz)
        c, s = math.cos(yaw), math.sin(yaw)
        t = bv.WALL_T
        mx = {0: nx * G - t / 2, 2: t / 2}.get(d, (lane + 1) * G)
        mz = {1: nz * G - t / 2, 3: t / 2}.get(d, (lane + 1) * G)
        ox, oz = -G, t / 2
        m = gd((yaw, (mx + c * ox + s * oz, 0, mz - s * ox + c * oz)))
        out.append((kit("cs_wall_2G_doorway"), m))
        out.append((mesh("cs_vault_corridor_end"), up @ m))
        # Three cells of corridor leaving through it (_corridor_slots), the second and third as stairs up:
        # level bays at each cell's upper end, a riser closing the step (castle_stone_kit.gd).
        yaw = math.atan2(-dz, dx)
        c, s = math.cos(yaw), math.sin(yaw)
        ex = {0: nx * G, 2: 0.0}.get(d, (lane + 1) * G)
        ez = {1: nz * G, 3: 0.0}.get(d, (lane + 1) * G)
        for n in range(3):
            cx, cz = ex + dx * (n + 0.5) * G, ez + dz * (n + 0.5) * G
            ox, oz = -G / 2, G
            y = max(0, n - 1) * bv.LEVEL_H / bv.STAIR_RUN
            m = gd((yaw, (cx + c * ox + s * oz, y, cz - s * ox + c * oz)))
            rise = bv.LEVEL_H / bv.STAIR_RUN if n else 0.0
            out.append((mesh("cs_vault_corridor_2p3"), Matrix.Translation((0, 0, rise)) @ up @ m))
            if n:                               # the riser's frame climbs +Y, the corridor's runs +X
                out.append((kit("stair_vault_riser"), m @ Matrix.Translation((0, 2 * G, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "Z")))
            for side in (0, 1):
                w = m @ (Matrix.Translation((0, 0, 0)) if side == 0 else Matrix.Translation((G, 2 * G, 0)) @ Matrix.Rotation(math.pi, 4, "Z"))
                out.append((kit("cs_wall_2p3"), Matrix.Translation((0, 0, rise)) @ w))
                if n:                           # filler below, set back so nothing is coplanar
                    out.append((kit("cs_wall_2p3"), Matrix.Translation((0, 0, rise - WALL_H)) @ w))
                out.append((kit("cs_floor_flag_2p3"), m @ Matrix.Translation((0, side * G, 0))))
    return out


def tree(items, extra=()):
    vs, fs = [], []
    for me, m in items:
        base = len(vs)
        vs += [m @ v.co for v in me.vertices]
        fs += [[base + i for i in p.vertices] for p in me.polygons]
    for quad in extra:
        base = len(vs)
        vs += [Vector(p) for p in quad]
        fs.append([base, base + 1, base + 2, base + 3])
    return BVHTree.FromPolygons(vs, fs, epsilon=0.0)


def room_size(name):
    """cs_room_vault_6x8_open.glb -> (6, 8)"""
    return tuple(map(int, name.split(".")[0].split("_")[3].split("x")))


def closed(me):
    """Directed edges without an opposite, by position."""
    key = [tuple(round(c, 4) for c in v.co) for v in me.vertices]
    edges = {}
    for p in me.polygons:
        ks = [key[i] for i in p.vertices]
        for a, b in zip(ks, ks[1:] + ks[:1]):
            if a != b:
                e, s = ((a, b), 1) if a < b else ((b, a), -1)
                edges[e] = edges.get(e, 0) + s
    return sum(1 for v in edges.values() if v)


def bad_normals(me):
    """Corners whose shading normal points away from their face."""
    n = 0
    for p in me.polygons:
        for i in p.loop_indices:
            n += me.corner_normals[i].vector.dot(p.normal) < 0.2
    return n


def leaks(items, points, seals, count):
    """Rays from inside: how many escape, and how many first meet the back of a face."""
    t = tree(items, seals)
    rng = random.Random(5)
    out = back = 0
    worst = []
    for _ in range(count):
        o = rng.choice(points)
        o = Vector([c + rng.uniform(-0.4, 0.4) for c in o])
        z = rng.uniform(-0.1, 1)
        a = rng.uniform(0, math.tau)
        r = math.sqrt(1 - z * z)
        d = Vector((r * math.cos(a), r * math.sin(a), z))
        hit, n, _, _ = t.ray_cast(o, d)
        if hit is None:
            out += 1
            worst.append([round(c, 2) for c in (*o, *d)])
        elif n.dot(d) > 1e-4:
            back += 1
            worst.append([round(c, 3) for c in hit])
    return out, back, worst[:4]


def outside(items, points, seals, centre, count):
    """Rays from far outside to points inside: how many get there."""
    t = tree(items, seals)
    rng = random.Random(6)
    through = 0
    for _ in range(count):
        to = rng.choice(points)
        a, z = rng.uniform(0, math.tau), rng.uniform(0.05, 1)
        r = math.sqrt(1 - z * z)
        o = Vector(centre) + Vector((r * math.cos(a), r * math.sin(a), z)) * 60
        d = Vector(to) - o
        hit = t.ray_cast(o, d.normalized(), d.length)[0]
        through += hit is None
    return through


def corridor_rays():
    """leaks() for a doorway and its corridor, sealed at the far end and floor: seen from its level cell, and from its two
    stair cells, where the lower bay no longer hides the risers. Many rays: a riser's joints are 12 mm wide."""
    items = room(6, 6, (1, 1))
    y = -(6 * G + 3 * G - 0.01)
    far = [[(-1, y, 12), (12, y, 12), (12, y, -1), (-1, y, -1)], [(-1, 1, -0.6), (12, 1, -0.6), (12, -30, -0.6), (-1, -30, -0.6)]]
    level = [Vector((2 * G, -(6 * G + s), h)) for s in (0.6, 1.2, 1.8) for h in (2.0, 5.3)]
    rise = bv.LEVEL_H / bv.STAIR_RUN
    stairs = [Vector((2 * G + x, -(6 * G + n * G + s), n * rise + h)) for n in (1, 2) for s in (0.7, 1.15, 1.6)
              for x in (-1.2, 0.0, 1.2) for h in (1.0, 5.0)]
    return {"corridor": leaks(items, level, far, 20000), "stairs": leaks(items, stairs, far, 400000)}


def check():
    res = {"closed": {}, "bad_normals": {}, "fit": {}, "rays": {}}
    for name in list(bv.simple_pieces()):
        res["closed"][name] = closed(mesh(name))
        res["bad_normals"][name] = bad_normals(mesh(name))
    res["smooth"] = {n: [round(v, 4) for v in bv.smoothness(n)] for n in range(4, bv.ROOM_CELLS[-1] + 1)}
    res["jpeg_icc"] = [n for n in os.listdir(bv.OUT) if n.startswith("cs_room_vault") and room_size(n) in bv.ROOMS
                       and b"ICC_PROFILE" in open(os.path.join(bv.OUT, n), "rb").read()]
    for nx, nz in bv.ROOMS:
        name = "cs_room_vault_%dx%d" % (nx, nz)
        me = mesh(name)
        res["closed"][name] = closed(me)
        res["bad_normals"][name] = bad_normals(me)
        parts = load(os.path.join(bv.OUT, name + "_open.glb"))
        for n, p in parts.items():
            if n.startswith("curb") and closed(p):
                res["closed"][name + "/" + n] = closed(p)
        # Against the builder's _vault(): art may hang below (ribs), never sit above by more than a joint.
        t = tree([(me, Matrix())])
        rng = random.Random(nx * 10 + nz)
        ax, ay = nx * G / 2, nz * G / 2
        above, web = 0.0, []
        for _ in range(3000):
            x, y = rng.uniform(0.56, 2 * ax - 0.56), -rng.uniform(0.56, 2 * ay - 0.56)
            hit = t.ray_cast(Vector((x, y, -3)), Vector((0, 0, 1)))[0]
            d = hit.z - bv.height(ax, ay, x - ax, y + ay)
            above = max(above, d)
            if d > -0.06:
                web.append(abs(d))
        res["fit"][name] = {"max_above_m": round(above, 4), "web_mean_abs_m": round(sum(web) / len(web), 4),
                            "web_share": round(len(web) / 3000, 2)}
        # Whole room, with an open cell pair where there is room, sealed at the top of the shaft.
        pts = [Vector(((x + 0.5) * G, -(z + 0.5) * G, h)) for x in range(1, nx - 1) for z in range(1, nz - 1) for h in (1.7, 5.4)]
        whole = room(nx, nz)
        o, b, w = leaks(whole, pts, (), 6000)
        thr = outside(whole, pts, (), (ax, -ay, 0), 3000)
        hole = {(1, 1), (2, 1), (1, 2), (2, 2)}
        zt = WALL_H + bv.LEVEL_H - WALL_H - 0.02
        seal = [[(G, -G, zt), (3 * G, -G, zt), (3 * G, -3 * G, zt), (G, -3 * G, zt)]]
        cut = room(nx, nz, None, hole)
        o2, b2, w2 = leaks(cut, pts, seal, 6000)
        cx, cz = nx // 2, nz // 2           # by the boss, where most ribs are cut
        one = {(cx, cz)}
        seal1 = [[(cx * G, -cz * G, zt), ((cx + 1) * G, -cz * G, zt), ((cx + 1) * G, -(cz + 1) * G, zt), (cx * G, -(cz + 1) * G, zt)]]
        by_boss = room(nx, nz, None, one)
        o3, b3, w3 = leaks(by_boss, pts, seal1, 6000)
        # Close rays at the boss, which such an opening cuts.
        t = tree(by_boss, seal1)
        mid = Vector((ax, -ay, WALL_H + bv.GROIN_RISE - 0.2))
        for _ in range(3000):
            to = mid + Vector([rng.uniform(-0.4, 0.4) for _ in range(3)])
            eye = mid + Vector((rng.uniform(-2.5, 2.5), rng.uniform(-2.5, 2.5), rng.uniform(-3, -0.5)))
            hit, n, _, _ = t.ray_cast(eye, (to - eye).normalized())
            o3 += hit is None
            if hit is not None and n.dot(to - eye) > 1e-4:
                b3 += 1
                w3 = (w3 + [[round(c, 3) for c in hit]])[:4]
        res["rays"][name] = {"whole": [o, b, thr], "open2x2": [o2, b2, outside(cut, pts, seal, (ax, -ay, 0), 3000)],
                             "open1x1": [o3, b3], "at": w + w2 + w3}
    res["rays"].update(corridor_rays())
    with open(os.path.join(HERE, "check.json"), "w") as f:
        json.dump(res, f, indent=1)
    print("CHECK smooth: cells [sag m, kink deg]", res["smooth"])
    print("CHECK jpegs with a profile", res["jpeg_icc"] or "none")
    print("CHECK open edges", {k: v for k, v in res["closed"].items() if v} or "none")
    print("CHECK bad normals", {k: v for k, v in res["bad_normals"].items() if v} or "none")
    print("CHECK fit above max", max(v["max_above_m"] for v in res["fit"].values()),
          "web mean abs max", max(v["web_mean_abs_m"] for v in res["fit"].values()))
    for k, v in res["rays"].items():
        if k in ("corridor", "stairs") or any(v["whole"] + v["open2x2"] + v["open1x1"]):
            print("CHECK rays", k, v)
    print("CHECK rays done", len(res["rays"]))


# ---------------------------------------------------------------- renders

def scene(items, lights, eye, to, lens, name, sun=False, size=(1100, 700)):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    for i, (me, m) in enumerate(items):
        o = bpy.data.objects.new("i%d" % i, me)
        o.matrix_world = m
        sc.collection.objects.link(o)
    for at, power, col in lights:
        l = bpy.data.lights.new("l", "POINT")
        l.energy, l.color, l.shadow_soft_size = power, col, 0.15
        o = bpy.data.objects.new("l", l)
        o.location = at
        sc.collection.objects.link(o)
    if sun:
        l = bpy.data.lights.new("s", "SUN")
        l.energy = 4
        o = bpy.data.objects.new("s", l)
        o.rotation_euler = (0.7, 0.3, 0.5)
        sc.collection.objects.link(o)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.lens = lens
    cam.location = eye
    cam.rotation_euler = (Vector(to) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(cam)
    sc.camera = cam
    try:
        sc.render.engine = "CYCLES"
    except TypeError as e:
        print("ENGINE", e)
    sc.cycles.samples = 48
    sc.cycles.max_bounces = 4
    if sc.world is None:
        sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.02, 0.025, 0.035, 1)
    sc.render.resolution_x, sc.render.resolution_y = size
    path = os.path.join(HERE, "preview", name + ".png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(px)
    lum = px.reshape(-1, 4)[:, :3].mean(axis=1)
    bpy.data.images.remove(img)
    print("RENDER", name, "mean %.3f std %.3f" % (lum.mean(), lum.std()))
    if lum.std() < 0.02:
        raise RuntimeError("blank render: " + name)


WARM, COOL = (1.0, 0.72, 0.45), (0.65, 0.78, 1.0)


def torches(nx, nz, p=260):
    X, Z = nx * G, nz * G
    return [((X * 0.5, -0.9, 3.0), p, WARM), ((0.9, -Z * 0.55, 3.0), p, WARM), ((X - 0.9, -Z * 0.4, 3.0), p, WARM),
            ((X * 0.5, -Z * 0.55, 2.5), p * 0.35, COOL)]


def render():
    os.makedirs(os.path.join(HERE, "preview"), exist_ok=True)
    only = [a for a in args if a not in ("check", "render", "--no-build")]

    def shot(name, *a, **k):
        if not only or name in only:
            scene(a[0](), *a[1:], name, **k)
    r = lambda: room(9, 12, (3, 3))
    shot("room_9x12_inside", r, torches(9, 12, 600), (10.35, -26.4, 1.7), (10.35, -12, 5.4), 20)
    shot("room_9x12_corner", r, torches(9, 12, 600), (9.5, -10.5, 2.2), (0.6, -0.6, 6.0), 26)
    shot("room_6x6_inside", lambda: room(6, 6, (3, 0)), torches(6, 6, 300), (12.6, -12.8, 1.7), (4.0, -3.0, 5.5), 18)
    shot("room_10x10_inside", lambda: room(10, 10, (3, 4)), torches(10, 10, 700), (21.5, -21.8, 1.7), (7.5, -6.5, 5.8), 20)
    shot("room_6x12_up", lambda: room(6, 12), torches(6, 12, 450), (6.9, -13.9, 0.3), (6.9, -13.8, 7.0), 12, size=(900, 900))
    shot("opening_2x2", lambda: room(9, 9, None, {(4, 4), (5, 4), (4, 5), (5, 5)}), torches(9, 9, 600), (17.5, -17.5, 1.7),
         (11.3, -11.3, 6.9), 24)
    shot("opening_1x1", lambda: room(7, 11, None, {(1, 4)}), torches(7, 11, 500), (7.5, -5.5, 1.7), (3.4, -10.4, 7.0), 24)
    shot("corridor", lambda: room(6, 6, (1, 1)), [((2 * G, -(6 * G + 1.6), 3.2), 70, WARM)] + torches(6, 6, 200),
         (2 * G, -(6 * G + 4.2), 2.6), (2 * G, -6 * G, 5.2), 18)
    shot("corridor_stairs", lambda: room(6, 6, (1, 1)), [((2 * G, -(6 * G + 1.6), 3.0), 90, WARM)],
         (2 * G - 0.6, -(6 * G + 0.3), 2.0), (2 * G + 0.3, -(6 * G + 6), 6.8), 18)
    shot("outside", lambda: room(9, 12, (1, 3)), [], (-13, 13, 27), (10, -14, 4), 30, sun=True)


if "check" in args:
    check()
if "render" in args:
    render()
