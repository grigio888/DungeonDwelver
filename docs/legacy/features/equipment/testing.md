> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Equipment: testing

**Updated:** 2026-12-24 · [Design](design.md) · [Implementation](implementation.md)

Run: `godot --headless --path . --script res://tests/test_dungeon_flow.gd`, `... --script res://tests/test_systems_combat.gd` (exit 0 = pass).

## Acceptance criteria
- [x] Equipped starter torch starts lit at 8 m and cycles through dimmed 2 m, extinguished 0 m, and relit, emitting `light_state_changed` (`tests/test_dungeon_flow.gd › test_light_states, test_scene_contract`)
- [x] Gear noise multiplier scales `CombatRules.sound_radius()` (e.g. swing 10 m × 1.5 = 15 m) (`tests/test_systems_combat.gd › test_sound_radii_and_events`)
- [ ] `Player.equipment` six-slot keys and starter `torch` / `short_sword` values asserted by an automated test (`not proven: no test inspects the equipment dictionary`)
- [ ] Six-slot equip/unequip, inventory, item stat/noise/light aggregation, and corpse-sourced swaps (`not proven: not implemented in MVP; see adventurer remains`)
- [ ] Light fuel, backup light swapping, and hand-slot conflicts (`not proven: not implemented in MVP`)

Covered in [dungeon crawl](../dungeon-crawl/testing.md): camera and visibility envelope around the carried torch; [combat](../combat/testing.md): starter weapon damage and stamina.

## Playtest checks
1. Start the project, accept retrieve, press `F` (or gamepad `Y`) to cycle the torch and verify light radius, HUD light text, and shadow response in the cave.
2. Confirm that light state is emitted to monsters while dimmed and extinguished (covered by [monster perception](../monster-perception/testing.md)).

## History
- 2026-12-24: criteria written against the MVP headless tests.
