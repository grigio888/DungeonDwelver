extends SceneTree
## Saves stills of scenes/cave_greybox.tscn from fixed cameras. Needs a window.
## Run: godot --path . --display-driver x11 --script res://tests/cave_greybox_stills.gd
## Optional: -- --out=DIR (default res://.godot/greybox_stills).

var level: Node3D


func _initialize() -> void:
	var out := "res://.godot/greybox_stills"
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--out="):
			out = arg.get_slice("=", 1)
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(out))
	root.size = Vector2i(1280, 720)
	level = load("res://scenes/cave_greybox.tscn").instantiate()
	root.add_child(level)
	await process_frame
	Input.set_mouse_mode(Input.MOUSE_MODE_VISIBLE)
	level.get_node("Player").visible = false
	level.get_node("Player/torch").visible = false
	level.get_node("Player/edge_fill").visible = false
	var camera := Camera3D.new()
	camera.fov = 80.0
	root.add_child(camera)
	camera.make_current()
	var env: Environment = level.get_node("WorldEnvironment").environment
	env.ambient_light_energy = 0.5
	var ceiling: Node3D = level.builder.get_node("Ceiling")

	# name, eye, target, orthogonal size (0 = perspective), near plane,
	# ceiling shown
	var shots := [
		["1_plan_cutaway", Vector3(40, 90, 36), Vector3(40, 0, 35.9), 78.0, 0.05, false],
		["2_oblique_cutaway", Vector3(-6, 46, 86), Vector3(38, 2, 34), 0.0, 0.05, false],
		["3_ramp_from_bottom", Vector3(63.0, 2.0, 27.0), Vector3(64.0, 5.0, 42.0), 0.0, 0.05, true],
		["4_ramp_from_top", Vector3(61.0, 10.2, 54.0), Vector3(65.0, 3.0, 34.0), 0.0, 0.05, true],
		["5_lower_under_crossing", Vector3(45.0, 1.8, 18.5), Vector3(32.0, 1.6, 27.0), 0.0, 0.05, true],
		["6_upper_over_crossing", Vector3(36.5, 9.8, 36.0), Vector3(36.0, 9.0, 18.0), 0.0, 0.05, true],
		["7_ledge_from_above", Vector3(22.0, 11.2, 15.0), Vector3(16.5, 6.0, 20.5), 0.0, 0.05, true],
		["8_ledge_from_below", Vector3(12.0, 1.7, 25.0), Vector3(17.5, 7.0, 19.0), 0.0, 0.05, true],
		["9_section_at_crossing", Vector3(14.0, 6.0, 25.0), Vector3(40.0, 6.0, 25.0), 26.0, 22.0, true],
	]
	for shot: Array in shots:
		ceiling.visible = shot[5]
		camera.projection = Camera3D.PROJECTION_ORTHOGONAL if shot[3] > 0.0 else Camera3D.PROJECTION_PERSPECTIVE
		if shot[3] > 0.0:
			camera.size = shot[3]
		camera.near = shot[4]
		env.background_color = Color(0.12, 0.02, 0.16) if shot[3] > 0.0 else Color.BLACK
		var up := Vector3.FORWARD if absf((shot[2] - shot[1]).normalized().y) > 0.99 else Vector3.UP
		camera.look_at_from_position(shot[1], shot[2], up)
		for i in 8:
			await process_frame
		await RenderingServer.frame_post_draw
		var path: String = out.path_join(shot[0] + ".png")
		root.get_texture().get_image().save_png(path)
		print("saved " + path)
	print("draw calls %d, primitives %d" % [RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)])
	quit()
