extends Resource
## Data for one dungeon type. Every difficulty-scaled value is a Vector2
## (value at difficulty 0, value at difficulty 1), linearly interpolated.
## A new dungeon type is a new .tres; the graph algorithm reads only this.

@export var id: String = "cave"

@export_group("Difficulty curve (x = d0, y = d1)")
@export var room_count := Vector2(10, 24)
@export var grid_cells := Vector2(4, 8)
@export var footprint_m := Vector2(100, 180)
@export var objective_time_s := Vector2(30, 60)
@export var overwhelm_time_s := Vector2(60, 120)
@export var group_count := Vector2(8, 18)
@export var minor_wave_size := Vector2(2, 4)
@export var escape_burst := Vector2(15, 35)

@export_group("Caps (all difficulties and platforms)")
@export var cap_exploring := 40
@export var cap_escaping := 80

@export_group("Layout")
@export var cell_size_m := 22.0
@export var room_size_min_m := 13
@export var room_size_max_m := 17
@export var room_jitter_m := 1
@export var corridor_width_m := 4.0
## Loop edges to attempt, as a share of the room count (at least one).
@export var loop_ratio := 0.15
@export var path_tolerance := 0.10
@export var max_attempts := 2000

@export_group("Population")
@export var group_size_min := 3
@export var group_size_max := 6
## No pre-placed anchor or member within this distance of the player start.
@export var spawn_exclusion_radius_m := 25.0
@export var wave_spawns_per_room := 2
@export var remains_per_room := 0.35
@export var archetypes: PackedStringArray = ["spider", "dog", "goblin"]

@export_group("Multi-level chambers")
## Difficulty at which the cave gains its 2nd, 3rd and 4th level.
@export var level_thresholds: PackedFloat32Array = [0.25, 0.5, 0.75]
## Floor to floor.
@export var level_height_m := 8.0
## Mean chamber radius range; outlines vary around it.
@export var chamber_radius_min_m := 5.5
@export var chamber_radius_max_m := 7.0
## Floor outline width of winding corridors. Each wall may stand 0.5 m in, so
## 4.6 keeps at least 3.5 m clear.
@export var chamber_corridor_width_m := 4.6
## Ramps are built no steeper than this (the hard limit is 30 degrees).
@export var ramp_max_slope_deg := 26.0
## Rock kept between spaces that are not connected.
@export var rock_gap_m := 1.5

@export_group("Terrain")
@export var vertex_spacing_m := 1.0
@export_enum("64:64", "128:128", "256:256") var region_size := 64
@export var wall_height_m := 5.0
## Extra rock height noise above wall_height_m (never below it).
@export var rock_noise_m := 1.0

@export_group("Roof")
@export var roof_min_clearance_m := 4.5
@export var roof_vault_rise_m := 2.0
@export var roof_vault_reach_m := 6.0
@export var roof_noise_m := 0.5
## Height of the roof rim, buried inside the rock (must be < wall_height_m).
@export var roof_rim_height_m := 3.5
@export var roof_chunk_m := 16


func _lerped(p_range: Vector2, p_difficulty: float) -> float:
	return lerpf(p_range.x, p_range.y, p_difficulty)


## Interpolated parameters for a difficulty (clamped to 0..1); counts rounded.
func params(p_difficulty: float, p_walk_speed_mps: float) -> Dictionary:
	var d := clampf(p_difficulty, 0.0, 1.0)
	var objective_s := _lerped(objective_time_s, d)
	return {
		"difficulty": d,
		"rooms": roundi(_lerped(room_count, d)),
		"grid": roundi(_lerped(grid_cells, d)),
		"footprint_m": _lerped(footprint_m, d),
		"objective_time_s": objective_s,
		"path_target_m": objective_s * p_walk_speed_mps,
		"overwhelm_time_s": _lerped(overwhelm_time_s, d),
		"groups": roundi(_lerped(group_count, d)),
		"minor_wave_size": roundi(_lerped(minor_wave_size, d)),
		"escape_burst": roundi(_lerped(escape_burst, d)),
		"cap_exploring": cap_exploring,
		"cap_escaping": cap_escaping,
	}


## 1..4 levels; one level means no crossing.
func level_count(p_difficulty: float) -> int:
	var levels := 1
	for threshold in level_thresholds:
		if clampf(p_difficulty, 0.0, 1.0) >= threshold:
			levels += 1
	return levels
