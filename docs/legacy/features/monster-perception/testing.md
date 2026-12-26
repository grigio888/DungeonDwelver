> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Monster perception: testing

**Updated:** 2026-12-25 · [Design](design.md) · [Implementation](implementation.md)

Run: `godot --headless --path . --script res://tests/test_systems_perception.gd`, `... --script res://tests/test_systems_monster.gd`, `... --script res://tests/test_systems_integration.gd`, `... --script res://tests/test_escape_surge_smoke.gd` (exit 0 = pass).

## Acceptance criteria
- [x] Archetype sense mapping is spider = sound, dog = dual, goblin = light (`tests/test_systems_perception.gd › test_profiles`)
- [x] Light hunter detects lit light at 18 m and dimmed light at 6 m, ignores sound and out-of-range light, requires line of sight, and loses the stimulus when extinguished (`tests/test_systems_perception.gd › test_light_only, test_light_los_and_extinguish`)
- [x] Live 8 m / 2 m torch navigation radii do not cap lit 18 m / dimmed 6 m detection (`tests/test_systems_perception.gd › test_live_torch_radius_does_not_cap_detection`; `tests/test_systems_monster.gd › test_live_light_radius_and_hit_alert`; `tests/test_dungeon_flow.gd › test_live_monster_perception_parity`)
- [x] Sound hunter ignores light, uses 4 / 10 / 22 m hearing ranges, promotes repeated sound to direct pursuit, downgrades after 3 s of silence, and returns to unaware after 8 s search (`tests/test_systems_perception.gd › test_sound_only_and_ranges, test_pursuit_grace_and_search`)
- [x] Dual sense picks the stronger/closer channel and keeps using sound when light is cut (`tests/test_systems_perception.gd › test_dual_sense`)
- [x] Dual-sense ties pick the closer stimulus (`tests/test_systems_perception.gd › test_dual_sense_tie_picks_closer`)
- [x] Direct pursuit tracks the player's current position while the stimulus persists (`tests/test_systems_perception.gd › test_pursuit_tracks_player_position`)
- [x] Each wall halves sound range, 0.5 s debounce replaces the stimulus position without promoting, and the escape directive forces direct pursuit even with blocked line of sight (`tests/test_systems_perception.gd › test_wall_attenuation, test_debounce, test_escape_override`)
- [x] Cutting the stimulus can shed an escape pursuer after grace and search; the escape flag itself does not re-force pursuit (`tests/test_systems_perception.gd › test_escape_override`)
- [x] A single clock advances once per `update(delta)` so 0.6 s sound memory, 3 s pursuit grace, 8 s search, and 0.5 s debounce expire on schedule (`tests/test_systems_perception.gd › test_single_clock_timing`)
- [x] `DungeonRoot.sound_event` and `light_state_changed` wire into live monsters; injected sound obeys sense profile; stealth damage alerts target and death emits once (`tests/test_systems_monster.gd › test_setup_and_root_signals, test_stimulus_and_damage`)
- [x] A non-stealth hit alerts the target (`tests/test_systems_monster.gd › test_live_light_radius_and_hit_alert`)
- [x] Escape spawns receive the pursuit directive, direct pursuit emits `attack_player` with archetype damage, and `player_died` halts AI (`tests/test_systems_monster.gd › test_escape_and_attack`)
- [x] Objective completion does not directive already-live monsters; a monster spawned while escape is active does receive the directive (`tests/test_systems_monster.gd › test_objective_does_not_directive_live_monsters`)
- [x] Live dungeon goblins seed the current lit state, later spawns are not light-blind, and the light stimulus follows the walking player (`tests/test_dungeon_flow.gd › test_live_monster_perception_parity`)
- [x] Escape directive targets the real player position on burst spawns, falling back to the monster's spawn position when the root has no `get_player_position()` (`tests/test_systems_monster.gd › test_escape_target_uses_spawn_position`; `tests/test_escape_surge_smoke.gd › escape-surge smoke check`)
- [x] Loaded goblin GLB exposes `idle`, `walk`, `attack`, and `hurt` clips, and monster GLB meshes do not cast self-shadows (`tests/test_systems_integration.gd › test_real_cave_and_models`; `tests/test_escape_surge_smoke.gd › burst monster GLB meshes do not cast self-shadows`)
- [x] Live dungeon monsters stand on the floor and block the player (`tests/test_dungeon_flow.gd › test_monster_ground_and_collision`)
- [x] An off-view monster mesh can hide while that monster keeps physics and AI running (`tests/test_dungeon_flow.gd › test_occlusion_culling`)
- [ ] Player can tell which sense detected them in play (`not proven: no HUD or diegetic cue and no playtest`)

Covered in [wave director](../wave-director/testing.md): escape surge timing, in-tree spawn setup, and spawn directives on the real dungeon scene.

## Playtest checks
1. Approach a dog, goblin, and spider separately while dimmed and quiet; confirm goblin reacts primarily to light, spider to noise, and dog to either.
2. Cut light and stand still during the escape surge; confirm individual pursuers can be shed while new escape spawns keep the surge alive.

## History
- 2026-12-24: criteria written against the MVP headless tests.
- 2026-12-24: added regression criteria for the single perception clock, escape-target fallback, and disabled monster self-shadows from the QA fix pass.
- 2026-12-24: added live-dungeon grounding and player-block checks (D-013).
- 2026-12-24: added live 8 / 2 m torch-radius, pursuit tracking, hit-alert, dual-sense tie, and sheddable-escape regression checks.
- 2026-12-25: added the off-view mesh hide / AI-keeps-running criterion (D-021).
