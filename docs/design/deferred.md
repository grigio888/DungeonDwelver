# Deferred and revisit later

**Version:** 0.4 · **Updated:** 2026-12-31 · [GDD](GDD.md) · [Gameplay](#gameplay-and-scope) · [Player model](#player-model-and-animation) · [Testing](#testing-and-performance) · [Cave](#cave-construction-and-look)

Things already noticed that are to be revisited or added later. Nothing here is a new decision. Remove a row once it is done or decided, and record decisions in the [GDD](GDD.md#decisions).

## Gameplay and scope

| What | Why deferred | Revisit when | Affects |
|---|---|---|---|
| Fall damage and player health. Ledges between levels are open and safe until then | User decided: no damage yet; needs a health/combat system | A health/combat system is built | [combat](features/combat/design.md), [dungeon-crawl](features/dungeon-crawl/design.md) |
| Enemies dropping off ledges to chase | User chose ramps only for now | Enemy AI is built, or the stacked floors have been played | [monster-perception](features/monster-perception/design.md), [wave-director](features/wave-director/design.md), [dungeon-crawl](features/dungeon-crawl/design.md) |
| Wave director runtime | Out of scope so far | M2 ([milestones](GDD.md#milestones)) | [wave-director](features/wave-director/design.md) |
| Enemy AI | Out of scope so far | M1 ([milestones](GDD.md#milestones)) | [monster-perception](features/monster-perception/design.md), [combat](features/combat/design.md) |
| Rescue escort | Out of scope so far | Work starts on the "help someone" task (M3) | [quest-loop](features/quest-loop/design.md) |
| Quest board | Out of scope so far | M1 ([milestones](GDD.md#milestones)) | [quest-loop](features/quest-loop/design.md) |
| Loot tables | Out of scope so far | M2, with adventurer remains | [adventurer-remains](features/adventurer-remains/design.md), [equipment](features/equipment/design.md) |
| Final art | Out of scope so far | Not set | [visual direction](visual-direction.md), [performance budget: asset budgets](performance-budget.md#asset-budgets) |

## Player model and animation
Animation advice has been given but **not applied**.

| What | Why deferred | Revisit when | Affects |
|---|---|---|---|
| `player.glb` mesh is broken: half a mesh, 90° off the skeleton, bad weights, no UV0. Observed in a wireframe plot, not in the engine | Not fixed yet | Before the model is used in a scene or animation work starts | [player.glb](../../assets/models/player.glb), [performance budget: character gates](performance-budget.md#character-glb-gates) |
| Missing clips: heavy attack, block, parry, guard break, strafe, backpedal | Advisory only | Player combat is implemented | [player.glb](../../assets/models/player.glb), [combat](features/combat/design.md) |
| Clip loop flags | Advisory only | An `AnimationTree` is set up for the player | [player.glb](../../assets/models/player.glb) import settings |
| Combat timings are undefined (windups, dodge, block/parry windows) | Still `[ASSUMPTION]` with no values | Before the combat clips are authored | [combat](features/combat/design.md) |
| Licence of `player.glb` is unverified: possibly CC-BY (BlendSwap #21680, named in [legacy docs](../legacy/features/dungeon-crawl/implementation.md)) | Not checked | Before any build or asset is shared | [player.glb](../../assets/models/player.glb), credits |

## Testing and performance

| What | Why deferred | Revisit when | Affects |
|---|---|---|---|
| Steam Deck performance never measured (desktop only) | Deck run still pending | Deck hardware is available; no later than the [D1 gate](performance-budget.md#d1-gate), before M2 tuning | [performance budget](performance-budget.md), [visual direction](visual-direction.md) |
| 80-enemy peak untested | Not run yet | The D1 gate, once enemy AI, combat and effects run together | [performance budget](performance-budget.md), [wave-director](features/wave-director/design.md) |
| Release export untested | Not run yet | Before the D1 gate, which measures a release export | [performance budget: verification](performance-budget.md#verification) |
| No human playtest. Check enemy chase speeds against the overwhelm times; docs say `[ASSUMPTION] 6 / 7 / 8 m/s` (D-022) but the code still uses `[ASSUMPTION] 10 m/s` | Not run yet | A playable chase exists | [movement config](../../resources/movement_config.tres), [GDD difficulty](GDD.md#difficulty), [wave-director](features/wave-director/design.md) |
| Walk times run slightly short of targets: 29 / 45 / 57 s against 30 / 45 / 60 s on tested seeds | Within the 10% rule | Playtest | [GDD difficulty](GDD.md#difficulty), [dungeon-crawl](features/dungeon-crawl/design.md) |

## Cave construction and look

| What | Why deferred | Revisit when | Affects |
|---|---|---|---|
| Debug controls still active in the cave: noclip (C), flight (Q/E) and mid-air jump | The cave still uses the debug player | Before a playtest or a shared build | [debug_player.gd](../../scripts/debug_player.gd), [cave_level.tscn](../../scenes/cave_level.tscn) |
| Cave load blocks the main thread for about 2–8 s on desktop, mostly rock placement | No load-time budget or loading screen yet | A hub-to-dungeon transition is built, or before the Deck run | [cave_rocks.gd](../../scripts/dungeon/cave_rocks.gd), [multi_cave.gd](../../scripts/dungeon/multi_cave.gd) |
| Torch range is 9 m and far walls are barely visible | Left as set | Playtest or the next cave look pass | [cave_level.tscn](../../scenes/cave_level.tscn), [light-state visual contract](visual-direction.md#light-state-visual-contract), [equipment](features/equipment/design.md) |
| Baked rock normal/ORM atlas is unused | Not wired up | Next rock material pass | [normal](../../assets/models/cave_rocks_normal.png), [ORM](../../assets/models/cave_rocks_orm.png), [cave_rock.gdshader](../../assets/materials/cave_rock.gdshader) |
| Five rock pieces may look repetitive | Not judged by a playtester | Playtest or visual review of the reworked cave | [cave_rocks.glb](../../assets/models/cave_rocks.glb), [build_rocks.py](../../art-source/cave_rocks/build_rocks.py) |
| No occlusion culling; hundreds of draw calls in open views | Within budget on desktop; Deck unmeasured | The Deck run | [performance budget](performance-budget.md), [multi_builder.gd](../../scripts/dungeon/multi_builder.gd) |
| Roof rocks hang up to 0.43 m against a 0.4 m target | Seated on sample vertices only | Next cave look pass | [cave_rocks.gd](../../scripts/dungeon/cave_rocks.gd) |
| Unlit rock faces render pure black and can read as holes | Follows from torch-only light | Next cave look pass | [cave_rock.gdshader](../../assets/materials/cave_rock.gdshader), [light-state visual contract](visual-direction.md#light-state-visual-contract) |
| Ledge openings are plain hexagons and hard to see from the floor | Rim dressing not built; [floor-edge readability](features/dungeon-crawl/design.md) is a requirement | Playtest or next cave look pass | [multi_builder.gd](../../scripts/dungeon/multi_builder.gd) |
| Old single-level dungeon scripts and tests are unused | Kept until the user says to delete | The user confirms | [dungeon_builder.gd](../../scripts/dungeon/dungeon_builder.gd) |

### Known cave smoke failures

Recorded 2026-12-30, status: **deferred**. The cave smoke run passes 148 of 150; these two are the failures.

| What | Why deferred | Revisit when | Affects |
|---|---|---|---|
| 2026-12-30, deferred. Difficulty 0.5, seed 2: the player gets stuck on the walk back, where the navmesh path runs close to a bulging wall | A tighter navmesh setting fixed this map but broke the navmesh on whole maps, so it was reverted. Possible direction (untested): keep walls further from the navmesh path | Not set | [cave_level_smoke.gd](../../tests/cave_level_smoke.gd), [cave_walls.gd](../../scripts/dungeon/cave_walls.gd) |
| 2026-12-30, deferred. Difficulty 0.5, seed 18: one ray in 30,000 passes exactly along an edge inside a single wall mesh | Physics precision; snapping cannot fix it. Possible direction (untested): one merged collision mesh | Not set | [cave_level_smoke.gd](../../tests/cave_level_smoke.gd), [cave_walls.gd](../../scripts/dungeon/cave_walls.gd) |

**Accepted, no action (2026-12-30):** cave load time is up 17% at the median against the committed baseline (2.73 s → 3.20 s; mean 2.92 → 3.05 s), measured on a busy machine. The user accepted it; the loading screen covers it.

### Cave stuck spots

Recorded 2026-12-31, status: **deferred** to a separate later task. Room-tour testing (every room, plus the objective and back, with real key input) found stalls on the maps below. Layouts differ between the two versions and current maps have more rooms, so the same seed is not the same map.

| Version | Maps with stalls | Failing maps (difficulty, seed) |
|---|---|---|
| Current | 6 of 49 | 0.5, 2; 0.25, 301; 0.25, 307; 0.75, 401; 1.0, 501; 1.0, 502 |
| HEAD (committed) | 4 of 64 | 0.5, 18; 0.5, 33; 1.0, 505; 1.0, 507 |

- Difficulty 0.75, seed 401 also fails the walk back in [cave_level_smoke.gd](../../tests/cave_level_smoke.gd).
- Jumping frees the player at the one spot checked (difficulty 1.0, seed 501), where the player wedges between two wall facets.

### Cave look not verified visually

Recorded 2026-12-31: the user chose to skip the before/after cave screenshots. The environment and light count are unchanged, but wall, rock and ledge-rim geometry code changed, so the cave look is **unverified** visually.

### Enemy density

Recorded 2026-12-31: the user chose **per room floor** as the meaning of "same enemies per floor area". Cave density per room floor is within 2% of HEAD. Counting corridor floor too it is about 20% higher, and a difficulty 0.5 map has 82.8 group members instead of 58.7 (+41%) for the same walk time.

### Castle enemy values

Recorded 2026-12-31: the castle's enemy values in [castle.tres](../../resources/dungeon/castle.tres) are placeholders equal to the cave's. Group count follows room floor area, so the castle has more groups. Revisit when the castle is played with real enemies.

### Known castle seal failures

Recorded 2026-12-31, status: **accepted, no action**. In each, one test ray passes within 0.03 mm of an edge shared by two triangles; there is no real gap.

| What | Failing maps (difficulty, seed) | Affects |
|---|---|---|
| 4 build/seal checks (30 seeds at each of 5 difficulties): one back face each. 758 checks pass | 0.75, 8; 0.75, 13; 1.0, 10; 1.0, 19 | [multi_build_test.gd](../../tests/multi_build_test.gd), [castle_builder.gd](../../scripts/dungeon/castle/castle_builder.gd) |
| 1 castle smoke map: one ray in 30,000 sees a surface from behind | 1.0, 12 | [cave_level_smoke.gd](../../tests/cave_level_smoke.gd), [castle_builder.gd](../../scripts/dungeon/castle/castle_builder.gd) |

Castle seeds 20 and 21 are also accepted single-ray failures (recorded 2026-12-31; difficulty and test not given here).
