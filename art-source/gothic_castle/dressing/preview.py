"""Re-imports the exported GLBs and renders contact sheets to preview/."""
import bpy, math, os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.abspath(os.path.join(HERE, "..", "..", "..", "assets", "models", "castle_kit"))
OUT = os.path.join(HERE, "preview")


def scene(bg):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = 24
    s.cycles.use_denoising = True
    w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True
    n = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    n.inputs[0].default_value = (*bg, 1); n.inputs[1].default_value = .9
    for rot, e in (((45, 0, -35), 2.6), ((60, 0, 60), 1.0)):
        l = bpy.data.lights.new("s", "SUN"); l.energy = e; l.angle = .4
        o = bpy.data.objects.new("s", l); s.collection.objects.link(o)
        o.rotation_euler = [math.radians(a) for a in rot]
    return s


def put(name, loc):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(GLB, name + ".glb"))
    for o in set(bpy.data.objects) - before:
        if o.parent is None:
            o.location = Vector(loc)
    cu = bpy.data.curves.new(name, "FONT"); cu.body = name; cu.size = .16; cu.align_x = "CENTER"
    return cu


def label(cu, loc, rot):
    o = bpy.data.objects.new(cu.name, cu); bpy.context.scene.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot
    m = bpy.data.materials.new("lbl"); m.use_nodes = True
    n = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    n.inputs["Base Color"].default_value = (0, 0, 0, 1); cu.materials.append(m)


def backdrop(size, loc, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.scale = (size[0], size[1], 1)
    m = bpy.data.materials.new("bg"); m.use_nodes = True
    n = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    n.inputs["Base Color"].default_value = (.23, .22, .23, 1); n.inputs["Roughness"].default_value = 1
    o.data.materials.append(m)


def render(s, name, target, direction, ortho, res):
    c = bpy.data.cameras.new("c"); c.type = "ORTHO"; c.ortho_scale = ortho
    o = bpy.data.objects.new("c", c); s.collection.objects.link(o); s.camera = o
    d = Vector(direction).normalized()
    o.location = Vector(target) + d * 30
    o.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    s.render.resolution_x, s.render.resolution_y = res
    s.view_settings.view_transform = "Standard"
    s.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)


def floor_sheet(name, rows, dx, dy, ortho, res):
    s = scene((.6, .6, .65))
    backdrop((40, 40), (0, 0, -.002))
    for j, row in enumerate(rows):
        for i, n in enumerate(row):
            x = (i - (len(row) - 1) / 2) * dx
            y = -(j - (len(rows) - 1) / 2) * dy
            label(put(n, (x, y, 0)), (x, y - dy * .44, .01), (0, 0, 0))
    render(s, name, (0, 0, .2), (0, -1, 1.15), ortho, res)


floor_sheet("floor.png", [["prop_rubble_a", "prop_rubble_b", "prop_rubble_c"],
                          ["prop_skull_a", "prop_bones_a", "prop_bones_b"],
                          ["prop_moss_floor_a", "prop_moss_floor_b", "prop_soot_floor_a"],
                          ["prop_rubble_chunk_a", "prop_rubble_chunk_b", "prop_rubble_chunk_c"]], 2.5, 2.0, 9.4, (1600, 1600))
floor_sheet("standing.png", [["prop_brazier_a", "prop_brazier_b", "marker_entrance_a", "marker_objective_a"]],
            2.5, 3.0, 10.2, (1600, 700))

s = scene((.6, .6, .65))
backdrop((14, 8), (0, .012, 0), (math.pi / 2, 0, 0))
for n, x, z in [("prop_banner_a", -5.0, 1.6), ("prop_banner_b", -3.6, 1.6), ("prop_sconce_a", -2.4, .6),
                ("prop_chain_a", -1.4, 1.7), ("prop_chain_c", -.6, 1.7), ("prop_chain_b", 1.0, 1.7),
                ("prop_moss_wall_a", 3.2, 1.3), ("prop_soot_wall_a", 4.9, .7)]:
    label(put(n, (x, -.001, z)), (x, -.02, -1.25), (math.pi / 2, 0, 0))
render(s, "wall.png", (0, 0, .3), (.22, -1, .08), 12.4, (1800, 700))
