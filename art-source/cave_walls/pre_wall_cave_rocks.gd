extends RefCounted
## Visual-only rock dressing: wall formations, wall-foot rubble and roof relief,
## as chunked MultiMeshes. No collision, so layout, walkable area and navmesh
## are untouched. Placement comes from its own RNG stream, so it never shifts
## the layout, waves or loot streams.

const Layout := preload("res://scripts/dungeon/dungeon_layout.gd")
const Raster := preload("res://scripts/dungeon/cave_raster.gd")
const RngStreams := preload("res://scripts/dungeon/rng_streams.gd")
const SOURCE := preload("res://assets/models/cave_rocks.glb")
const MATERIAL := preload("res://assets/materials/cave_rock.tres")

const STREAM := "decor_rocks"
const CHUNK_M := 16.0
## Chunk distance at which LOD0 hands over to LOD1.
const LOD_SWITCH_M := 24.0
## How far a rock may stick out of the terrain surface into the air.
## The camera keeps 0.5 m from terrain and its near plane is 0.25 m; the player
## capsule radius is 0.5 m.
const PROTRUDE_LOW_M := 0.3
const PROTRUDE_HIGH_M := 0.35
const HIGH_FROM_Y := 2.6
const PROTRUDE_RUBBLE_M := 0.35
## Roof rocks: maximum drop below the roof surface (roof clearance is 4.5 m).
const DROP_ROOF_M := 0.4
## Instances needing to move further than this into the wall are dropped.
const MAX_PUSH_M := 1.6
## Keep-out radius around doorway centres (the jambs are 2 m from the centre).
const DOOR_CLEAR_FORMATION_M := 2.8
const DOOR_CLEAR_RUBBLE_M := 2.4
const SPOT_CLEAR_M := 1.2

const SUPPORT_DIRECTIONS := 64


## Returns a "Rocks" node with Formations, Rubble and Roof children.
static func build(p_layout: Layout, p_raster: Raster, p_roof: Dictionary) -> Node3D:
	var meshes := _load_meshes()
	var support := {}
	var full := {}
	for key: String in ["bulge", "ledge", "buttress", "rubble", "roof"]:
		support[key] = _support_points(meshes[key + "_LOD0"])
		full[key] = _unique_vertices(meshes[key + "_LOD0"])

	var rng := RngStreams.make(p_layout.seed_value, STREAM)
	var edges := _wall_edges(p_raster)
	var doors: Array[Vector2] = []
	for corridor in p_layout.corridors:
		doors.append(corridor["portal_a"])
		doors.append(corridor["portal_b"])
	var spots := _gameplay_spots(p_layout)

	var formations: Array[Dictionary] = []
	_place_walls(formations, edges, doors, p_raster, support, full, rng)
	var rubble: Array[Dictionary] = []
	_place_rubble(rubble, edges, doors, spots, p_raster, support, full, rng)
	var roof_rocks: Array[Dictionary] = []
	_place_roof(roof_rocks, p_raster, p_roof["heights"], support, rng)

	var root := Node3D.new()
	root.name = "Rocks"
	root.add_child(_chunked("Formations", formations, meshes, true))
	root.add_child(_chunked("Rubble", rubble, meshes, false))
	root.add_child(_chunked("Roof", roof_rocks, meshes, false))
	return root


static func _load_meshes() -> Dictionary:
	var scene := SOURCE.instantiate()
	var meshes := {}
	for node: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		meshes[String(node.name)] = node.mesh
	scene.free()
	return meshes


## Extreme vertices in evenly spread directions: enough to bound a rock.
static func _support_points(p_mesh: Mesh) -> PackedVector3Array:
	var vertices: PackedVector3Array = p_mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	var picked := {}
	for k in SUPPORT_DIRECTIONS:
		var y := 1.0 - 2.0 * (k + 0.5) / SUPPORT_DIRECTIONS
		var yaw := k * 2.39996323
		var dir := Vector3(cos(yaw) * sqrt(1.0 - y * y), y, sin(yaw) * sqrt(1.0 - y * y))
		var best := vertices[0]
		for v in vertices:
			if v.dot(dir) > best.dot(dir):
				best = v
		picked[best] = true
	return PackedVector3Array(picked.keys())


static func _unique_vertices(p_mesh: Mesh) -> PackedVector3Array:
	var seen := {}
	for v: Vector3 in p_mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]:
		seen[v] = true
	return PackedVector3Array(seen.keys())


# --- surfaces ---------------------------------------------------------------

## Height of a vertex grid at a world XZ position. Takes the lower of the two
## possible triangulations, so protrusion is never under-estimated.
static func _sample(p_heights: PackedFloat32Array, p_raster: Raster, p_x: float, p_z: float) -> float:
	var u := (p_x - p_raster.origin.x) / p_raster.spacing
	var v := (p_z - p_raster.origin.y) / p_raster.spacing
	var i := clampi(floori(u), 0, p_raster.count - 2)
	var j := clampi(floori(v), 0, p_raster.count - 2)
	var fx := clampf(u - i, 0.0, 1.0)
	var fz := clampf(v - j, 0.0, 1.0)
	var k := j * p_raster.count + i
	var a := p_heights[k]
	var b := p_heights[k + 1]
	var c := p_heights[k + p_raster.count]
	var d := p_heights[k + p_raster.count + 1]
	var first := a + (b - a) * fx + (c - a) * fz if fx + fz <= 1.0 else d + (c - d) * (1.0 - fx) + (b - d) * (1.0 - fz)
	var second := a + (b - a) * fx + (d - b) * fz if fx >= fz else a + (c - a) * fz + (d - c) * fx
	return minf(first, second)


## Horizontal distance a point must travel against p_out to be inside terrain.
static func protrusion(p_raster: Raster, p_point: Vector3, p_out: Vector2) -> float:
	if p_point.y <= 0.0 or _sample(p_raster.heights, p_raster, p_point.x, p_point.z) >= p_point.y:
		return 0.0
	var lo := 0.0
	var hi := 2.5
	if _sample(p_raster.heights, p_raster, p_point.x - p_out.x * hi, p_point.z - p_out.y * hi) < p_point.y:
		return hi
	for step in 7:
		var mid := (lo + hi) * 0.5
		if _sample(p_raster.heights, p_raster, p_point.x - p_out.x * mid, p_point.z - p_out.y * mid) >= p_point.y:
			hi = mid
		else:
			lo = mid
	return hi


## Floor vertices that border rock, each with the direction into the open.
static func _wall_edges(p_raster: Raster) -> Array[Dictionary]:
	var edges: Array[Dictionary] = []
	for j in range(2, p_raster.count - 2):
		for i in range(2, p_raster.count - 2):
			if not p_raster.is_open(i, j):
				continue
			if (p_raster.is_open(i + 1, j) and p_raster.is_open(i - 1, j)
					and p_raster.is_open(i, j + 1) and p_raster.is_open(i, j - 1)):
				continue
			var out := Vector2.ZERO
			for dy in range(-2, 3):
				for dx in range(-2, 3):
					if (dx != 0 or dy != 0) and not p_raster.is_open(i + dx, j + dy):
						out -= Vector2(dx, dy) / float(dx * dx + dy * dy)
			if out.length() < 0.1:
				continue
			edges.append({"at": p_raster.origin + Vector2(i, j) * p_raster.spacing, "out": out.normalized()})
	return edges


static func _gameplay_spots(p_layout: Layout) -> Array[Vector2]:
	var spots: Array[Vector2] = [p_layout.player_start(), p_layout.objective_position()]
	for group in p_layout.groups:
		spots.append_array(group["members"])
	for spawn in p_layout.wave_spawns:
		spots.append(spawn["pos"])
	for remain in p_layout.remains:
		spots.append(remain["pos"])
	return spots


static func _near(p_at: Vector2, p_points: Array[Vector2], p_radius: float) -> bool:
	for point in p_points:
		if p_at.distance_squared_to(point) < p_radius * p_radius:
			return true
	return false


# --- placement --------------------------------------------------------------

## Moves a rock along the wall normal until it sticks out no further than
## allowed. Returns {} if it cannot be seated.
static func _seat(p_raster: Raster, p_points: PackedVector3Array, p_all: PackedVector3Array,
		p_basis: Basis, p_at: Vector3, p_out: Vector2, p_low: float, p_high: float) -> Dictionary:
	var out := Vector3(p_out.x, 0.0, p_out.y)
	var origin := p_at + out * 0.6
	var pushed := 0.0
	for pass_index in 10:
		var excess := -INF
		var deepest := 0.0
		for local in p_points:
			var point := origin + p_basis * local
			var depth := protrusion(p_raster, point, p_out)
			deepest = maxf(deepest, depth)
			excess = maxf(excess, depth - (p_low if point.y < HIGH_FROM_Y else p_high))
		if excess <= 0.01:
			# The support points guide the push; a concave wall corner can still
			# catch a vertex between them, so confirm against every vertex.
			excess = _excess(p_raster, p_all, Transform3D(p_basis, origin), p_out, p_low, p_high)
		if excess <= 0.01:
			# Buried rocks would cost triangles and show nothing.
			return {"transform": Transform3D(p_basis, origin), "protrusion": deepest} if deepest > 0.08 else {}
		origin -= out * (excess + 0.01)
		pushed += excess
		if pushed > MAX_PUSH_M:
			return {}
	return {}


## How far the worst vertex exceeds its protrusion limit (-INF if none does).
## One terrain sample per vertex; the search runs only for offenders.
static func _excess(p_raster: Raster, p_vertices: PackedVector3Array, p_transform: Transform3D,
		p_out: Vector2, p_low: float, p_high: float) -> float:
	var excess := -INF
	var back := Vector3(p_out.x, 0.0, p_out.y)
	for point: Vector3 in p_transform * p_vertices:
		if point.y <= 0.0:
			continue
		var limit := p_low if point.y < HIGH_FROM_Y else p_high
		var inside := point - back * (limit + 0.01)
		if (_sample(p_raster.heights, p_raster, inside.x, inside.z) >= point.y
				or _sample(p_raster.heights, p_raster, point.x, point.z) >= point.y):
			continue
		excess = maxf(excess, protrusion(p_raster, point, p_out) - limit)
	return excess


static func _wall_basis(p_out: Vector2, p_pitch: float, p_roll: float, p_scale: Vector3) -> Basis:
	var yaw := atan2(p_out.x, p_out.y)
	return Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, p_pitch) * Basis(Vector3.BACK, p_roll) * Basis.from_scale(p_scale)


static func _place_walls(r_items: Array[Dictionary], p_edges: Array[Dictionary], p_doors: Array[Vector2],
		p_raster: Raster, p_support: Dictionary, p_full: Dictionary, p_rng: RandomNumberGenerator) -> void:
	# Two passes: the main relief low on the wall, then a sparser upper band.
	for band in 2:
		var order := range(p_edges.size())
		RngStreams.shuffle(order, p_rng)
		var taken: Array[Vector2] = []
		var spacing := 1.6 if band == 0 else 2.4
		for index: int in order:
			var at: Vector2 = p_edges[index]["at"]
			var out: Vector2 = p_edges[index]["out"]
			if _near(at, taken, spacing) or _near(at, p_doors, DOOR_CLEAR_FORMATION_M):
				continue
			var roll := p_rng.randf()
			var kind := "bulge"
			var size := p_rng.randf_range(0.85, 1.4)
			# Shallow in depth: the part that shows is then a broad mass, not a cap.
			var scale := Vector3(size, p_rng.randf_range(0.8, 1.25) * size, p_rng.randf_range(0.6, 0.85) * size)
			var y: float
			var tilt := p_rng.randf_range(-0.4, 0.4)
			if band == 0 and roll < 0.42:
				kind = "buttress"
				scale.y = p_rng.randf_range(0.85, 1.15)
				y = 1.75 * scale.y
				tilt *= 0.3
			elif roll > (0.85 if band == 0 else 0.7):
				kind = "ledge"
				# Thickened so it reads as a stratum rather than a shelf.
				scale.y *= 1.6
				y = p_rng.randf_range(1.0, 2.4) if band == 0 else p_rng.randf_range(2.8, 3.8)
				tilt *= 0.35
			else:
				y = p_rng.randf_range(0.5, 2.0) if band == 0 else p_rng.randf_range(2.7, 3.8)
			var jitter := out.orthogonal() * p_rng.randf_range(-0.35, 0.35)
			var basis := _wall_basis(out, p_rng.randf_range(-0.18, -0.04), tilt, scale)
			var seated := _seat(p_raster, p_support[kind], p_full[kind], basis,
					Vector3(at.x + jitter.x, y, at.y + jitter.y), out, PROTRUDE_LOW_M, PROTRUDE_HIGH_M)
			if seated.is_empty():
				continue
			taken.append(at)
			seated["mesh"] = kind
			r_items.append(seated)


static func _place_rubble(r_items: Array[Dictionary], p_edges: Array[Dictionary], p_doors: Array[Vector2],
		p_spots: Array[Vector2], p_raster: Raster, p_support: Dictionary, p_full: Dictionary,
		p_rng: RandomNumberGenerator) -> void:
	var order := range(p_edges.size())
	RngStreams.shuffle(order, p_rng)
	var taken: Array[Vector2] = []
	for index: int in order:
		var at: Vector2 = p_edges[index]["at"]
		var out: Vector2 = p_edges[index]["out"]
		if _near(at, taken, 1.5) or _near(at, p_doors, DOOR_CLEAR_RUBBLE_M) or _near(at, p_spots, SPOT_CLEAR_M):
			continue
		taken.append(at)
		# Gaps keep the wall foot from reading as a continuous kerb.
		if p_rng.randf() < 0.25:
			continue
		var size := p_rng.randf_range(0.65, 1.15)
		var basis := _wall_basis(out, 0.0, p_rng.randf_range(-0.05, 0.05), Vector3(size, size * p_rng.randf_range(0.7, 1.1), size))
		if p_rng.randf() < 0.5:
			basis = basis * Basis(Vector3.UP, PI)
		var seated := _seat(p_raster, p_support["rubble"], p_full["rubble"], basis, Vector3(at.x, 0.03, at.y), out,
				PROTRUDE_RUBBLE_M, PROTRUDE_RUBBLE_M)
		if seated.is_empty():
			continue
		seated["mesh"] = "rubble"
		r_items.append(seated)


static func _place_roof(r_items: Array[Dictionary], p_raster: Raster, p_heights: PackedFloat32Array,
		p_support: Dictionary, p_rng: RandomNumberGenerator) -> void:
	var step := maxi(1, roundi(3.5 / p_raster.spacing))
	for j in range(2, p_raster.count - 2, step):
		for i in range(2, p_raster.count - 2, step):
			var at := p_raster.origin + Vector2(i, j) * p_raster.spacing
			at += Vector2(p_rng.randf_range(-1.2, 1.2), p_rng.randf_range(-1.2, 1.2))
			var size := p_rng.randf_range(0.6, 1.5)
			var basis := Basis(Vector3.UP, p_rng.randf() * TAU) * Basis.from_scale(Vector3(size, size * p_rng.randf_range(0.7, 1.3), size))
			if p_rng.randf() < 0.2 or not p_raster.is_open(i, j):
				continue
			var centre := _sample(p_heights, p_raster, at.x, at.y)
			if is_nan(centre):
				continue
			var origin := Vector3(at.x, centre, at.y)
			var excess := -INF
			for local: Vector3 in p_support["roof"]:
				var point := origin + basis * local
				var roof_y := _sample(p_heights, p_raster, point.x, point.z)
				if not is_nan(roof_y):
					excess = maxf(excess, roof_y - point.y - DROP_ROOF_M)
			if excess == -INF:
				continue
			origin.y += excess
			r_items.append({"mesh": "roof", "transform": Transform3D(basis, origin), "protrusion": DROP_ROOF_M})


# --- nodes ------------------------------------------------------------------

## One MultiMesh per (chunk, mesh, LOD). Instance transforms are relative to the
## chunk centre so visibility ranges measure from the chunk, not the world origin.
static func _chunked(p_name: String, p_items: Array[Dictionary], p_meshes: Dictionary, p_shadows: bool) -> Node3D:
	var holder := Node3D.new()
	holder.name = p_name
	var chunks := {}
	var deepest := 0.0
	for item in p_items:
		var origin: Vector3 = (item["transform"] as Transform3D).origin
		var key := [floori(origin.x / CHUNK_M), floori(origin.z / CHUNK_M), item["mesh"]]
		if not chunks.has(key):
			chunks[key] = []
		(chunks[key] as Array).append(item["transform"])
		deepest = maxf(deepest, item["protrusion"])
	for key: Array in chunks:
		var transforms: Array = chunks[key]
		var centre := Vector3((key[0] + 0.5) * CHUNK_M, 0.0, (key[1] + 0.5) * CHUNK_M)
		for lod in 2:
			var multimesh := MultiMesh.new()
			multimesh.transform_format = MultiMesh.TRANSFORM_3D
			multimesh.mesh = p_meshes["%s_LOD%d" % [key[2], lod]]
			multimesh.instance_count = transforms.size()
			for n in transforms.size():
				var local: Transform3D = transforms[n]
				local.origin -= centre
				multimesh.set_instance_transform(n, local)
			var instance := MultiMeshInstance3D.new()
			instance.name = "%s_%d_%d_LOD%d" % [key[2], key[0], key[1], lod]
			instance.position = centre
			instance.multimesh = multimesh
			instance.material_override = MATERIAL
			if lod == 0:
				instance.visibility_range_end = LOD_SWITCH_M
				instance.cast_shadow = (GeometryInstance3D.SHADOW_CASTING_SETTING_ON if p_shadows
						else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
			else:
				instance.visibility_range_begin = LOD_SWITCH_M
				instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			holder.add_child(instance)
	holder.set_meta("instances", p_items.size())
	holder.set_meta("max_protrusion_m", deepest)
	return holder
