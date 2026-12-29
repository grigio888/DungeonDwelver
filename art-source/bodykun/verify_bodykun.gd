extends Node
## Headless check for the bodykun GLB imports. Prints facts only; changes nothing.

func _ready() -> void:
	var rigged: Node = load("res://assets/models/bodykun_rigged.glb").instantiate()
	add_child(rigged)
	var ap: AnimationPlayer = _find(rigged, "AnimationPlayer")
	if ap:
		for n in ap.get_animation_list():
			var a: Animation = ap.get_animation(n)
			print("ANIM ", n, " len=", snapped(a.length, 0.001), " loop_mode=", a.loop_mode, " tracks=", a.get_track_count())
	else:
		print("NO_ANIMATION_PLAYER")
	var sk: Skeleton3D = _find(rigged, "Skeleton3D")
	if sk:
		var names := []
		for i in sk.get_bone_count():
			names.append(sk.get_bone_name(i))
		print("BONES ", sk.get_bone_count(), " ", names)
	var meshes: Array = _find_all(rigged, "MeshInstance3D")
	print("MESH_INSTANCES ", meshes.size())
	for mi in meshes:
		var mesh: ArrayMesh = mi.mesh
		print("MESH ", mi.name, " surfaces=", mesh.get_surface_count(), " aabb=", mi.get_aabb().size)
		for s in mesh.get_surface_count():
			var arr: Array = mesh.surface_get_arrays(s)
			var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var idx: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
			var uv = arr[Mesh.ARRAY_TEX_UV]
			var bones = arr[Mesh.ARRAY_BONES]
			var weights = arr[Mesh.ARRAY_WEIGHTS]
			var max_inf := 0
			if weights:
				for v in verts.size():
					var c := 0
					for k in 4:
						if weights[v * 4 + k] > 0.0001:
							c += 1
					max_inf = max(max_inf, c)
			print("SURF ", s, " verts=", verts.size(), " tris=", idx.size() / 3, " uv0=", uv != null, " max_influences=", max_inf)
		var mat = mi.get_active_material(0)
		if mat is StandardMaterial3D:
			print("MAT cull_mode=", mat.cull_mode, " (2 = back-face culling, single-sided)")
	for prop in ["bodykun_prop_sword.glb", "bodykun_prop_torch.glb"]:
		var p: Node = load("res://assets/models/" + prop).instantiate()
		var pm: MeshInstance3D = _find(p, "MeshInstance3D")
		print("PROP ", prop, " aabb=", pm.get_aabb().size if pm else "none")
		p.free()
	get_tree().quit()


func _find(node: Node, cls: String) -> Node:
	if node.is_class(cls):
		return node
	for c in node.get_children():
		var r := _find(c, cls)
		if r:
			return r
	return null


func _find_all(node: Node, cls: String) -> Array:
	var out: Array = []
	if node.is_class(cls):
		out.append(node)
	for c in node.get_children():
		out += _find_all(c, cls)
	return out
