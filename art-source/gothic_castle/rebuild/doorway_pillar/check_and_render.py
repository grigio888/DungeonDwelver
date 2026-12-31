"""Checks the exported doorway and pillars, then renders them placed as castle_builder.gd places its slots.

    flatpak run org.blender.Blender -b --factory-startup --python <this file>

Both vaults, the stone over the walls and the corridor's end face are rebuilt from the builder's formulas; walls
and floors are the kit's GLBs. Writes checks.json and previews/.
"""

import json
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = "/var/home/ps5/Desktop/testing"
HERE = os.path.join(ROOT, "art-source/gothic_castle/rebuild/doorway_pillar")
KIT = os.path.join(ROOT, "assets/models/castle_kit")
OUT = os.path.join(HERE, "previews")
DIM = json.load(open(os.path.join(HERE, "dimensions.json")))
C = DIM["code"]
G, T, HW = C["cell_m"], C["WALL_T"], C["WALL_H"]
PILLARS = DIM["pillars"]
DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1)]          # castle_generator.gd DIRS


def profile(off):
    u = abs(off)
    if u > 0.9999:
        return 0.0
    p = C["VAULT_POINT"]
    return math.sqrt((1 - ((u + p) / (1 + p)) ** 2) / (1 - (p / (1 + p)) ** 2))


def arch(off, half, rise):
    if abs(off) > half - 0.0001:
        return 0.0
    r = (half * half + rise * rise) / (2 * half)
    return math.sqrt(max(0.0, r * r - (abs(off) + r - half) ** 2))


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
library = {}


def load(name):
    if name not in library:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(KIT, name + ".glb"))
        new = [o for o in bpy.data.objects if o not in before]
        library[name] = {"names": [o.name for o in new],
                         "mesh": next(o.data for o in new if o.type == "MESH" and "colonly" not in o.name),
                         "matrix": [list(map(list, o.matrix_world)) for o in new]}
        for o in new:
            bpy.data.objects.remove(o)
    return library[name]


# ---------------------------------------------------------------- checks

def check(name):
    data = load(name)
    me = data["mesh"]
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    tris = len(bm.faces)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    # every closed solid must face outward
    seen, solids, inverted = set(), 0, 0
    for f in bm.faces:
        if f in seen:
            continue
        stack, volume = [f], 0.0
        seen.add(f)
        while stack:
            g = stack.pop()
            a, b, c = [v.co for v in g.verts]
            volume += a.dot(b.cross(c)) / 6
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        stack.append(h)
        solids += 1
        inverted += volume <= 0
    cos = [v.co.copy() for v in bm.verts]        # copies: bm is gone when the caller reads them
    lo = [round(min(c[i] for c in cos), 3) for i in range(3)]
    hi = [round(max(c[i] for c in cos), 3) for i in range(3)]
    tree = BVHTree.FromBMesh(bm)
    out = {"nodes": data["names"], "triangles": tris, "bbox_min": lo, "bbox_max": hi, "materials": [m.name for m in me.materials],
           "solids": solids, "inverted_solids": inverted, "open_or_non_manifold_edges": open_edges,
           "degenerate_triangles": sum(1 for f in bm.faces if f.calc_area() < 1e-9)}
    return out, tree, cos


report = {}
out, tree, cos = check("rebuild/cs_wall_2G_doorway")
half = G - T
blocked = holes = frame = 0


def collider_arch(s):
    """Height of the builder's arch: ARC straight pieces on _profile()."""
    k = (s + half) / (2 * half) * C["ARC"]
    i = min(int(k), int(C["ARC"]) - 1)
    y = [C["DOOR_SPRING"] + profile(2 * n / C["ARC"] - 1) * (C["DOOR_APEX"] - C["DOOR_SPRING"]) for n in (i, i + 1)]
    return y[0] + (y[1] - y[0]) * (k - i)


ARCH_LINE = [(G + half * math.cos(a), C["DOOR_SPRING"] + profile(math.cos(a)) * (C["DOOR_APEX"] - C["DOOR_SPRING"]))
             for a in (math.pi * n / 150 for n in range(151))]
for i in range(231):
    for j in range(261):
        x, z = 0.01 + (2 * G - 0.02) * i / 230, 0.02 + (HW - 0.04) * j / 260
        inside = abs(x - G) < half - 1e-3 and z < collider_arch(x - G) - 1e-3
        hit = tree.ray_cast(Vector((x, 3, z)), Vector((0, -1, 0)))[0]
        # the joints are open for 0.08 m at the reveal's corner; the corridor's walls stand right behind them
        near = -0.01 < abs(x - G) - half < 0.09 and z < C["DOOR_SPRING"] or min(math.hypot(x - a, z - b) for a, b in ARCH_LINE) < 0.07
        if inside:
            blocked += hit is not None
        elif not near:
            frame += 1
            holes += hit is None
out["rays_blocked_in_opening"] = blocked
out["rays_through_masonry"] = f"{holes} of {frame}"
out["clear_width_m"] = round(min(c.x for c in cos if c.x > G and c.z < 4.5) - max(c.x for c in cos if c.x < G and c.z < 4.5), 4)
crown = tree.ray_cast(Vector((G - 0.1, 0.275, 1)), Vector((0, 0, 1)))[0]
out["soffit_height_near_apex_m"] = [round(crown.z, 4), "code", round(C["DOOR_SPRING"] + profile(0.1 / half) * (C["DOOR_APEX"] - C["DOOR_SPRING"]), 4)]
report["cs_wall_2G_doorway"] = out
for name, info in PILLARS.items():
    out, tree, cos = check("rebuild/" + name)
    out["slot_height"] = info["height"]
    out["radius_below_3m"] = round(max(math.hypot(c.x, c.y) for c in cos if c.z < 3), 4)
    report[name] = out
print("CHECKS", json.dumps(report, indent=1))
json.dump(report, open(os.path.join(HERE, "checks.json"), "w"), indent=1)


# ---------------------------------------------------------------- scene, in Godot's coordinates

C4 = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
to_blender = lambda p: Vector((p[0], -p[2], p[1]))


def clear():
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)


def put(name, transform):
    o = bpy.data.objects.new(name, load(name)["mesh"])
    scene.collection.objects.link(o)
    o.matrix_world = C4 @ transform @ C4.inverted()


def slot(name, at, outward, origin):
    """castle_builder.gd _slot()."""
    basis = Matrix.Rotation(math.atan2(outward[0], outward[1]), 4, "Y")
    put(name, Matrix.Translation(Vector(at) + basis @ Vector(origin)) @ basis)


def surface(name, quads):
    me = bpy.data.meshes.new(name)
    verts = [to_blender(p) for q in quads for p in q]
    me.from_pydata(verts, [], [tuple(range(i, i + 4)) for i in range(0, len(verts), 4)])
    m = bpy.data.materials.get("builder_shell") or bpy.data.materials.new("builder_shell")
    m.use_nodes = True
    n = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    n.inputs["Base Color"].default_value = (0.13, 0.125, 0.12, 1)
    n.inputs["Roughness"].default_value = 0.95
    me.materials.append(m)
    scene.collection.objects.link(bpy.data.objects.new(name, me))


def room(nx, nz, lane, pillar):
    """A room of nx by nz cells from (0, 0), a corridor of three cells leaving to -Z at `lane`."""
    def vault(x, z):
        return max(profile(x / (nx * G / 2) - 1), profile(z / (nz * G / 2) - 1)) * C["GROIN_RISE"]
    for x in range(nx):
        for z in range(nz):
            mid = ((x + 0.5) * G, 0, (z + 0.5) * G)
            slot("cs_floor_flag_2p3", mid, DIRS[1], (-G / 2, 0, G / 2))
            for d, (dx, dz) in enumerate(DIRS):
                if 0 <= x + dx < nx and 0 <= z + dz < nz or d == 3 and x in (lane, lane + 1):
                    continue
                slot("cs_wall_2p3", mid, DIRS[d], (-G / 2, 0, G / 2))
    n = int(C["VAULT_STEPS"])
    s = G / n
    p = lambda i, j: (i * s, HW + vault(i * s, j * s), j * s)
    surface("vault", [(p(i, j), p(i + 1, j), p(i + 1, j + 1), p(i, j + 1)) for i in range(nx * n) for j in range(nz * n)])
    over = []
    for i in range(nx * n):
        a, b = i * s, (i + 1) * s
        for z in (T, nz * G - T):
            over.append(((a, HW, z), (b, HW, z), (b, HW + 0.15 + vault(b, z), z), (a, HW + 0.15 + vault(a, z), z)))
    for i in range(nz * n):
        a, b = i * s, (i + 1) * s
        for x in (T, nx * G - T):
            over.append(((x, HW, a), (x, HW, b), (x, HW + 0.15 + vault(x, b), b), (x, HW + 0.15 + vault(x, a), a)))
    surface("over_walls", over)
    # doorway: _build_doorway(), direction 3
    mid_x = (lane + 1) * G
    slot("rebuild/cs_wall_2G_doorway", (mid_x, 0, T / 2), DIRS[3], (-G, 0, T / 2))
    # corridor: _corridor_slots(), direction 3, and its end face over the door
    side = (1, 0)
    for k in range(3):
        centre = Vector((mid_x, 0, -(k + 0.5) * G))
        for h in (-0.5, 0.5):
            at = centre + Vector((side[0], 0, side[1])) * G * h
            sign = math.copysign(1, h)
            slot("cs_wall_2p3", at, (side[0] * sign, side[1] * sign), (-G / 2, 0, G / 2))
            slot("cs_floor_flag_2p3", at, DIRS[1], (-G / 2, 0, G / 2))
    a = G - T
    t = [-a + 2 * a * i / 24 for i in range(25)]
    surface("lunette", [((mid_x + u, HW, 0), (mid_x + v, HW, 0), (mid_x + v, HW + arch(v, a, C["BARREL_RISE"]), 0),
                         (mid_x + u, HW + arch(u, a, C["BARREL_RISE"]), 0)) for u, v in zip(t, t[1:])])
    # the corridor's vault from _corridor_shell(): cs_vault_barrel_2p3.glb does not have this section
    surface("barrel", [((mid_x + u, HW + arch(u, a, C["BARREL_RISE"]), -k * G), (mid_x + v, HW + arch(v, a, C["BARREL_RISE"]), -k * G),
                        (mid_x + v, HW + arch(v, a, C["BARREL_RISE"]), -(k + 1) * G),
                        (mid_x + u, HW + arch(u, a, C["BARREL_RISE"]), -(k + 1) * G)) for u, v in zip(t, t[1:]) for k in range(3)])
    for x in {2, nx - 2}:
        for z in {2, nz - 2}:
            put("rebuild/" + pillar, Matrix.Translation((x * G, 0, z * G)))


def lamp(at, power, size=0.4):
    l = bpy.data.lights.new("lamp", "POINT")
    l.energy, l.shadow_soft_size, l.color = power, size, (1.0, 0.9, 0.78)
    o = bpy.data.objects.new("lamp", l)
    scene.collection.objects.link(o)
    o.location = to_blender(at)


def shot(name, eye, target, lens=24, size=(960, 640)):
    cam = bpy.data.cameras.new("cam")
    cam.lens = lens
    o = bpy.data.objects.new("cam", cam)
    scene.collection.objects.link(o)
    o.location = to_blender(eye)
    o.rotation_euler = (to_blender(target) - to_blender(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size
    path = os.path.join(OUT, name + ".png")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path, check_existing=False)
    px = np.array(img.pixels[:]).reshape(-1, 4)[:, :3].mean(axis=1)
    print(f"RENDER {name} mean {px.mean():.3f} std {px.std():.3f} min {px.min():.3f} max {px.max():.3f}",
          "BLANK" if px.std() < 0.02 else "ok")


os.makedirs(OUT, exist_ok=True)
scene.render.engine = "CYCLES"
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.view_settings.view_transform = "Standard"
world = bpy.data.worlds.new("world")
scene.world = world
world.use_nodes = True
back = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
back.inputs[0].default_value, back.inputs[1].default_value = (0.5, 0.55, 0.65, 1), 0.3

room(5, 5, 1, "cs_pillar_round_7p10")
door = 2 * G
lamp((2.6, 3.4, 5.0), 420)
lamp((9.2, 3.2, 8.6), 420)
lamp((door + 0.9, 3.0, -4.2), 160)
shot("doorway_from_room", (door + 0.7, 1.7, 5.2), (door - 0.1, 3.2, 0), 18)
shot("doorway_from_corridor", (door - 0.5, 1.8, -5.6), (door, 3.4, 0), 20)
shot("doorway_arch_close", (door + 1.3, 3.0, 3.0), (door - 0.4, 4.75, 0.3), 26)
shot("doorway_springer_close", (door - 0.3, 3.4, 2.0), (door - 1.75, 4.6, 0.4), 30)
shot("pillars_in_room", (10.4, 1.8, 10.2), (4.2, 3.7, 4.0), 18, (800, 1000))
shot("pillar_capital_5_cell_room", (7.6, 3.6, 2.6), (2 * G, 6.6, 2 * G), 32)
shot("pillar_base_close", (6.3, 1.3, 2.8), (2 * G, 0.55, 2 * G), 32)
clear()
room(6, 6, 2, "cs_pillar_round_7p00")
lamp((3.4, 3.4, 7.0), 520)
lamp((11.0, 3.2, 9.6), 520)
shot("pillar_capital_6_cell_room", (7.8, 3.6, 2.4), (2 * G, 6.5, 2 * G), 32)
clear()
# old and new side by side
back.inputs[1].default_value = 0.6
put("cs_wall_2G_doorway", Matrix.Translation((0, 0, 0)))
put("rebuild/cs_wall_2G_doorway", Matrix.Translation((5.4, 0, 0)))
put("cs_pillar_round", Matrix.Translation((11.2, 0, 0)))
put("rebuild/cs_pillar_round_7p00", Matrix.Translation((13.0, 0, 0)))
put("rebuild/cs_pillar_round_7p10", Matrix.Translation((14.8, 0, 0)))
sun = bpy.data.lights.new("sun", "SUN")
sun.energy, sun.angle = 3.0, 0.1
o = bpy.data.objects.new("sun", sun)
scene.collection.objects.link(o)
o.rotation_euler = Vector((0.7, -0.75, -0.8)).to_track_quat("-Z", "Y").to_euler()
shot("old_and_new", (7.7, 3.4, -17.0), (7.7, 3.4, 0), 34, (1280, 640))
