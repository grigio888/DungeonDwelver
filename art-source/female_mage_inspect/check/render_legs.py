import bpy, mathutils

OUT = "/var/home/ps5/Desktop/testing/art-source/female_mage_inspect/renders/legs_check"
sc = bpy.context.scene
colors = {"Body": (0.55, 0.55, 0.55, 1), "Right leg": (0.9, 0.2, 0.2, 1), "Left leg": (0.2, 0.4, 0.9, 1)}
sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light, sh.color_type, sh.show_cavity = "STUDIO", "OBJECT", True
sc.render.resolution_x, sc.render.resolution_y = 700, 900
sc.view_settings.view_transform = "Standard"
cam = bpy.data.cameras.new("c")
cam.type = "ORTHO"
c = bpy.data.objects.new("c", cam)
sc.collection.objects.link(c)
sc.camera = c
for o in sc.objects:
    if o.type == "MESH":
        o.hide_set(False)
        o.color = colors.get(o.name, (0.5, 0.5, 0.5, 1))


def shot(name, names, direction, z, scale):
    for o in sc.objects:
        if o.type == "MESH":
            o.hide_render = o.name not in names
    d = mathutils.Vector(direction).normalized()
    cam.ortho_scale = scale
    c.location = mathutils.Vector((0, 0, z)) + d * 4
    c.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = f"{OUT}/{name}.png"
    bpy.ops.render.render(write_still=True)


legs = ["Right leg", "Left leg"]
shot("legs_front", legs, (0, -1, 0), -0.56, 1.0)
shot("legs_side", legs, (-1, 0, 0), -0.56, 1.0)
shot("body_front", ["Body"], (0, -1, 0), 0.0, 2.1)
shot("body_below", ["Body"], (0, -0.6, -1), -0.6, 1.3)
