extends RefCounted
## Quality tier for the cave look. Two tiers: the Steam Deck preset (minimum
## target, 1280x800) and the desktop preset. Auto-detection reads Steam's
## SteamDeck=1 environment variable; the caller may force either tier.
##
## Deck preset: parallax occlusion off, SSAO off, torch shadow off (the torch
## light and its fog and particles stay on). Desktop: all three on.
## Both tiers: occlusion culling (occluders from cave_occluders.gd). No TAA (it
## erased the torch embers and added first-frame load) and no FSR2 (it needs a
## GPU-bound measurement on a Deck).

## Override values for the cave_level export (index 0 = Auto).
const TIER_AUTO := 0
const TIER_STEAM_DECK := 1
const TIER_DESKTOP := 2


## True when the Deck preset applies.
static func resolve_steam_deck(p_tier: int) -> bool:
	match p_tier:
		TIER_STEAM_DECK:
			return true
		TIER_DESKTOP:
			return false
	return OS.get_environment("SteamDeck") == "1"


## Applies the tier to the cave: SSAO on the Environment, torch shadows on the
## torch light, pom_enabled on every rock or wall material under p_builder, and
## occlusion culling on the builder's viewport.
static func apply(p_steam_deck: bool, p_builder: Node, p_env: Environment, p_torch: OmniLight3D) -> void:
	p_env.ssao_enabled = not p_steam_deck
	if p_torch:
		p_torch.shadow_enabled = not p_steam_deck
	if p_builder == null:
		return
	p_builder.get_viewport().use_occlusion_culling = true
	for node: Node in p_builder.find_children("*", "GeometryInstance3D", true, false):
		var material := (node as GeometryInstance3D).material_override
		if material is ShaderMaterial:
			(material as ShaderMaterial).set_shader_parameter("pom_enabled", not p_steam_deck)
