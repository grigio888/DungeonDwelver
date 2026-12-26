> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Wave director: testing

**Updated:** 2026-12-24 · [Design](design.md) · [Implementation](implementation.md)

Run: `godot --headless --path . --script res://tests/test_systems_wave_director.gd`, `... --script res://tests/test_systems_integration.gd`, `... --script res://tests/test_escape_surge_smoke.gd` (exit 0 = pass).

## Acceptance criteria
- [x] Pre-placed state spawns 12 groups of >= 3 enemies once, never respawns them, and transitions to `minor_waves` on first tick (`tests/test_systems_wave_director.gd › test_preplaced_static_population`)
- [x] Minor waves spawn 2–4 enemies at least 15 m from the player, outside the lit radius and extraction zone, with cadence tightening from 75 s to a 30 s floor (`tests/test_systems_wave_director.gd › test_minor_waves_constraints`)
- [x] Objective completion emits `escape_started` once, cancels the minor timer, and after the 1.5 s telegraph releases a 25-enemy burst with escape directives plus 4–6 follow-ups every 10 s (`tests/test_systems_wave_director.gd › test_escape_surge_once_and_directives`)
- [x] Death or run completion cancels timers and prevents further spawns; `reset()` clears counters and the escape flag (`tests/test_systems_wave_director.gd › test_cancellation_and_reset`)
- [x] With no qualifying spawn point the wave is held, `wave_held` is emitted, and retry is scheduled (`tests/test_systems_wave_director.gd › test_hold_when_no_valid_spawn`)
- [x] Against the real `CaveGraph`, pre-placed monsters land on walkable floor and the escape burst spawns 25 (`tests/test_systems_integration.gd › test_wave_director_with_real_cave`)
- [x] Against the real `DungeonRoot`, chalice pickup triggers the escape phase and a 25-enemy burst whose monsters are in-tree before `setup()`, hold escape directives with real player-position targets, and run six physics frames with no engine errors (`tests/test_escape_surge_smoke.gd › escape-surge smoke check; 0 stderr errors in the 8-suite run 2026-12-24`)
- [ ] Objective-to-exit travel time (45–75 s) and stationary survival time (30–45 s) targets (`not proven: no timed playtest measurement`)

Covered in [monster perception](../monster-perception/testing.md): escape pursuit directive on newly spawned surge monsters, and shedding after stimulus loss.

## Playtest checks
1. Start `scenes/dungeon.tscn`, wait for a minor wave while standing still, and confirm spawns appear outside the torch radius rather than in view.
2. Take the chalice and escape to the entrance; note whether the 25-enemy surge plus follow-ups makes stopping fatal while moving stays viable.

## History
- 2026-12-24: criteria written against the MVP headless tests.
- 2026-12-24: added real-`DungeonRoot` escape-surge smoke criterion from the QA fix pass (in-tree spawns, directives, no engine errors).
