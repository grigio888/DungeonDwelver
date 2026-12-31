@tool
extends EditorScenePostImport
## Import script of assets/models/mage/mage.glb. Adds to each animation what glTF
## cannot carry, from mage_anim.json beside the model (written with the GLB by
## art-source/mage_game/assemble.py): the sprite face, her hair without the hat
## (blend shape HatOff) and which movements loop.

const MESH := "Mage/Skeleton3D/MageMesh"
const FACE := ["eyes", "brows", "mouth"]


func _post_import(p_scene: Node) -> Object:
	var path := get_source_file().get_base_dir().path_join("mage_anim.json")
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	var player: AnimationPlayer = p_scene.get_node_or_null("AnimationPlayer")
	if not data is Dictionary or player == null or p_scene.get_node_or_null(MESH) == null:
		push_error("mage import: %s or the nodes of the model are missing" % path)
		return p_scene
	for clip in player.get_animation_list():
		if not data.has(String(clip)):
			push_warning("mage import: nothing about '%s' in %s" % [clip, path])
			continue
		var info: Dictionary = data[String(clip)]
		var animation := player.get_animation(clip)
		animation.loop_mode = Animation.LOOP_LINEAR if info.loop else Animation.LOOP_NONE
		for part: String in FACE:
			var track := animation.add_track(Animation.TYPE_VALUE)
			animation.track_set_path(track, "%s:instance_shader_parameters/%s" % [MESH, part])
			animation.value_track_set_update_mode(track, Animation.UPDATE_DISCRETE)
			for key: Array in info[part]:
				animation.track_insert_key(track, key[0], float(key[1]))
		var hair := animation.add_track(Animation.TYPE_BLEND_SHAPE)
		animation.track_set_path(hair, MESH + ":HatOff")
		for key: Array in info.hat_off:
			animation.blend_shape_track_insert_key(hair, key[0], float(key[1]))
	return p_scene
