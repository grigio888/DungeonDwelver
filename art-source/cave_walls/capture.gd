extends SceneTree
## A/B of the deformed walls: same seed, poses and torch. "before" hides the
## wall mesh, drops its collision and rebuilds the rocks with the pre-wall
## script; "after" is the game as built.
## Run windowed: godot --path . --disable-vsync --script res://art-source/cave_walls/capture.gd
## Optional: -- --seed=N

const OUT := "res://art-source/cave_walls/verification/"
const OLD := "res://art-source/cave_walls/pre_wall_cave_rocks.gd"

var level: Node3D
var player: CharacterBody3D
var rig: Node3D
var arm: SpringArm3D


func _initialize() -> void:
	var seed_value := 1
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--seed="):
			seed_value = int(arg.get_slice("=", 1))
	DirAccess.make_dir_recursive_absolute(OUT)
	FileAccess.open("res://art-source/cave_walls/.gdignore", FileAccess.WRITE).close()
	await process_frame
	DisplayServer.window_set_size(Vector2i(1280, 800))
	root.size = Vector2i(1280, 800)
	level = load("res://scenes/cave_level.tscn").instantiate()
	level.seed = seed_value
	root.add_child(level)
	player = level.get_node("Player")
	rig = player.get_node("CameraManager")
	arm = rig.get_node("Arm")
	level.get_node("HUD").visible = false
	player.gravity_enabled = false
	player.set_physics_process(false)
	rig.set_process_input(false)
	RenderingServer.viewport_set_measure_render_time(root.get_viewport_rid(), true)
	await _frames(90)

	var builder: Node3D = level.builder
	var walls: Node3D = builder.get_node("Walls")
	var rocks: Node3D = builder.get_node("Rocks")
	var old_rocks: Node3D = load(OLD).build(level.layout, builder.raster, builder.roof)
	old_rocks.name = "OldRocks"
	builder.add_child(old_rocks)

	for pose: Dictionary in _poses():
		for state: String in ["before", "after"]:
			var after := state == "after"
			walls.visible = after
			rocks.visible = after
			old_rocks.visible = not after
			for body: StaticBody3D in walls.get_children():
				body.collision_layer = 1 if after else 0
			player.global_position = pose["at"]
			rig.rotation.y = pose["yaw"]
			arm.rotation.x = pose["pitch"]
			await _frames(60)
			var m := await _measure(3.0)
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png(OUT + "%s_%s.png" % [pose["name"], state])
			print("MEASURE %s %s %s" % [pose["name"], state, JSON.stringify(m)])
	quit()


func _frames(p_count: int) -> void:
	for i in p_count:
		await process_frame


func _measure(p_seconds: float) -> Dictionary:
	var frame: Array[float] = []
	var gpu: Array[float] = []
	var cpu: Array[float] = []
	var vp := root.get_viewport_rid()
	var start := Time.get_ticks_usec()
	var last := start
	var torch: Node3D = player.get_node("torch")
	var home := torch.position
	var tick := 0
	while Time.get_ticks_usec() - start < p_seconds * 1e6:
		# A static omni shadow is cached; in play the torch moves every frame.
		tick += 1
		torch.position = home + Vector3(0.0005 * (tick % 2), 0.0, 0.0)
		await process_frame
		var now := Time.get_ticks_usec()
		frame.append((now - last) / 1000.0)
		last = now
		gpu.append(RenderingServer.viewport_get_measured_render_time_gpu(vp))
		cpu.append(RenderingServer.viewport_get_measured_render_time_cpu(vp))
	torch.position = home
	for list: Array in [frame, gpu, cpu]:
		list.sort()
	var info := func(p_type: int, p_info: int) -> int:
		return RenderingServer.viewport_get_render_info(vp, p_type, p_info)
	return {
		"frame_ms": snappedf(frame[frame.size() / 2], 0.01), "frame_p99_ms": snappedf(frame[int(frame.size() * 0.99)], 0.01),
		"gpu_ms": snappedf(gpu[gpu.size() / 2], 0.01), "cpu_ms": snappedf(cpu[cpu.size() / 2], 0.01),
		"draws": info.call(RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME),
		"tris": info.call(RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME),
		"shadow_draws": info.call(RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME),
		"shadow_tris": info.call(RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME),
	}


## Camera yaw looks along -Z at 0.
func _yaw(p_dir: Vector2) -> float:
	return atan2(-p_dir.x, -p_dir.y)


func _poses() -> Array[Dictionary]:
	var layout: RefCounted = level.layout
	var room: Rect2 = layout.rooms[layout.entrance_id]["rect"]
	var c := room.get_center()
	var corridor: Dictionary = {}
	for item: Dictionary in layout.corridors:
		if item["a"] == layout.entrance_id or item["b"] == layout.entrance_id:
			corridor = item
			break
	var a: Vector2 = corridor["portal_a"]
	var b: Vector2 = corridor["portal_b"]
	var along := (b - a).normalized()
	var side := along.orthogonal()
	var mid := (a + b) * 0.5
	var poses: Array[Dictionary] = []
	var add := func(p_name: String, p_at: Vector2, p_dir: Vector2, p_pitch: float) -> void:
		poses.append({"name": p_name, "at": Vector3(p_at.x, 0.05, p_at.y), "yaw": _yaw(p_dir), "pitch": deg_to_rad(p_pitch)})
	add.call("room_wall", c + Vector2(0.0, -room.size.y * 0.5 + 5.0), Vector2(0, -1), -8.0)
	add.call("room_grazing", Vector2(room.position.x + 2.2, c.y + 3.0), Vector2(-0.25, -1).normalized(), -5.0)
	add.call("corridor", mid - along * 1.0, along, -12.0)
	add.call("corridor_grazing", mid - along * 3.0 + side * 0.8, (along + side * 0.3).normalized(), -6.0)
	add.call("doorway", a - along * 5.0, along, -10.0)
	return poses
