extends Node3D
## Visual root of the cave spider (scenes/spider.tscn): call play_clip() to animate it.
## One AnimationTree drives the near and far skeletons together.

const CLIPS: Array[StringName] = [&"idle", &"walk", &"run", &"attack", &"stagger", &"death"]

@onready var _tree: AnimationTree = $AnimationTree
@onready var _near_mesh: MeshInstance3D = $Near/SpiderRig/Skeleton3D/SpiderMesh
@onready var _far_mesh: MeshInstance3D = $Far/SpiderFarRig/Skeleton3D/SpiderFarMesh
@onready var _near_cast_shadow := _near_mesh.cast_shadow

var _near_shown := true


func _ready() -> void:
	_merge_clips()
	_tree.active = true


## Omni and spot shadows ignore visibility ranges, so the near mesh would keep
## casting after the far mesh takes over. Follow the renderer's switch: distance
## to the far mesh's AABB centre, with the begin margin as hysteresis.
func _process(_delta: float) -> void:
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return
	var center := _far_mesh.global_transform * _far_mesh.get_aabb().get_center()
	var margin := _far_mesh.visibility_range_begin_margin
	var threshold := _far_mesh.visibility_range_begin + (margin if _near_shown else -margin)
	var shown := camera.global_position.distance_to(center) < threshold
	if shown != _near_shown:
		_near_shown = shown
		_near_mesh.cast_shadow = _near_cast_shadow if shown else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


## Play idle, walk, run, attack, stagger or death. attack and stagger restart when
## called again and fall back to idle when done; death holds its last pose.
func play_clip(clip: StringName) -> void:
	if clip not in CLIPS:
		push_warning("Spider: unknown clip '%s'" % clip)
		return
	var playback: AnimationNodeStateMachinePlayback = _tree.get("parameters/playback")
	var current := playback.get_current_node()
	if current == clip:
		if clip == &"attack" or clip == &"stagger":
			playback.start(clip)
	elif current == &"death" or not playback.is_playing():
		playback.start(clip)
	else:
		playback.travel(clip)


## Each GLB only animates its own skeleton, so copy both sets of tracks into one
## library. Built at load time so it follows re-imports of the GLBs.
func _merge_clips() -> void:
	var library := AnimationLibrary.new()
	var sources := {"Near/": $Near/AnimationPlayer, "Far/": $Far/AnimationPlayer}
	for clip in CLIPS:
		var merged := Animation.new()
		for prefix: String in sources:
			var source: Animation = (sources[prefix] as AnimationPlayer).get_animation(clip)
			merged.length = source.length
			merged.loop_mode = source.loop_mode
			for track in source.get_track_count():
				source.copy_track(track, merged)
				var last := merged.get_track_count() - 1
				merged.track_set_path(last, NodePath(prefix + String(merged.track_get_path(last))))
		library.add_animation(clip, merged)
	($AnimationPlayer as AnimationPlayer).add_animation_library(&"", library)
