extends SceneTree
## Geometry checks on every rock vertex, independent of the placement code:
## determinism, protrusion past the deformed wall surface,
## doorway clearance and camera-to-rock distance.
## Needs a real renderer: --headless stores no MultiMesh transforms.
## Run: godot --path . --fixed-fps 60 --script res://art-source/cave_rocks/check_rocks.gd

const Rocks := preload("res://scripts/dungeon/cave_rocks.gd")
const CAMERA_POSES := 1500


func _initialize() -> void:
	if DisplayServer.get_name() == "headless":
		printerr("check_rocks needs a real renderer")
		quit(1)
		return
	await process_frame
	for seed_value: int in [1, 2, 7]:
		await _check_seed(seed_value)
	quit()


func _check_seed(p_seed: int) -> void:
	var level: Node3D = load("res://scenes/cave_level.tscn").instantiate()
	level.seed = p_seed
	root.add_child(level)
	for i in 10:
		await physics_frame
	var builder: Node3D = level.builder
	var raster: RefCounted = builder.raster
	var rocks: Node3D = builder.get_node("Rocks")

	var again: Node3D = Rocks.build(level.layout, raster, builder.roof, builder.walls)
	print("seed %d deterministic: %s" % [p_seed, _signature(rocks) == _signature(again)])
	again.free()

	var triangles: Array = []
	for holder in rocks.get_children():
		var worst := 0.0
		var lowest := INF
		var door := INF
		var count := 0
		var over := 0
		var total := 0
		for instance: MultiMeshInstance3D in holder.get_children():
			if not String(instance.name).ends_with("LOD0"):
				continue
			var mesh: Mesh = instance.multimesh.mesh
			var faces := mesh.get_faces()
			var vertices: PackedVector3Array = mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
			count += instance.multimesh.instance_count
			for n in instance.multimesh.instance_count:
				var world := instance.transform * instance.multimesh.get_instance_transform(n)
				triangles.append([world.origin, world * faces])
				for local in vertices:
					var v := world * local
					if holder.name == "Roof":
						var roof_y: float = Rocks._sample(builder.roof["heights"], raster, v.x, v.z)
						if not is_nan(roof_y):
							worst = maxf(worst, roof_y - v.y)
						lowest = minf(lowest, v.y)
						continue
					var depth := Rocks.protrusion(builder.walls, v)
					worst = maxf(worst, depth)
					total += 1
					over += int(depth > 0.4)
					for corridor: Dictionary in level.layout.corridors:
						for key: String in ["portal_a", "portal_b"]:
							if v.y < 2.5:
								door = minf(door, Vector2(v.x, v.z).distance_to(corridor[key]))
		if holder.name == "Roof":
			print("  Roof instances %d, max drop below roof %.2f m, lowest point %.2f m" % [count, worst, lowest])
		else:
			print("  %s instances %d, max protrusion %.2f m, vertices over 0.40 m: %d of %d, nearest to a doorway centre %.2f m (jambs at 2.00)" % [holder.name, count, worst, over, total, door])

	await _check_camera(level, raster, triangles)
	level.queue_free()
	await process_frame
	await process_frame


func _signature(p_rocks: Node3D) -> String:
	var parts := PackedStringArray()
	for holder in p_rocks.get_children():
		for instance: MultiMeshInstance3D in holder.get_children():
			parts.append(String(instance.name) + var_to_str(instance.multimesh.buffer))
	return "".join(parts).sha256_text()


func _check_camera(p_level: Node3D, p_raster: RefCounted, p_triangles: Array) -> void:
	var player: CharacterBody3D = p_level.get_node("Player")
	var rig: Node3D = player.get_node("CameraManager")
	var arm: SpringArm3D = rig.get_node("Arm")
	var camera: Camera3D = arm.get_node("Camera3D")
	player.set_physics_process(false)
	# Poses hugging walls are the risky ones, so sample floor next to rock.
	var spots: Array[Vector2] = []
	for j in range(1, p_raster.count - 1):
		for i in range(1, p_raster.count - 1):
			var flat := true
			for dy in range(-1, 2):
				for dx in range(-1, 2):
					flat = flat and p_raster.is_open(i + dx, j + dy)
			if flat:
				spots.append(p_raster.origin + Vector2(i, j) * p_raster.spacing)
	var rng := RandomNumberGenerator.new()
	rng.seed = 99
	var nearest := INF
	var near_count := 0
	var clip_count := 0
	var wall_clip := 0
	var poses := 0
	var sphere := SphereShape3D.new()
	sphere.radius = 0.25
	var query := PhysicsShapeQueryParameters3D.new()
	query.shape = sphere
	query.collision_mask = 1
	for k in CAMERA_POSES:
		var at := spots[rng.randi_range(0, spots.size() - 1)] + Vector2(rng.randf_range(-0.4, 0.4), rng.randf_range(-0.4, 0.4))
		# The capsule must fit: a pose inside a wall is not reachable in play.
		var fits := true
		for y: float in [0.6, 1.0, 1.5, 2.0]:
			fits = fits and p_level.builder.walls.front_distance(Vector3(at.x, y, at.y)) >= 0.55
		if not fits:
			continue
		poses += 1
		player.global_position = Vector3(at.x, 0.05, at.y)
		rig.rotation.y = rng.randf() * TAU
		arm.rotation.x = rng.randf_range(deg_to_rad(-60.0), deg_to_rad(40.0))
		for i in 3:
			await physics_frame
		var eye := camera.global_position
		query.transform = Transform3D(Basis(), eye)
		# Walls and roof only: sphere queries report false hits on the terrain heightfield.
		for hit: Dictionary in p_level.get_world_3d().direct_space_state.intersect_shape(query, 8):
			if hit["collider"] is StaticBody3D:
				wall_clip += 1
				break
		var distance := INF
		for entry: Array in p_triangles:
			if (entry[0] as Vector3).distance_squared_to(eye) > 16.0:
				continue
			var faces: PackedVector3Array = entry[1]
			for f in range(0, faces.size(), 3):
				distance = minf(distance, _triangle_distance(eye, faces[f], faces[f + 1], faces[f + 2]))
		nearest = minf(nearest, distance)
		near_count += int(distance < 0.44)
		clip_count += int(distance < 0.25)
	print("  camera poses %d: nearest rock %.2f m, within 0.44 m (near-plane corner) %d, within 0.25 m (near plane) %d" % [poses, nearest, near_count, clip_count])
	print("  camera within 0.25 m of wall or roof collision: %d" % wall_clip)


func _triangle_distance(p: Vector3, a: Vector3, b: Vector3, c: Vector3) -> float:
	var normal := (b - a).cross(c - a)
	if normal.length_squared() > 1e-10:
		normal = normal.normalized()
		var projected := p - normal * (p - a).dot(normal)
		var s1 := (b - a).cross(projected - a).dot(normal)
		var s2 := (c - b).cross(projected - b).dot(normal)
		var s3 := (a - c).cross(projected - c).dot(normal)
		if s1 >= 0.0 and s2 >= 0.0 and s3 >= 0.0:
			return absf((p - a).dot(normal))
	return minf(p.distance_to(Geometry3D.get_closest_point_to_segment(p, a, b)),
			minf(p.distance_to(Geometry3D.get_closest_point_to_segment(p, b, c)),
			p.distance_to(Geometry3D.get_closest_point_to_segment(p, c, a))))
