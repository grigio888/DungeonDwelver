> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Quest loop: testing

**Updated:** 2026-12-25 · [Design](design.md) · [Implementation](implementation.md)

Run: `godot --headless --path . --script res://tests/test_m1_loop.gd`, `... --script res://tests/test_dungeon_flow.gd`, `... --script res://tests/test_visual_rig.gd` (exit 0 = pass).

## Acceptance criteria
- [x] Tavern hub loads the shell, bar, board, door, taverner, four tables, and `player_hub.glb`, and spawns at the door on the visible floor with a readable OTS camera (`tests/test_m1_loop.gd › test_hub_tavern_and_board_copy`)
- [x] Holding W walks the hub player from spawn toward the board and toward the door (`tests/test_m1_loop.gd › test_hub_walk_from_spawn`)
- [x] Taverner interact points to the board and does not select retrieve or load the cave (`tests/test_m1_loop.gd › test_taverner_points_to_board`)
- [x] Board copy states the dungeon, retrieve objective, and torch-optional entrance extraction (`tests/test_m1_loop.gd › test_hub_tavern_and_board_copy`)
- [x] Door interact with no mission stays in the tavern and prompts for the board (`tests/test_m1_loop.gd › test_door_without_mission_stays_in_hub`)
- [x] Board interact selects retrieve; door interact then loads the cave with a `run_config` and HUD (`tests/test_m1_loop.gd › test_board_then_door_loads_cave`)
- [x] Dungeon player keeps `player.glb` and is not in hub mode (`tests/test_m1_loop.gd › test_board_then_door_loads_cave`)
- [x] Chalice pickup at the farthest room emits `objective_completed` once, sets the escape flag, and triggers `WaveDirector.is_escape_triggered()` (`tests/test_dungeon_flow.gd › test_chalice_and_extraction`)
- [x] Returning to the entrance with the chalice extracts even when the torch is extinguished (`tests/test_dungeon_flow.gd › test_chalice_and_extraction`; `tests/test_m1_loop.gd › test_torch_optional_extract_result_then_hub`)
- [x] Extract shows a short success result, then returns to the tavern at the door on the visible floor with retrieve unselected (`tests/test_m1_loop.gd › test_torch_optional_extract_result_then_hub`)
- [x] Death shows a short failure result, then returns to the tavern at the door on the visible floor with retrieve unselected (`tests/test_m1_loop.gd › test_board_again_after_death`)
- [x] Lethal damage emits `player_died` once and extinguishes the carried light (`tests/test_dungeon_flow.gd › test_monster_and_damage`)
- [x] A standalone dungeon starts with the player at the entrance, escape inactive, and a `WaveDirector` attached (`tests/test_dungeon_flow.gd › test_scene_contract`)
- [x] Tavern uses ACES, HDR bloom, SSAO authored off, volumetric length 96, a visible FogVolume, a soft-shadow key, and point-light shadows off (`tests/test_visual_rig.gd › test_hub_profile`)
- [x] An SSAO toggle left on still respects the tavern's authored-off SSAO meta (`tests/test_visual_rig.gd › test_toggles_respect_authored_intent`)
- [ ] Reaching the extraction zone before taking the chalice does not complete the run (`not proven: no test enters the extraction zone before pickup`)
- [ ] Help/purge tasks, meta-progression banking, and save/load (`not proven: out of M1 scope`)
- [ ] Run-collected gear loss on death and abandonment rules (`not proven: remains/loot are out of M1 scope`)

Covered in [wave director](../wave-director/testing.md): post-objective surge state, telegraph, and the real-scene 25-enemy escape burst.

## Playtest checks
1. Start the project, walk the tavern, read the board, select retrieve, use the door, take the chalice, and return to the entrance; expect the escape wave, a short success result, and the tavern at the door with retrieve unselected.
2. Die before or after pickup; expect a short failure result, then the tavern at the door, with the board mission required again before the door will leave.
3. Real-window captures: `screenshots/m1_tavern_overview.png`, `m1_hub_player.png`, `m1_board.png`, `m1_taverner_bar.png`, `m1_tables.png`, `m1_door_prompt.png`, `m1_door_depart.png`, `m1_return_spawn.png`.
4. Real-window ACES tavern capture 2026-12-25: `screenshots/visual_tavern.png`.

## History
- 2026-12-24: criteria written against the MVP headless tests.
- 2026-12-24: linked the real-scene escape burst smoke coverage from [wave director](../wave-director/testing.md).
- 2026-12-24: added hub accept, torch-optional extract, and result-then-hub criteria (`tests/test_m1_loop.gd`).
- 2026-12-24: loop criteria now board-select then door-interact; after return, retrieve must be unselected (`tests/test_m1_loop.gd`).
- 2026-12-24: added hub walk, visible-floor spawn/return, and taverner-interact criteria (`tests/test_m1_loop.gd`).
- 2026-12-25: added tavern ACES / bloom / authored-off SSAO / fog criteria (`tests/test_visual_rig.gd`).
