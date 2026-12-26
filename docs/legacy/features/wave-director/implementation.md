> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Wave director: implementation

**Updated:** 2026-12-24 · [Design](design.md) · [Testing](testing.md) · [Architecture](../../ARCHITECTURE.md)

## Approach
`WaveDirector` is a `Node` driven by accumulated `_process(delta)` / `tick(delta)` floats so timers cancel deterministically on `player_died` or `run_completed`. It draws candidate points from `CaveGraph.monster_spawn_points` and room centres, filters them against distance/light/extraction-zone rules, and calls an injected `spawn_fn` provided by `DungeonRoot.spawn_monster`. See D-009 and D-010 in [GDD](../../GDD.md) §Decisions.

## Code map
| File / module | Role in this feature |
|---|---|
| `scripts/systems/wave_director.gd` (`WaveDirector`) | Three spawn states, timers, spawn validity, active caps, route bias, RNG |
| `scripts/dungeon_root.gd` (`DungeonRoot`) | `setup(graph, self, Callable(self, "spawn_monster"))`, `spawn_monster()`, `monster_died` |
| `scripts/cave/cave_graph.gd` (`CaveGraph`) | `monster_spawn_points`, `rooms`, `is_walkable()`, `nearest_walkable()` |
| `scripts/systems/monster.gd` (`Monster`) | `apply_escape_directive()` and `Monster.died` → `active_count` decrement |

**Signals:** `wave_spawned(payload: Dictionary)`, `wave_held(reason: String)`, `state_changed(state: String)`, `escape_started()`.
**Public API:** `setup(graph, root, spawn_fn)`, `on_objective_completed()`, `cancel()`, `reset()`, `tick(delta)`, `get_state()`, `is_escape_triggered()`, `is_escape_active()`, `is_running()`, `get_elapsed()`, `get_minor_interval()`, `get_minor_timer()`, `get_escape_timer()`, `get_hold_timer()`, `minor_timer_reset()`.

## Data and config
- **`[ASSUMPTION]` constants in `scripts/systems/wave_director.gd`:** `DEFAULT_SEED := 20261224`, `ARCHETYPES := ["spider", "dog", "goblin"]`, `PREPLACED_GROUPS := 12`, `PREPLACED_GROUP_MIN := 3`, `PREPLACED_GROUP_MAX := 6`, `MINOR_INTERVAL_START := 75.0`, `MINOR_INTERVAL_FLOOR := 30.0`, `MINOR_ESCALATION_PER_MIN := 0.90`, `MINOR_WAVE_MIN := 2`, `MINOR_WAVE_MAX := 4`, `ACTIVE_CAP_EXPLORING := 40`, `MIN_SPAWN_DISTANCE_MINOR := 15.0`, `ESCAPE_BURST := 25`, `ESCAPE_FOLLOWUP_INTERVAL := 10.0`, `ESCAPE_FOLLOWUP_MIN := 4`, `ESCAPE_FOLLOWUP_MAX := 6`, `ACTIVE_CAP_ESCAPE := 80`, `ESCAPE_TELEGRAPH := 1.5`, `MIN_SPAWN_DISTANCE_ESCAPE := 6.0`, `HOLD_RETRY_DELAY := 2.0`, `EXTRACTION_ZONE_RADIUS := 6.0`, `ROUTE_BIAS_STRENGTH := 2.0`.
- **Persistence:** none; `reset()` clears counters and re-seeds `_rng` from `graph.SEED` or `DEFAULT_SEED`.

## Deviations from design
- `state` leaves `STATE_PREPLACED` for `STATE_MINOR` on the first `tick()` rather than at `setup()`; `state_changed` emits each transition.
- `wave_spawned` payload includes `archetypes` alongside `wave_id`, `phase`, `spawn_points`, and `count` (see [Architecture](../../ARCHITECTURE.md) §4).
- Pre-placed placement also skips points inside the player's current lit radius, matching spawn validity for States 1–2.
- Escape directives apply only to newly spawned State 3 monsters. Already-live monsters keep perception-only aggro, and a shed escape pursuer is not re-directed on a timer.
- Minor interval uses `MINOR_INTERVAL_START * 0.90^(elapsed / 60.0)` clamped to `MINOR_INTERVAL_FLOOR`; `active_count` is decremented from `DungeonRoot.monster_died`.

## History
- 2026-12-24: implementation notes written against the MVP code.
- 2026-12-24: escape directives limited to newly spawned surge monsters; pre-placed placement skips the player's lit radius.
