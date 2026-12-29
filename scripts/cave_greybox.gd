extends Node3D
## Greybox for the multi-level cave: one ramp, one upper corridor crossing a
## lower one, and one ledge to drop from. The layout is authored by hand in the
## generator's data format and meshed by the same builder the full cave will use.
##
##   level 0: A (entrance) == winding corridor == B
##   ramp:    B -> C
##   level 1: C == corridor over the A-B corridor == D, whose floor opens over A
##
## WASD move, Shift sprint, Space jump, left click attack, L torch,
## 1-3 teleport (A, C, D), F8 quit.

const Generator := preload("res://scripts/dungeon/multi_generator.gd")
const Layout := preload("res://scripts/dungeon/multi_layout.gd")
const Builder := preload("res://scripts/dungeon/multi_builder.gd")
const RngStreams := preload("res://scripts/dungeon/rng_streams.gd")

const A := 0
const B := 1
const C := 2
const D := 3
const LEVEL_M := 8.0
const WIDTH_M := 4.6
const PIT := Vector2(17.0, 19.5)
const PIT_RADIUS_M := 1.5

@warning_ignore("shadowed_global_identifier")
@export var seed: int = 1

## Player.gd reads get_parent().terrain.
var terrain: Object = null
var layout: Layout
var builder: Builder

@onready var player: CharacterBody3D = $Player


func _ready() -> void:
	layout = make_layout(seed)
	builder = Builder.new()
	builder.name = "Cave"
	add_child(builder)
	builder.build(layout)
	_add_lights()
	teleport(A)
	print("[greybox] build ms %s" % builder.timings)


func _input(p_event: InputEvent) -> void:
	if p_event is InputEventKey and p_event.pressed and not p_event.echo:
		match p_event.keycode:
			KEY_L:
				player.toggle_torch()
			KEY_1:
				teleport(A)
			KEY_2:
				teleport(C)
			KEY_3:
				teleport(D)
			KEY_F8:
				get_tree().quit()


func teleport(p_room: int) -> void:
	var at := layout.room_position(p_room)
	player.global_position = Vector3(at.x, builder.ground_at(Vector2(at.x, at.z), at.y) + 0.1, at.z)
	player.velocity = Vector3.ZERO


static func make_layout(p_seed: int) -> Layout:
	var result := Layout.new()
	result.seed_value = p_seed
	result.type_id = "greybox"
	result.level_count = 2
	result.level_height_m = LEVEL_M
	var rng := RngStreams.make(p_seed, "greybox")
	for entry: Array in [[0, Vector2(15, 22), 6.8], [0, Vector2(62, 22), 6.5], [1, Vector2(60, 58), 6.2], [1, Vector2(18, 16), 6.8]]:
		var id := result.rooms.size()
		result.rooms.append(Generator.make_room(id, entry[0], Vector2i(id, 0), entry[1], entry[2], LEVEL_M, rng))
	var lines := [
		[A, B, [Vector2(15, 22), Vector2(28, 28), Vector2(36, 25), Vector2(46, 17), Vector2(62, 22)]],
		[B, C, [Vector2(62, 22), Vector2(65, 33), Vector2(63.5, 46), Vector2(60, 58)]],
		[C, D, [Vector2(60, 58), Vector2(46, 55), Vector2(35, 44), Vector2(38, 26), Vector2(34, 10), Vector2(18, 16)]],
	]
	for line: Array in lines:
		var corridor := Generator.make_corridor(result.rooms[line[0]], result.rooms[line[1]], spline(line[2]), WIDTH_M, 26.0, false)
		assert(not corridor.is_empty(), "greybox ramp too steep")
		result.corridors.append(corridor)
		result.rooms[line[0]]["degree"] += 1
		result.rooms[line[1]]["degree"] += 1
	var hole := PackedVector2Array()
	for i in 9:
		hole.append(PIT + Vector2.from_angle(TAU * i / 9.0) * PIT_RADIUS_M * rng.randf_range(0.9, 1.1))
	result.ledges.append({"upper": D, "lower": A, "hole": hole})
	result.entrance_id = A
	result.objective_id = D
	var walk := Generator.walk_distances(result)
	result.path_length_m = walk["room_dist"][D]
	result.main_route.assign(walk["routes"][D])
	return result


## Catmull-Rom through the control points, one point per metre.
static func spline(p_points: Array) -> PackedVector2Array:
	var line := PackedVector2Array()
	for i in p_points.size() - 1:
		var a: Vector2 = p_points[maxi(0, i - 1)]
		var b: Vector2 = p_points[i]
		var c: Vector2 = p_points[i + 1]
		var d: Vector2 = p_points[mini(p_points.size() - 1, i + 2)]
		for n in 16:
			line.append(b.cubic_interpolate(c, a, d, n / 16.0))
	line.append(p_points[-1])
	return Generator.resample(line, Generator.PATH_STEP_M)


## Plain lamps so the greybox is readable: one per room, one every 9 m of
## corridor. No shadows.
func _add_lights() -> void:
	var at: Array[Vector3] = []
	for room in layout.rooms:
		var floor_at := layout.room_position(room["id"])
		at.append(Vector3(floor_at.x, builder.ground_at(Vector2(floor_at.x, floor_at.z), floor_at.y) + 3.6, floor_at.z))
	for corridor in layout.corridors:
		var path: PackedVector3Array = corridor["path"]
		for i in range(9, path.size() - 6, 9):
			at.append(path[i] + Vector3.UP * 3.4)
	for position_at in at:
		var light := OmniLight3D.new()
		light.position = position_at
		light.omni_range = 9.0
		light.light_energy = 0.9
		light.light_color = Color(1.0, 0.9, 0.78)
		# Shadows keep light from bleeding through walls and floors.
		light.shadow_enabled = true
		add_child(light)
