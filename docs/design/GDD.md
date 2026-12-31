# Grimm Delve — Game Design Document

**Version:** 0.13 · **Updated:** 2026-12-31 · [Features](#feature-index) · [Decisions](#decisions) · [Change log](#change-log)

## Summary
A dark fantasy medieval Grimm dungeon crawler in 3D over-the-shoulder third person, built in Godot 4.7 (Forward Plus). The player takes a quest from a lit tavern hub, descends into a dense dark cave or castle carrying a light — the dark is impassable without one — and fights or sneaks past packed enemies using light and sound discipline. Taking the objective erupts the escape surge; dead adventurers' remains supply gear, and extraction feeds meta progression back at the hub. Runs generate from named per-system RNG streams (layout, waves, loot) so encounters are reproducible, and enemy density is the primary constraint every system budgets against.

| | |
|---|---|
| Genre and camera | Dark fantasy medieval Grimm dungeon exploration; 3D over-the-shoulder third person |
| Audience | [ASSUMPTION] core players comfortable with tension, darkness and dense combat |
| Platforms and input | PC, keyboard/mouse and controller. Minimum hardware: Steam Deck, 1280×800 at 60 FPS. |
| Session | One hub → quest → dungeon → escape → extraction run; [ASSUMPTION] target run duration unconfirmed |
| Engine | Godot 4.7, Forward Plus renderer; see [visual direction](visual-direction.md) and [performance budget](performance-budget.md) |
| Scope | [ASSUMPTION] small indie release; prototype scope not yet fixed |
| References | Ragnarok Online (classic 3D JRPG, anime chibi-lite characters and monsters) is the style reference for characters, enemies and equipment; a style reference for models, not a copy target. See [model and character aesthetic](visual-direction.md#model-and-character-aesthetic) |

## Pillars
1. **Density is the identity.** Dungeons are packed with enemies; encounters are built around crowds and waves, not isolated duels. Enemy density is the primary constraint: every other system's budget defers to it.
2. **Light is a lifeline and a beacon.** A carried light is required to move through the dark, and the same light lets monsters see you; dimming or shielding it is a real tactical choice.
3. **Sound is a weapon and a tell.** Noise pulls packs toward you; discipline lets you bypass them or set up ambushes.
4. **Every delve is a task with an exit.** A quest sends you in for a person, an item, or a monster; taking the objective turns the crawl into a desperate escape.
5. **The dungeon equips you.** Dead adventurers' remains are the source of items across six slots (head, torso, left hand, right hand, legs, shoes), so each run's loadout is scavenged, not pre-built.

## Core loop
```
Hub (accept task) → dark 3D dungeon with light equipped
  → dense rooms: pre-placed groups + minor periodic waves (avoid or ambush by light/sound)
  → loot adventurer remains into six equipment slots → retrieve objective
  → escape surge → fight or sneak to extraction → bank rewards + meta progression → Hub
```
- **Seconds:** read silhouettes in the dark, modulate the carried light, control noise, strike or evade in melee ([combat](features/combat/design.md), [monster-perception](features/monster-perception/design.md)).
- **Minutes:** clear or bypass pre-placed groups, survive minor waves, scavenge remains and swap gear, reach the objective and trigger the escape surge ([dungeon-crawl](features/dungeon-crawl/design.md), [wave-director](features/wave-director/design.md), [adventurer-remains](features/adventurer-remains/design.md), [equipment](features/equipment/design.md)).
- **Session and between sessions:** quest → delve → escape → extraction → hub and meta progression ([quest-loop](features/quest-loop/design.md)). Co-op is a later direction only (feature index); no mechanics are specified this round.

## Difficulty
A run takes a seed, a dungeon type (`cave` or `castle`; each has its own scene, with no selection menu yet) and a difficulty from `0.0` to `1.0` (clamped). Values interpolate linearly, counts round to integers, and they live in the dungeon type resource (`resources/dungeon/cave.tres`, `castle.tres`).

| Parameter | 0.0 | 0.5 | 1.0 |
|---|---|---|---|
| Rooms: cave / castle | 15 / 18 | 23 / 23 | 30 / 30 |
| Footprint side: cave / castle | 100 / 150 m | 140 / 210 m | 180 / 270 m |
| Levels (8 m apart); a castle above 0.0 has at least 2 | 1 | 3 | 4 |
| Entrance → objective at 5 m/s: cave / castle | 30 / 42 s (150 / 210 m) | 45 / 63 s (225 / 315 m) | 60 / 84 s (300 / 420 m) |
| Overwhelm time | 60 s | 90 s | 120 s |
| Pre-placed groups (3–6 enemies), by room floor area: cave / castle | ≈12 / 37 | ≈18 / 46 | ≈23 / 58 |
| Minor wave size | 2 | 3 | 4 |
| Escape burst | 15 | 25 | 35 |
| Awake caps, exploring / escaping | 40 / 80 | 40 / 80 | 40 / 80 |

Layouts are a room graph with loop routes and some dead ends; the entrance room is also the extraction room.

## Feature index
| Feature | Status | Scope | Summary | Docs |
|---|---|---|---|---|
| Quest loop | designed | MVP | Tavern board selects a task; completion is irreversible; quitting mid-run counts as abandonment | [design](features/quest-loop/design.md) |
| Dungeon crawl | designed | MVP | Seeded dark cave or castle with carried light; torch-optional extraction; light loss impairs sight without ending the run (D-001) | [design](features/dungeon-crawl/design.md) |
| Wave director | designed | MVP | Pre-placed groups, minor periodic waves, and the sheddable-but-escalating post-objective escape surge (D-002) | [design](features/wave-director/design.md) |
| Monster perception | designed | MVP | Archetype senses — spider hunts sound, dog both, goblin sight of a lit player — three-state model with intransitive counter-play (D-004) | [design](features/monster-perception/design.md) |
| Combat | designed | MVP | Melee plus stealth around light and sound discipline; stealth strikes; transitive sound-cost balance | [design](features/combat/design.md) |
| Equipment | designed | MVP | Six slots; torch in the left hand; two-hand weapons stow the light at a real tactical cost (D-003) | [design](features/equipment/design.md) |
| Adventurer remains | designed | MVP | Dead adventurers' bodies yield gear at a time/noise cost; a risk-reward beat during the escape | [design](features/adventurer-remains/design.md) |
| Co-op | idea | later | 2–4 player cooperative runs; future-direction note only (host-authority sketch); no mechanics specified this round | — |

## Milestones
1. **M1, greybox core loop:** quest-loop, dungeon-crawl, combat, monster-perception, equipment · done when: a player selects a tavern board task, leaves through the door, moves through a dark 3D room with a light source, avoids or fights a packed enemy group, retrieves the objective, triggers the escape surge, and extracts back to the tavern with the torch optional.
2. **M2, density and scavenging:** wave-director, adventurer-remains · done when: pre-placed groups, minor periodic waves, and the post-objective surge are each distinct and readable, and items from remains equip into the six slots mid-run.
3. **M3, full quest and meta loop:** quest-loop · done when: help, retrieve, and purge tasks all play end to end and extraction meaningfully changes hub state.

## Decisions
| ID | Date | Decision | Alternatives considered | Why | Affects |
|---|---|---|---|---|---|
| D-001 | 2026-12-26 | Light loss impairs sight: when the player's light goes out, visibility drops and darkness impairs sight; runs are light-based, so there is no run-ending penalty and no hard movement clamp | Run ends as failure on light loss; hard clamp of movement to a short dark-step radius | User confirmed: darkness tension comes from impaired readability, not from ending or gating the run; resolves the legacy design-vs-implementation conflict | [dungeon-crawl](features/dungeon-crawl/design.md), [monster-perception](features/monster-perception/design.md) |
| D-002 | 2026-12-26 | Escape surge is sheddable but escalating: the early surge is outplayable via light/sound discipline, and pressure ramps the longer the player delays extraction | Near-inevitable surge on hesitation; fully sheddable surge with no ramp | User confirmed: keeps the escape outplayable while making hesitation costly; resolves the legacy surge-vs-sheddable contradiction | [wave-director](features/wave-director/design.md), [combat](features/combat/design.md) |
| D-003 | 2026-12-26 | Light slot is the left hand: the torch occupies left_hand; swapping to a two-hand weapon drops or stows the light, a real tactical cost | Dedicated light attachment outside the six slots; one-handed-weapons-only restriction | User confirmed: makes light handling a slot-level tactical decision; resolves the legacy unresolved light-slot question | [equipment](features/equipment/design.md), [combat](features/combat/design.md) |
| D-004 | 2026-12-26 | Sense dominance is a balanced trade-off: dual-sense monsters require countering both quiet movement and dim light simultaneously; no archetype is strictly dominant and each has distinct counter-play (intransitive balance) | Dual-sense strictly dominant; one global stealth stat; one sense for all monsters | User confirmed: preserves distinct counter-play per archetype (quiet vs. dim light vs. both); resolves the legacy dual-sense dominance question | [monster-perception](features/monster-perception/design.md), [combat](features/combat/design.md) |
| D-005 | 2026-12-27 | Density is identical on all platforms: the active cap counts awake enemies, and performance is recovered through fidelity before the shared cap is lowered (no lower than 64 without the user) | Per-platform enemy caps; lowering the shared cap before reducing fidelity | User approved: density is the identity and must not differ by platform | [wave-director](features/wave-director/design.md), [performance budget](performance-budget.md) |
| D-006 | 2026-12-27 | The lights-out silhouette aid (R_edge cue) is a readability cue, not emission | Treat the cue as light emission | User approved: the cue adds readability without affecting detection or revealing beyond R_edge | [dungeon-crawl](features/dungeon-crawl/design.md), [monster-perception](features/monster-perception/design.md) |
| D-007 | 2026-12-27 | Tonemapper is ACES with fixed exposure (restores legacy D-019); torch shadows are off on Steam Deck and on for desktop | Keep AgX/Filmic; one torch-shadow setting for all platforms | User approved: restores the legacy ACES look while keeping the Steam Deck within its budget | [visual direction](visual-direction.md), [performance budget](performance-budget.md) |
| D-008 | 2026-12-27 | Difficulty is a 0.0–1.0 value that scales size, travel time, population and overwhelm time linearly; awake caps do not scale | Discrete presets; scaling the caps | User approved: one curve per run, density cap stays identical (D-005) | [wave-director](features/wave-director/design.md), [dungeon-crawl](features/dungeon-crawl/design.md) |
| D-009 | 2026-12-27 | Caves are a seeded room graph with loops and dead ends; Terrain3D shapes floor and walls, a generated vaulted rock mesh is the roof; the entrance room is the extraction room and no enemy ever spawns in it (construction superseded by D-010) | Modular room kits; Terrain3D holes as walls; separate extraction room | User required Terrain3D rooms, chose the vaulted mesh roof and the entrance exclusion | [dungeon-crawl](features/dungeon-crawl/design.md), [wave-director](features/wave-director/design.md) |
| D-010 | 2026-12-29 | The cave is generated meshes only (no Terrain3D): irregular chambers, winding corridors, 1–4 stacked levels 8 m apart joined by ramps of at most 30°, and open ledges the player may drop from with no damage; enemies use ramps only | Keep the single-level Terrain3D cave | User approved after trying the multi-level greybox | [dungeon-crawl](features/dungeon-crawl/design.md), [visual direction](visual-direction.md), [wave-director](features/wave-director/design.md) |
| D-011 | 2026-12-29 | Placed lights (environment or player) do not change `R_visible`, except that enemies lit by them beyond torch range are visible. They can expose the player to enemies. Only the player's own light radius blocks spawns, so enemies may appear under placed lights (visibility exception widened by D-013) | Placed lights extend `R_visible`; placed lights block spawns | User decision | [dungeon-crawl](features/dungeon-crawl/design.md), [wave-director](features/wave-director/design.md), [monster-perception](features/monster-perception/design.md), [visual direction](visual-direction.md) |
| D-012 | 2026-12-29 | Sight detects the player, not the light, and needs the player visible in light and inside the enemy's view (angle, range, line of sight). Out of view: no reaction. Visible but not close: investigating (walks); visible and close: direct pursuit. Barely visible: investigating, direct pursuit if too close. Unlit, directly in front within arm's reach: noticed. Applies to the goblin and the dog's light channel; the spider stays sound only (D-004). Sound, damage, stealth strike, escape surge and R_edge (D-006, never counts as being lit) are unchanged. Values are `[ASSUMPTION]` in the feature note | Light emission itself as the stimulus, detected whatever the enemy faces | User decision | [monster-perception](features/monster-perception/design.md), [combat](features/combat/design.md), [equipment](features/equipment/design.md), [visual direction](visual-direction.md) |
| D-013 | 2026-12-29 | Anything a placed light touches is visible beyond torch range: walls, floors, fog, enemies and objects. The torch's `R_visible` formula is unchanged. The objective glow and extraction beacon count as placed lights: they reveal and can expose the player | Only lit enemies visible beyond torch range; glow and beacon as emissive cues only | User decision | [dungeon-crawl](features/dungeon-crawl/design.md), [monster-perception](features/monster-perception/design.md), [visual direction](visual-direction.md) |
| D-014 | 2026-12-29 | An investigating (curious) enemy can still be stealth struck; only direct pursuit removes the bonus | Any raised alert removes the bonus | User decision | [combat](features/combat/design.md) |
| D-015 | 2026-12-29 | Placed lights never reveal through solid rock, using baked or otherwise static occlusion on every tier; verified by a rendering check | Limit light position and radius; accept bleed-through | User decision | [visual direction](visual-direction.md) |
| D-016 | 2026-12-29 | All spawns are off-screen, including escape follow-ups; off-screen spawns under placed lights are allowed | Allow spawns in view during the escape | User decision | [wave-director](features/wave-director/design.md) |
| D-017 | 2026-12-29 | VAT stays a fallback: keep the skinned far variant; use VAT only if far animation exceeds `[ASSUMPTION] 2.0 ms` on Steam Deck | Adopt VAT now | User decision; bench on a PS5 APU, not a Deck ([evidence](performance-budget.md#enemies)) | [performance budget](performance-budget.md), [visual direction](visual-direction.md) |
| D-018 | 2026-12-29 | Lit, on-screen enemies, including beyond 20 m, keep animating at a low `[ASSUMPTION]` update rate; only unlit or unseen ones freeze. This includes lit, on-screen dormant enemies: animation only, they stay unsimulated. Needs a cost test | Freeze all rigs beyond 20 m | User decision | [performance budget](performance-budget.md#animation-lod) |
| D-019 | 2026-12-29 | Enemy groups use soft separation, limited alert calls and token/slot flanking, with no knowledge beyond own senses or an ally's call. Calls cross species: every non-spider answers any non-spider call; spiders neither call nor respond. Values are `[ASSUMPTION]` in the feature notes | No group behaviour; same-species calls only | User accepted the proposals and chose cross-species calls | [combat](features/combat/design.md), [monster-perception](features/monster-perception/design.md), [wave-director](features/wave-director/design.md), [performance budget](performance-budget.md#group-behaviour) |
| D-020 | 2026-12-29 | A `[ASSUMPTION] 90°` escape gap stays open while exploring and early in the escape, then closes to full encirclement as the escape drags on | Gap always open; full encirclement from the start | User decision | [combat](features/combat/design.md), [wave-director](features/wave-director/design.md) |
| D-021 | 2026-12-29 | Off-camera attacks are allowed with warning: audio cue and `[ASSUMPTION] 50%` longer wind-up | No off-camera attacks | User decision | [combat](features/combat/design.md) |
| D-022 | 2026-12-29 | Chase speeds: goblin `[ASSUMPTION] 6`, spider `[ASSUMPTION] 7`, dog `[ASSUMPTION] 8 m/s`, below player sprint. The code still uses `[ASSUMPTION] 10 m/s` | Keep one speed equal to sprint | User decision | [combat](features/combat/design.md), [deferred](deferred.md) |
| D-023 | 2026-12-29 | Enemies block the player; dodge passes through them | No player–enemy blocking | User decision | [combat](features/combat/design.md) |
| D-024 | 2026-12-29 | A successful stealth strike kills in one hit, including on investigating enemies (D-014); replaces double damage plus stagger (**superseded by D-027**) | Keep double damage plus stagger | User decision | [combat](features/combat/design.md) |
| D-025 | 2026-12-29 | A stealth swing hitting several eligible enemies kills all only on a heavy attack; on a light attack only the primary target dies and the others take normal damage `[ASSUMPTION]` (**superseded by D-027**) | All die on any attack; only the primary target ever dies | User decision | [combat](features/combat/design.md) |
| D-026 | 2026-12-29 | Heavy attacks and parries stagger enemies | Any player hit staggers; no stagger | User decision | [combat](features/combat/design.md) |
| D-027 | 2026-12-29 | Every stealth strike is a critical hit: `[ASSUMPTION] 3×` the attack's normal damage (light `[ASSUMPTION] 22 → 66`, heavy `[ASSUMPTION] 36 → 108`, standard health `[ASSUMPTION] 66`) and a `[ASSUMPTION] 1 s` stagger, on every eligible enemy the swing hits. No instant kill; supersedes D-024 and D-025 | One-hit kill; heavy-only multi-target kill | User decision: a light stealth critical still killing standard enemies is wanted | [combat](features/combat/design.md) |
| D-028 | 2026-12-29 | When multiple values clash, the highest is used; durations do not add (a heavy stealth critical staggers `[ASSUMPTION] 1.5 s`) | Adding durations | User decision | [combat](features/combat/design.md) |
| D-029 | 2026-12-30 | A greybox castle is a second dungeon type beside the cave, on the same room graph and rules. In both, flat corridors are about half as long and rooms vary from 5 to 9 m in radius; more rooms keep the walk time, and enemy groups scale with floor area (supersedes the free-off-grid cave sizes of D-010 only where they differ) | Keep the cave only; keep the fixed room grid | User request | [dungeon-crawl](features/dungeon-crawl/design.md), [wave-director](features/wave-director/design.md) |
| D-030 | 2026-12-30 | Castle rooms are about 50% wider (radius 7.5–13.5 m) with the same room count, so the castle walk is 42–84 s; the cave is unchanged (supersedes D-029 for the castle's room size and walk time) | Keep 5–9 m; fewer rooms to hold the walk time | User playtest: rooms should be wider | [dungeon-crawl](features/dungeon-crawl/design.md) |
| D-031 | 2026-12-31 | "Same enemies per floor area" means per room floor; corridor floor is not counted | Count room and corridor floor | User decision ([what it changes](deferred.md#enemy-density)) | [wave-director](features/wave-director/design.md) |
| D-032 | 2026-12-31 | Jumping the castle balcony rail is accepted as a shortcut | Block the jump | User decision | [dungeon-crawl](features/dungeon-crawl/design.md) |

## Open questions
- **Deferred work:** items already noticed, to revisit or add later, are listed in [deferred](deferred.md).
- **Assumptions to confirm:** every `[ASSUMPTION]` below is an unvalidated starting number; each value's home is the linked feature note's Formulas / Tuning Knobs section.
  - [ASSUMPTION] Audience, platform/input, scope and target run duration (Summary table).
  - [ASSUMPTION] dungeon-crawl: edge silhouette band, corridor width/ceiling, room footprint, run footprint, stealth-route share, camera distances.
  - [ASSUMPTION] monster-perception: view angle, front cone, view ranges, engage / too-close / arm's-reach distances, barely-visible band and solid-cover blocking of placed lights, curious-sighting and sight-pursuit persistence rules, wall attenuation, dual-sense effective range, search time, pursuit grace, stimulus debounce, competing-stimulus priority, call wind-up/cooldown/radius, D-002 pursuit-ramp rate.
  - [ASSUMPTION] wave-director: group counts and sizes, minor-wave cadence and escalation, active caps, escape burst/follow-up/telegraph, spawn distances, travel-time and stationary-survival targets, hold-and-retry delay.
  - [ASSUMPTION] combat: health, stamina pool/regeneration/costs, damage and TTK targets, reach/arc, windups, dodge, block/parry values, heavy-attack damage, stealth critical multiplier and stagger durations, per-action sound radii, cleave cap, separation spacing, attack tokens, slot ring, escape-gap timing, chase speeds.
  - [ASSUMPTION] equipment: stat modifier ranges, noise modifiers, light emission radii per state, fuel/burn, carry capacity, swap time.
  - [ASSUMPTION] quest-loop: active task count, offers per visit, loot-loss share on death, meta-reward form and task multipliers.
  - [ASSUMPTION] adventurer-remains: bodies per dungeon, search duration and noise, items per body, rarity weights, light-source share, empty-search chance.
  - [ASSUMPTION] Unresolved mechanics questions kept in feature notes: block-vs-parry model, dedicated quiet/crouch state, camera lock behavior, loss-on-death gear policy, meta-progression form.
- **Enemy damage and attack timing** are undefined (damage, wind-up, recovery, cooldown per archetype).
- **Placed lights and sight (D-011, D-012):**
  - How does the player place a light, and does a dropped torch stay lit?
  - May distance fade switch off a far placed light? Part of the D-015 rendering follow-up ([light-state visual contract](visual-direction.md#light-state-visual-contract)).
  - Far-enemy shadows ([performance budget](performance-budget.md#animation-lod)).
- **Risks:**
  - "Packed with enemies" versus melee/stealth survivability — greybox a dense room to check that dimming light and sound discipline create a real bypass without making combat trivial.
  - Darkness versus readability — test that the light requirement creates tension while navigation and threat silhouettes stay legible.
  - Escape-wave frustration — check that failure is frequent enough to be meaningful but recovery is fast enough to invite another run; the D-002 ramp is the tuning lever.
  - Late encirclement (D-020) plus body blocking (D-023) can trap the player; dodge is the only way out.
  - No dog model or scene exists, so dog behaviour cannot be built or tested.

## Change log
**0.13 (2026-12-31):** castle footprint, room minimum and walk distances added to the difficulty table; enemy density defined per room floor; D-031 logged; castles above difficulty 0 have at least two levels; D-032 logged.

**0.12 (2026-12-30):** greybox castle dungeon type added; corridors shortened and room sizes varied; castle rooms widened; room and group counts updated; D-029 and D-030 logged.

**0.11 (2026-12-29):** enemy separation, alerting and flanking designed; open question closed; D-019–D-028 logged; D-027 supersedes D-024 and D-025.

**0.10 (2026-12-29):** enemy separation, alerting and flanking noted as open questions.

**0.9 (2026-12-29):** VAT kept as fallback; lit on-screen far enemies keep animating; D-017 and D-018 logged.

**0.8 (2026-12-29):** no placed-light reveal through rock, and all spawns off-screen; D-015 and D-016 logged.

**0.7 (2026-12-29):** anything placed lights touch is visible; glow and beacon are placed lights; investigating enemies can be stealth struck; D-013 and D-014 logged.

**0.6 (2026-12-29):** placed-light visibility and player-based enemy sight decided; D-011 and D-012 logged.

**0.5 (2026-12-29):** multi-level mesh cave built; D-010 logged and supersedes the construction part of D-009.

**0.4 (2026-12-28):** reference game confirmed: Ragnarok Online is the style reference for characters, enemies and equipment ([model and character aesthetic](visual-direction.md#model-and-character-aesthetic)); reference-game assumption removed.

**0.3 (2026-12-27):** difficulty curve added; procedural cave generator implemented (loops plus dead ends, extraction at the entrance, entrance spawn exclusion); D-008 and D-009 logged.

**0.2 (2026-12-27):** Steam Deck 1280×800 at 60 FPS set as minimum hardware; performance budget linked; active-cap, dormancy, escape-burst and perception-timing rules added; D-005–D-007 logged.

**0.1 (2026-12-26):** first draft in `docs/design/`; seven features designed, co-op indexed as `idea`; D-001–D-004 logged.