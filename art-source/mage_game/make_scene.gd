extends SceneTree
## Step 5: writes scenes/mage.tscn (model, staff in her hand, animation states).
## Run after the GLBs are imported; it replaces the scene:
##   godot --headless --path . --script res://art-source/mage_game/make_scene.gd

const DIR := "res://assets/models/mage/"
const FADE := 0.15


func _initialize() -> void:
	var root_node := Node3D.new()
	root_node.name = "Mage"
	root_node.set_script(load("res://scripts/mage_visual.gd"))
	var model: Node = load(DIR + "mage.glb").instantiate(PackedScene.GEN_EDIT_STATE_INSTANCE)
	model.name = "Model"
	root_node.add_child(model)
	model.owner = root_node
	root_node.set_editable_instance(model, true)
	var skeleton: Skeleton3D = model.get_node("Mage/Skeleton3D")
	var socket := BoneAttachment3D.new()
	socket.name = "WeaponSocket"
	skeleton.add_child(socket)
	socket.owner = root_node
	socket.bone_name = "WeaponSocket.R"
	var staff: Node = load(DIR + "mage_staff.glb").instantiate(PackedScene.GEN_EDIT_STATE_INSTANCE)
	staff.name = "Staff"
	socket.add_child(staff)
	staff.owner = root_node

	var clips: Array = root_node.get_script().get_script_constant_map()["CLIPS"]
	var once: Array = root_node.get_script().get_script_constant_map()["ONCE"]
	var machine := AnimationNodeStateMachine.new()
	for i in clips.size():
		var node := AnimationNodeAnimation.new()
		node.animation = clips[i]
		machine.add_node(clips[i], node, Vector2(280 + 200 * (i % 4), 40 + 180 * (i / 4)))
	var start := AnimationNodeStateMachineTransition.new()
	start.advance_mode = AnimationNodeStateMachineTransition.ADVANCE_MODE_AUTO
	machine.add_transition("Start", "idle", start)
	for from: StringName in clips:
		for to: StringName in clips:
			if from == to or from == &"death":
				continue
			var step := AnimationNodeStateMachineTransition.new()
			step.xfade_time = FADE
			if from in once and to == &"idle":
				step.switch_mode = AnimationNodeStateMachineTransition.SWITCH_MODE_AT_END
				step.advance_mode = AnimationNodeStateMachineTransition.ADVANCE_MODE_AUTO
			machine.add_transition(from, to, step)
	var tree := AnimationTree.new()
	tree.name = "AnimationTree"
	root_node.add_child(tree)
	tree.owner = root_node
	tree.tree_root = machine
	tree.anim_player = NodePath("../Model/AnimationPlayer")
	# the pictures of the face switch, they must never be mixed
	tree.callback_mode_discrete = AnimationMixer.ANIMATION_CALLBACK_MODE_DISCRETE_DOMINANT
	tree.active = false

	var packed := PackedScene.new()
	var error := packed.pack(root_node)
	if error == OK:
		error = ResourceSaver.save(packed, "res://scenes/mage.tscn")
	print("scene saved: ", error_string(error))
	root_node.free()
	quit(error)
