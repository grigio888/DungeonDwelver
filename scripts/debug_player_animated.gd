extends "res://scripts/debug_player.gd"
## Debug-level-only player: animates the rigged mannequin ($Model,
## assets/models/bodykun_rigged.glb), turns it toward the movement direction and
## handles the sword swing and the hand-held torch. Locomotion itself is
## inherited unchanged from scripts/debug_player.gd (which the cave scenes use).
##
## AnimationTree (built in _build_tree):
##   move (state machine: idle/walk/run/jump/jump_again/fall/land)
##   -> torch (left-arm Blend2: torch_light / torch_hold_left / torch_extinguish)
##   -> attack (upper-body OneShot: attack_right) -> output
##
## Input overlap rule: the torch layer owns the left arm and the attack layer
## owns spine/chest/right arm, so L and left click may overlap freely. Within a
## layer, a new request is ignored until the running action has finished.
## Visual only: the sword does no hit detection.

## Emitted when the torch light actually turns on or off (mid-animation).
signal torch_light_changed(is_on: bool)

enum TorchState { LIT, LIGHTING, UNLIT, EXTINGUISHING }

const SWORD_SCENE := preload("res://assets/models/bodykun_prop_sword.glb")
const TORCH_SCENE := preload("res://assets/models/bodykun_prop_torch.glb")

## Clip authoring speeds (m/s): playback scale = speed / authored speed.
const WALK_CLIP_SPEED := 5.0
const RUN_CLIP_SPEED := 9.4
const MOVE_EPSILON := 0.2
## Render layer (1-20) of the mannequin and its props. The hand-held torch
## skips it when casting shadows; every other light treats it as before.
const CHARACTER_RENDER_LAYER := 20

# Tuning proposals (seconds).
const BLEND_LOCOMOTION := 0.15
const BLEND_AIR := 0.1
const BLEND_LAND := 0.06
const ARM_FADE := 0.15
const ATTACK_FADE_IN := 0.08
const ATTACK_FADE_OUT := 0.15
## Off the floor this long (without a jump) before the fall clip starts.
const FALL_DELAY := 0.1
## While moving, landing gives way to walk/run after this long.
const LAND_MOVING_TIME := 0.08
const TORCH_PROP_SHOW_AT := 0.35
const TORCH_LIGHT_ON_AT := 0.7
const TORCH_LIGHT_OFF_AT := 0.4
const TORCH_PROP_HIDE_AT := 0.8

## Prop rotations in the socket bones' space, derived from the clip poses: the
## sword blade sits 45 deg off the finger direction (forward-down in idle) with
## the crossguard in the swing plane; the torch is upright, tipped 10 deg
## forward, in torch_hold_left.
const SWORD_ROTATION := Quaternion(0.604907, 0.110683, 0.487782, 0.619601)
const TORCH_ROTATION := Quaternion(0.551974, 0.353009, -0.474949, 0.58748)
## Flame position above the torch's handle centre (character units).
const FLAME_HEIGHT := 7.0
## Wall pull-back of the torch light (tuning proposals): the clearance kept in
## front of a wall (m; the light's size is 0.1) and how fast it moves in and
## back out (m/s). Rays to either side of the flame start the pull early, so it
## eases in before a rock edge arrives. A wall on the flame's own ray applies at
## once, so the light is never behind it.
const LIGHT_WALL_CLEARANCE := 0.15
const LIGHT_PULL_IN_SPEED := 2.0
const LIGHT_RELEASE_SPEED := 0.6
const LIGHT_FAN_STEP := deg_to_rad(7.5)
const LIGHT_FAN_SIDE_RAYS := 4

const LEFT_ARM_BONES: Array[String] = ["UpperArm.L", "LowerArm.L", "Hand.L", "TorchSocket.L"]
const ATTACK_BONES: Array[String] = ["Spine", "Chest", "UpperArm.R", "LowerArm.R", "Hand.R", "WeaponSocket.R"]

var torch_state := TorchState.LIT
var tree: AnimationTree
var sword_prop: Node3D
var torch_prop: Node3D
## Yaw of the model, 0 = facing -Z.
var facing_yaw := 0.0
## How far (m) the torch light is currently held back from the flame.
var light_pullback := 0.0

var _flame: Marker3D
var _animations: AnimationPlayer
var _skeleton: Skeleton3D
var _model_base: Transform3D
var _torch_time := 0.0
var _arm_weight := 1.0
var _attack_time_left := 0.0
var _air_time := 0.0
var _land_time := 0.0
var _jump_requested := false
## Logical locomotion state (what was last requested from the state machine).
var _move_state := &"idle"

@onready var torch_light: OmniLight3D = $torch


func _ready() -> void:
	super()
	_model_base = model_root.transform
	_animations = model_root.find_child("AnimationPlayer", true, false) as AnimationPlayer
	_skeleton = model_root.find_child("Skeleton3D", true, false) as Skeleton3D
	sword_prop = _attach_prop(SWORD_SCENE, "WeaponSocket.R", SWORD_ROTATION)
	torch_prop = _attach_prop(TORCH_SCENE, "TorchSocket.L", TORCH_ROTATION)
	# The light keeps its scene settings; only its position follows the flame
	# (see _place_torch_light).
	_flame = Marker3D.new()
	_flame.name = "Flame"
	_flame.position = Vector3(0, FLAME_HEIGHT, 0)
	torch_prop.add_child(_flame)
	# The body and both props; the flame effects hang from the light, not here.
	fade_meshes = _collect_meshes(model_root)
	for mesh: MeshInstance3D in model_root.find_children("*", "MeshInstance3D", true, false):
		mesh.layers = 1 << (CHARACTER_RENDER_LAYER - 1)
	torch_light.shadow_caster_mask &= ~(1 << (CHARACTER_RENDER_LAYER - 1))
	_build_tree()


func _physics_process(p_delta: float) -> void:
	super(p_delta)
	_update_facing(p_delta)
	_update_locomotion(p_delta)
	_update_torch(p_delta)
	_place_torch_light(p_delta)
	_attack_time_left = maxf(_attack_time_left - p_delta, 0.0)


func _input(p_event: InputEvent) -> void:
	# Third person only: V never reaches the first_person toggle.
	if p_event is InputEventKey and p_event.keycode == KEY_V:
		return
	super(p_event)
	if p_event is InputEventKey and p_event.pressed and not p_event.echo and p_event.keycode == KEY_SPACE:
		_jump_requested = true
	elif p_event is InputEventMouseButton and p_event.pressed and p_event.button_index == MOUSE_BUTTON_LEFT:
		attack()


## Swings the sword. Ignored while a swing is already playing.
func attack() -> void:
	if _attack_time_left > 0.0:
		return
	_attack_time_left = _animations.get_animation(&"attack_right").length
	tree.set("parameters/attack/request", AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)


## Puts the torch away or takes it out. Ignored while either is still playing.
func toggle_torch() -> void:
	match torch_state:
		TorchState.LIT:
			torch_state = TorchState.EXTINGUISHING
			_arm_playback().start(&"extinguish")
		TorchState.UNLIT:
			torch_state = TorchState.LIGHTING
			_arm_playback().start(&"light")
		_:
			return
	_torch_time = 0.0


## Current locomotion state name (idle, walk, run, jump, fall or land).
func locomotion_state() -> StringName:
	return &"jump" if _move_state == &"jump_again" else _move_state


func _update_facing(p_delta: float) -> void:
	var direction := _camera_relative_input()
	if Vector2(direction.x, direction.z).length() > 0.01:
		var target := atan2(-direction.x, -direction.z)
		facing_yaw = lerp_angle(facing_yaw, target, 1.0 - exp(-config.turn_speed * p_delta))
	model_root.transform = Transform3D(Basis(Vector3.UP, facing_yaw), Vector3.ZERO) * _model_base


func _update_locomotion(p_delta: float) -> void:
	var speed := Vector2(velocity.x, velocity.z).length()
	var moving := speed > MOVE_EPSILON
	var grounded := is_on_floor()
	_air_time = 0.0 if grounded else _air_time + p_delta
	var next := _move_state
	var airborne := _move_state in [&"jump", &"jump_again", &"fall"]
	if _jump_requested:
		# Alternate between two identical states so a mid-air jump cross-fades.
		next = &"jump_again" if _move_state == &"jump" else &"jump"
		_jump_requested = false
	elif not grounded:
		if _move_state in [&"jump", &"jump_again"]:
			if velocity.y <= 0.0:
				next = &"fall"
		elif _air_time >= FALL_DELAY:
			next = &"fall"
	else:
		if airborne:
			next = &"land"
			_land_time = 0.0
		elif _move_state == &"land":
			_land_time += p_delta
			var done := _land_time >= _animations.get_animation(&"land").length
			if done or (moving and _land_time >= LAND_MOVING_TIME):
				next = _ground_state(moving)
		else:
			next = _ground_state(moving)
	if next != _move_state:
		_move_state = next
		(tree.get("parameters/move/playback") as AnimationNodeStateMachinePlayback).travel(next)
	tree.set("parameters/move/walk/scale/scale", speed / WALK_CLIP_SPEED)
	tree.set("parameters/move/run/scale/scale", speed / RUN_CLIP_SPEED)


func _ground_state(moving: bool) -> StringName:
	if not moving:
		return &"idle"
	return &"run" if Input.is_key_pressed(KEY_SHIFT) else &"walk"


func _update_torch(p_delta: float) -> void:
	_torch_time += p_delta
	match torch_state:
		TorchState.LIGHTING:
			if _torch_time >= TORCH_PROP_SHOW_AT:
				torch_prop.visible = true
			if _torch_time >= TORCH_LIGHT_ON_AT:
				_set_light(true)
			if _torch_time >= _animations.get_animation(&"torch_light").length:
				torch_state = TorchState.LIT
				_arm_playback().travel(&"hold")
		TorchState.EXTINGUISHING:
			if _torch_time >= TORCH_LIGHT_OFF_AT:
				_set_light(false)
			if _torch_time >= TORCH_PROP_HIDE_AT:
				torch_prop.visible = false
			if _torch_time >= _animations.get_animation(&"torch_extinguish").length:
				torch_state = TorchState.UNLIT
	_arm_weight = move_toward(_arm_weight, 0.0 if torch_state == TorchState.UNLIT else 1.0, p_delta / ARM_FADE)
	tree.set("parameters/torch/blend_amount", _arm_weight)


## Puts the light on the flame, or just short of a wall between the body axis
## and the flame.
func _place_torch_light(p_delta: float) -> void:
	# Read the bone itself: the BoneAttachment3D only catches up later in the frame.
	var socket := _skeleton.get_bone_global_pose(_skeleton.find_bone("TorchSocket.L"))
	var flame: Vector3 = _skeleton.global_transform * socket * torch_prop.transform * _flame.position
	var axis := Vector3(global_position.x, flame.y, global_position.z)
	var reach := axis.distance_to(flame)
	var direction := axis.direction_to(flame)
	var needed := _wall_intrusion(axis, direction, reach)
	var coming := needed
	for i in range(1, LIGHT_FAN_SIDE_RAYS + 1):
		var weight := 1.0 - i / (LIGHT_FAN_SIDE_RAYS + 1.0)
		for side: float in [-1.0, 1.0]:
			var turned := direction.rotated(Vector3.UP, side * i * LIGHT_FAN_STEP)
			coming = maxf(coming, _wall_intrusion(axis, turned, reach) * weight)
	var speed := LIGHT_PULL_IN_SPEED if coming > light_pullback else LIGHT_RELEASE_SPEED
	light_pullback = maxf(needed, move_toward(light_pullback, coming, speed * p_delta))
	torch_light.global_position = flame - direction * minf(light_pullback, reach)


## How far (m) a point `p_reach` along `p_direction` would have to move back to
## keep the wall clearance; 0 if no wall is that close.
func _wall_intrusion(p_axis: Vector3, p_direction: Vector3, p_reach: float) -> float:
	var end := p_axis + p_direction * (p_reach + LIGHT_WALL_CLEARANCE)
	var query := PhysicsRayQueryParameters3D.create(p_axis, end, collision_mask, [get_rid()])
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return 0.0
	return clampf(p_reach + LIGHT_WALL_CLEARANCE - p_axis.distance_to(hit["position"]), 0.0, p_reach)


func _set_light(is_on: bool) -> void:
	if torch_light.visible == is_on:
		return
	torch_light.visible = is_on
	torch_light_changed.emit(is_on)


func _arm_playback() -> AnimationNodeStateMachinePlayback:
	return tree.get("parameters/arm/playback")


func _attach_prop(scene: PackedScene, bone: String, rotation_offset: Quaternion) -> Node3D:
	var attachment := BoneAttachment3D.new()
	attachment.name = bone.replace(".", "_")
	_skeleton.add_child(attachment)
	attachment.bone_name = bone
	var prop := scene.instantiate() as Node3D
	prop.quaternion = rotation_offset.normalized()
	attachment.add_child(prop)
	return prop


func _build_tree() -> void:
	var move := AnimationNodeStateMachine.new()
	move.add_node(&"idle", _clip(&"idle"))
	move.add_node(&"walk", _scaled_clip(&"walk"))
	move.add_node(&"run", _scaled_clip(&"run"))
	move.add_node(&"jump", _clip(&"jump"))
	move.add_node(&"jump_again", _clip(&"jump"))
	move.add_node(&"fall", _clip(&"fall"))
	move.add_node(&"land", _clip(&"land"))
	var states: Array[StringName] = [&"idle", &"walk", &"run", &"jump", &"jump_again", &"fall", &"land"]
	for from in states:
		for to in states:
			if from == to:
				continue
			var fade := BLEND_LOCOMOTION
			if to == &"land":
				fade = BLEND_LAND
			elif to in [&"jump", &"jump_again", &"fall"]:
				fade = BLEND_AIR
			_link(move, from, to, fade)
	_link(move, &"Start", &"idle", 0.0)

	var arm := AnimationNodeStateMachine.new()
	arm.add_node(&"hold", _clip(&"torch_hold_left"))
	arm.add_node(&"light", _clip(&"torch_light"))
	arm.add_node(&"extinguish", _clip(&"torch_extinguish"))
	_link(arm, &"Start", &"hold", 0.0)
	_link(arm, &"light", &"hold", BLEND_LOCOMOTION)

	var torch_blend := AnimationNodeBlend2.new()
	_filter(torch_blend, LEFT_ARM_BONES)
	var shot := AnimationNodeOneShot.new()
	shot.fadein_time = ATTACK_FADE_IN
	shot.fadeout_time = ATTACK_FADE_OUT
	_filter(shot, ATTACK_BONES)

	var root := AnimationNodeBlendTree.new()
	root.add_node(&"move", move)
	root.add_node(&"arm", arm)
	root.add_node(&"torch", torch_blend)
	root.add_node(&"swing", _clip(&"attack_right"))
	root.add_node(&"attack", shot)
	root.connect_node(&"torch", 0, &"move")
	root.connect_node(&"torch", 1, &"arm")
	root.connect_node(&"attack", 0, &"torch")
	root.connect_node(&"attack", 1, &"swing")
	root.connect_node(&"output", 0, &"attack")

	tree = AnimationTree.new()
	tree.name = "AnimationTree"
	tree.tree_root = root
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_PHYSICS
	# Pose first, so the torch light reads this tick's hand position.
	tree.process_physics_priority = -1
	model_root.add_child(tree)
	tree.anim_player = tree.get_path_to(_animations)
	tree.active = true
	tree.set("parameters/torch/blend_amount", _arm_weight)


func _clip(clip: StringName) -> AnimationNodeAnimation:
	var node := AnimationNodeAnimation.new()
	node.animation = clip
	return node


## A clip behind a TimeScale node named "scale".
func _scaled_clip(clip: StringName) -> AnimationNodeBlendTree:
	var blend := AnimationNodeBlendTree.new()
	blend.add_node(&"clip", _clip(clip))
	blend.add_node(&"scale", AnimationNodeTimeScale.new())
	blend.connect_node(&"scale", 0, &"clip")
	blend.connect_node(&"output", 0, &"scale")
	return blend


func _link(machine: AnimationNodeStateMachine, from: StringName, to: StringName, fade: float) -> void:
	var transition := AnimationNodeStateMachineTransition.new()
	transition.xfade_time = fade
	if from == &"Start":
		transition.advance_mode = AnimationNodeStateMachineTransition.ADVANCE_MODE_AUTO
	machine.add_transition(from, to, transition)


func _filter(node: AnimationNode, bones: Array[String]) -> void:
	node.filter_enabled = true
	var skeleton_path := str(_animations.get_node(_animations.root_node).get_path_to(_skeleton))
	for bone in bones:
		node.set_filter_path(NodePath("%s:%s" % [skeleton_path, bone]), true)
