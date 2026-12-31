extends Node

# Binds an imported castle kit piece to the shared castle_stone shader.
#
# Attach to the root of an instanced kit piece (or call bind_piece() on it).
# For every surface it reads the imported StandardMaterial3D (named by its
# glTF material, e.g. "castle_wall") and:
#   - picks the castle slot resource of the same name as the base,
#   - duplicates it, so each surface gets its own ShaderMaterial instance,
#   - copies the piece's own baked AO (occlusion on UV2) and the embedded
#     masonry albedo into that instance,
#   - sets masks_enabled: true for every mesh of the stone kit
#     (assets/models/castle_kit/stone/, COLOR_0 masks), otherwise the export
#     value (true only for worn pieces; stairs, ledges leave it false),
#   - sets block_layout from the piece name (per-block tone on the modelled joints).
# Shader and slot resources are shared; only the per-piece textures are per instance.
# Dressing and markers (prop_*, marker_*) must NOT be bound: they use their own
# imported materials and vertex colour as shading, not masonry.

const SLOT_DIR := "res://assets/materials/castle/"
const STONE_DIR := "castle_kit/stone/"

@export var masks_enabled: bool = false


func _ready() -> void:
	bind_piece(self)


func bind_piece(root: Node) -> void:
	for mi in _mesh_instances(root):
		var mesh := (mi as MeshInstance3D).mesh
		if mesh == null:
			continue
		for s in mesh.get_surface_count():
			var src: Material = mesh.surface_get_material(s)
			if src == null:
				continue
			var slot_path := SLOT_DIR + src.resource_name + ".tres"
			if not ResourceLoader.exists(slot_path):
				continue
			var base := load(slot_path) as ShaderMaterial
			if base == null:
				continue  # not a shader slot, e.g. castle_metal / castle_cloth
			var mat := base.duplicate() as ShaderMaterial
			var std := src as StandardMaterial3D
			if std != null:
				mat.set_shader_parameter("kit_albedo_tex", std.albedo_texture)
				mat.set_shader_parameter("ao_tex", std.ao_texture)
			mat.set_shader_parameter("masks_enabled", _masks_for(mesh))
			mat.set_shader_parameter("block_layout", _block_layout_for(mi.name, root.name, src.resource_name))
			(mi as MeshInstance3D).set_surface_override_material(s, mat)


# Stone kit meshes always carry the COLOR_0 masks, so they are always masked.
# Detection is by the mesh's resource path (unverified on import; if it does
# not match, the export value applies and the piece must be set by hand).
func _masks_for(mesh: Mesh) -> bool:
	if mesh.resource_path.contains(STONE_DIR):
		return true
	return masks_enabled


# Per-block tone follows the modelled joints only:
#   1 walls (cs_wall*) and the vault head (cs_vault_head*): 0.52 m courses, 1.15 m blocks
#   2 floor flags (cs_floor*): 1.15 m grid
#   3 pillar shaft drums (cs_pillar* on castle_wall only): one drum per block
#   4 corridor end panel (cs_vault_corridor_end): 0.52 m courses, 1.2 m blocks
# Pillar base, bell and abacus (castle_trim) get 0, as do ledges, stairs,
# other vaults and anything unknown.
func _block_layout_for(mesh_name: String, root_name: String, slot_name: String) -> int:
	for piece in [mesh_name, root_name]:
		var n := String(piece).to_lower()
		if n.begins_with("cs_pillar"):
			return 3 if slot_name == "castle_wall" else 0
		if n.begins_with("cs_vault_corridor_end"):
			return 4
		if n.begins_with("cs_vault_head"):
			return 1
		if n.begins_with("cs_wall"):
			return 1
		if n.begins_with("cs_floor"):
			return 2
		if n.begins_with("ledge") or n.begins_with("stair"):
			return 0
	return 0


func _mesh_instances(n: Node) -> Array:
	var out: Array = []
	if n is MeshInstance3D:
		out.append(n)
	for c in n.get_children():
		out.append_array(_mesh_instances(c))
	return out
