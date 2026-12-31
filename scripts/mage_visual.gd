extends Node3D
## Visual root of the white mage (scenes/mage.tscn): call play_clip() to animate her.
## The model faces +Z and stands on the ground at the origin. The sprite face is
## animated by the clips; set_look() moves only her pupils.

const CLIPS: Array[StringName] = [&"idle", &"walk", &"jog", &"attack", &"spell", &"hurt", &"death"]
## These play once and fall back to idle; they begin and end in the idle pose.
const ONCE: Array[StringName] = [&"attack", &"spell", &"hurt"]

@onready var staff: Node3D = $Model/Mage/Skeleton3D/WeaponSocket/Staff

@onready var _tree: AnimationTree = $AnimationTree
@onready var _mesh: MeshInstance3D = $Model/Mage/Skeleton3D/MageMesh


func _ready() -> void:
	_tree.active = true


## Play idle, walk, jog, attack, spell, hurt or death. attack, spell and hurt
## restart when called again and fall back to idle when done; death holds its
## last pose until another clip is asked for.
func play_clip(p_clip: StringName) -> void:
	if p_clip not in CLIPS:
		push_warning("Mage: unknown clip '%s'" % p_clip)
		return
	var playback: AnimationNodeStateMachinePlayback = _tree.get("parameters/playback")
	var current := playback.get_current_node()
	if current == p_clip:
		if p_clip in ONCE:
			playback.start(p_clip)
	elif current == &"death" or not playback.is_playing():
		playback.start(p_clip)
	else:
		playback.travel(p_clip)


func get_clip() -> StringName:
	return (_tree.get("parameters/playback") as AnimationNodeStateMachinePlayback).get_current_node()


## Where her pupils point: x to her left (1) or right (-1), y up (1) or down (-1).
func set_look(p_direction: Vector2) -> void:
	_mesh.set_instance_shader_parameter(&"look", p_direction.limit_length())
