extends SceneTree
## Rays against the castle's ART, as drawn (back faces let a ray through):
## no sight through the floor, nothing over a balcony opening (the vault's curb,
## which was made to line it, may reach CURB_M in), nothing new over a flight,
## and each balcony's way through as wide to the eye as to the body. godot --headless --script res://tests/castle_art_floor_test.gd
## Optional: -- --seeds=N (per difficulty, default 2) --first=S --rays=N

const Castle := preload("res://scripts/dungeon/castle/castle_dungeon.gd")
const Kit := preload("res://scripts/dungeon/castle/castle_stone_kit.gd")

const DIFFICULTIES: Array[float] = [0.05, 0.5, 1.0]
const ART := 1 << 9
## A hit this far under the walked surface is a way through it.
const SUNK_M := 0.15
const CURB_M := 0.35
const NUDGE_M := 0.002

var passed := 0
var failed := 0


func _initialize() -> void:
	await process_frame
	var seeds := 2
	var first := 1
	var rays := 30000
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--seeds="):
			seeds = int(arg.get_slice("=", 1))
		elif arg.begins_with("--first="):
			first = int(arg.get_slice("=", 1))
		elif arg.begins_with("--rays="):
			rays = int(arg.get_slice("=", 1))
	var type: Resource = load("res://resources/dungeon/castle.tres")
	for d in DIFFICULTIES:
		for s in range(first, first + seeds):
			await _map("d=%.2f seed=%d" % [d, s], type, s, d, rays)
	print("Results: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


func _check(p_ok: bool, p_what: String) -> void:
	if p_ok:
		passed += 1
	else:
		failed += 1
		print("  FAIL " + p_what)


func _map(p_tag: String, p_type: Resource, p_seed: int, p_difficulty: float, p_rays: int) -> void:
	var world := Node3D.new()
	root.add_child(world)
	var made := Castle.create(world, p_seed, p_type, p_difficulty, Callable(), Kit)
	if made["layout"] == null:
		_check(false, p_tag + " built: " + made["error"])
		world.free()
		return
	var builder: Node3D = made["builder"]
	var layout: RefCounted = made["layout"]
	_collide_art(builder, world)
	for i in 3:
		await physics_frame
	var space := world.get_world_3d().direct_space_state

	# Walked surfaces, by area.
	var triangles: Array = []
	var areas := PackedFloat32Array()
	var total := 0.0
	for kind: String in ["floor", "ramp"]:
		var faces: PackedVector3Array = builder.faces[kind]
		for i in range(0, faces.size(), 3):
			total += (faces[i + 1] - faces[i]).cross(faces[i + 2] - faces[i]).length() * 0.5
			areas.append(total)
			triangles.append([faces[i], faces[i + 1], faces[i + 2], kind])
	var rng := RandomNumberGenerator.new()
	rng.seed = p_seed
	var half: float = layout.params["cell_m"] * 0.5
	var cast := 0
	var leaks := 0
	var first_leak := ""
	var over := 0
	var first_over := ""
	for n in p_rays:
		var t: Array = triangles[areas.bsearch(rng.randf() * total)]
		var u := sqrt(rng.randf())
		var v := rng.randf()
		var at: Vector3 = t[0] * (1.0 - u) + t[1] * (u * (1.0 - v)) + t[2] * (u * v)
		# Half of them on the lines of the half-cell grid, where pieces meet.
		if n % 2 == 0:
			if n % 4 == 0:
				at.x = roundf(at.x / half) * half
			else:
				at.z = roundf(at.z / half) * half
		# Every third ray straight down, the rest at a slant as from an eye.
		var lean := Vector2.ZERO if n % 3 == 0 else Vector2.from_angle(rng.randf() * TAU) * rng.randf() * 2.5
		var from := at + Vector3(lean.x, 1.7, lean.y)
		var dir := from.direction_to(at)
		var walked := _cast(space, from, at + dir * 0.5, 1, true)
		if walked.is_empty() or walked["position"].distance_to(at) > 0.02:
			continue
		cast += 1
		var drawn := _cast(space, from, at + dir * 40.0, ART, false)
		if drawn.is_empty() or drawn["position"].y < at.y - SUNK_M:
			# A ray exactly on the edge two triangles share can miss both, which
			# drawing does not: a slit is one a ray NUDGE_M aside goes through too.
			for side: Vector3 in [Vector3(NUDGE_M, 0.0, 0.0), Vector3(-NUDGE_M, 0.0, 0.0),
					Vector3(0.0, 0.0, NUDGE_M), Vector3(0.0, 0.0, -NUDGE_M)]:
				drawn = _cast(space, from + side, at + side + dir * 40.0, ART, false)
				if not drawn.is_empty() and drawn["position"].y >= at.y - SUNK_M:
					break
		# (A wall met a little under the floor, down one of its joints, is masonry.)
		if drawn.is_empty() or (drawn["position"].y < at.y - SUNK_M and not (drawn["position"].y > at.y - 0.3
				and String((drawn["collider"] as Node).get_meta("of")).begins_with("cs_wall"))):
			# (Nor behind one, outside the level, where no floor lies below.)
			if _in_wall(builder, from) or _cast(space, from, from + Vector3.DOWN * 5.0, 1, true).is_empty():
				continue
			leaks += 1
			if first_leak.is_empty():
				first_leak = "at %s toward %s" % [from, at]
		# (The stair's side plinths and the walls stand over the ramp's edges.)
		elif t[3] == "ramp" and n % 3 == 0 and drawn["position"].y > at.y + SUNK_M \
				and not String((drawn["collider"] as Node).get_meta("of")).begins_with("stair_flight") \
				and not String((drawn["collider"] as Node).get_meta("of")).begins_with("cs_wall"):
			over += 1
			if first_over.is_empty():
				first_over = "over %s hit %s of %s" % [at, drawn["position"], (drawn["collider"] as Node).get_meta("of")]
	_check(leaks == 0, "%s floor sealed: %d of %d rays through, %s" % [p_tag, leaks, cast, first_leak])
	_check(over == 0, "%s flights clear: %d rays stopped above, %s" % [p_tag, over, first_over])

	# No way out of a flight: rays every way from over its treads meet art, and
	# aimed at the foot of either wall they stop at the wall.
	var escaped := 0
	var far := 0
	var first_escape := ""
	var first_far := ""
	var aimed := 0
	for slot: Dictionary in builder.kit_slots:
		if slot["piece"] != "stair_flight":
			continue
		var at: Transform3D = slot["transform"]
		for n in 3000:
			var f := rng.randf()
			var up: float = f * slot["rise"]
			var from: Vector3 = at * Vector3(rng.randf_range(0.8, 3.8), up + rng.randf_range(0.4, 2.5), -f * slot["run"])
			var dir := Vector3(rng.randf_range(-1, 1), rng.randf_range(-1, 1), rng.randf_range(-1, 1)).normalized()
			# (A miss must repeat NUDGE_M aside, as for the floor.)
			var open := true
			for side: Vector3 in [Vector3.ZERO, Vector3(NUDGE_M, 0.0, 0.0), Vector3(0.0, NUDGE_M, 0.0), Vector3(0.0, 0.0, NUDGE_M)]:
				open = open and _cast(space, from + side, from + side + dir * 80.0, ART, false).is_empty()
			if open:
				escaped += 1
				if first_escape.is_empty():
					var k: Dictionary = slot
					first_escape = "from %s along %s (flight local %s, dir local %s, rise %s)" % [from, dir,
							at.affine_inverse() * from, at.basis.inverse() * dir, k["rise"]]
			# Straight across, just over the steps and up the wall.
			var left := n % 2 == 0
			var across: Vector3 = at.basis * (Vector3.LEFT if left else Vector3.RIGHT)
			var eye: Vector3 = at * Vector3(2.3, up + 0.12 + 1.5 * (n % 7) / 7.0, -f * slot["run"])
			var hit := _cast(space, eye, eye + across * 4.0, ART, false)
			aimed += 1
			if hit.is_empty() or eye.distance_to(hit["position"]) > 1.75 + 0.1:
				far += 1
				if first_far.is_empty():
					first_far = "from %s hit %s" % [eye, hit.get("position")]
	_check(escaped == 0, "%s flights closed: %d rays out, %s" % [p_tag, escaped, first_escape])
	_check(far == 0, "%s stair walls down to the steps: %d of %d rays past the wall face, %s" % [p_tag, far, aimed, first_far])

	var blocked := 0
	var first_block := ""
	for i in layout.ledges.size():
		var ledge: Dictionary = layout.ledges[i]
		var top: float = layout.rooms[ledge["upper"]]["floor_y"]
		var hole: PackedVector2Array = builder.openings[i]
		var rect := Rect2(hole[0], hole[2] - hole[0]).grow(-0.15)
		for x in 9:
			for z in 9:
				var p := rect.position + rect.size * Vector2(x, z) / 8.0
				var hit := _cast(space, Vector3(p.x, top + 1.7, p.y), Vector3(p.x, top - 12.0, p.y), ART, false)
				var curb := not hit.is_empty() and not rect.grow(0.15 - CURB_M).has_point(p) \
						and String((hit["collider"] as Node).get_meta("of")).begins_with("cs_room_vault")
				if hit.is_empty() or (hit["position"].y > top - 3.0 and not curb):
					blocked += 1
					if first_block.is_empty():
						first_block = "at %s hit %s of %s" % [p, hit.get("position"), (hit["collider"] as Node).get_meta("of") if hit.has("collider") else "-"]
	_check(blocked == 0, "%s openings clear: %d rays of %d balconies, %s" % [p_tag, blocked, layout.ledges.size(), first_block])

	var unlike := []
	var widths := []
	for i in layout.ledges.size():
		var ledge: Dictionary = layout.ledges[i]
		var hole: PackedVector2Array = builder.openings[i]
		var top: float = layout.rooms[ledge["upper"]]["floor_y"]
		var out := Vector2([Vector2i(1, 0), Vector2i(0, 1), Vector2i(-1, 0), Vector2i(0, -1)][ledge["gap"]])
		var line := (hole[0] + hole[2]) * 0.5 + out * ((hole[2].x - hole[0].x) * 0.5 + 0.1)
		var seen := _way(space, line, out, top + 0.5, ART, false)
		var walked := _way(space, line, out, top + 0.5, 1, true)
		widths.append(walked)
		if absf(seen - walked) > 0.08 or walked < 1.0:
			unlike.append("balcony %d: drawn %.2f m, walkable %.2f m" % [i, seen, walked])
	_check(unlike.is_empty(), "%s ways through: %s" % [p_tag, unlike])
	if not widths.is_empty():
		print("%s: ways through %.2f..%.2f m" % [p_tag, widths.min(), widths.max()])
	print("%s: %d floor rays, %d through, %d balconies" % [p_tag, cast, leaks, layout.ledges.size()])
	world.free()
	await process_frame


## Width of the clear way across the rail line at p_line, about its middle: rays
## across it every 2 cm to each side until one is stopped.
func _way(p_space: PhysicsDirectSpaceState3D, p_line: Vector2, p_out: Vector2, p_y: float, p_mask: int,
		p_back: bool) -> float:
	var along := Vector2(-p_out.y, p_out.x)
	var width := 0.0
	for side: float in [-1.0, 1.0]:
		var reach := 0.0
		while reach < 2.5:
			var at := p_line + along * side * (reach + 0.01)
			var from := at + p_out * 0.4
			var to := at - p_out * 0.25
			if not _cast(p_space, Vector3(from.x, p_y, from.y), Vector3(to.x, p_y, to.y), p_mask, p_back).is_empty():
				break
			reach += 0.02
		width += reach
	return width


## Inside the masonry of a wall or doorway piece, where no eye can be: the
## greybox wall there has no underside to stop a ray that starts in it.
func _in_wall(p_builder: Node3D, p_at: Vector3) -> bool:
	for slot: Dictionary in p_builder.kit_slots:
		var piece: String = slot["piece"]
		if piece.begins_with("cs_wall"):
			var wide := 4.6 if piece.contains("2G") else 2.3
			var local: Vector3 = (slot["transform"] as Transform3D).affine_inverse() * p_at
			# (A stair's wall runs from its own foot.)
			var foot: float = slot["bottom"] - slot["transform"].origin.y if slot.has("bottom") else 0.0
			if local.x >= 0.0 and local.x <= wide and local.y >= foot and local.y <= 5.2 and local.z >= -0.55 and local.z <= 0.0:
				return true
		elif piece == "stair_flight":
			# The ramp runs the corridor's full width, under the walls too.
			var local: Vector3 = (slot["transform"] as Transform3D).affine_inverse() * p_at
			if local.z <= 0.01 and local.z >= -slot["run"] - 0.01 and local.y >= -0.5 and local.y <= slot["rise"] + 5.2 \
					and local.x >= -0.01 and local.x <= slot["width"] + 0.01 and (local.x < 0.56 or local.x > slot["width"] - 0.56):
				return true
	return false


## One-sided colliders on every visible mesh, as the renderer sees them.
func _collide_art(p_builder: Node3D, p_world: Node3D) -> void:
	var shapes := {}
	for node: GeometryInstance3D in p_builder.find_children("*", "GeometryInstance3D", true, false):
		if not node.is_visible_in_tree():
			continue
		var mesh: Mesh = null
		var places: Array[Transform3D] = []
		if node is MultiMeshInstance3D:
			mesh = node.multimesh.mesh
			for place: Transform3D in node.get_meta("places"):
				places.append(node.global_transform * place)
		elif node is MeshInstance3D:
			mesh = node.mesh
			places.append(node.global_transform)
		if mesh == null:
			continue
		if not shapes.has(mesh):
			var shape := ConcavePolygonShape3D.new()
			# Front faces are those the renderer draws (checked below, in _map).
			shape.set_faces(mesh.get_faces())
			shapes[mesh] = shape
		for place in places:
			# A body each: thousands of shapes on one are not all queried.
			var body := StaticBody3D.new()
			body.collision_layer = ART
			body.collision_mask = 0
			body.transform = place
			body.set_meta("of", String(node.name))
			var collider := CollisionShape3D.new()
			collider.shape = shapes[mesh]
			body.add_child(collider)
			p_world.add_child(body)


func _cast(p_space: PhysicsDirectSpaceState3D, p_from: Vector3, p_to: Vector3, p_mask: int, p_back: bool) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(p_from, p_to, p_mask)
	query.hit_back_faces = p_back
	return p_space.intersect_ray(query)
