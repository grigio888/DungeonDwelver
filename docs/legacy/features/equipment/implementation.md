> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Equipment: implementation

**Updated:** 2026-12-25 · [Design](design.md) · [Testing](testing.md) · [Architecture](../../ARCHITECTURE.md)

## Approach
MVP equipment is the hardcoded `Player.equipment` six-slot dictionary holding the starter loadout: `left_hand = "torch"`, `right_hand = "short_sword"`, and the other four slots empty strings. It gates `Player.cycle_light()` (requires non-empty `left_hand`) and fixes `GEAR_NOISE_MULTIPLIER := 1.0` for all sound events. No item resources, inventory, equip/unequip, or remains loot exist; see D-011 in [GDD](../../GDD.md) §Decisions and [adventurer remains](../adventurer-remains/design.md).

## Code map
| File / module | Role in this feature |
|---|---|
| `scripts/player/player.gd` (`Player`) | `equipment` dictionary, `torch_light` (`OmniLight3D`), `cycle_light()`, `get_light_state()`, `get_light_radius()`, `GEAR_NOISE_MULTIPLIER` |
| `scripts/dungeon_root.gd` (`DungeonRoot`) | `emit_light_state()` relays torch radius/state to perception; `_place_props()` spawns `bones`/`rubble` GLBs as non-lootable props |
| `scripts/systems/combat_rules.gd` (`CombatRules`) | `sound_radius(action, gear_noise_multiplier)` accepts the gear multiplier |
| `scenes/dungeon.tscn` | `Player/TorchLight` node (`shadow_enabled = false`; D-019 point-light shadows stay off) |

**Public API:** `Player.cycle_light()`, `get_light_state()`, `get_light_radius()`, `get_light_position()`, `refresh_light_state()`; `Player.equipment` dictionary; `CombatRules.sound_radius(action, gear_noise_multiplier)`.

## Data and config
- **`[ASSUMPTION]` constants in `scripts/player/player.gd`:** `equipment = {"head": "", "torso": "", "left_hand": "torch", "right_hand": "short_sword", "legs": "", "shoes": ""}`, `GEAR_NOISE_MULTIPLIER := 1.0`, `LIGHT_RADIUS_LIT := 8.0`, `LIGHT_RADIUS_DIMMED := 2.0`, `LIGHT_RADIUS_EXTINGUISHED := 0.0`, `LIGHT_RANGE_MULTIPLIER := 1.6`, `LIGHT_HEIGHT := 1.1`.
- **Confirmed torch energies (user, 2026-12-24):** `LIGHT_ENERGY := {"lit": 4.4, "dimmed": 1.04, "extinguished": 0.0}` — 20% dimmer than the previous 5.5 / 1.3 placeholders; radii and `LIGHT_RANGE_MULTIPLIER` unchanged. No longer an `[ASSUMPTION]`.
- **Persistence:** none; starter loadout is reconstructed when a dungeon run starts. M1 HUD light text reads `Player.get_light_state()`.

## Deviations from design
- Six slot names exist but only the starter torch and short sword are populated; no item definitions, stat modifiers, inventory capacity, equip/unequip rules, light fuel, or noise profiles from gear beyond the fixed `1.0` multiplier.
- `DungeonRoot._place_props()` places `bones.glb` and `rubble.glb` up to `PROP_COUNT_MAX := 8` as pure scenery, not searchable [adventurer remains](../adventurer-remains/design.md).

## History
- 2026-12-24: implementation notes written against the MVP code.
- 2026-12-24: torch light energies synced to the user-confirmed 4.4 lit / 1.04 dimmed (commit 9f1e911); removed from the `[ASSUMPTION]` list.
- 2026-12-24: M1 HUD light text reads the carried torch state.
- 2026-12-25: torch `shadow_enabled` is false so point-light shadows stay off (D-019).
