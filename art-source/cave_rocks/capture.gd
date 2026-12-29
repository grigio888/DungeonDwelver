extends SceneTree
## A/B capture of the rock dressing: same seed, camera and light in every state.
## Run windowed: godot --path . --disable-vsync --script res://art-source/cave_rocks/capture.gd
## Optional: -- --seed=N

const OUT := "res://art-source/cave_rocks/verification/"
## state name -> [Formations, Rubble, Roof] visibility
const STATES := {
	"before": [false, false, false],
	"walls": [true, true, false],
	"full": [true, true, true],
}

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
	FileAccess.open(OUT + ".gdignore", FileAccess.WRITE).close()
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

	var rocks: Node3D = level.builder.get_node("Rocks")
	for pose: Dictionary in _poses():
		player.global_position = pose["at"]
		rig.rotation.y = pose["yaw"]
		arm.rotation.x = pose["pitch"]
		await _frames(40)
		for state: String in STATES:
			var shown: Array = STATES[state]
			for i in 3:
				rocks.get_child(i).visible = shown[i]
			await _frames(40)
			var m := await _measure(3.0)
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png(OUT + "%s_%s.png" % [pose["name"], state])
			print("MEASURE %s %s %s" % [pose["name"], state, JSON.stringify(m)])

	# Lights-out: only the silhouette aid and ambient remain.
	var first: Dictionary = _poses()[0]
	player.global_position = first["at"]
	rig.rotation.y = first["yaw"]
	arm.rotation.x = first["pitch"]
	player.get_node("torch").visible = false
	for state: String in ["before", "full"]:
		for i in 3:
			rocks.get_child(i).visible = STATES[state][i]
		await _frames(40)
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(OUT + "lightsout_%s.png" % state)
	player.get_node("torch").visible = true

	# 5 s pan at 10 deg/s, a frame every 0.5 s, to look for popping.
	for i in 3:
		rocks.get_child(i).visible = true
	var pan: Dictionary = _poses()[1]
	player.global_position = pan["at"]
	arm.rotation.x = pan["pitch"]
	for step in 11:
		rig.rotation.y = pan["yaw"] + deg_to_rad(5.0 * step)
		await _frames(10)
		await RenderingServer.frame_post_draw
		if step % 2 == 0:
			root.get_texture().get_image().save_png(OUT + "pan_%02d.png" % step)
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
	var mid := (a + b) * 0.5
	var poses: Array[Dictionary] = []
	var add := func(p_name: String, p_at: Vector2, p_dir: Vector2, p_pitch: float) -> void:
		poses.append({"name": p_name, "at": Vector3(p_at.x, 0.05, p_at.y), "yaw": _yaw(p_dir), "pitch": deg_to_rad(p_pitch)})
	add.call("wall", c + Vector2(0.0, -room.size.y * 0.5 + 5.0), Vector2(0, -1), -8.0)
	add.call("grazing", Vector2(room.position.x + 2.2, c.y + 3.0), Vector2(-0.25, -1).normalized(), -5.0)
	add.call("corridor", mid - along * 1.0, along, -12.0)
	add.call("doorway", a - along * 5.0, along, -10.0)
	add.call("up", c, Vector2(1, 0), 18.0)
	return poses
