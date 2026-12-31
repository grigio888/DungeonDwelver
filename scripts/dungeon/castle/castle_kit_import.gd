@tool
extends EditorScenePostImport
## Set as the import script of every masonry GLB of the castle kit. Each embeds
## its own copy of the same colour picture: the imported scene points at one
## shared texture instead, so the copies are never loaded. Baked AO, vertex
## colour masks and geometry stay as they are.

const SHARED := "res://assets/models/castle_kit/stone/cs_wall_2p3_castle_masonry_albedo.jpg"
const MASONRY := ["castle_wall", "castle_trim", "castle_vault", "castle_floor"]


func _post_import(p_scene: Node) -> Object:
	if not ResourceLoader.exists(SHARED):
		push_warning("castle kit import: no shared colour texture, %s keeps its own" % get_source_file())
		return p_scene
	var shared: Texture2D = load(SHARED)
	for node: MeshInstance3D in p_scene.find_children("*", "MeshInstance3D", true, false):
		for surface in node.mesh.get_surface_count():
			var material := node.mesh.surface_get_material(surface) as BaseMaterial3D
			if material != null and material.resource_name in MASONRY and material.albedo_texture != null:
				material.albedo_texture = shared
	return p_scene
