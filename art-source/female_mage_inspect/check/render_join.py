import bpy, mathutils

OUT = "/var/home/ps5/Desktop/testing/art-source/female_mage_inspect/renders/staff_check"
sc = bpy.context.scene
s = bpy.data.objects["Staff"]
for o in sc.objects:
    o.hide_render = o != s
sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light, sh.color_type, sh.show_cavity = "STUDIO", "SINGLE", False
sh.single_color = (0.6, 0.6, 0.6)
sc.render.resolution_x, sc.render.resolution_y = 500, 900
sc.view_settings.view_transform = "Standard"
cam = bpy.data.cameras.new("c")
cam.type, cam.ortho_scale = "ORTHO", 0.6
c = bpy.data.objects.new("c", cam)
sc.collection.objects.link(c)
sc.camera = c
target = mathutils.Vector((0.435, -0.275, -0.05))
for name, d in (("front", (0, -1, 0)), ("side", (-1, 0, 0))):
    c.location = target + mathutils.Vector(d) * 3
    c.rotation_euler = (-mathutils.Vector(d)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = f"{OUT}/join_{name}.png"
    bpy.ops.render.render(write_still=True)
