"""Assemble the 8 m stair corridor from the exported GLBs (KIT section 5 recipe),
ray-cast the headroom over the generator's ramp line and render two views.

blender -b --factory-startup --python check_stair_corridor.py
"""

import math
import os

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "assets", "models", "castle_kit"))
OUT = os.path.join(HERE, "previews")
G, W, LEVEL, CELLS, SPRING = 2.3, 4.6, 8.0, 8, 5.2
RISE = LEVEL / CELLS
LIBRARY = {}


def load(name):
    if name not in LIBRARY:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(KIT, name + ".glb"))
        new = set(bpy.data.objects) - before
        vis = next(o for o in new if o.type == "MESH" and "colonly" not in o.name)
        mesh = vis.data
        mesh.transform(vis.matrix_world)
        for o in new:
            bpy.data.objects.remove(o)
        LIBRARY[name] = mesh
    return LIBRARY[name]


def place(name, xyz, turn=0, tag=""):
    ob = bpy.data.objects.new(name + tag, load(name))
    ob.matrix_world = Matrix.Translation(xyz) @ Matrix.Rotation(math.radians(turn), 4, "Z")
    bpy.context.scene.collection.objects.link(ob)
    return ob


def cell(y, z):
    """Walls and vault of one corridor cell, floor/base height z."""
    place("cs_wall_2p3", (0, y + G, z), -90, "_left")
    place("cs_wall_2p3", (W, y, z), 90, "_right")
    place("cs_vault_barrel_2p3", (W, y, z), 90, "_vault")


bpy.ops.wm.read_factory_settings(use_empty=True)
# lower landing (y -2.3..0), flight (0..18.4), upper landing (18.4..20.7)
for y, z in ((-G, 0.0), (CELLS * G, LEVEL)):
    for x in (0, G):
        place("cs_floor_flag_2p3", (x, y, z))
    cell(y, z)
for k in range(CELLS):
    place("stair_flight_2p3", (0, k * G, k * RISE))
    cell(k * G, (k + 1) * RISE)
    place("stair_vault_riser", (0, k * G, k * RISE))
bpy.context.view_layer.update()

verts, faces = [], []
for ob in bpy.context.scene.collection.objects:
    base = len(verts)
    verts += [ob.matrix_world @ v.co for v in ob.data.vertices]
    faces += [[base + i for i in p.vertices] for p in ob.data.polygons]
tree = BVHTree.FromPolygons(verts, faces)


def floor_at(y):
    return min(max(y / (CELLS * G), 0.0), 1.0) * LEVEL


worst = (99.0, None)
misses = 0
for xi in range(29):
    x = 0.56 + 3.48 * xi / 28
    for yi in range(1, 1150):
        y = -G + (CELLS + 2) * G * yi / 1150
        start = Vector((x, y, floor_at(y) + 0.15))
        hit = tree.ray_cast(start, Vector((0, 0, 1)))[0]
        if hit is None:
            misses += 1
        elif hit.z - floor_at(y) < worst[0]:
            worst = (hit.z - floor_at(y), (round(x, 2), round(y, 2)))
# holes in the ceiling seen from a walker looking forward and up
leaks = total = 0
for yi in range(0, CELLS + 1):
    y = yi * G - 1.0
    eye = Vector((2.3, y, floor_at(y) + 1.7))
    for a in range(-30, 31, 3):
        for b in range(5, 70, 3):
            d = Vector((math.tan(math.radians(a)), 1.0, math.tan(math.radians(b)))).normalized()
            hit = tree.ray_cast(eye, d)[0]
            total += 1
            leaks += hit is None and eye.y + d.y * 30 < (CELLS + 1) * G
print(f"HEADROOM min {worst[0]:.2f} m at {worst[1]}, upward misses {misses}, "
      f"forward leaks {leaks}/{total}")

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 1100, 720
scene.world = bpy.data.worlds.new("w")
scene.world.use_nodes = True
bg = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.5, 0.52, 0.58, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam


def shot(name, pos, target, lens=50, ortho=0):
    cam.location = pos
    cam.data.type = "ORTHO" if ortho else "PERSP"
    cam.data.ortho_scale = ortho or 1
    cam.data.lens = lens
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)


lights = []
for k in range(-1, CELLS + 2, 2):
    lamp = bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "POINT"))
    lamp.data.energy = 180
    lamp.location = (2.3, k * G + 1.1, floor_at(k * G) + 4.0)
    scene.collection.objects.link(lamp)
    lights.append(lamp)
shot("corridor_inside", (2.3, -2.0, 1.9), (2.3, 9.0, 5.0), lens=18)
for ob in list(scene.collection.objects):
    if ob.name.endswith("_left"):
        ob.hide_render = True
shot("corridor_section", (-40, 9.2, 6.5), (2.3, 9.2, 6.5), ortho=26)
