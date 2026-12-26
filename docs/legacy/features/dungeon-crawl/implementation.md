> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Dungeon crawl: implementation

**Updated:** 2026-12-25 · [Design](design.md) · [Testing](testing.md) · [Architecture](../../ARCHITECTURE.md)

## Approach
`CaveGraph` generates a deterministic connected room-and-corridor layout from an SDF-like `signed_distance_xz()`, recording both directions of every spanning-tree and loop corridor in `adjacency`; `get_path()` reuses a cached room-centre / corridor-midpoint nav graph built once after layout. `CaveMeshBuilder` turns that SDF into split per-sector rock meshes plus a coarser `ConcavePolygonShape3D` trimesh collider (D-006, D-007, D-009, D-021). The player, camera pull-in, and perception rays still use that trimesh. `CaveVisibility` hides unseen sectors and monster meshes. Monsters stand on a dedicated floor plane and collide with the player and each other; cave walls stay on `CaveGraph` walkability (D-013). Packed sense/path ticks are staggered (D-022). `DungeonRoot.spawn_monster()` assigns `position` and calls `add_child()` before `setup()`, so monster setup always runs on an in-tree node. `DungeonRoot._setup_visuals()` applies the cave ACES profile, dim key, and FogVolume (D-019). `Player` owns the over-the-shoulder camera, raw input, and three-state carried torch light. Body yaw follows camera look yaw so the adventurer faces the view direction; pitch stays on the camera rig. M1 adds `RunHud`, shoulder world tells, stronger chalice/exit glows, and camera pull-in that can go below `CAMERA_MIN_DISTANCE` plus near-rock fade (D-016). See also [Architecture](../../ARCHITECTURE.md) §2 for the no-autoload / no-InputMap convention.

## Code map
| File / module | Role in this feature |
|---|---|
| `scripts/cave/cave_graph.gd` (`CaveGraph`) | Seeded room/corridor graph, SDF, walkability, pathing, spawn and prop points |
| `scripts/cave/cave_mesh.gd` (`CaveMeshBuilder`) | Split faceted `RockMesh` sectors and `StaticBody3D` `ConcavePolygonShape3D` (`CaveCollider`, layer 1) |
| `scripts/cave/cave_visibility.gd` (`CaveVisibility`) | Hides rock, monsters, and props the camera cannot see through rock |
| `scripts/surface_noise.gd` (`SurfaceNoise`) | Seeded displacement, cave/character materials, and 8-corner character hulls |
| `scripts/player/player.gd` (`Player`) | Over-the-shoulder camera rig, torch `OmniLight3D`, dark step clamp, raw WASD/mouse/gamepad input, health/stamina world tells |
| `scripts/dungeon_root.gd` (`DungeonRoot`) | Builds cave, places player at entrance, places chalice/extraction and props, owns `RunHud` and cave fade |
| `scripts/ui/run_hud.gd` (`RunHud`) | Thin HUD for health, stamina, light, and objective/escape |
| `shaders/cave_near_fade.gdshader` | Fades rock near the camera so pull-in does not sit inside walls |
| `scenes/dungeon.tscn` | Dark `WorldEnvironment`, cave/player/prop holders, camera and torch nodes |
| `scripts/scene_lighting.gd` (`SceneLighting`) | Cave ACES profile, dim key light, and `FogVolume` |
| `scripts/visual_settings.gd` (`VisualSettings`) | Persisted ACES / bloom / SSAO / fog / soft-shadow toggles |

**Public API:** `CaveGraph.generate()`, `generate_with_seed(seed)`, `is_walkable(p)`, `nearest_walkable(p)`, `clamp_walkable(p)`, `signed_distance_xz(p)`, `get_path(from, to)`, `get_navigation_points()`; `CaveMeshBuilder.build(graph)`, `rock_meshes(cave)`; `CaveVisibility.update(...)`; `Player.bind_root()`, `refresh_light_state()`, `set_look_yaw()`, `cycle_light()`, `get_light_state()`, `get_light_radius()`, `get_light_position()`.

## Data and config
- **Cave constants:** `CaveGraph.SEED := 20261224`, `ROOM_COUNT := 9`, `CORRIDOR_WIDTH := 4.0` (user confirmed), `CaveMeshBuilder.WALL_HEIGHT := 5.0` (user confirmed). `[ASSUMPTION]` `ROOM_RADIUS_MIN := 6.5`, `ROOM_RADIUS_MAX := 8.5`, `ENTRANCE_RADIUS := 7.5`, `CORRIDOR_WIDTH_JITTER := 0.12`, `FOOTPRINT_HALF := 54.0`, `WALK_MARGIN := 0.25`, `ROOM_GAP := 3.2`, `LOOP_MAX_DISTANCE := 32.0`; `CaveMeshBuilder.CELL_PLAIN := 1.5`, `CELL_NOISE := 0.25`, `CELL_COLLIDER := 1.0`, `ROOM_VAULT := 1.6`, `WALL_SEGMENTS_PLAIN := 4`, `WALL_SEGMENTS_NOISE := 20`; `SurfaceNoise.CHARACTER_HULL_MAX := 8`.
- **`[ASSUMPTION]` camera/light constants in `Player`:** `LIGHT_RADIUS_LIT := 8.0`, `LIGHT_RADIUS_DIMMED := 2.0`, `LIGHT_RADIUS_EXTINGUISHED := 0.0`, `CAMERA_DISTANCE := 3.5`, `CAMERA_SHOULDER_OFFSET := 0.6`, `CAMERA_EYE_HEIGHT := 1.7`, `CAMERA_MIN_DISTANCE := 1.5`, `CAMERA_MARGIN := 0.2`, `CAMERA_PROBE_RADIUS := 0.28`, `CAMERA_NEAR_FLOOR := 0.35`, `SPEED_EXTINGUISHED_FACTOR := 0.4`, `DARK_STEP_RADIUS := 2.0`, `LIGHT_RANGE_MULTIPLIER := 1.6`.
- **Confirmed torch energies (user, 2026-12-24):** `LIGHT_ENERGY := {"lit": 4.4, "dimmed": 1.04, "extinguished": 0.0}` — 20% dimmer than the previous 5.5 / 1.3 placeholders; radii and `LIGHT_RANGE_MULTIPLIER` unchanged. No longer an `[ASSUMPTION]`.
- **Persistence:** none; fixed-seed cave regenerated on scene load.

## Deviations from design
- Natural rock instead of masonry (D-006), generated faceted mesh instead of authored tiles (D-007), fixed MVP seed instead of per-run seeds (D-009), skeletal GLB model instead of primitives (D-008). Dungeon `player.glb` and tavern `player_hub.glb` share the [BlendSwap #21680](https://blendswap.com/blend/21680) mesh (*Basic male character*, CC-BY, johnthedrag12) on the Godot Standard skeleton from `Godot/AnimationLibrary_Godot_Standard.glb` (`idle`, `walk`, `jog`, `attack`, `hurt`, `idle_torch`); rebuild with `assets/source/blendswap/build_player_glb.py`.
- Total darkness clamps movement to `DARK_STEP_RADIUS` (2.0 m) from `_last_lit_position` and slows speed to `SPEED_EXTINGUISHED_FACTOR` (0.4) instead of ending the run, so relighting (`F` / `Y`) always works.
- Camera collision uses a sphere probe plus offset rays on collision mask 1 (cave rock). If a wall is nearer than `CAMERA_MIN_DISTANCE`, the camera pulls closer rather than sitting inside rock, and `cave_near_fade.gdshader` fades nearby rock. No minimap, compass, or sense pip exists.
- HUD layout, shoulder world-tell placement, and chalice/beacon energies stay `[ASSUMPTION]`. Glow energies are stronger than the previous 0.6 / 2.5 placeholders and are not user-confirmed.
- The cave visual is split into sector meshes; one trimesh collider remains. `CaveVisibility` hides unseen sectors and monster meshes (D-021). Monsters spawn at `MONSTER_SPAWN_Y` 0.02, stand on `MonsterFloor`, and collide with the player and other monsters; cave walls stay on `CaveGraph.is_walkable()` (D-013). The player still walks the trimesh. Packed monsters move kinematically and share `clamp_walkable()` (D-022).
- Mouse look gates on the player-owned `_mouse_captured` flag **or** a live `MOUSE_MODE_CAPTURED` — the flag is set by the left click that requests engine capture and cleared by ESC (even while dead) or by `_reconcile_mouse_mode()` when the mode changes outside the player (a CAPTURED→VISIBLE transition clears it so the next click re-captures) — because the DisplayServer-owned mode alone cannot carry the gate: it silently stays visible when the display server cannot grab the pointer (e.g. headless). Click-to-capture behaviour unchanged in real windows (commit 9f1e911 plus the reconciliation follow-up).
- The player body snaps to camera look yaw (`rotation.y = _yaw`). `player.glb` already faces Godot −Z, so no model offset is applied. `CameraRig` stays `top_level`, and the carried `TorchLight` turns with the body.
- Cave lighting is the D-019 ACES rig: SSAO on, volumetric length 24, FogVolume density `[ASSUMPTION] 0.045`, key energy `[ASSUMPTION] 0.18`. Godot 4.7 aliases `light_size` and `light_angular_distance`, so the calibrated angular distance `≥ 1.5` is written last. Torch and other point lights keep shadows off.
- `Player` emits the carried light position every physics tick so light hunters track a walking player. Navigation radii stay 8 m / 2 m; hunter detection ranges stay on [monster perception](../monster-perception/design.md).

## History
- 2026-12-24: implementation notes written against the MVP code.
- 2026-12-24: synced symmetric `CaveGraph.adjacency` and in-tree monster spawn ordering to the QA fix pass; fixed-seed `20261224` layout unchanged.
- 2026-12-24: synced the mouse-look capture-state gate (`_mouse_captured`) and the user-confirmed torch energies (4.4 lit / 1.04 dimmed) to commit 9f1e911.
- 2026-12-24: cached `CaveGraph` nav nodes for `get_path()` and kept the cave trimesh for the player, camera, and perception rays (D-012).
- 2026-12-24: added per-physics-tick reconciliation (`_reconcile_mouse_mode`), the live-CAPTURED look gate, and ESC release while dead; synced `scenes/dungeon.tscn` `TorchLight` to the confirmed `light_energy = 4.4`.
- 2026-12-24: player body yaw now follows camera look yaw so the character faces the view direction.
- 2026-12-24: grounded monster spawns and restored player/pack/floor collision without trimesh sliding (D-013).
- 2026-12-24: carried light position is emitted every physics tick so perception tracks a walking player.
- 2026-12-24: widened corridors to 4.0 m, raised the ceiling to 5.0 m, grew chambers, and vaulted / irregularised the rock shell (D-014).
- 2026-12-24: M1 camera pull-in/fade, HUD plus world tells, and stronger chalice/exit glows (D-016).
- 2026-12-25: cave WorldEnvironment, key light, and FogVolume come from `SceneLighting` / `VisualSettings` (D-019).
- 2026-12-25: split rock meshes, occlusion hiding, noise displacement, cheap hulls, and staggered packed AI (D-020, D-021, D-022).
- 2026-12-25: dungeon `player.glb` mesh swapped to BlendSwap #21680 via `assets/source/blendswap/build_player_glb.py`.
- 2026-12-25: player clips rebaked onto `AnimationLibrary_Godot_Standard` rig; sprint uses `jog`, lit idle uses `idle_torch`.
