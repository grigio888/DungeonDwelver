"""Quick preview renders of the mage without touching the user's scene settings. Runs inside Blender.

    g = {}; exec(open(".../preview.py").read(), g); g["shots"]("tag", [("front", (0, -1.5, 1.53), (0, 0, 1.53), 115)])
"""
import bpy
from mathutils import Vector

OUT = "/var/home/ps5/Desktop/testing/art-source/tripo/preview/"
MAGE = ("anime girl 3d model", "white robe 3d model", "Mage_Face", "Mage_Hair")


def shots(tag, views, objs=MAGE, res=480):
    """views: (name, camera position, look-at point, lens in mm), measured from where she stands."""
    main = bpy.context.scene
    base = bpy.data.objects["Mage_Rig"].matrix_world.translation.copy()     # she doesn't stand at the origin
    sc = bpy.data.scenes.new("_preview")
    made = []
    try:
        sc.frame_set(main.frame_current)
        for n in objs:
            if n in bpy.data.objects:
                sc.collection.objects.link(bpy.data.objects[n])
        cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
        sun = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
        made += [cam, sun]
        for o in made:
            sc.collection.objects.link(o)
        sun.data.energy = 1.9
        sun.rotation_euler = Vector((.45, .8, -.75)).to_track_quat("-Z", "Y").to_euler()
        world = sc.world = bpy.data.worlds.new("_world")
        world.use_nodes = True
        bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
        if bg:
            bg.inputs["Color"].default_value = (.62, .64, .68, 1)
            bg.inputs["Strength"].default_value = .75
        try:
            sc.render.engine = "BLENDER_EEVEE"
        except TypeError:
            sc.render.engine = main.render.engine
        sc.view_settings.view_transform = "Standard"
        sc.render.resolution_x = sc.render.resolution_y = res
        sc.render.resolution_percentage = 100
        sc.render.image_settings.file_format = "PNG"
        sc.camera = cam
        cam.data.clip_start = .01
        if hasattr(sc.eevee, "taa_render_samples"):
            sc.eevee.taa_render_samples = 16
        for name, at, to, lens in views:
            cam.location = base + Vector(at)
            cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
            cam.data.lens = lens
            sc.render.filepath = f"{OUT}{tag}_{name}.png"
            bpy.ops.render.render(write_still=True, scene=sc.name)
    finally:
        world = sc.world
        bpy.data.scenes.remove(sc)
        for o in made:
            d = o.data
            bpy.data.objects.remove(o)
            (bpy.data.cameras if isinstance(d, bpy.types.Camera) else bpy.data.lights).remove(d)
        if world:
            bpy.data.worlds.remove(world)
