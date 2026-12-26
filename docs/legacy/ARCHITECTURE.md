> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# <Project Name> — Architecture

**Updated:** 2026-12-25 · [GDD](GDD.md)

*Shared structure for the Godot 4.7 GDScript implementation. M1 starts in `scenes/hub.tscn`, which instantiates `scenes/dungeon.tscn` and receives a `run_result` dictionary; `scripts/` and `assets/models/` hold the cave run. The folder tree, payload keys, and structural choices below remain `[ASSUMPTION]` proposals for the full hub-and-save game until confirmed. Feature rules and tuning numbers live in the linked feature notes, not here; see [GDD](GDD.md) §Decisions (D-006–D-022) and the `implementation.md` notes linked from the [GDD feature index](GDD.md#feature-index) for the code as it is.*

## 1. Stack
| | |
|---|---|
| Engine / framework | Godot 4.7 |
| Language | GDScript |
| Build / bundler | Godot project + export presets [ASSUMPTION]; no export targets chosen |
| Target runtime | [ASSUMPTION] PC desktop; see GDD §Summary |
| Key libraries | None required by the first draft |
| Hosting / distribution | [ASSUMPTION] undecided |

## 2. Structure
Scenes pass dictionaries and talk through direct signals. There are **no autoloads and no InputMap actions** (AGENTS.md conventions); a single root scene owns run state and injects it into child scenes.

```
HubRoot (`scenes/hub.tscn`, walkable tavern)
   │  board interact selects retrieve; door interact instantiates DungeonRoot, pass run_config: Dictionary
   ▼
DungeonRoot (`scenes/dungeon.tscn`) ── owns ── WaveDirector, Player, RunHud
   │  on objective retrieval → escape phase (WaveDirector)
   │  on extraction / death → short result, emit run_result: Dictionary
   ▼
HubRoot (free dungeon, spawn at the tavern door, retrieve unselected)
```

- **Game state owner:** `HubRoot` holds retrieve selection and last `run_result`; `DungeonRoot` holds only ephemeral run state and returns a result dictionary. MetaState and save/load stay later.
- **Main loop:** Godot scene tree processing; dense enemy simulation is the load driver, so fixed-step choices and budgets are deferred to the first greybox measurement [ASSUMPTION].

## 3. Module map
**MVP code (2026-12-24):** implementation lives in flat `scripts/cave/`, `scripts/player/`, and `scripts/systems/` folders wired by `scripts/dungeon_root.gd`; the proposed `systems/<name>/` folders below are not yet in place.

| Module / folder | Responsibility | Used by features |
|---|---|---|
| `scenes/hub/` | Quest board, hub presentation, applies extraction results | [quest-loop](features/quest-loop/design.md) |
| `scenes/dungeon/` | Assembles and wires the dungeon systems; relays signals between children; owns run-scoped state | [dungeon-crawl](features/dungeon-crawl/design.md) |
| `systems/wave_director/` | Pre-placed group activation, minor periodic waves, massive escape spawns | [wave-director](features/wave-director/design.md) |
| `systems/monster_perception/` | Archetype-specific light and sound detection, alert/target state | [monster-perception](features/monster-perception/design.md) |
| `systems/equipment/` | Six slots (head, torso, left hand, right hand, legs, shoes), equip/unequip, light and noise profile aggregation | [equipment](features/equipment/design.md) |
| `systems/lighting/` | Carried light source state: enabled, shielded, dimmed, effective radiance; dungeon darkness contract | [dungeon-crawl](features/dungeon-crawl/design.md) |
| `systems/remains/` | Dead adventurer bodies, loot generation, interaction to collect items | [adventurer-remains](features/adventurer-remains/design.md) |
| `systems/combat/` | Melee hits, stealth/ambush state resolution, damage and death events | [combat](features/combat/design.md) |
| `systems/quest_state/` | Quest definitions, objective tracking, extraction resolution, save/load state | [quest-loop](features/quest-loop/design.md) |

## 4. Cross-cutting conventions
- **Events / messaging:** direct signals only; no global event bus or autoload. Each system emits only its own signals, wired by `DungeonScene` at assembly. Payloads are plain dictionaries; key names are `[ASSUMPTION]`:
  - `run_config`: `{ quest_id, quest_type, dungeon_seed, loadout }` — Hub → Dungeon at instantiation.
  - `light_state`: `{ enabled, shielded, dimmed, radiance }` — `LightController` → `MonsterPerception`, `DungeonScene`.
  - `noise_event`: `{ source, position, loudness }` — `CombatResolver`, movement, and `EquipmentRig` → `MonsterPerception`.
  - `perception_update`: `{ monster_id, state, target }` — `MonsterPerception` → `CombatResolver`, `WaveDirector` (for AI-driven spawn pressure).
  - `equip_changed`: `{ slot, item_id, light_profile, noise_profile }` — `EquipmentRig` → `LightController`, `CombatResolver`.
  - `remains_loot`: `{ remains_id, items }` — `RemainsSpawner` → `EquipmentRig` (inventory).
  - `wave_spawned`: `{ wave_id, phase, spawn_points, count }` — `WaveDirector` → `DungeonScene`.
  - `objective_state`: `{ quest_id, retrieved }` — `QuestObjective` → `WaveDirector` (triggers escape phase), `DungeonScene`.
  - `run_result`: `{ quest_id, success, extracted_with, killed, elapsed }` — `DungeonScene` → `HubScene`.
- **Config and tuning [ASSUMPTION]:** proposed target is external data files (e.g. `assets/data/`) keyed by the constants named in each `design.md`; the MVP currently hardcodes `[ASSUMPTION]` constants in GDScript (see each feature's `implementation.md`).
- **Data / content:** quests, enemy perception archetypes, wave phases, and item/remains tables as data resources or JSON [ASSUMPTION], authored per feature note.
- **Persistence:** versioned dictionary saved under `user://` [ASSUMPTION]; `save_version` [ASSUMPTION] and `slot_count` [ASSUMPTION] are unconfirmed. Current draft schema:
  ```
  {
	"save_version": <int [ASSUMPTION]>,
	"meta": { "<progression_markers>", "<unlocked_items>" },
	"active_quest": { "quest_id", "quest_type", "stage", "dungeon_seed" },
	"loadout": { "head", "torso", "left_hand", "right_hand", "legs", "shoes" }
  }
  ```
  Saved on hub departure and on extraction [ASSUMPTION]; in-dungeon progress is ephemeral and carried loot lost on death [ASSUMPTION] (see GDD §Open questions). Migration runs ordered version steps on load; a mismatched or unreadable save is backed up rather than overwritten.
- **Randomness:** a per-run RNG created from `run_config["dungeon_seed"]`, passed by reference to `WaveDirector`, `RemainsSpawner`, and loot generation; derived named streams per system so changing one system's draws does not shift another's. Whether runs must be deterministic/replayable is [ASSUMPTION]. No RNG autoload.
- **Input:** each scene reads raw Godot input events directly and translates them to intent dictionaries; no InputMap actions (AGENTS.md conventions). Rebinding and controller mapping are unconfirmed [ASSUMPTION].
- **Rendering / UI layering:** 3D world with over-the-shoulder third-person camera; darkness and carried light are part of the dungeon's visual contract, with legibility rules owned by [dungeon-crawl](features/dungeon-crawl/design.md). Forward+ uses the shared ACES rig in `scripts/scene_lighting.gd`, gated by `scripts/visual_settings.gd` (`user://visual-settings.json`); SSAO is authored on in the cave and off in the tavern (D-019). HUD overlay separation is [ASSUMPTION].

## 5. File layout
Proposed tree [ASSUMPTION]:
```
scenes/
  hub/           # hub + quest board
  dungeon/       # dungeon root and assembly
systems/
  wave_director/ monster_perception/ equipment/ lighting/
  remains/       combat/ quest_state/
assets/data/     # tunables and content tables
tests/           # headless GDScript tests
```
**MVP file layout (2026-12-25):** `scenes/hub.tscn`, `scenes/dungeon.tscn`, `scripts/hub_root.gd`, `scripts/dungeon_root.gd`, `scripts/scene_lighting.gd`, `scripts/visual_settings.gd`, `scripts/ui/run_hud.gd`, `scripts/cave/{cave_graph,cave_mesh}.gd`, `scripts/player/player.gd`, `scripts/systems/{combat_rules,monster,perception,wave_director}.gd`, `shaders/cave_near_fade.gdshader`, `assets/models/*.glb`, and `tests/test_*.gd`; governing decisions are D-006–D-019 in [GDD](GDD.md) §Decisions.

## 6. Performance budget
Enemy density is the primary constraint. Windowed measurement on 2026-12-24 (Godot 4.7.2, Forward+, AMD Custom Zen 2 / Oberon, 1280×720, vsync off, seed `20261224`, 54 pre-placed monsters):

| | Before | After D-012 |
|---|---|---|
| Live cave FPS | ~27 falling to ~7 within 4 s | ~217–392 uncapped over 10 s |
| GPU render | ~0.3 ms | ~0.3 ms |
| Physics | ~18–23 ms, then catch-up | ~6–15 ms |
| Draw calls / visible primitives | ~267 / ~35k | ~267 / ~35k |

The cave is still one `RockMesh`, so the whole shell is submitted every frame; at 4484 faces that cost is small on this GPU. The stall was monster `get_path()` every physics tick plus `move_and_slide()` against the cave trimesh, which pushed one physics step over 16.67 ms and made the engine run multiple steps per rendered frame. D-013 keeps cached paths and walkability walls, and gives monsters a separate floor plane plus player/pack collision; restoring trimesh sliding dropped the live cave to ~6 FPS, while the floor-layer split held ~224–237 uncapped. Target FPS floor and memory budgets remain [ASSUMPTION].

**2026-12-25 noise / occlusion / packed AI (D-020–D-022):** visual rock is split into per-room and per-corridor meshes. `CaveVisibility` hides sectors, monsters, and props the camera cannot see through rock. Noise uses visual cell `0.25` and collider cell `1.0`. Characters use 8-corner hulls. Monsters move kinematically, share one walk-clamp cache, and run sense/path every third physics tick. Windowed measurement on 2026-12-25 (Godot 4.7.2, Forward+, 1280×720, vsync off, seed `20261224`, 54 pre-placed monsters, 8 s): ~83–91 FPS, ~36 draws, ~25k primitives.

## 7. Testing and tooling
Headless GDScript tests run as `godot --headless --path . --script res://tests/test_<name>.gd` (AGENTS.md). `make help` lists Make targets; `make debug-scene` lists `scenes/*.tscn`; `make debug-scene scene=hub`, `scene=dungeon`, or `scene=debug_sandbox` launches that scene in a real window with verbose engine output. `debug_sandbox` is a flat arena for player animations, monster archetypes, combat, torch, and perception shortcuts (see on-screen help). Once features gain code, mode D of the local `game-docs` skill adds `implementation.md` and `testing.md` per feature; this architecture document is updated whenever shared structure changes.

## 8. Build and release
[ASSUMPTION] No dev server, export target, or release pipeline has been selected.

## 9. Future co-op authority boundary
The host is authoritative for dungeon seed, wave spawning, monster perception resolution, loot rolls, objective state, and extraction; clients own local input, predicted local movement, and their own carried light state, which they report to the host. Noise and light events from clients are sent to the host for resolution — clients are never trusted to decide hits, drops, or spawns. How light and noise from multiple players combine (for example, whether party radiance stacks for light-hunting monsters) is [ASSUMPTION] and must be settled with [monster-perception](features/monster-perception/design.md) and [co-op](features/co-op/design.md) before co-op moves beyond `idea`.
