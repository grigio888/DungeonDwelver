extends SceneTree
## Headless test of scenes/cave_greybox.tscn: determinism, ramp slope, navmesh
## across levels, sealing, rock between stacked spaces, corridor width, a
## scripted walk up the ramp and the ledge drop.
## Run: godot --headless --path . --script res://tests/cave_greybox_test.gd

const SCENE_PATH := "res://scenes/cave_greybox.tscn"
const Generator := preload("res://scripts/dungeon/multi_generator.gd")
const Builder := preload("res://scripts/dungeon/multi_builder.gd")
const CaveSeal := preload("res://tests/cave_seal.gd")

var passed := 0
var failed := 0
var level: Node3D
var player: CharacterBody3D
var space: PhysicsDirectSpaceState3D


func _initialize() -> void:
	await process_frame
	level = load(SCENE_PATH).instantiate()
	root.add_child(level)
	player = level.get_node("Player")
	# The navigation map syncs asynchronously.
	var map: RID = level.get_world_3d().navigation_map
	var waited := 0
	while waited < 300 and (NavigationServer3D.map_get_iteration_id(map) == 0
			or NavigationServer3D.map_get_closest_point(map, level.layout.room_position(3)).distance_to(level.layout.room_position(3)) > 1.0):
		await physics_frame
		waited += 1
	for i in 10:
		await physics_frame
	space = level.get_world_3d().direct_space_state
	if await _run() != true:
		_check(false, "test run did not finish (runtime error?)")
	print("Results: %d passed, %d failed" % [passed, failed])
	level.queue_free()
	await process_frame
	await process_frame
	quit(1 if failed > 0 else 0)


func _check(p_ok: bool, p_label: String) -> void:
	if p_ok:
		passed += 1
		print("  ok   " + p_label)
	else:
		failed += 1
		printerr("  FAIL " + p_label)


func _run() -> bool:
	var layout: RefCounted = level.layout
	var builder: Node3D = level.builder
	var rng := RandomNumberGenerator.new()
	rng.seed = 4242

	# Data rules.
	_check(Generator.clearance_violations(layout, 1.5) == 0, "unconnected pieces keep rock between them")
	_check(Generator.crossings(layout) > 0, "one floor passes over another")
	var steepest := 0.0
	for corridor: Dictionary in layout.corridors:
		steepest = maxf(steepest, corridor["slope_deg"])
	_check(steepest > 15.0 and steepest <= 30.0, "ramp slope %.1f deg in the data" % steepest)
	var mesh_slope := 0.0
	var floor_faces: PackedVector3Array = builder.faces["floor"]
	for t in range(0, floor_faces.size(), 3):
		var n := (floor_faces[t + 1] - floor_faces[t]).cross(floor_faces[t + 2] - floor_faces[t])
		var c := (floor_faces[t] + floor_faces[t + 1] + floor_faces[t + 2]) / 3.0
		# The skirt behind the walls is not walkable.
		if n.length() > 1e-4 and _inside(c) >= 0.0:
			mesh_slope = maxf(mesh_slope, rad_to_deg(acos(clampf(absf(n.normalized().y), 0.0, 1.0))))
	_check(mesh_slope <= 30.0, "steepest floor triangle %.1f deg" % mesh_slope)

	# Determinism.
	_check(builder.open_loops == 0, "wall outlines all close")
	var again := Builder.new()
	root.add_child(again)
	again.build(level.make_layout(level.seed))
	var same: bool = again.walls.vertices == builder.walls.vertices
	for kind: String in builder.faces:
		same = same and again.faces[kind] == builder.faces[kind]
	_check(same and level.make_layout(level.seed).serialize() == layout.serialize(),
			"same seed: identical layout, floor, ceiling, shafts and %d wall vertices" % builder.walls.vertices.size())
	again.queue_free()
	var other := Builder.new()
	root.add_child(other)
	other.build(level.make_layout(level.seed + 1))
	_check(other.walls.vertices != builder.walls.vertices and other.open_loops == 0, "another seed differs")
	other.queue_free()
	await physics_frame
	await physics_frame

	# Points to stand on: floor triangles at least 1 m inside the floor outlines.
	var points: Array[Vector3] = []
	for t in range(0, floor_faces.size(), 3):
		var c := (floor_faces[t] + floor_faces[t + 1] + floor_faces[t + 2]) / 3.0
		if _inside(c) >= 1.0:
			points.append(c)
	_check(points.size() > 1000, "%d sample points inside the cave" % points.size())

	# Sealed: from inside, every ray meets the front of a surface.
	var escaped := 0
	var backs := 0
	const RAYS := 30000
	for k in RAYS:
		var origin := points[rng.randi_range(0, points.size() - 1)] + Vector3.UP * rng.randf_range(0.3, 4.0)
		var lift := rng.randf_range(-0.2, 0.2) if k % 2 == 0 else rng.randf_range(-1.5, 1.5)
		var yaw := rng.randf() * TAU
		var to := origin + Vector3(cos(yaw), lift, sin(yaw)).normalized() * 200.0
		var any := _ray(origin, to, true)
		if any.is_empty():
			escaped += 1
			if escaped <= 5:
				print("    escaped from %s to %s" % [origin, to])
			continue
		var front := _ray(origin, to, false)
		if front.is_empty() or (front["position"] as Vector3).distance_to(any["position"]) > 0.02:
			backs += 1
			if backs <= 5:
				print("    back face at %s from %s" % [any["position"], origin])
	_check(escaped == 0, "no holes: %d of %d rays left the cave" % [escaped, RAYS])
	_check(backs == 0, "no surface seen from behind: %d of %d rays" % [backs, RAYS])
	# Colliders and rendered meshes, from walkable points and at the ledge rim.
	var copies := CaveSeal.add_copies(builder)
	for i in 3:
		await physics_frame
	var seal := CaveSeal.sweep(builder, layout, 4242, 20000)
	copies.free()
	_check(seal["back"] == 0 and seal["escaped"] == 0, "sealed on %d levels: %d back faces, %d escaped of %d rays %s"
			% [seal["levels"], seal["back"], seal["escaped"], seal["rays"], seal["first"]])

	# Ceiling and the rock between stacked spaces.
	var lowest := INF
	var thinnest := INF
	var stacked := 0
	for p in points:
		var up := _ray(p + Vector3.UP * 0.2, p + Vector3.UP * 60.0, true)
		if up.is_empty():
			lowest = -1.0
			continue
		var height: float = up["position"].y - p.y
		lowest = minf(lowest, height)
		# Above the ceiling: is there a floor of the upper level?
		var above := _ray(up["position"] + Vector3.UP * 0.05, up["position"] + Vector3.UP * 30.0, true)
		if not above.is_empty() and p.y < 0.5 and _collider_is(above, "Floor"):
			stacked += 1
			thinnest = minf(thinnest, above["position"].y - up["position"].y)
	_check(lowest >= 4.4, "ceiling at least 4.4 m over the floor (min %.2f)" % lowest)
	_check(stacked > 50 and thinnest >= 1.5, "solid rock between stacked spaces: min %.2f m over %d samples" % [thinnest, stacked])

	# Clear width along every corridor, ramp included.
	var narrowest := INF
	var where := Vector3.ZERO
	for corridor: Dictionary in layout.corridors:
		var path: PackedVector3Array = corridor["path"]
		for i in range(1, path.size() - 1):
			var along := path[i + 1] - path[i - 1]
			var side := Vector3(-along.z, 0.0, along.x).normalized()
			for h: float in [0.6, 1.0, 1.7, 2.0]:
				# On a slope the floor rises toward neither side, so level rays are fair.
				var centre := path[i] + Vector3.UP * h
				var width := 0.0
				for way: float in [-1.0, 1.0]:
					var hit := _ray(centre, centre + side * way * 40.0, true)
					width += centre.distance_to(hit["position"]) if not hit.is_empty() else 40.0
				if width < narrowest:
					narrowest = width
					where = centre
	_check(narrowest >= 3.5, "corridor clear width >= 3.5 m (min %.2f at %s)" % [narrowest, where])

	# Navigation.
	var mesh: NavigationMesh = builder.nav_region.navigation_mesh
	var map: RID = level.get_world_3d().navigation_map
	_check(mesh.get_polygon_count() > 0, "navmesh baked (%d polygons)" % mesh.get_polygon_count())
	var grounded := true
	for v: Vector3 in mesh.get_vertices():
		grounded = grounded and not _ray(v + Vector3.UP * 0.3, v + Vector3.DOWN * 1.0, true).is_empty()
	_check(grounded, "every navmesh vertex has floor under it")
	var data: Array = Generator.walk_distances(layout)["room_dist"]
	for from_id in layout.rooms.size():
		for to_id in layout.rooms.size():
			if from_id == to_id:
				continue
			var goal: Vector3 = layout.room_position(to_id)
			var path := NavigationServer3D.map_get_path(map, layout.room_position(from_id), goal, true)
			if path.is_empty() or path[-1].distance_to(goal) > 1.0:
				_check(false, "navmesh path room %d -> %d" % [from_id, to_id])
	_check(true, "all ordered room pairs tried on the navmesh")
	var out := NavigationServer3D.map_get_path(map, layout.room_position(0), layout.room_position(3), true)
	var back := NavigationServer3D.map_get_path(map, layout.room_position(3), layout.room_position(0), true)
	var out_length := _length(out)
	_check(absf(out_length - data[3]) <= data[3] * 0.1, "navmesh A -> D %.1f m, layout says %.1f m" % [out_length, data[3]])
	_check(_length(back) > data[3] * 0.9, "enemies go back by the ramp, not the ledge (%.1f m)" % _length(back))

	# Walk up the ramp with real key input.
	var frames := await _walk(out)
	_check(player.global_position.distance_to(layout.room_position(3)) < 2.0,
			"player walked A -> B -> ramp -> C -> D in %.1f s, ends at %s" % [frames / 60.0, player.global_position])

	# Walk back down.
	await _walk(back)
	_check(player.global_position.distance_to(layout.room_position(0)) < 2.0, "player walked D -> A down the ramp")

	# Drop through the ledge from several sides.
	var pit: Vector2 = level.PIT
	var centre: Vector2 = layout.rooms[3]["center"]
	var drops := 0
	var tried := 0
	var rig: Node3D = player.get_node("CameraManager")
	for angle: float in [0.0, 1.3, 2.6, 3.9, 5.2]:
		var from: Vector2 = pit + Vector2.from_angle(angle) * 3.0
		if Generator.inside_by(from, layout.rooms[3]["outline"]) < 1.0:
			continue
		tried += 1
		player.global_position = Vector3(from.x, 8.1, from.y)
		player.velocity = Vector3.ZERO
		for i in 10:
			await physics_frame
		var dir := pit - from
		rig.rotation.y = atan2(-dir.x, -dir.y)
		_key(KEY_W, true)
		var frame := 0
		while player.global_position.y > 7.0 and frame < 120:
			await physics_frame
			frame += 1
		_key(KEY_W, false)
		for i in 120:
			await physics_frame
		var at := player.global_position
		if absf(at.y) < 0.2 and player.is_on_floor() and Geometry2D.is_point_in_polygon(Vector2(at.x, at.z), layout.rooms[0]["outline"]):
			drops += 1
		else:
			print("    drop from %s ended at %s" % [from, at])
	_check(tried >= 3 and drops == tried, "ledge drop lands on A's floor: %d/%d approaches" % [drops, tried])
	var up := NavigationServer3D.map_get_path(map, player.global_position, layout.room_position(3), true)
	_check(not up.is_empty() and up[-1].distance_to(layout.room_position(3)) < 1.0, "way back up after dropping")

	# Run at walls while jumping: nobody leaves the cave.
	var out_of_bounds := 0
	const TRIES := 40
	for k in TRIES:
		var p := points[rng.randi_range(0, points.size() - 1)]
		player.global_position = p + Vector3.UP * 0.1
		player.velocity = Vector3.ZERO
		rig.rotation.y = rng.randf() * TAU
		_key(KEY_W, true)
		for frame in 150:
			if frame % 40 == 20:
				_key(KEY_SPACE, true)
				_key(KEY_SPACE, false)
			await physics_frame
		_key(KEY_W, false)
		var at := player.global_position
		if at.y < -0.5 or _ray(at + Vector3.UP * 0.5, at + Vector3.DOWN * 20.0, false).is_empty() \
				or _ray(at + Vector3.UP * 1.0, at + Vector3.UP * 40.0, false).is_empty():
			out_of_bounds += 1
			print("    escaped from %s to %s" % [p, at])
	_check(out_of_bounds == 0, "player contained in %d/%d runs at walls" % [TRIES - out_of_bounds, TRIES])
	return true


## How far a floor point lies inside the layout's floor plan (its own level).
func _inside(p_at: Vector3) -> float:
	var flat := Vector2(p_at.x, p_at.z)
	var best := -INF
	for room: Dictionary in level.layout.rooms:
		if absf(room["floor_y"] - p_at.y) < 1.0:
			best = maxf(best, Generator.inside_by(flat, room["outline"]))
	for corridor: Dictionary in level.layout.corridors:
		var path: PackedVector3Array = corridor["path"]
		for i in path.size() - 1:
			var on := Geometry3D.get_closest_point_to_segment(p_at, path[i], path[i + 1])
			if absf(on.y - p_at.y) < 1.5:
				best = maxf(best, corridor["width"] * 0.5 - flat.distance_to(Vector2(on.x, on.z)))
	return best


func _collider_is(p_hit: Dictionary, p_holder: String) -> bool:
	return (p_hit["collider"] as Node).get_parent().name == p_holder


func _ray(p_from: Vector3, p_to: Vector3, p_back_faces: bool) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(p_from, p_to, 1)
	query.hit_back_faces = p_back_faces
	return space.intersect_ray(query)


func _length(p_path: PackedVector3Array) -> float:
	var total := 0.0
	for i in range(1, p_path.size()):
		total += p_path[i - 1].distance_to(p_path[i])
	return total


## Holds W and steers the camera yaw along the navmesh path. Returns frames.
func _walk(p_path: PackedVector3Array) -> int:
	var rig: Node3D = player.get_node("CameraManager")
	player.get_node("CameraManager/Arm").rotation.x = 0.0
	player.global_position = p_path[0]
	player.velocity = Vector3.ZERO
	var next := 1
	var frames := 0
	_key(KEY_W, true)
	while next < p_path.size() and frames < 60 * 120:
		var delta := p_path[next] - player.global_position
		delta.y = 0.0
		if delta.length() < 0.3:
			next += 1
			continue
		rig.rotation.y = atan2(-delta.x, -delta.z)
		await physics_frame
		frames += 1
	_key(KEY_W, false)
	for i in 20:
		await physics_frame
	return frames


func _key(p_code: Key, p_down: bool) -> void:
	var event := InputEventKey.new()
	event.keycode = p_code
	event.physical_keycode = p_code
	event.pressed = p_down
	Input.parse_input_event(event)
	Input.flush_buffered_events()
