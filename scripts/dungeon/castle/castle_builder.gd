extends Node3D
## Greybox castle from a castle layout (castle_generator.gd): floors, walls,
## pointed doorway arches, a cross vault over each room, pointed barrel vaults over
## corridors and stairs, visible steps over smooth ramp colliders, pillars,
## balcony openings with a railing, and the navmesh. Add it to the tree, then
## call build().
##
## It offers what the shared level code asks of a builder (ground_at, faces,
## walls.chunks, nav_region, timings, on_stage, a "Rocks" node) and records in
## kit_slots where each castle kit piece belongs (castle_visual_kit.gd).
##
## Everything is in the kit's measures (art-source/gothic_castle/KIT.md): 2.3 m
## cells, walls 0.55 m thick inside their cell, 5.2 m to the spring line.

const Layout := preload("res://scripts/dungeon/multi_layout.gd")
const Generator := preload("res://scripts/dungeon/castle/castle_generator.gd")
const Graph := preload("res://scripts/dungeon/dungeon_graph.gd")

const WALL_T := 0.55
const WALL_H := 5.2
## Vault rise above the spring line: rooms and corridors.
const GROIN_RISE := 2.0
const BARREL_RISE := 1.85
## A room's vault springs at its four corners only; this much of a half span is
## cut off the ellipse's crown, which makes the point.
const VAULT_POINT := 0.3
## Grid steps of a room vault per cell.
const VAULT_STEPS := 4
## Doorway arches stay over the 4.6 m every ceiling keeps.
const DOOR_SPRING := 4.6
const DOOR_APEX := 5.15
const RAIL_H := 1.1
const RAIL_T := 0.2
## The kit's gapped balcony pieces stand a post at each side of the way through,
## this far in from the ends of a one-cell side, or out from the middle of a
## two-cell one; its collider is as thick as the rail, so none of it overhangs
## the opening.
const POST_FROM_END_M := 0.18
const POST_FROM_MIDDLE_M := 0.98
const POST_M := RAIL_T
## Six steps to a cell's metre of rise, as the kit's stair.
const STEP_RISE_M := 1.0 / 6.0
## Walls of a flight reach this far under the ramp, behind the steps.
const FOOT_M := 0.5
## Kit wall blocks of a flight cell reach this far under its lower end: behind
## the steps, short of the soffit. Those of the upper landing, behind its floor.
const WALL_FOOT_M := 0.3
const LANDING_FOOT_M := 0.06
const CHUNK_M := 16.0
const ARC := 8
const SNAP_M := 0.0005
const COLOURS := {"Floor": Color(0.22, 0.21, 0.2), "Walls": Color(0.3, 0.29, 0.28),
		"Ceiling": Color(0.26, 0.25, 0.25), "Shafts": Color(0.2, 0.19, 0.19)}
const HOLDER_OF := {"floor": "Floor", "ramp": "Floor", "wall": "Walls", "ceiling": "Ceiling", "shaft": "Shafts",
		"guard": "Walls", "step": "Floor", "head": "Ceiling", "pillar": "Walls",
		"barrel": "Ceiling", "flight_vault": "Ceiling"}
## Kinds drawn apart so that a visual kit can swap them by itself (mesh meta
## "part"); they collide as the surfaces named here.
const FACES_OF := {"head": "ceiling", "pillar": "wall", "barrel": "ceiling", "flight_vault": "ceiling"}

var nav_region: NavigationRegion3D
var timings := {}
var on_stage := Callable()
var open_loops := 0
## Outline of each balcony opening, in the order of the layout's ledges.
var openings: Array[PackedVector2Array] = []
## Collision triangles per surface kind. "ramp": the flights of stairs, walked
## on but never seen (so they are no occluder: the steps lie under them).
## "guard": unseen upward extension of walls and pillars into the vault (_guard).
var faces := {"floor": PackedVector3Array(), "ramp": PackedVector3Array(), "wall": PackedVector3Array(),
		"ceiling": PackedVector3Array(), "shaft": PackedVector3Array(), "guard": PackedVector3Array()}
## No separate wall chunks: every castle surface collides as it looks.
var walls := {"chunks": []}
## {piece, transform, level, ...}: see castle_visual_kit.gd.
var kit_slots: Array[Dictionary] = []

var _layout: Layout
var _cell := 2.3
## [kind, Vector3i chunk] -> {"mesh": Array, "solid": Array} of vertices (plain
## Arrays: a packed array inside a Dictionary is copied on every append).
var _buckets := {}
## Vector2i -> Array of pieces {cells, level, corridor (-1 for a room)}.
var _pieces := {}
## Vector2i -> Array of [Rect2, bottom, top, round]: solids for front_distance().
var _solids := {}


func build(p_layout: Layout, p_walls_ready := Callable()) -> void:
	_layout = p_layout
	_cell = p_layout.params["cell_m"]
	var t := Time.get_ticks_usec()
	_index_pieces()
	t = _time("spans", t)
	var doors := _doors()
	for room in p_layout.rooms:
		_build_room(room, doors)
	for i in p_layout.corridors.size():
		if p_layout.corridors[i]["ramp"]:
			_build_stair(i)
		else:
			_build_corridor(i)
	for door: Dictionary in doors.values():
		_build_doorway(door)
	openings.clear()
	for ledge in p_layout.ledges:
		var cells: Rect2i = ledge["cells"]
		var from := Vector2(cells.position) * _cell
		var to := Vector2(cells.end) * _cell
		openings.append(PackedVector2Array([from, Vector2(to.x, from.y), to, Vector2(from.x, to.y)]))
		_build_balcony(ledge)
	for obstacle in p_layout.obstacles:
		_build_pillar(obstacle)
	t = _time("walls", t)
	if p_walls_ready.is_valid():
		p_walls_ready.call()
	t = _time("floor_ceiling", t)
	_add_bodies()
	var rocks := Node3D.new()
	rocks.name = "Rocks"
	rocks.set_meta("items", [])
	add_child(rocks)
	t = _time("bodies", t)
	_bake_navigation()
	t = _time("navmesh", t)


func _time(p_stage: String, p_since: int) -> int:
	var now := Time.get_ticks_usec()
	timings[p_stage] = (now - p_since) / 1000.0
	if on_stage.is_valid():
		on_stage.call(p_stage)
		now = Time.get_ticks_usec()
	return now


# --- queries ----------------------------------------------------------------

## Walking surface height at p_at on the space at about p_floor.
func ground_at(p_at: Vector2, p_floor: float) -> float:
	var best := p_floor
	var off := INF
	for piece: Dictionary in _pieces.get(Vector2i((p_at / _cell).floor()), []):
		var y: float = piece["floor_y"] if piece["corridor"] < 0 else _corridor_y(piece["corridor"], p_at)
		if absf(y - p_floor) < off:
			off = absf(y - p_floor)
			best = y
	return best


## Horizontal distance from the nearest wall, rail or pillar at p_point's
## height, positive in the open, clamped to +-3.
func front_distance(p_point: Vector3, p_floor: float) -> float:
	var at := Vector2(p_point.x, p_point.z)
	var cell := Vector2i((at / _cell).floor())
	var open := false
	for piece: Dictionary in _pieces.get(cell, []):
		var y := ground_at(at, p_floor)
		open = open or absf(y - p_floor) < 1.5
	var best := 3.0
	for dz in range(-1, 2):
		for dx in range(-1, 2):
			for solid: Array in _solids.get(cell + Vector2i(dx, dz), []):
				if p_point.y < solid[1] or p_point.y > solid[2]:
					continue
				var rect: Rect2 = solid[0]
				var away := at.distance_to(at.clamp(rect.position, rect.end))
				if solid[3]:
					away = at.distance_to(rect.get_center()) - rect.size.x * 0.5
				elif rect.has_point(at):
					away = -minf(minf(at.x - rect.position.x, rect.end.x - at.x),
							minf(at.y - rect.position.y, rect.end.y - at.y))
				best = minf(best, away)
	return best if open else -3.0


## Spring line of the vault over the floor at p_floor.
func ceiling_at(p_at: Vector2, p_floor: float) -> float:
	return ground_at(p_at, p_floor) + WALL_H


func ceiling_near(p_at: Vector2, p_floor: float) -> float:
	return ceiling_at(p_at, p_floor)


func _corridor_y(p_index: int, p_at: Vector2) -> float:
	var path: PackedVector3Array = _layout.corridors[p_index]["path"]
	var along := Vector2(Generator.DIRS[_layout.corridors[p_index]["dir"]])
	var s := (p_at - Vector2(path[0].x, path[0].z)).dot(along)
	var from := Vector2(path[0].x, path[0].z)
	for i in range(1, path.size()):
		var next := (Vector2(path[i].x, path[i].z) - from).dot(along)
		if s <= next:
			var before := (Vector2(path[i - 1].x, path[i - 1].z) - from).dot(along)
			return lerpf(path[i - 1].y, path[i].y, clampf((s - before) / maxf(next - before, 1e-6), 0.0, 1.0))
	return path[-1].y


# --- plan -------------------------------------------------------------------

func _index_pieces() -> void:
	for room in _layout.rooms:
		_index(room["cells"], {"floor_y": room["floor_y"], "corridor": -1})
	for i in _layout.corridors.size():
		_index(_layout.corridors[i]["cells"], {"floor_y": 0.0, "corridor": i})


func _index(p_cells: Rect2i, p_piece: Dictionary) -> void:
	for z in range(p_cells.position.y, p_cells.end.y):
		for x in range(p_cells.position.x, p_cells.end.x):
			var key := Vector2i(x, z)
			if not _pieces.has(key):
				_pieces[key] = []
			(_pieces[key] as Array).append(p_piece)


## Openings in room walls: "room dir lane" -> {room, dir, lane}.
func _doors() -> Dictionary:
	var doors := {}
	for c in _layout.corridors:
		var cells: Rect2i = c["cells"]
		var lane := cells.position.y if c["dir"] % 2 == 0 else cells.position.x
		for end: Array in [[c["a"], c["dir"]], [c["b"], (int(c["dir"]) + 2) % 4]]:
			doors["%d %d %d" % [end[0], end[1], lane]] = {"room": end[0], "dir": end[1], "lane": lane}
	return doors


func _cell_rect(p_cell: Vector2i) -> Rect2:
	return Rect2(Vector2(p_cell) * _cell, Vector2.ONE * _cell)


## The strip of p_width inside p_rect along its side facing Generator.DIRS[p_dir].
static func _strip(p_rect: Rect2, p_dir: int, p_width: float) -> Rect2:
	match p_dir:
		0:
			return Rect2(p_rect.end.x - p_width, p_rect.position.y, p_width, p_rect.size.y)
		1:
			return Rect2(p_rect.position.x, p_rect.end.y - p_width, p_rect.size.x, p_width)
		2:
			return Rect2(p_rect.position.x, p_rect.position.y, p_width, p_rect.size.y)
	return Rect2(p_rect.position.x, p_rect.position.y, p_rect.size.x, p_width)


## The two ends of that side, in order along it.
static func _edge(p_rect: Rect2, p_dir: int) -> Array[Vector2]:
	match p_dir:
		0:
			return [Vector2(p_rect.end.x, p_rect.position.y), p_rect.end]
		1:
			return [Vector2(p_rect.position.x, p_rect.end.y), p_rect.end]
		2:
			return [p_rect.position, Vector2(p_rect.position.x, p_rect.end.y)]
	return [p_rect.position, Vector2(p_rect.end.x, p_rect.position.y)]


## Height of a two-centre pointed arch of half span p_half and rise p_rise, at
## p_off from its middle.
static func _arch(p_off: float, p_half: float, p_rise: float) -> float:
	# Exactly zero at the springing: rounding there left neighbouring bays 3 mm apart.
	if absf(p_off) > p_half - 0.0001:
		return 0.0
	var radius := (p_half * p_half + p_rise * p_rise) / (2.0 * p_half)
	var off := minf(absf(p_off), p_half) + radius - p_half
	return sqrt(maxf(0.0, radius * radius - off * off))


# --- rooms ------------------------------------------------------------------

## Height of p_room's cross vault above the spring line at p_at: two pointed
## vaults crossing, whichever is higher, so it comes down only in the corners and
## the arches stand on the walls.
func _vault(p_room: Dictionary, p_at: Vector2) -> float:
	var rect: Rect2 = p_room["rect"]
	var off := (p_at - rect.get_center()) / (rect.size * 0.5)
	return maxf(_profile(off.x), _profile(off.y)) * GROIN_RISE


## 1 at 0, exactly 0 at +-1: an elliptic quarter with its crown cut off.
static func _profile(p_off: float) -> float:
	var u := absf(p_off)
	if u > 0.9999:
		return 0.0
	var cut := VAULT_POINT / (1.0 + VAULT_POINT)
	var at := (u + VAULT_POINT) / (1.0 + VAULT_POINT)
	return sqrt((1.0 - at * at) / (1.0 - cut * cut))



func _build_room(p_room: Dictionary, p_doors: Dictionary) -> void:
	var cells: Rect2i = p_room["cells"]
	var floor_y: float = p_room["floor_y"]
	var open_floor: Array[Rect2i] = []
	var open_vault: Array[Rect2i] = []
	for ledge in _layout.ledges:
		if ledge["upper"] == p_room["id"]:
			open_floor.append(ledge["cells"])
		if ledge["lower"] == p_room["id"]:
			open_vault.append(ledge["cells"])
	for z in range(cells.position.y, cells.end.y):
		for x in range(cells.position.x, cells.end.x):
			var cell := Vector2i(x, z)
			var rect := _cell_rect(cell)
			var holed := open_floor.any(func(r: Rect2i) -> bool: return r.has_point(cell))
			if not holed:
				_flat("floor", rect, floor_y, Vector3.UP)
				_slot_cell("cs_floor_flag_2p3", rect, floor_y, 1, p_room["level"])
			for dir in 4:
				if cells.has_point(cell + Generator.DIRS[dir]):
					continue
				_slot_cell("cs_vault_head_2p3", rect, floor_y + WALL_H, dir, p_room["level"])
				var across := 1 - dir % 2
				var door := false
				for lane: int in [cell[across], cell[across] - 1]:
					door = door or p_doors.has("%d %d %d" % [p_room["id"], dir, lane])
				if not door:
					_box("wall", _strip(rect, dir, WALL_T), floor_y, floor_y + WALL_H)
					_slot_cell("cs_wall_2p3", rect, floor_y, dir, p_room["level"])
				# Stone between the top of the wall and the vault, over doors too,
				# flush with the wall: the wall below has no top to see into.
				var edge := _edge(rect, dir)
				var inward := -Vector2(Generator.DIRS[dir]) * WALL_T
				_under_vault(p_room, edge[0] + inward, edge[1] + inward, floor_y + WALL_H, -Generator.DIRS[dir])
	_room_vault(p_room, open_vault)
	var area: Rect2 = p_room["rect"]
	kit_slots.append({"piece": "room_vault", "level": p_room["level"], "size": area.size, "rise": GROIN_RISE,
			"open": open_vault, "transform": Transform3D(Basis.IDENTITY,
			Vector3(area.position.x, floor_y + WALL_H, area.position.y))})


## Point p_step grid steps into p_cell, and on the vault there.
func _vault_point(p_room: Dictionary, p_cell: Vector2i, p_step: Vector2i) -> Vector3:
	var p := Vector2(p_cell * VAULT_STEPS + p_step) * (_cell / VAULT_STEPS)
	return Vector3(p.x, p_room["floor_y"] + WALL_H + _vault(p_room, p), p.y)


## The vault over the room, but for the cells under a balcony.
func _room_vault(p_room: Dictionary, p_open: Array[Rect2i]) -> void:
	var cells: Rect2i = p_room["cells"]
	for z in range(cells.position.y, cells.end.y):
		for x in range(cells.position.x, cells.end.x):
			var cell := Vector2i(x, z)
			if p_open.any(func(r: Rect2i) -> bool: return r.has_point(cell)):
				continue
			for j in VAULT_STEPS:
				for i in VAULT_STEPS:
					_quad("ceiling", _vault_point(p_room, cell, Vector2i(i, j)), _vault_point(p_room, cell, Vector2i(i + 1, j)),
							_vault_point(p_room, cell, Vector2i(i + 1, j + 1)), _vault_point(p_room, cell, Vector2i(i, j + 1)),
							Vector3.DOWN)


## The face between the level p_bottom and the room vault along p_from-p_to (a
## cell side or several), reaching just past the vault so no slit is left.
func _under_vault(p_room: Dictionary, p_from: Vector2, p_to: Vector2, p_bottom: float, p_facing: Vector2i) -> void:
	var steps := roundi(p_from.distance_to(p_to) / _cell) * VAULT_STEPS
	for i in steps:
		var a := p_from.lerp(p_to, float(i) / steps)
		var b := p_from.lerp(p_to, float(i + 1) / steps)
		var over: float = p_room["floor_y"] + WALL_H + 0.15
		_quad("head", Vector3(a.x, p_bottom, a.y), Vector3(b.x, p_bottom, b.y),
				Vector3(b.x, over + _vault(p_room, b), b.y), Vector3(a.x, over + _vault(p_room, a), a.y),
				Vector3(p_facing.x, 0.0, p_facing.y))


## The face under a pointed arch standing on p_from-p_to, from p_spring up,
## seen from the side p_facing.
func _lunette(p_from: Vector2, p_to: Vector2, p_spring: float, p_half: float, p_rise: float, p_facing: Vector2i) -> void:
	var mid := (p_from + p_to) * 0.5
	var along := (p_to - p_from).normalized()
	var facing := Vector3(p_facing.x, 0.0, p_facing.y)
	for i in ARC:
		var s0 := -p_half + 2.0 * p_half * i / ARC
		var s1 := -p_half + 2.0 * p_half * (i + 1) / ARC
		var a := mid + along * s0
		var b := mid + along * s1
		_quad("head", Vector3(a.x, p_spring, a.y), Vector3(b.x, p_spring, b.y),
				Vector3(b.x, p_spring + _arch(s1, p_half, p_rise), b.y),
				Vector3(a.x, p_spring + _arch(s0, p_half, p_rise), a.y), facing)


## The wall round a corridor mouth: a post each side and a pointed arch over the
## opening, inside the room.
func _build_doorway(p_door: Dictionary) -> void:
	var room: Dictionary = _layout.rooms[p_door["room"]]
	var dir: int = p_door["dir"]
	var across := 1 - dir % 2
	var floor_y: float = room["floor_y"]
	var first: Vector2i = room["cells"].position
	var along := 1 - across
	first[along] = room["cells"].end[along] - 1 if dir < 2 else room["cells"].position[along]
	first[across] = p_door["lane"]
	var span := Vector2i.ZERO
	span[across] = 1
	var rect := _cell_rect(first).merge(_cell_rect(first + span))
	var strip := _strip(rect, dir, WALL_T)
	var post := Vector2.ONE * WALL_T
	_box("wall", Rect2(strip.position, post), floor_y, floor_y + WALL_H)
	_box("wall", Rect2(strip.end - post, post), floor_y, floor_y + WALL_H)
	_guard(strip, floor_y + WALL_H)

	var width := strip.size[across]
	var half := width * 0.5 - WALL_T
	var normal := Vector3(Generator.DIRS[dir].x, 0.0, Generator.DIRS[dir].y)
	var point := func(s: float, y: float, depth: float) -> Vector3:
		# s: from the middle along the wall; depth: from the outer face inwards.
		var p := strip.get_center()
		p[across] += s
		p[along] += (WALL_T * 0.5 - depth) * (1.0 if dir < 2 else -1.0)
		return Vector3(p.x, floor_y + y, p.y)
	for i in ARC:
		var s0 := -half + 2.0 * half * i / ARC
		var s1 := -half + 2.0 * half * (i + 1) / ARC
		var y0 := DOOR_SPRING + _profile(s0 / half) * (DOOR_APEX - DOOR_SPRING)
		var y1 := DOOR_SPRING + _profile(s1 / half) * (DOOR_APEX - DOOR_SPRING)
		for depth: float in [0.0, WALL_T]:
			_quad("wall", point.call(s0, y0, depth), point.call(s1, y1, depth), point.call(s1, WALL_H, depth),
					point.call(s0, WALL_H, depth), normal if depth == 0.0 else -normal)
		_quad("wall", point.call(s0, y0, 0.0), point.call(s1, y1, 0.0), point.call(s1, y1, WALL_T),
				point.call(s0, y0, WALL_T), Vector3.DOWN)
	var mid := strip.get_center()
	_slot("cs_wall_2G_doorway", Vector3(mid.x, floor_y, mid.y), Vector2(Generator.DIRS[dir]),
			Vector3(-_cell, 0.0, WALL_T * 0.5), room["level"])
	_slot("cs_vault_corridor_end", Vector3(mid.x, floor_y + WALL_H, mid.y), Vector2(Generator.DIRS[dir]),
			Vector3(-_cell, 0.0, WALL_T * 0.5), room["level"])


# --- corridors and stairs ----------------------------------------------------

## Point of a corridor s metres along it and p_across from its left edge.
func _corridor_point(p_corridor: Dictionary, p_s: float, p_across: float, p_y: float) -> Vector3:
	var path: PackedVector3Array = p_corridor["path"]
	var along := Vector2(Generator.DIRS[p_corridor["dir"]])
	var side := Vector2(-along.y, along.x)
	var at := Vector2(path[0].x, path[0].z) + along * p_s + side * (p_across - float(p_corridor["width"]) * 0.5)
	return Vector3(at.x, p_y, at.y)


## Walls, barrel vault and its end faces between p_s0 and p_s1, the floor going
## from p_y0 to p_y1.
func _corridor_shell(p_corridor: Dictionary, p_s0: float, p_s1: float, p_y0: float, p_y1: float) -> void:
	var width: float = p_corridor["width"]
	var along := Vector2(Generator.DIRS[p_corridor["dir"]])
	var side := Vector2(-along.y, along.x)
	var foot := FOOT_M if p_y0 != p_y1 else 0.0
	for edge: Array in [[0.0, WALL_T, side], [width, width - WALL_T, -side]]:
		var facing := Vector3(edge[2].x, 0.0, edge[2].y)
		var inner: float = edge[1]
		_quad("wall", _corridor_point(p_corridor, p_s0, inner, p_y0 - foot), _corridor_point(p_corridor, p_s1, inner, p_y1 - foot),
				_corridor_point(p_corridor, p_s1, inner, p_y1 + WALL_H), _corridor_point(p_corridor, p_s0, inner, p_y0 + WALL_H), facing)
		var a := _corridor_point(p_corridor, p_s0, edge[0], 0.0)
		var b := _corridor_point(p_corridor, p_s1, inner, 0.0)
		var rect := Rect2(Vector2(a.x, a.z), Vector2.ZERO).expand(Vector2(b.x, b.z))
		_remember(rect, minf(p_y0, p_y1) - foot, maxf(p_y0, p_y1) + WALL_H)
	var half := width * 0.5 - WALL_T
	for i in ARC:
		var t0 := -half + 2.0 * half * i / ARC
		var t1 := -half + 2.0 * half * (i + 1) / ARC
		var h0 := WALL_H + _arch(t0, half, BARREL_RISE)
		var h1 := WALL_H + _arch(t1, half, BARREL_RISE)
		var a0 := width * 0.5 + t0
		var a1 := width * 0.5 + t1
		_quad("barrel" if p_y0 == p_y1 else "flight_vault", _corridor_point(p_corridor, p_s0, a0, p_y0 + h0), _corridor_point(p_corridor, p_s0, a1, p_y0 + h1),
				_corridor_point(p_corridor, p_s1, a1, p_y1 + h1), _corridor_point(p_corridor, p_s1, a0, p_y1 + h0), Vector3.DOWN)


## The two faces that close a corridor's vault against its rooms' walls.
func _corridor_ends(p_corridor: Dictionary) -> void:
	var path: PackedVector3Array = p_corridor["path"]
	var dir: Vector2i = Generator.DIRS[p_corridor["dir"]]
	var width: float = p_corridor["width"]
	var length := Vector2(path[-1].x - path[0].x, path[-1].z - path[0].z).length()
	for end: Array in [[0.0, path[0].y, dir], [length, path[-1].y, -dir]]:
		var a := _corridor_point(p_corridor, end[0], WALL_T, 0.0)
		var b := _corridor_point(p_corridor, end[0], width - WALL_T, 0.0)
		_lunette(Vector2(a.x, a.z), Vector2(b.x, b.z), end[1] + WALL_H, width * 0.5 - WALL_T, BARREL_RISE, end[2])


## One barrel piece per cross-section, the walls as two cell-long pieces.
## p_wall_y: the walls and vault bay of a flight stand at their cell's upper end,
## as the kit's stair is made, so that no gap opens between them.
func _corridor_slots(p_corridor: Dictionary, p_s: float, p_y: float, p_level: int, p_floor: bool,
		p_wall_y := p_y, p_courses := {}) -> void:
	var dir: int = p_corridor["dir"]
	var width: float = p_corridor["width"]
	var centre := _corridor_point(p_corridor, p_s + _cell * 0.5, width * 0.5, p_y)
	var along := Vector2(Generator.DIRS[dir])
	var side := Vector2(-along.y, along.x)
	var yaw := atan2(-along.y, along.x)
	var basis := Basis(Vector3.UP, yaw)
	kit_slots.append({"piece": "cs_vault_barrel_2p3", "level": p_level, "transform": Transform3D(basis,
			Vector3(centre.x, p_wall_y + WALL_H, centre.z) + basis * Vector3(-_cell * 0.5, 0.0, _cell))})
	for half: float in [-0.5, 0.5]:
		var at := centre + Vector3(side.x, 0.0, side.y) * _cell * half
		_slot("cs_wall_2p3", Vector3(at.x, p_wall_y, at.z), side * signf(half),
				Vector3(-_cell * 0.5, 0.0, _cell * 0.5), p_level)
		if not p_courses.is_empty():
			kit_slots[-1].merge(p_courses)
		if p_floor:
			_slot("cs_floor_flag_2p3", at, Vector2(0.0, 1.0), Vector3(-_cell * 0.5, 0.0, _cell * 0.5), p_level)


func _build_corridor(p_index: int) -> void:
	var c: Dictionary = _layout.corridors[p_index]
	var y: float = c["door_a"].y
	var cells: Rect2i = c["cells"]
	var rect := Rect2(Vector2(cells.position) * _cell, Vector2(cells.size) * _cell)
	_flat("floor", rect, y, Vector3.UP)
	var length := Vector2(c["door_b"].x - c["door_a"].x, c["door_b"].z - c["door_a"].z).length()
	_corridor_shell(c, 0.0, length, y, y)
	_corridor_ends(c)
	var level: int = _layout.rooms[c["a"]]["level"]
	for n in roundi(length / _cell):
		_corridor_slots(c, n * _cell, y, level, true)


## Flat landings at both ends, between them one flight: steps to look at, a ramp
## to walk on. Written from the low end.
func _build_stair(p_index: int) -> void:
	var c: Dictionary = _layout.corridors[p_index]
	var path: PackedVector3Array = c["path"]
	var width: float = c["width"]
	var length := Vector2(path[-1].x - path[0].x, path[-1].z - path[0].z).length()
	# Distances along the corridor where the flight starts and ends.
	var from := 0.0
	var to := length
	for p in path:
		var s := Vector2(p.x - path[0].x, p.z - path[0].z).length()
		if is_equal_approx(p.y, path[0].y):
			from = maxf(from, s)
		if is_equal_approx(p.y, path[-1].y):
			to = minf(to, s)
	var low := minf(path[0].y, path[-1].y)
	var level: int = roundi(low / _layout.level_height_m)
	for part: Array in [[0.0, from, path[0].y, path[0].y], [from, to, path[0].y, path[-1].y], [to, length, path[-1].y, path[-1].y]]:
		if part[1] - part[0] > 0.01:
			_corridor_shell(c, part[0], part[1], part[2], part[3])
			var flight: bool = part[2] != part[3]
			_quad("ramp" if flight else "floor", _corridor_point(c, part[0], 0.0, part[2]), _corridor_point(c, part[0], width, part[2]),
					_corridor_point(c, part[1], width, part[3]), _corridor_point(c, part[1], 0.0, part[3]), Vector3.UP,
					not flight)
			for n in roundi((part[1] - part[0]) / _cell):
				var t: float = n * _cell / (part[1] - part[0])
				var next: float = (n + 1) * _cell / (part[1] - part[0])
				# A visual kit lays the walls of a flight and of its upper landing
				# on courses counted from the low floor, down to what is walked on.
				var walked := minf(lerpf(part[2], part[3], t), lerpf(part[2], part[3], next))
				var courses := {}
				if flight or walked > low + 0.01:
					courses = {"anchor": low, "bottom": walked - (WALL_FOOT_M if flight else LANDING_FOOT_M)}
				_corridor_slots(c, part[0] + n * _cell, lerpf(part[2], part[3], t), level, not flight,
						maxf(lerpf(part[2], part[3], t), lerpf(part[2], part[3], next)), courses)
	_corridor_ends(c)

	# Steps, seen only: the ramp cuts each at half its riser, so a foot on the
	# ramp is never more than half a riser off the tread.
	var rise: float = path[-1].y - path[0].y
	var up := signf(rise)
	var bottom := from if up > 0.0 else to
	var run := to - from
	var count := roundi(absf(rise) / STEP_RISE_M)
	var tread := run / count
	var step := absf(rise) / count
	var along := Vector2(Generator.DIRS[c["dir"]])
	var downhill := Vector3(-along.x, 0.0, -along.y) * up
	for k in count + 1:
		var s0 := bottom + up * tread * k
		var under := low + maxf(step * (k - 0.5), 0.0)
		var over := low + minf(step * (k + 0.5), absf(rise))
		_quad("step", _corridor_point(c, s0, 0.0, under), _corridor_point(c, s0, width, under),
				_corridor_point(c, s0, width, over), _corridor_point(c, s0, 0.0, over), downhill, true, false)
		if k < count:
			var s1 := bottom + up * tread * (k + 1)
			_quad("step", _corridor_point(c, s0, 0.0, over), _corridor_point(c, s0, width, over),
					_corridor_point(c, s1, width, over), _corridor_point(c, s1, 0.0, over), Vector3.UP, true, false)
	var mid := _corridor_point(c, from, width * 0.5, path[0].y)
	var high := _corridor_point(c, to, width * 0.5, path[-1].y)
	var foot := mid if up > 0.0 else high
	var basis := Basis(Vector3.UP, atan2(downhill.x, downhill.z))
	# Origin as the kit's stairs: SW corner of the low end, rising toward -Z.
	kit_slots.append({"piece": "stair_flight", "level": level, "rise": absf(rise), "run": run, "width": width,
			"transform": Transform3D(basis, foot + basis * Vector3(-width * 0.5, 0.0, 0.0))})


# --- balconies and pillars ---------------------------------------------------

## The shaft from the lower vault up to the upper floor, and the railing round
## the opening with one way through.
func _build_balcony(p_ledge: Dictionary) -> void:
	var cells: Rect2i = p_ledge["cells"]
	var hole := Rect2(Vector2(cells.position) * _cell, Vector2(cells.size) * _cell)
	var top: float = _layout.rooms[p_ledge["upper"]]["floor_y"]
	var lower: Dictionary = _layout.rooms[p_ledge["lower"]]
	var level: int = _layout.rooms[p_ledge["upper"]]["level"]
	for dir in 4:
		var edge := _edge(hole, dir)
		var inward := Vector3(-Generator.DIRS[dir].x, 0.0, -Generator.DIRS[dir].y)
		var side_cells: int = cells.size.x
		var steps := side_cells * VAULT_STEPS
		for i in steps:
			var a := edge[0].lerp(edge[1], float(i) / steps)
			var b := edge[0].lerp(edge[1], float(i + 1) / steps)
			var spring: float = lower["floor_y"] + WALL_H
			_quad("shaft", Vector3(a.x, spring + _vault(lower, a), a.y), Vector3(b.x, spring + _vault(lower, b), b.y),
					Vector3(b.x, top, b.y), Vector3(a.x, top, a.y), inward)
		# The rail stands on the floor just outside the opening.
		var outside := hole.grow(RAIL_T)
		var rail := _strip(outside, dir, RAIL_T)
		var across := 1 - dir % 2
		var gapped: bool = dir == p_ledge["gap"]
		if gapped:
			# The way through is one cell wide: all of a 2.3 m side.
			var stub := rail.size
			stub[across] = (rail.size[across] - _cell) * 0.5
			if stub[across] > RAIL_T * 2.0:
				_box("wall", Rect2(rail.position, stub), top, top + RAIL_H)
				_box("wall", Rect2(rail.end - stub, stub), top, top + RAIL_H)
			var centre := rail.get_center()
			var along := (edge[1] - edge[0]).normalized()
			var from_middle := _cell * 0.5 - POST_FROM_END_M if side_cells == 1 else POST_FROM_MIDDLE_M
			for way: float in [-1.0, 1.0]:
				_box("wall", Rect2(centre + along * from_middle * way, Vector2.ZERO).grow(POST_M * 0.5), top, top + RAIL_H)
		else:
			_box("wall", rail, top, top + RAIL_H)
		var mid := (edge[0] + edge[1]) * 0.5
		# A floor piece outside this side, its -Z edge on the opening.
		var piece := "ledge_balcony_%s%s" % ["4p6" if side_cells == 2 else "2p3", "_gap" if gapped else ""]
		_slot(piece, Vector3(mid.x, top, mid.y), Vector2(Generator.DIRS[dir]),
				Vector3(-_cell * side_cells * 0.5, 0.0, _cell), level)


func _build_pillar(p_obstacle: Dictionary) -> void:
	var pos: Vector2 = p_obstacle["pos"]
	var radius: float = p_obstacle["radius"]
	var y: float = p_obstacle["level"] * _layout.level_height_m
	var room: Dictionary = {}
	for other in _layout.rooms:
		if other["level"] == p_obstacle["level"] and (other["rect"] as Rect2).has_point(pos):
			room = other
	var height := WALL_H + _vault(room, pos)
	var drawn := PackedVector3Array()
	for i in 12:
		var a := pos + Vector2.from_angle(TAU * i / 12.0) * radius
		var b := pos + Vector2.from_angle(TAU * (i + 1) / 12.0) * radius
		var out := (a + b) * 0.5 - pos
		# Up into the vault it carries.
		var corners := [Vector3(a.x, y, a.y), Vector3(b.x, y, b.y),
				Vector3(b.x, y + WALL_H + _vault(room, b) + 0.05, b.y), Vector3(a.x, y + WALL_H + _vault(room, a) + 0.05, a.y)]
		_quad("pillar", corners[0], corners[1], corners[2], corners[3], Vector3(out.x, 0.0, out.y))
		# Clockwise from outside, as _quad draws it: the kit's stand-in.
		drawn.append_array([corners[0], corners[1], corners[2], corners[0], corners[2], corners[3]])
	_remember(Rect2(pos, Vector2.ZERO).grow(radius), y, y + height, true)
	kit_slots.append({"piece": "cs_pillar_round", "level": p_obstacle["level"], "height": height, "greybox": drawn,
			"transform": Transform3D(Basis.IDENTITY, Vector3(pos.x, y, pos.y))})


# --- kit slots ----------------------------------------------------------------

## A kit piece on a cell: origin at its SW corner, its face toward -Z, turned so
## that +Z is Generator.DIRS[p_dir].
func _slot_cell(p_piece: String, p_rect: Rect2, p_y: float, p_dir: int, p_level: int) -> void:
	var mid := p_rect.get_center()
	_slot(p_piece, Vector3(mid.x, p_y, mid.y), Vector2(Generator.DIRS[p_dir]),
			Vector3(-_cell * 0.5, 0.0, _cell * 0.5), p_level)


func _slot(p_piece: String, p_at: Vector3, p_out: Vector2, p_origin: Vector3, p_level: int) -> void:
	var basis := Basis(Vector3.UP, atan2(p_out.x, p_out.y))
	kit_slots.append({"piece": p_piece, "level": p_level, "transform": Transform3D(basis, p_at + basis * p_origin)})


# --- geometry ----------------------------------------------------------------

## A quad a-b-c-d seen from the side p_facing points to.
func _quad(p_kind: String, p_a: Vector3, p_b: Vector3, p_c: Vector3, p_d: Vector3, p_facing: Vector3,
		p_seen := true, p_solid := true) -> void:
	_triangle(p_kind, p_a, p_b, p_c, p_facing, p_seen, p_solid)
	_triangle(p_kind, p_a, p_c, p_d, p_facing, p_seen, p_solid)


func _triangle(p_kind: String, p_a: Vector3, p_b: Vector3, p_c: Vector3, p_facing: Vector3, p_seen: bool,
		p_solid: bool) -> void:
	# Neighbouring cells reach a shared corner by different sums: without this
	# they differ in the last bits, and a ray (or a marker's floor test) slips
	# through the seam.
	var snap := Vector3.ONE * SNAP_M
	p_a = p_a.snapped(snap)
	p_b = p_b.snapped(snap)
	p_c = p_c.snapped(snap)
	var normal := (p_c - p_a).cross(p_b - p_a)
	if normal.length_squared() < 1e-8:
		return
	# Godot's front faces are clockwise.
	if normal.dot(p_facing) < 0.0:
		var swap := p_b
		p_b = p_c
		p_c = swap
	var centre := (p_a + p_b + p_c) / 3.0
	var key := [p_kind, Vector3i(floori(centre.x / CHUNK_M), floori(centre.y / 8.0), floori(centre.z / CHUNK_M))]
	if not _buckets.has(key):
		_buckets[key] = {"mesh": [], "solid": []}
	if p_seen:
		_buckets[key]["mesh"].append_array([p_a, p_b, p_c])
	if p_solid:
		_buckets[key]["solid"].append_array([p_a, p_b, p_c])


func _flat(p_kind: String, p_rect: Rect2, p_y: float, p_facing: Vector3) -> void:
	_quad(p_kind, Vector3(p_rect.position.x, p_y, p_rect.position.y), Vector3(p_rect.end.x, p_y, p_rect.position.y),
			Vector3(p_rect.end.x, p_y, p_rect.end.y), Vector3(p_rect.position.x, p_y, p_rect.end.y), p_facing)


## Sides of a solid standing on a floor, and its top if it stops below the spring
## line. A top at the spring line would be a shelf under the vault, which the
## player's support ray catches from above and lifts the body through the roof.
func _box(p_kind: String, p_rect: Rect2, p_bottom: float, p_top: float) -> void:
	for dir in 4:
		var edge := _edge(p_rect, dir)
		_quad(p_kind, Vector3(edge[0].x, p_bottom, edge[0].y), Vector3(edge[1].x, p_bottom, edge[1].y),
				Vector3(edge[1].x, p_top, edge[1].y), Vector3(edge[0].x, p_top, edge[0].y),
				Vector3(Generator.DIRS[dir].x, 0.0, Generator.DIRS[dir].y))
	if p_top - p_bottom < WALL_H - 0.01:
		_flat(p_kind, p_rect, p_top, Vector3.UP)
	else:
		_guard(p_rect, p_top)
	_remember(p_rect, p_bottom, p_top)


## Collision only, from the spring line to above the vault: nothing gets on top
## of, or into, the masonry below.
func _guard(p_rect: Rect2, p_from: float) -> void:
	var to := p_from + GROIN_RISE + 0.2
	for dir in 4:
		var edge := _edge(p_rect, dir)
		_quad("guard", Vector3(edge[0].x, p_from, edge[0].y), Vector3(edge[1].x, p_from, edge[1].y),
				Vector3(edge[1].x, to, edge[1].y), Vector3(edge[0].x, to, edge[0].y),
				Vector3(Generator.DIRS[dir].x, 0.0, Generator.DIRS[dir].y), false)


func _remember(p_rect: Rect2, p_bottom: float, p_top: float, p_round := false) -> void:
	var from := Vector2i((p_rect.position / _cell).floor())
	var to := Vector2i((p_rect.end / _cell).floor())
	for z in range(from.y, to.y + 1):
		for x in range(from.x, to.x + 1):
			var key := Vector2i(x, z)
			if not _solids.has(key):
				_solids[key] = []
			(_solids[key] as Array).append([p_rect, p_bottom, p_top, p_round])


## Holders Floor, Walls, Ceiling and Shafts, one StaticBody per chunk, as the
## cave builder lays them out.
func _add_bodies() -> void:
	var materials := {}
	for name: String in COLOURS:
		var holder := Node3D.new()
		holder.name = name
		add_child(holder)
		var material := StandardMaterial3D.new()
		material.albedo_color = COLOURS[name]
		material.roughness = 0.95
		materials[name] = material
	for key: Array in _buckets:
		var bucket: Dictionary = _buckets[key]
		var kind: String = key[0]
		var holder := get_node(HOLDER_OF[kind] as String)
		var body := StaticBody3D.new()
		body.name = "Chunk%d" % holder.get_child_count()
		body.collision_layer = 1
		body.collision_mask = 0
		# Unseen: the camera passes through (castle_camera.gd).
		if kind == "guard":
			body.set_meta("guard", true)
		if not (bucket["mesh"] as Array).is_empty():
			var instance := MeshInstance3D.new()
			instance.name = "Mesh"
			instance.mesh = _mesh(PackedVector3Array(bucket["mesh"]))
			instance.material_override = materials[HOLDER_OF[kind]]
			instance.set_meta("part", kind)
			body.add_child(instance)
		if not (bucket["solid"] as Array).is_empty():
			var solid := PackedVector3Array(bucket["solid"])
			var shape := ConcavePolygonShape3D.new()
			shape.set_faces(solid)
			shape.backface_collision = true
			var collider := CollisionShape3D.new()
			collider.name = "Collider"
			collider.shape = shape
			body.add_child(collider)
			faces[FACES_OF.get(kind, kind)].append_array(solid)
		holder.add_child(body)


static func _mesh(p_faces: PackedVector3Array) -> ArrayMesh:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = p_faces
	var tool := SurfaceTool.new()
	tool.create_from_arrays(arrays)
	tool.generate_normals()
	return tool.commit()


## Floors (ramps, not steps), walls, rails, pillars and shafts. Never ceilings.
func _bake_navigation() -> void:
	var template := NavigationMesh.new()
	template.agent_height = 2.0
	template.agent_radius = 0.5
	# Tighter than the default 1.3 voxels, which cuts across the sharp doorway
	# corners so closely that a walker catches on them.
	template.edge_max_error = 0.5
	template.agent_max_climb = 0.25
	template.agent_max_slope = 30.0
	var source := NavigationMeshSourceGeometryData3D.new()
	for kind: String in ["floor", "ramp", "wall", "shaft"]:
		if not (faces[kind] as PackedVector3Array).is_empty():
			source.add_faces(faces[kind], Transform3D.IDENTITY)
	NavigationServer3D.bake_from_source_geometry_data(template, source)
	Graph.drop_unreachable(template)
	nav_region = NavigationRegion3D.new()
	nav_region.name = "Navigation"
	nav_region.use_edge_connections = false
	nav_region.navigation_mesh = template
	add_child(nav_region)
