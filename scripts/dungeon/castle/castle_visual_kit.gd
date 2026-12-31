extends RefCounted
## Base of a castle visual kit: the hook where the castle art goes in. Extend
## it, override dress(), and set the script on CastleLevel's "visual_kit".
##
## Rules:
##   - Visual only. Collision, navmesh and layout come from the greybox
##     (castle_builder.gd) and stay: add no colliders (strip the -colonly and
##     -convcolonly nodes of the kit GLBs) and no lights.
##   - Draw repeated pieces with MultiMeshInstance3D, one per piece and per
##     chunk (occlusion and culling work per instance).
##   - Seed any choice (variant, dressing) from layout.seed_value with
##     rng_streams.gd, so a seed looks the same every time.
##   - Add everything under `builder`; it is freed with the dungeon.
##
## builder.kit_slots: {piece, transform, level}. The transform places the piece
## with KIT.md pivots (SW corner of the footprint, room face toward -Z):
##   cs_floor_flag_2p3, cs_wall_2p3     one per cell / cell edge
##   cs_wall_2G_doorway                 one per corridor mouth, room side
##   cs_vault_head_2p3                  one per room cell edge, at the spring
##                                      line (doors included)
##   cs_vault_corridor_end              one per corridor mouth, at the spring
##   room_vault {size, rise, open}      one per room: a cross vault over the
##                                      whole room, springing at its corners
##                                      (origin: the -X -Z corner at the spring);
##                                      "open" lists the cells left out under
##                                      balconies. The kit's 2.3 m
##                                      cs_vault_cross_2p3 does not fit it.
##   cs_vault_barrel_2p3                one per corridor cross-section, origin at
##                                      the spring (under stairs it must follow
##                                      the slope: the piece has none)
##   cs_pillar_round {height, greybox}  origin at the column centre; "height"
##                                      reaches the vault; "greybox" is the
##                                      column's triangles, for a stand-in
##   stair_flight {rise, run, width}    SW corner of the low end, rising to -Z
##   ledge_balcony_{2p3,4p6}(_gap)      floor piece 2.3 or 4.6 wide, 2.3 deep,
##                                      outside one side of an opening, its -Z
##                                      edge on the opening; it lies on floor
##                                      cells already slotted
## A flight's walls stand at their cell's upper end.
## Each greybox "Mesh" has a meta "part": floor, step, wall, pillar, ceiling
## (room vaults), barrel, flight_vault, head (the stone between wall top and
## vault) or shaft.
## castle_stone_kit.gd is the kit the castle level uses.
## Variants (slit, niche, cracked) are the kit's choice on top of the base name.
## Markers (entrance, objective) are in builder.get_node("Markers").

## True hides the greybox meshes once dress() has run.
var replaces_greybox := true


func apply(p_builder: Node3D, p_layout: RefCounted) -> void:
	var greybox: Array = []
	for holder: String in ["Floor", "Walls", "Ceiling", "Shafts"]:
		greybox.append_array(p_builder.get_node(holder).find_children("Mesh", "MeshInstance3D", true, false))
	dress(p_builder, p_layout)
	if replaces_greybox:
		for mesh: MeshInstance3D in greybox:
			mesh.visible = false


## Override: add the art under p_builder.
func dress(_builder: Node3D, _layout: RefCounted) -> void:
	replaces_greybox = false
