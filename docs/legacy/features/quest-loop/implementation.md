> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Quest loop: implementation

**Updated:** 2026-12-25 · [Design](design.md) · [Testing](testing.md) · [Architecture](../../ARCHITECTURE.md)

## Approach
`HubRoot` is the main scene (`scenes/hub.tscn`). It builds the walkable tavern, spawns the hub-mode `Player` at the door, and keeps retrieve unselected until the board is used. Tavern lighting applies the hub ACES profile with SSAO authored off (D-019). Board interact selects retrieve and shows the offer copy. Door interact loads `scenes/dungeon.tscn` only after retrieve is selected, passing a `run_config` dictionary. `DungeonRoot` still owns the cave retrieve/escape run: chalice pickup starts the escape phase, and returning to the entrance extraction zone finishes the run even if the torch is extinguished (D-017). Death or extract shows a short result, emits `run_result`, and `HubRoot` frees the dungeon, clears retrieve, and respawns at the door. Help/purge, meta progression, and save/load stay later; see D-011, D-015, D-017, and D-018 in [GDD](../../GDD.md) §Decisions.

## Code map
| File / module | Role in this feature |
|---|---|
| `scenes/hub.tscn` | Main scene: tavern `HubRoot` plus hub-mode `Player` |
| `scripts/hub_root.gd` (`HubRoot`) | Tavern assembly, board/door/taverner interact, dungeon instantiate, `run_result`, door respawn |
| `scripts/scene_lighting.gd` (`SceneLighting`) | Tavern ACES profile with SSAO authored off, fog length 96, and a room `FogVolume` |
| `scripts/visual_settings.gd` (`VisualSettings`) | Shared visual toggles applied when the tavern is built or restored |
| `scenes/dungeon.tscn` | Run scene: `DungeonRoot`, `Player`, `Chalice`/`Pedestal`/`PickupArea`, `ExtractionZone` |
| `scripts/dungeon_root.gd` (`DungeonRoot`) | `apply_run_config()`, objective, escape flag, torch-optional extraction, result overlay, `run_result` |
| `scripts/ui/run_hud.gd` (`RunHud`) | Result overlay plus in-run HUD |
| `scripts/player/player.gd` (`Player`) | Hub mode: `player_hub.glb`, walk/look/interact, combat and torch off. Dungeon: `_try_interact()` → `try_pickup_chalice()`; `R` / Back → `restart_run()` |
| `scripts/cave/cave_graph.gd` (`CaveGraph`) | `chalice_room_id` and `entrance_room_id` placement anchors |
| `scripts/systems/wave_director.gd` (`WaveDirector`) | Consumes `objective_completed` to start the escape surge |
| `assets/models/tavern_*.glb`, `taverner.glb`, `player_hub.glb` | Tavern shell, bar, board, door, table, taverner, hub player |

**Signals** (`DungeonRoot`): `sound_event(position, radius, kind)`, `light_state_changed(position, radius, state)`, `objective_completed()`, `player_died()`, `run_completed()`, `run_result(result)`, `monster_died(archetype, position)`.
**Signals** (`HubRoot`): `quest_accepted(run_config)`, `hub_ready()`.
**Public API** (`DungeonRoot`): `apply_run_config(config)`, `is_objective_complete()`, `is_escape_active()`, `try_pickup_chalice()`, `restart_run()`, `is_result_showing()`, `get_last_result()`, `emit_sound()`, `emit_light_state()`, `get_player_position()`, `get_light_radius()`, `get_light_state()`, `get_light_position()`, `get_monsters()`, `spawn_monster(archetype, position)`.
**Public API** (`HubRoot`): `try_interact()`, `interact_board()`, `interact_door()`, `interact_taverner()`, `make_run_config()`, `get_offer_text()`, `is_retrieve_selected()`, `is_offer_visible()`, `get_prompt_text()`, `get_inspect_text()`, `get_player()`, `get_spawn_position()`, `has_active_dungeon()`, `get_dungeon()`.
**Public API** (`Player` hub): `is_hub_mode()`, `get_model_path()`.

## Data and config
- **Confirmed tavern constants in `scripts/hub_root.gd`:** `INTERIOR_WIDTH := 24.0`, `INTERIOR_DEPTH := 16.0`, `CEILING_HEIGHT := 6.0`.
- **`[ASSUMPTION]` hub constants:** `SPAWN_POSITION := Vector3(0.0, 0.02, 4.0)`, `INTERACT_RANGE := 2.4`, furniture transforms, prompt/inspect copy, lighting.
- **Hub collision:** shell `ConcavePolygonShape3D.backface_collision = true` plus a y=0 `WorldBoundaryShape3D` floor, matching the cave collider path so the player stands on the visible floor.
- **`[ASSUMPTION]` constants in `scripts/dungeon_root.gd`:** `CHALICE_PICKUP_RADIUS := 1.4`, `EXTRACTION_TRIGGER_RADIUS := 2.6`, `CHALICE_PICKUP_SOUND_RADIUS := 6.0`, `RESULT_DELAY := 1.8`, `RESULT_SUCCESS_COPY`, `RESULT_FAIL_COPY`, `PROP_COUNT_MAX := 8`, `MONSTER_COLLIDER_RADIUS := 0.4`, `MONSTER_COLLIDER_HEIGHT := 1.5`, `MONSTER_SPAWN_Y := 0.02`; stronger `[ASSUMPTION]` glow values `CHALICE_GLOW_ENERGY := 2.4`, `CHALICE_GLOW_RANGE := 8.0`, `EXTRACTION_BEACON_ENERGY := 5.0`, `EXTRACTION_BEACON_RANGE := 14.0`, `PORTAL_RING_EMISSION := 3.2`.
- **`[ASSUMPTION]` board copy in `scripts/hub_root.gd`:** dungeon `Natural-rock cave`, retrieve the chalice, extract at the entrance without a lit torch.
- **`run_config` keys `[ASSUMPTION]`:** `{ quest_id, quest_type, dungeon_seed, dungeon_name, loadout }`.
- **`run_result` keys `[ASSUMPTION]`:** `{ quest_id, success, extracted_with, killed, elapsed }`.
- **Persistence:** none. `auto_reload: bool = true` returns to the hub after the result; tests set it false to keep a standalone dungeon alive.

## Deviations from design
- Only the **retrieve** objective exists (chalice in farthest room); **help**/**purge** tasks, meta-progression rewards, and save/load are not implemented.
- Extraction needs the chalice taken and the entrance reached. A lit torch is not required (D-017).
- Result copy and `RESULT_DELAY` stay `[ASSUMPTION]`. There is no permadeath; the tavern board can post retrieve again.
- Board copy is shown as an inspect readout after interact (`[ASSUMPTION]` board-mesh vs inspect readout).
- Table GLBs currently include two benches and no stools (modeler placeholder).
- Tavern lighting uses the D-019 ACES rig. SSAO stays authored off; volumetric fog length is 96; FogVolume density stays `[ASSUMPTION] 0.012`.

## History
- 2026-12-24: implementation notes written against the MVP code.
- 2026-12-24: stub hub, torch-optional extract, and result-then-hub landed; scene reload replaced by `run_result` (D-015, D-017).
- 2026-12-24: stub hub replaced by the walkable tavern; board select then door interact; retrieve clears on return (D-018).
- 2026-12-24: shell collider uses backface collision and a y=0 floor plane; spawn stands on the visible floor.
- 2026-12-25: tavern WorldEnvironment, key light, and FogVolume come from `SceneLighting` / `VisualSettings` (D-019).
