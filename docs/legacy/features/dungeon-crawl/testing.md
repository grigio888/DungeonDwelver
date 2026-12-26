> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Dungeon crawl: testing

**Updated:** 2026-12-25 · [Design](design.md) · [Implementation](implementation.md)

Run: `godot --headless --path . --script res://tests/test_cave_graph.gd`, `... --script res://tests/test_dungeon_flow.gd`, `... --script res://tests/test_surface_noise.gd`, `... --script res://tests/test_m1_loop.gd`, `... --script res://tests/test_systems_integration.gd`, `... --script res://tests/test_visual_rig.gd` (exit 0 = pass).

## Acceptance criteria
- [x] `CaveGraph.generate()` produces identical layouts across calls, and 40 seeds stay connected with reachable chalice and traversable corridor midpoints (`tests/test_cave_graph.gd › test_seed_determinism, test_seed_sweep`)
- [x] Every room is reachable from the entrance, has at least one corridor and walkable centre, and not every room pair is linked (`tests/test_cave_graph.gd › test_connectivity, test_every_room_has_exit, test_not_all_pairs_linked`)
- [x] The chalice room is a farthest room by hops and is not the entrance (`tests/test_cave_graph.gd › test_chalice_farthest`)
- [x] `is_walkable()`, `nearest_walkable()`, and monster spawn points agree with the cave SDF (`tests/test_cave_graph.gd › test_walkable_and_nearest`)
- [x] `CaveMeshBuilder.build()` yields one `ArrayMesh` surface with >300 collider faces in a `ConcavePolygonShape3D` (`tests/test_cave_graph.gd › test_mesh_and_collider`)
- [x] Main scene builds the graph, procedural mesh, trimesh collider, and places the player at the entrance with an 8 m lit radius (`tests/test_dungeon_flow.gd › test_scene_contract`)
- [x] Lit / dimmed / extinguished / relight states report 8 / 2 / 0 / 8 m and emit `light_state_changed` (`tests/test_dungeon_flow.gd › test_light_states`)
- [x] Camera pulls in when a rock wall blocks the arm, staying >= 1.3 m, and pulls below `CAMERA_MIN_DISTANCE` rather than sitting inside a nearer wall (`tests/test_dungeon_flow.gd › test_camera_pull_in`)
- [x] HUD reports health, stamina, light, and retrieve/escape objective, with health/stamina world tells and no map, compass, or sense pip (`tests/test_dungeon_flow.gd › test_hud_state`)
- [x] Chalice glow starts stronger than the old 0.6 placeholder, and the extraction beacon lights stronger than the old 2.5 placeholder after pickup (`tests/test_m1_loop.gd › test_accept_loads_cave`; `tests/test_dungeon_flow.gd › test_chalice_and_extraction`)
- [x] Click-to-capture latches the player-owned flag (headless mode stays VISIBLE), motion steers yaw/pitch only while captured, a captured left click takes the light-attack branch, ESC releases the flag and mode, an external CAPTURED→VISIBLE mode change reconciles the flag so the next click re-captures, and mouse look turns the body with the camera (`tests/test_dungeon_flow.gd › test_mouse_look`, 15 checks)
- [x] Spawn look, `set_look_yaw()`, and restored yaw keep `Player.rotation.y` equal to camera look yaw, with `$Visual` local yaw left at identity (`tests/test_dungeon_flow.gd › test_look_facing`)
- [x] Loaded monster GLB contains `idle`, `walk`, `attack`, and `hurt` clips and a walkable path step (`tests/test_systems_integration.gd › test_real_cave_and_models`)
- [x] Room adjacency is symmetric for every spanning-tree and loop corridor (including a 40-seed sweep), leaf rooms report neighbours, and the fixed-seed `20261224` layout stays identical across calls (`tests/test_cave_graph.gd › test_symmetric_adjacency`)
- [x] Repeated `get_path()` from the entrance to the chalice returns the same non-empty walkable hops (`tests/test_cave_graph.gd › test_cached_path`)
- [x] Cave build includes a player floor plane and a separate monster floor plane (`tests/test_cave_graph.gd › test_mesh_and_collider`)
- [x] Cave visual rock is split into more than one sector mesh, the current sector stays visible, at least one unseen sector is hidden, and a hidden monster keeps physics/AI (`tests/test_dungeon_flow.gd › test_scene_contract, test_occlusion_culling`)
- [x] Character convex hulls stay within the 8-point cheap cap (`tests/test_surface_noise.gd`; `tests/test_dungeon_flow.gd › test_monster_ground_and_collision`)
- [x] Generated corridors stay at least 3.1 m wide and walkable 1.2 m off centre, chambers keep radius >= 6.4 m, and the cave mesh ceiling reaches at least 5.4 m (`tests/test_cave_graph.gd › test_cave_scale`)
- [x] Every spawned monster stands on the cave floor, collides with the floor/player/pack, and blocks a walking player capsule (`tests/test_dungeon_flow.gd › test_monster_ground_and_collision`)
- [ ] Darkness step-out clamp to `DARK_STEP_RADIUS` from the last lit position (`not proven: no test moves the player while extinguished past 2.0 m`)
- [x] Cave uses ACES exposure 1.0 / white 1.0, HDR bloom threshold 1.15, SSAO on, volumetric density 0 / length 24, a visible FogVolume, a shadow-casting key, and torch point-light shadows off (`tests/test_visual_rig.gd › test_helpers, test_cave_profile`)
- [x] Visual toggles switch ACES to LINEAR, hide FogVolumes when fog is off, and keep key shadows on while zeroing soft-shadow knobs (`tests/test_visual_rig.gd › test_toggles_respect_authored_intent`)
- [ ] Visual legibility of lit/dimmed contrast and threat silhouettes in a real window (`not proven: headless tests only; needs a brightness playtest`)

Covered in [equipment](../equipment/testing.md): starter torch state cycling through the equipped `left_hand` slot; [wave director](../wave-director/testing.md): in-tree setup of escape-spawned monsters in the real dungeon scene; [monster perception](../monster-perception/testing.md): live light stimulus follows the walking player.

## Playtest checks
1. Start the project, accept retrieve, cycle `F` through lit → dimmed → extinguished → lit and verify corridor readability, detection tension, and no soft-lock while extinguished.
2. Back into a rock wall and an archway; confirm the camera pulls in and nearby rock fades without losing the over-the-shoulder view.
3. In a real window, click to capture the pointer and look around; press ESC and confirm the pointer releases; hand the OS a pointer release (e.g. alt-tab) and confirm the next click re-captures.
4. Real-window captures 2026-12-24: `screenshots/m1_hub.png`, `screenshots/m1_hud.png`, `screenshots/m1_corridor_camera.png`, `screenshots/m1_chalice_room.png`, `screenshots/m1_extract_result.png`.
5. Real-window ACES captures 2026-12-25: `screenshots/visual_cave_corridor.png`, `screenshots/visual_cave_chalice.png`.
6. Real-window packed-cave FPS capture 2026-12-25: `screenshots/dungeon_perf.png` (~83–91 FPS over 8 s, 54 monsters).

## History
- 2026-12-24: criteria written against the MVP headless tests.
- 2026-12-25: added cave ACES / bloom / SSAO / fog / key-shadow criteria (`tests/test_visual_rig.gd`).
- 2026-12-25: added split-mesh, occlusion, cheap-hull, and windowed FPS proof (D-020, D-021, D-022).
- 2026-12-24: added symmetric-adjacency regression criterion from the QA fix pass.
- 2026-12-24: extended `test_mouse_look` to 14 checks covering flag/mode state, external-release reconciliation, re-capture after ESC, and the captured-click attack branch; added a real-window mouse-look playtest check.
- 2026-12-24: added `test_cached_path` for repeated entrance-to-chalice hops after the nav-graph cache (D-012).
- 2026-12-24: added `test_look_facing` and a mouse-look body-yaw check so the character faces the camera look direction.
- 2026-12-24: added floor-plane and monster grounding/collision checks (D-013).
- 2026-12-24: added `test_cave_scale` for the 4.0 m corridors, grown chambers, and 5.0 m ceiling (D-014).
- 2026-12-24: added HUD, stronger-glow, and below-minimum camera pull-in checks; real-window M1 captures listed above.
