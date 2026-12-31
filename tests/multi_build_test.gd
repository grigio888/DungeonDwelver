extends SceneTree
## Builds caves through multi_cave.gd (as cave_level does) and checks the real
## 3D result: every room, the objective and the way back to the extraction on
## the navmesh, navmesh walk within 10% of the difficulty target, closed wall
## outlines, and no holes or back faces from walkable positions on any level
## (cave_seal.gd), also on extra maps with many ledges. Slow (about 5 s a map).
## Run: godot --headless --path . --script res://tests/multi_build_test.gd
## Optional: -- --seeds=N (per difficulty, default 3) --first=S --type=castle

const Generator := preload("res://scripts/dungeon/multi_generator.gd")
const Cave := preload("res://scripts/dungeon/multi_cave.gd")
const Builder := preload("res://scripts/dungeon/multi_builder.gd")
const CaveSeal := preload("res://tests/cave_seal.gd")
const DIFFICULTIES: Array[float] = [0.0, 0.25, 0.5, 0.75, 1.0]
## Random sealing rays a map, plus CaveSeal.RIM_RAYS per ledge.
const RAYS := 6000
## [seed, difficulty] of layouts with several ledge openings, the hardest places
## to seal.
const LEDGE_MAPS := [[5, 0.25], [5, 0.5], [23, 0.75], [17, 1.0]]
const CASTLE_LEDGE_MAPS := [[36, 0.25], [4, 0.5], [5, 0.75], [5, 1.0]]

var passed := 0
var failed := 0


func _initialize() -> void:
	await process_frame
	var seeds := 3
	var first := 1
	var type_name := "cave"
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--type="):
			type_name = arg.get_slice("=", 1)
		elif arg.begins_with("--seeds="):
			seeds = int(arg.get_slice("=", 1))
		elif arg.begins_with("--first="):
			first = int(arg.get_slice("=", 1))
	var cave: Resource = load("res://resources/dungeon/%s.tres" % type_name)
	var castle := type_name == "castle"
	var made_by: Script = load("res://scripts/dungeon/castle/castle_dungeon.gd") if castle else Cave
	var against_target: Array[float] = []
	var build_ms: Array[float] = []
	var triangles := 0
	var rejected := 0
	for d in DIFFICULTIES:
		for s in range(first, first + seeds):
			var tag := "d=%.2f seed=%d" % [d, s]
			var made: Dictionary = made_by.create(root, s, cave, d)
			var layout: RefCounted = made["layout"]
			rejected += made["rejected"].size()
			if layout == null:
				_check(false, tag + " built: " + made["error"])
				continue
			var builder: Node3D = made["builder"]
			await _synced(builder, layout)
			var map: RID = builder.get_world_3d().navigation_map

			_check(builder.open_loops == 0, tag + " wall outlines close")
			var from: Vector3 = layout.room_position(layout.entrance_id)
			var unreachable := 0
			var walked := 0.0
			for room in layout.rooms.size():
				if room == layout.entrance_id:
					continue
				var goal: Vector3 = layout.room_position(room)
				var path := NavigationServer3D.map_get_path(map, from, goal, true)
				if path.is_empty() or path[-1].distance_to(goal) > 1.0:
					unreachable += 1
				if room == layout.objective_id:
					for i in range(1, path.size()):
						walked += path[i - 1].distance_to(path[i])
			_check(unreachable == 0, tag + " every room on the navmesh (%d not)" % unreachable)
			var home := NavigationServer3D.map_get_path(map, layout.room_position(layout.objective_id), from, true)
			_check(not home.is_empty() and home[-1].distance_to(from) < 1.0, tag + " way back to the extraction")
			var target: float = layout.params["path_target_m"]
			_check(absf(walked - target) <= target * 0.1, tag + " navmesh walk %.1f m, target %.0f m" % [walked, target])
			against_target.append(walked / target)
			await _sealed(tag, layout, builder, s)
			var total := 0.0
			for ms: float in builder.timings.values():
				total += ms
			build_ms.append(total)
			var count: int = 0 if castle else builder.walls.base.size() * (builder.walls.ROW_COUNT - 1) * 2
			for kind: String in builder.faces:
				count += builder.faces[kind].size() / 3
			triangles = maxi(triangles, count)
			print("%s navmesh %.1f m, target %.0f m, build %.0f ms" % [tag, walked, target, total])
			builder.free()
			for i in 3:
				await physics_frame
	for entry: Array in (CASTLE_LEDGE_MAPS if castle else LEDGE_MAPS):
		var tag := "d=%.2f seed=%d" % [entry[1], entry[0]]
		var generator: Script = load("res://scripts/dungeon/castle/castle_generator.gd") if castle else Generator
		var layout: RefCounted = generator.generate(entry[0], cave, entry[1])["layout"]
		_check(layout != null and layout.ledges.size() > 0, tag + " still has ledges")
		if layout == null:
			continue
		var builder_script: Script = load("res://scripts/dungeon/castle/castle_builder.gd") if castle else Builder
		var builder: Node3D = builder_script.new()
		root.add_child(builder)
		builder.build(layout)
		await _sealed(tag, layout, builder, entry[0])
		var again: Node3D = builder_script.new()
		root.add_child(again)
		again.build(layout)
		_check(again.faces == builder.faces and (castle or again.walls.vertices == builder.walls.vertices),
				tag + " same seed, same geometry")
		again.free()
		builder.free()
		for i in 3:
			await physics_frame
	against_target.sort()
	build_ms.sort()
	print("%d maps, %d rejected and rebuilt: navmesh/target %.3f..%.3f, build ms median %.0f max %.0f, max triangles %d"
			% [against_target.size(), rejected, against_target[0], against_target[-1], build_ms[build_ms.size() / 2], build_ms[-1], triangles])
	print("Results: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


func _check(p_ok: bool, p_label: String) -> void:
	if p_ok:
		passed += 1
	else:
		failed += 1
		printerr("  FAIL " + p_label)


## The navigation map syncs asynchronously: wait until this cave's entrance and
## objective are both on it.
func _synced(p_builder: Node3D, p_layout: RefCounted) -> void:
	var map: RID = p_builder.get_world_3d().navigation_map
	var region: RID = p_builder.nav_region.get_rid()
	for frame in 1200:
		await physics_frame
		var there := NavigationServer3D.map_get_iteration_id(map) > 0
		for room: int in [p_layout.entrance_id, p_layout.objective_id]:
			var at: Vector3 = p_layout.room_position(room)
			# On this build's region: the map may still hold the last map's mesh.
			there = there and NavigationServer3D.map_get_closest_point(map, at).distance_to(at) < 1.0 \
					and NavigationServer3D.map_get_closest_point_owner(map, at) == region
		if there:
			break
		# The map syncs on another thread: give it wall time, not just frames.
		OS.delay_msec(5)
	for i in 20:
		await physics_frame


## No ray from a walkable position may leave the cave or meet a surface from
## behind, on the colliders or on the rendered meshes.
func _sealed(p_tag: String, p_layout: RefCounted, p_builder: Node3D, p_seed: int) -> void:
	var copies := CaveSeal.add_copies(p_builder)
	for i in 3:
		await physics_frame
	var seal := CaveSeal.sweep(p_builder, p_layout, p_seed, RAYS, 4.0)
	copies.free()
	_check(seal["back"] == 0 and seal["escaped"] == 0, "%s sealed: %d back faces, %d escaped of %d rays %s"
			% [p_tag, seal["back"], seal["escaped"], seal["rays"], seal["first"]])
