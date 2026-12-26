> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Monster perception: implementation

**Updated:** 2026-12-25 · [Design](design.md) · [Testing](testing.md) · [Architecture](../../ARCHITECTURE.md)

## Approach
`MonsterPerception` is a pure `RefCounted` state machine injected with line-of-sight and wall-count `Callable`s, so headless tests can stub geometry. `update()` delegates clock advancement to `tick(delta)` once per delta, keeping sound memory, debounce, pursuit grace, and search timers on one clock. `Monster` owns one perception instance per enemy, supplies raycasts against cave rock, caches `CaveGraph.get_path()` hops, and moves with `collision_mask = 2 | 4 | 8` (player, other monsters, floor plane) plus `clamp_walkable()` so packed enemies do not slide on the cave trimesh (D-013, D-022). Sense and pathing run every third physics tick; movement stays every tick. Light pose is cached each tick and evaluated inside `perception.update()`. Root signals are forwarded directly. Sense mapping is fixed by D-010 in [GDD](../../GDD.md) §Decisions; models and clips follow D-008.

## Code map
| File / module | Role in this feature |
|---|---|
| `scripts/systems/perception.gd` (`MonsterPerception`) | Archetype sense profiles, light/sound channels, 3 states, wall attenuation, escape directive |
| `scripts/systems/monster.gd` (`Monster`) | Root signal wiring, raycast LOS/wall count, waypoint navigation, GLB clips, attacks |
| `scripts/dungeon_root.gd` (`DungeonRoot`) | Emits `sound_event` / `light_state_changed` / `objective_completed`; exposes `get_light_radius()`, `get_light_state()`, `get_light_position()` |
| `scripts/player/player.gd` (`Player`) | Emits the carried light position every physics tick so hunters track a walking player |
| `scripts/systems/combat_rules.gd` (`CombatRules`) | `SOUND_RADIUS` emission values fed to `on_sound_event()` |

**Signals:** `MonsterPerception.state_changed(state, target)`, `Monster.attack_player(amount)`, `Monster.died(archetype, position)`.
**Public API (perception):** `configure(archetype, graph, los_check, wall_count_fn)`, `reset()`, `update(delta, monster_position, light_state, light_position, light_radius)`, `tick(delta)`, `on_sound_event(position, radius, kind)`, `on_light_state_changed(position, radius, state)`, `apply_escape_directive(position)`, `clear_escape_directive()`, `force_alert(position)`, `light_range_for_state()`, `hearing_range_for()`, `effective_sound_range()`, `count_walls()`, `has_line_of_sight()`, `get_state()`, `get_target_position()`, `get_last_stimulus_channel()`, `get_sense_profile()`, `hears_light()`, `hears_sound()`, `is_escape_directive_active()`, `has_active_stimulus()`, `set_monster_position()`, `set_player_position()`.
**Public API (monster):** `setup(archetype, graph, root)`, `receive_stimulus(kind, position, strength)`, `apply_escape_directive()`, `take_damage(amount, from_stealth)`.

## Data and config
- **`[ASSUMPTION]` constants in `scripts/systems/perception.gd`:** `ARCHETYPE_SENSE := {"spider": "sound", "dog": "dual", "goblin": "light"}`, `LIGHT_RANGE_LIT := 18.0`, `LIGHT_RANGE_DIMMED := 6.0`, `LIGHT_RANGE_EXTINGUISHED := 0.0`, `SOUND_RANGE_QUIET := 4.0`, `SOUND_RANGE_NORMAL := 10.0`, `SOUND_RANGE_COMBAT := 22.0`, `WALL_ATTENUATION := 0.5`, `INVESTIGATION_SEARCH_TIME := 8.0`, `PURSUIT_GRACE_PERIOD := 3.0`, `STIMULUS_DEBOUNCE := 0.5`, `MAX_INVESTIGATION_TIME := 25.0`, `ARRIVAL_RADIUS := 1.5`, `PROMOTION_HITS := 2`, `STRONG_STIMULUS_SCORE := 0.65`, `SOUND_MEMORY_WINDOW := 0.6`.
- **`[ASSUMPTION]` constants in `scripts/systems/monster.gd`:** `STUCK_SECONDS := 2.0`, `STUCK_PROGRESS := 0.15`, `REPATH_INTERVAL := 0.30`, `REPATH_TARGET_MOVE := 1.5`, `WAYPOINT_ARRIVE := 0.55`, `THINK_STRIDE := 3`; inline pursuit speed bonus `1.15`.
- **Persistence:** none; perception state resets per spawned monster and per run.

## Deviations from design
- Sound detection takes `min(emission_radius, hearing_range_for(kind))`, so both emitter and receiver radii gate hearing; wall count comes from three raycasts capped at 3 (or a graph-sampled fallback capped at 4).
- Light detection uses `light_range_for_state()` (18 m lit / 6 m dimmed / 0 extinguished). The player's 8 m / 2 m torch navigation radii stay on spawn avoidance and do not cap hunter vision. `Monster.setup()` and each physics tick seed light state and position from the root so later spawns are not light-blind.
- Direct pursuit tracks the player's current position while a sensory stimulus persists. Escape-only pursuit keeps the last known directive target until perception re-acquires.
- Newly spawned escape-wave monsters receive `apply_escape_directive()`. Live pre-placed monsters keep perception-only aggro. Cutting light and noise can shed an individual escape pursuer after the 3 s grace and 8 s search; the surge continues through new spawns. `Monster.apply_escape_directive()` falls back to the monster's `global_position` when the root has no `get_player_position()`.
- Any strike calls `force_alert()` (combat rule 4). Non-stealth hits also emit an `"impact"` sound event for nearby sound hunters.
- Dual-sense ties pick the closer stimulus; there is no hidden light priority.
- `Monster._load_model()` calls `_disable_self_shadow()` on the loaded GLB or greybox fallback so the carried torch does not cast self-shadows that turn monsters black.
- Monster `collision_mask` is `2 | 4 | 8` (player, other monsters, floor plane). Cave walls are enforced by clamping to `CaveGraph.clamp_walkable()` after a kinematic xz move (D-013, D-022). Spawn height is `0.02` so feet-origin models rest on the floor.
- No HUD pip or extra diegetic cue identifies which sense detected the player (D-016).

## History
- 2026-12-24: implementation notes written against the MVP code.
- 2026-12-24: synced single perception clock, escape-target fallback, and disabled monster self-shadows to the QA fix pass.
- 2026-12-24: cached monster path hops and switched packed movement off the cave trimesh (D-012).
- 2026-12-24: grounded monster bodies and restored player/pack/floor collision (D-013).
- 2026-12-24: live perception now uses documented 18 / 6 m light ranges, walking light position, player tracking in pursuit, hit alerts, closer-on-tie dual sense, and sheddable escape directives.
- 2026-12-24: M1 still has no HUD pip or extra sense cue (D-016).
- 2026-12-25: packed monsters cache the torch pose, share walk clamps, and stagger sense/path ticks (D-022).
