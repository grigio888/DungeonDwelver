"""Camera, light and pictures for checking the mage. Runs inside a background Blender."""
import bpy
from mathutils import Vector

VIEWS = dict(
    front=((0, -4.2, 1.1), (0, 0, .82), 78), fr=((-2.6, -3.2, 1.2), (0, .05, .82), 78), fl=((2.6, -3.2, 1.2), (0, .05, .82), 78), side=((4.2, .1, 1.1), (0, .05, .82), 78),
    back=((0, 4.2, 1.3), (0, 0, .82), 78), bl=((2.6, 3.2, 1.5), (0, .05, .82), 78), br=((-2.6, 3.2, 1.5), (0, .05, .82), 78),
    face=((.12, -1.5, 1.52), (0, 0, 1.53), 200), bb=((-.6, 2.6, 1.6), (0, .05, 1.15), 95),
    legs=((-1.5, -3.0, 1.1), (0, -.05, .38), 85), legs_s=((3.2, -.6, .7), (0, 0, .38), 85), legs_b=((1.3, 3.0, 1.0), (0, .1, .38), 85),
    low=((.6, -4.2, 1.9), (.15, 0, .55), 72), head=((.5, -2.0, 1.55), (0, 0, 1.45), 95), feet=((-1.0, -2.0, .55), (0, -.03, .22), 110), feet_s=((2.3, -.2, .35), (0, -.03, .22), 110), feet_b=((1.0, 2.0, .55), (0, 0, .22), 110), hands=((.5, -2.4, 1.2), (0, -.1, 1.15), 85),
)
KEEP = {"anime girl 3d model", "white robe 3d model", "Mage_Face", "Mage_Hair", "Mage_Hat", "Mage_Boots", "magic crystal staff 3d model"}


def stage(size=460):
    sc = bpy.context.scene
    for o in sc.objects:
        if o.name not in KEEP:
            o.hide_render = True
    cam, sun = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam")), bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
    me = bpy.data.meshes.new("_ground")
    w = bpy.data.objects["Mage_Rig"].matrix_world.translation
    me.from_pydata([(w.x + x, w.y + y, w.z - .001) for x, y in ((-9, -9), (9, -9), (9, 9), (-9, 9))], [], [(0, 1, 2, 3)])
    ground = bpy.data.objects.new("_ground", me)
    mat = bpy.data.materials.new("_ground")
    mat.use_nodes = True
    next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (.16, .19, .24, 1)
    me.materials.append(mat)
    for o in (cam, sun, ground):
        sc.collection.objects.link(o)
    sun.data.energy = 1.9
    sun.rotation_euler = Vector((.45, .8, -.75)).to_track_quat("-Z", "Y").to_euler()
    w = sc.world = bpy.data.worlds.new("_w")
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (.35, .50, .75, 1)
    bg.inputs["Strength"].default_value = .9
    try:
        sc.render.engine = "BLENDER_EEVEE"
    except TypeError as e:
        print(e)
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.eevee.taa_render_samples = 16
    sc.camera = cam


def shot(views, path):
    sc = bpy.context.scene
    base, cam = bpy.data.objects["Mage_Rig"].matrix_world.translation, bpy.data.objects["_cam"]
    for v in views:
        at, to, lens = VIEWS[v]
        cam.location = base + Vector(at)
        cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        sc.render.filepath = f"{path}_{v}.png"
        bpy.ops.render.render(write_still=True)
