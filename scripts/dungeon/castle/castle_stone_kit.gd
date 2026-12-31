extends "res://scripts/dungeon/castle/castle_visual_kit.gd"
## The stone kit on the greybox: walls, doorways, vault heads and corridor ends
## (stone/), floor flags (worn/), balcony pieces, stairs, room and corridor
## vaults (rebuild/) and pillars. The shafts under balconies stay greybox, as
## would a pillar of a height no piece has: none is stretched. A flight's vault is level bays stepped up with an arch
## between each two, as the stair kit is made.
## Visual only: just the visible mesh of each GLB is drawn, so no colliders.

const Binder := preload("res://assets/materials/castle/castle_kit_bind.gd")
const Builder := preload("res://scripts/dungeon/castle/castle_builder.gd")
const RngStreams := preload("res://scripts/dungeon/rng_streams.gd")

const KIT := "res://assets/models/castle_kit/"
const CHUNK_M := 16.0
## Share of pieces that are the cracked variant.
const CRACKED := 1.0 / 3.0
const NICHE := 1.0 / 12.0
## [cracked, plain...]
const WALLS := ["stone/cs_wall_2p3_v2", "stone/cs_wall_2p3", "stone/cs_wall_2p3_v3"]
const DOORS := ["stone/cs_wall_2G_doorway", "stone/cs_wall_2G_doorway_v2"]
const FLOORS := ["worn/cs_floor_flag_2p3_cracked", "worn/cs_floor_flag_2p3", "worn/cs_floor_flag_2p3_v2",
		"worn/cs_floor_flag_2p3_v3"]
## Pillar heights over the floor there are pieces for: [height, name]. Each has a
## cracked piece (the plain name) and an uncracked "_v2". A piece fits where the
## vault at the column's centre is within FIT_BELOW under to FIT_ABOVE over its
## height; the window is tight so none is picked for another's (7.15 serves
## 7.1604 too).
const PILLARS := [[6.6832, "6p68"], [6.7476, "6p75"], [6.8202, "6p82"], [6.9023, "6p90"], [6.9951, "7p00"],
		[7.15, "7p15"], [7.2, "7p20"]]
const FIT_BELOW := 0.005
const FIT_ABOVE := 0.015
## Balcony pieces hang corbels 1.1 m under the floor, made for a face over an
## 8 m drop. Here a room vault runs under them (0.8 m down at its crown), and they
## showed through it as loose stones: what reaches below the slab is left out.
const SLAB_BOTTOM := -0.55
## The flags stop short of their cell's edges and are hollow underneath: the
## greybox floor stays, dark and this far down, behind their joints. It is below
## any flag's top and follows the greybox, so no opening is covered.
const BACKING_M := 0.06
const BACKING_COLOUR := Color(0.035, 0.032, 0.028)
## The backing runs this far on under each end of a flight, shorter than the
## end tread, to close the joint where the floor meets the stair piece.
const BACKING_UNDER_STAIR_M := 0.15
## A balcony piece's rail runs RAIL_IN_PIECE_M from its far edge (local -Z: the
## opening is past -CELL); it is moved out to the line the collision rail has, half
## its thickness from the opening. Only the rail reaches above RAIL_ABOVE_M.
const RAIL_IN_PIECE_M := 1.94
const RAIL_ABOVE_M := 0.05
## The kit's grid cell (art-source/gothic_castle/KIT.md).
const CELL_M := 2.3
## Courses of the wall piece, and the run of them that stair walls are cut from:
## clear of the floor's baked shade and damp. It starts on an even course, so the
## bond carries on whatever even course it is laid on.
const COURSE_M := 0.52
const CUT_COURSES := Vector2i(4, 10)
## Dark strip under the ends of the treads, for what shows down a wall joint.
const GUTTER_M := 0.2
## Cells of rise the stair piece has.
const STAIR_CELLS := 8
## Where the stair piece's treads end and its side plinths begin, across it.
const STAIR_TREADS := Vector2(0.55, 4.05)
## What dress() did: {"pieces": name -> count, "greybox_pillars": height -> count}.
var report := {"pieces": {}, "greybox_pillars": {}}

var _meshes := {}
var _batches := {}


func apply(p_builder: Node3D, p_layout: RefCounted) -> void:
	dress(p_builder, p_layout)
	var backing := StandardMaterial3D.new()
	backing.albedo_color = BACKING_COLOUR
	backing.roughness = 1.0
	backing.metallic_specular = 0.0
	for holder: String in ["Floor", "Walls", "Ceiling"]:
		for mesh: MeshInstance3D in p_builder.get_node(holder).find_children("Mesh", "MeshInstance3D", true, false):
			if mesh.get_meta("part") == "floor":
				mesh.material_override = backing
				mesh.position.y = -BACKING_M
			else:
				mesh.visible = false
	_back_stairs(p_builder, backing)


## Dark strips: on under each end of a flight from the floor beyond, and along
## both sides below the ends of the treads.
func _back_stairs(p_builder: Node3D, p_material: Material) -> void:
	var faces := PackedVector3Array()
	for slot: Dictionary in p_builder.kit_slots:
		if slot["piece"] != "stair_flight":
			continue
		var at: Transform3D = slot["transform"]
		var run: float = slot["run"]
		var width: float = slot["width"]
		# [height, near edge, far edge] along the piece's -Z.
		for end: Array in [[0.0, 0.0, BACKING_UNDER_STAIR_M], [slot["rise"], run - BACKING_UNDER_STAIR_M, run]]:
			var y: float = end[0] - BACKING_M
			var a := at * Vector3(0.0, y, -end[1])
			var b := at * Vector3(width, y, -end[1])
			var c := at * Vector3(width, y, -end[2])
			var d := at * Vector3(0.0, y, -end[2])
			# Clockwise from above.
			faces.append_array([a, d, c, a, c, b])
		var rise: float = slot["rise"]
		for x: float in [STAIR_TREADS.x, STAIR_TREADS.y]:
			var a := at * Vector3(x - 0.12, -GUTTER_M, 0.0)
			var b := at * Vector3(x + 0.12, -GUTTER_M, 0.0)
			var c := at * Vector3(x + 0.12, rise - GUTTER_M, -run)
			var d := at * Vector3(x - 0.12, rise - GUTTER_M, -run)
			faces.append_array([a, d, c, a, c, b])
	if faces.is_empty():
		return
	var instance := MeshInstance3D.new()
	instance.name = "StairBacking"
	instance.mesh = Builder._mesh(faces)
	instance.material_override = p_material
	p_builder.get_node("StoneKit").add_child(instance)


func dress(p_builder: Node3D, p_layout: RefCounted) -> void:
	var cell: float = p_layout.params["cell_m"]
	var rng := RngStreams.make(p_layout.seed_value, "castle_kit")
	var root := Node3D.new()
	root.name = "StoneKit"
	p_builder.add_child(root)

	# Balcony pieces are floor pieces themselves: no flags under them.
	var covered := {}
	for slot: Dictionary in p_builder.kit_slots:
		var piece: String = slot["piece"]
		if piece.begins_with("ledge_"):
			for i in (2 if piece.contains("4p6") else 1):
				var at: Vector3 = slot["transform"] * Vector3((i + 0.5) * cell, 0.0, -cell * 0.5)
				covered[_cell_key(at, cell)] = true

	var stand_ins := PackedVector3Array()
	for slot: Dictionary in p_builder.kit_slots:
		var at: Transform3D = slot["transform"]
		var level: int = slot["level"]
		var piece: String = slot["piece"]
		match piece:
			"room_vault":
				var cells := Vector2i((slot["size"] / cell).round())
				var file := "rebuild/cs_room_vault_%dx%d" % [cells.x, cells.y]
				if (slot["open"] as Array).is_empty():
					_place(file, at, level)
				else:
					_open_vault(root, file + "_open", slot, cell)
			"cs_vault_barrel_2p3":
				_place("rebuild/cs_vault_corridor_2p3", at, level)
			"cs_wall_2p3":
				var file: String = WALLS[0]
				var niche := false
				if rng.randf() >= CRACKED:
					file = WALLS[rng.randi_range(1, 2)]
					niche = rng.randf() < NICHE
				if slot.has("anchor"):
					_stair_wall(file, slot, level)
				else:
					_place("stone/cs_wall_2p3_niche" if niche else file, at, level)
			"cs_wall_2G_doorway":
				_place(DOORS[0 if rng.randf() < CRACKED else 1], at, level)
			"cs_vault_head_2p3", "cs_vault_corridor_end":
				_place("stone/" + piece, at, level)
			"cs_floor_flag_2p3":
				if not covered.has(_cell_key(at * Vector3(cell * 0.5, 0.0, -cell * 0.5), cell)):
					_place(FLOORS[0] if rng.randf() < CRACKED else FLOORS[rng.randi_range(1, 3)], at, level)
			"cs_pillar_round":
				var variants := _pillar_for(slot["height"])
				if variants.is_empty():
					stand_ins.append_array(slot["greybox"])
					var key := snappedf(slot["height"], 0.01)
					report["greybox_pillars"][key] = report["greybox_pillars"].get(key, 0) + 1
				else:
					_place(variants[0 if rng.randf() < CRACKED else 1], at, level)
			"stair_flight":
				var cells := roundi(slot["run"] / cell)
				assert(cells == STAIR_CELLS, "the stair piece is %d cells long" % STAIR_CELLS)
				_place("stair_flight_8m", at, level)
				for k in cells:
					_place("stair_vault_riser",
							at.translated_local(Vector3(0.0, k * slot["rise"] / cells, -k * cell)), level)
			"ledge_balcony_2p3", "ledge_balcony_2p3_gap", "ledge_balcony_4p6_gap":
				_place(piece, at, level)
			"ledge_balcony_4p6":
				# No such piece: two of one cell.
				_place("ledge_balcony_2p3", at, level)
				_place("ledge_balcony_2p3", at.translated_local(Vector3(cell, 0.0, 0.0)), level)

	for key: Array in _batches:
		var transforms: Array = _batches[key]
		var multi := MultiMesh.new()
		multi.transform_format = MultiMesh.TRANSFORM_3D
		multi.mesh = _meshes[key[0]]
		multi.instance_count = transforms.size()
		for i in transforms.size():
			multi.set_instance_transform(i, transforms[i])
		var instance := MultiMeshInstance3D.new()
		instance.name = "%s_%d_%d_%d" % [(key[0] as String).get_file().replace("@", "_cut"), key[1].x, key[1].y, key[1].z]
		instance.multimesh = multi
		# A headless run keeps no instance data: for tests/castle_art_floor_test.gd.
		instance.set_meta("places", transforms)
		root.add_child(instance)
		var name: String = (key[0] as String)
		report["pieces"][name] = report["pieces"].get(name, 0) + transforms.size()
	_batches.clear()

	if not stand_ins.is_empty():
		var columns := MeshInstance3D.new()
		columns.name = "GreyboxPillars"
		columns.mesh = Builder._mesh(stand_ins)
		var material := StandardMaterial3D.new()
		material.albedo_color = Builder.COLOURS["Walls"]
		material.roughness = 0.95
		columns.material_override = material
		root.add_child(columns)


static func _cell_key(p_at: Vector3, p_cell: float) -> Vector3i:
	return Vector3i(floori(p_at.x / p_cell), roundi(p_at.y), floori(p_at.z / p_cell))


static func _pillar_for(p_height: float) -> Array:
	for entry: Array in PILLARS:
		if p_height >= entry[0] - FIT_BELOW and p_height <= entry[0] + FIT_ABOVE:
			var piece := "stone/cs_pillar_round_" + (entry[1] as String)
			return [piece, piece + "_v2"]
	return []


## A stair's wall over one cell: sections of the wall piece laid one over the
## other on the flight's courses, cut off at the slot's foot and at its spring.
func _stair_wall(p_file: String, p_slot: Dictionary, p_level: int) -> void:
	var at: Transform3D = p_slot["transform"]
	var anchor: float = p_slot["anchor"]
	var bottom: float = p_slot["bottom"]
	var top: float = at.origin.y + Builder.WALL_H
	var course := floori((bottom - anchor) / COURSE_M)
	course -= posmod(course, 2)
	var from := CUT_COURSES.x * COURSE_M
	var to := CUT_COURSES.y * COURSE_M
	while anchor + course * COURSE_M < top - 0.001:
		var lift := anchor + course * COURSE_M - from
		var low := snappedf(maxf(from, bottom - lift), 0.001)
		var high := snappedf(minf(to, top - lift), 0.001)
		if high - low > 0.001:
			var key := "%s@%d-%d" % [p_file, roundi(low * 1000.0), roundi(high * 1000.0)]
			if not _meshes.has(key):
				if not _meshes.has(p_file):
					_meshes[p_file] = _load(p_file)
				_meshes[key] = _between(_meshes[p_file] as ArrayMesh, low, high)
			var place := at
			place.origin.y = lift
			_place(key, place, p_level)
		course += CUT_COURSES.y - CUT_COURSES.x


## The part of a mesh between two heights: whole triangles where they fit, cut
## ones where they cross.
static func _between(p_mesh: ArrayMesh, p_low: float, p_high: float) -> ArrayMesh:
	var cut := ArrayMesh.new()
	for surface in p_mesh.get_surface_count():
		var arrays := p_mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		var kept := PackedInt32Array()
		var added: Array = []  # [index a, index b, weight of b]
		var count := vertices.size()
		for i in range(0, indices.size(), 3):
			var corners := [indices[i], indices[i + 1], indices[i + 2]]
			var y0 := vertices[corners[0]].y
			var y1 := vertices[corners[1]].y
			var y2 := vertices[corners[2]].y
			if minf(y0, minf(y1, y2)) >= p_low and maxf(y0, maxf(y1, y2)) <= p_high:
				kept.append_array(corners)
				continue
			if maxf(y0, maxf(y1, y2)) <= p_low or minf(y0, minf(y1, y2)) >= p_high:
				continue
			# A polygon of [a, b, weight] points, clipped by one height, then the other.
			var polygon: Array = [[corners[0], corners[0], 0.0], [corners[1], corners[1], 0.0], [corners[2], corners[2], 0.0]]
			for plane: Vector2 in [Vector2(p_low, 1.0), Vector2(p_high, -1.0)]:
				var clipped: Array = []
				for k in polygon.size():
					var p: Array = polygon[k]
					var q: Array = polygon[(k + 1) % polygon.size()]
					var yp := lerpf(vertices[p[0]].y, vertices[p[1]].y, p[2])
					var yq := lerpf(vertices[q[0]].y, vertices[q[1]].y, q[2])
					var p_in := (yp - plane.x) * plane.y >= 0.0
					if p_in:
						clipped.append(p)
					if p_in != ((yq - plane.x) * plane.y >= 0.0):
						# Along the triangle's own side from p to q.
						var t := (plane.x - yp) / (yq - yp)
						var a: int = p[0] if p[2] == 0.0 or p[0] == q[0] or p[0] == q[1] else p[1]
						var b: int = q[0] if q[2] == 0.0 else (q[1] if q[0] == a else q[0])
						var ya := vertices[a].y
						var yb := vertices[b].y
						clipped.append([a, b, clampf((yp + (yq - yp) * t - ya) / (yb - ya), 0.0, 1.0)])
				polygon = clipped
			var made := PackedInt32Array()
			for point: Array in polygon:
				if point[2] == 0.0:
					made.append(point[0])
				else:
					made.append(count + added.size())
					added.append(point)
			for k in range(1, made.size() - 1):
				kept.append_array([made[0], made[k], made[k + 1]])
		if kept.is_empty():
			continue
		for slot in Mesh.ARRAY_MAX:
			if slot == Mesh.ARRAY_INDEX or arrays[slot] == null or arrays[slot].is_empty():
				continue
			var data: Variant = arrays[slot]
			var per: int = data.size() / count
			for point: Array in added:
				for n in per:
					var a: Variant = data[point[0] * per + n]
					var b: Variant = data[point[1] * per + n]
					if slot == Mesh.ARRAY_TANGENT:
						data.append(a)
					elif slot == Mesh.ARRAY_NORMAL:
						data.append((a as Vector3).lerp(b, point[2]).normalized())
					else:
						data.append(lerp(a, b, point[2]))
			arrays[slot] = data
		arrays[Mesh.ARRAY_INDEX] = kept
		cut.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		cut.surface_set_material(cut.get_surface_count() - 1, p_mesh.surface_get_material(surface))
	return cut


func _place(p_file: String, p_transform: Transform3D, p_level: int) -> void:
	if not _meshes.has(p_file):
		_meshes[p_file] = _load(p_file)
	if _meshes[p_file] == null:
		return
	var chunk := Vector3i(floori(p_transform.origin.x / CHUNK_M), p_level, floori(p_transform.origin.z / CHUNK_M))
	var key := [p_file, chunk]
	if not _batches.has(key):
		_batches[key] = []
	(_batches[key] as Array).append(p_transform)


## The visible mesh of a kit GLB with the castle materials on it.
func _load(p_file: String) -> Mesh:
	var scene := load(KIT + p_file + ".glb") as PackedScene
	if scene == null:
		push_error("castle kit: cannot load " + p_file)
		return null
	var root := scene.instantiate()
	var binder := Binder.new()
	binder.masks_enabled = p_file.contains("worn/")
	binder.bind_piece(root)
	var mesh: Mesh = null
	var wanted := p_file.get_file()
	for node: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false) + ([root] if root is MeshInstance3D else []):
		if node.name == wanted:
			mesh = node.mesh.duplicate() as Mesh
			for surface in mesh.get_surface_count():
				var material := node.get_surface_override_material(surface)
				if material == null:
					continue
				mesh.surface_set_material(surface, material)
			if wanted.begins_with("stair_flight"):
				mesh = _dress_stair(mesh as ArrayMesh)
	binder.free()
	root.free()
	if mesh != null and wanted.begins_with("ledge_balcony"):
		mesh = _without_under(_rail_on_line(mesh as ArrayMesh), SLAB_BOTTOM)
	if mesh == null:
		push_error("castle kit: no mesh %s in its GLB" % wanted)
	return mesh


## The stair piece, put right without moving a vertex. The faces under the
## nosings show at shallow angles, where a carried light only grazes them: black
## dashed lines on the flight, so they are lit as the riser below. And its side
## plinths are left out: they lie inside the walls' thickness, a flat panel where
## the wall's own blocks belong (_stair_wall).
static func _dress_stair(p_mesh: ArrayMesh) -> ArrayMesh:
	var dressed := ArrayMesh.new()
	for surface in p_mesh.get_surface_count():
		var arrays := p_mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
		var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		var kept := PackedInt32Array()
		for i in range(0, indices.size(), 3):
			var corners := indices.slice(i, i + 3)
			var x := Vector3(vertices[corners[0]].x, vertices[corners[1]].x, vertices[corners[2]].x)
			var y := Vector3(vertices[corners[0]].y, vertices[corners[1]].y, vertices[corners[2]].y)
			if x[x.max_axis_index()] < STAIR_TREADS.x + 0.001 or x[x.min_axis_index()] > STAIR_TREADS.y - 0.001:
				continue
			# Thin, so never the sloped soffit under the whole flight.
			if x[x.min_axis_index()] > STAIR_TREADS.x - 0.001 and x[x.max_axis_index()] < STAIR_TREADS.y + 0.001 \
					and y[y.max_axis_index()] - y[y.min_axis_index()] < 0.02 \
					and (normals[corners[0]] + normals[corners[1]] + normals[corners[2]]).y < -2.4:
				for c in corners:
					normals[c] = Vector3.BACK
			kept.append_array(corners)
		if kept.is_empty():
			continue
		arrays[Mesh.ARRAY_NORMAL] = normals
		arrays[Mesh.ARRAY_INDEX] = kept
		dressed.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		dressed.surface_set_material(dressed.get_surface_count() - 1, p_mesh.surface_get_material(surface))
	return dressed


static func _rail_on_line(p_mesh: ArrayMesh) -> ArrayMesh:
	var moved := ArrayMesh.new()
	var shift := CELL_M - Builder.RAIL_T * 0.5 - RAIL_IN_PIECE_M
	for surface in p_mesh.get_surface_count():
		var arrays := p_mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		var rail := {}
		for i in range(0, indices.size(), 3):
			if maxf(vertices[indices[i]].y, maxf(vertices[indices[i + 1]].y, vertices[indices[i + 2]].y)) > RAIL_ABOVE_M:
				for k in 3:
					rail[indices[i + k]] = true
		for index: int in rail:
			vertices[index].z -= shift
		arrays[Mesh.ARRAY_VERTEX] = vertices
		moved.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		moved.surface_set_material(surface, p_mesh.surface_get_material(surface))
	return moved


static func _without_under(p_mesh: ArrayMesh, p_y: float) -> ArrayMesh:
	var cut := ArrayMesh.new()
	for surface in p_mesh.get_surface_count():
		var arrays := p_mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		var kept := PackedInt32Array()
		for i in range(0, indices.size(), 3):
			if minf(vertices[indices[i]].y, minf(vertices[indices[i + 1]].y, vertices[indices[i + 2]].y)) >= p_y:
				kept.append_array(indices.slice(i, i + 3))
		if kept.is_empty():
			continue
		arrays[Mesh.ARRAY_INDEX] = kept
		cut.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		cut.surface_set_material(cut.get_surface_count() - 1, p_mesh.surface_get_material(surface))
	return cut


## A room vault with the cells under its balconies left out, as one mesh: the
## GLB's "ring", the cells that stay, and a curb round each opening.
func _open_vault(p_root: Node3D, p_file: String, p_slot: Dictionary, p_cell: float) -> void:
	var scene := load(KIT + p_file + ".glb") as PackedScene
	if scene == null:
		push_error("castle kit: cannot load " + p_file)
		return
	var piece := scene.instantiate()
	var binder := Binder.new()
	binder.bind_piece(piece)
	var at: Transform3D = p_slot["transform"]
	var first := Vector2i((Vector2(at.origin.x, at.origin.z) / p_cell).round())
	var open := func(c: Vector2i) -> bool:
		return (p_slot["open"] as Array).any(func(r: Rect2i) -> bool: return r.has_point(c))
	var tools := {}
	var materials := {}
	for node: MeshInstance3D in piece.find_children("*", "MeshInstance3D", true, false):
		var words := String(node.name).split("_")
		var keep: bool = words[0] == "ring"
		if words[0] == "cell" or words[0] == "curb":
			var cell := first + Vector2i(int(words[1]), int(words[2]))
			if words[0] == "cell":
				keep = not open.call(cell)
			else:
				keep = open.call(cell) and not open.call(cell + Builder.Generator.DIRS[int(words[3])])
		if not keep:
			continue
		for surface in node.mesh.get_surface_count():
			var slot_name: String = node.mesh.surface_get_material(surface).resource_name
			if not tools.has(slot_name):
				tools[slot_name] = SurfaceTool.new()
				var material := node.get_surface_override_material(surface) as ShaderMaterial
				materials[slot_name] = material
			(tools[slot_name] as SurfaceTool).append_from(node.mesh, surface, node.transform)
	# The nodes hold the only reference to the materials left unused: freed with
	# them, the renderer complains.
	var held: Array[Material] = []
	for node: MeshInstance3D in piece.find_children("*", "MeshInstance3D", true, false):
		for surface in node.mesh.get_surface_count():
			held.append(node.get_surface_override_material(surface))
	var mesh := ArrayMesh.new()
	for slot_name: String in tools:
		(tools[slot_name] as SurfaceTool).commit(mesh)
		mesh.surface_set_material(mesh.get_surface_count() - 1, materials[slot_name])
	binder.free()
	piece.free()
	var instance := MeshInstance3D.new()
	instance.name = "%s_%d_%d" % [p_file.get_file(), first.x, first.y]
	instance.mesh = mesh
	instance.transform = at
	p_root.add_child(instance)
	report["pieces"][p_file] = report["pieces"].get(p_file, 0) + 1
