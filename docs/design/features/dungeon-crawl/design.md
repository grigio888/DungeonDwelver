# Dungeon crawl

**Status:** designed · **Updated:** 2026-12-29 · [GDD](../../GDD.md)

## Overview
The dark 3D cave dungeon every run takes place in: interconnected rock rooms and corridors seen from an over-the-shoulder third-person camera. A carried light is required to read the space, and the same light lets its packed enemy population see the player, so navigation, stealth, and crowd survival are one continuous decision. Serves the pillars *Light is a lifeline and a beacon* and *Density is the identity*.

## Player Fantasy
A fragile explorer threading vaulted darkness with a flame in hand: every meter of visibility is purchased, and every bright corridor is also a beacon. The player should feel tense but never helpless — darkness costs readability, not agency (D-001).

## Detailed Rules
1. The dungeon is fully 3D, viewed over-the-shoulder; movement, melee, and facing orient from that camera.
2. A light source must be equipped and active to enter and advance through unlit space. Which slot holds the light is owned by [equipment](../equipment/design.md) (left hand, D-003).
3. **Light loss (D-001):** when the player's light goes out — extinguished, stowed by a two-hand weapon swap, or lost — the run does not end and movement is not clamped. Visibility drops: the usable radius shrinks toward zero and layout, enemies, and remains become unreadable (except what placed lights touch, rule 4). The player can still move, at rising risk, toward known ground or the extraction zone.
4. The active light defines the usable visibility radius: emission radii per light state are owned by [equipment](../equipment/design.md); content outside the radius is unreadable except faint silhouette cues near the edge and whatever a placed light touches. **Placed lights (D-011)**, from the environment or the player, do not change `R_visible`, but anything they touch (walls, floors, fog, enemies, objects) is visible beyond torch range (D-013). The objective glow and extraction beacon count as placed lights. Placed lights can also expose the player to enemies (D-012, [monster-perception](../monster-perception/design.md)).
5. Dimming shrinks the visibility radius and makes the player only barely visible to enemies while keeping enough light to move; extinguishing leaves the player unlit unless a placed light reaches them, and leaves navigation unsafe. Light states and toggle behavior are owned by [equipment](../equipment/design.md) and [combat](../combat/design.md).
6. Layouts are built for density: interconnected rooms, chokepoints, and side pockets where pre-placed groups ([wave-director](../wave-director/design.md)) can converge, with alternate routes for light/sound stealth. Dead adventurers' bodies are placed along the main route and in side pockets ([adventurer-remains](../adventurer-remains/design.md)).
7. Readability under limited light is a hard requirement: floor edges, walls, interactables, the objective, and the extraction zone read inside the active light radius and wherever a placed light touches. No map or compass; the objective carries a stronger diegetic glow and the extraction beacon lights after pickup.
8. Each dungeon hosts one task's objective, selected by [quest-loop](../quest-loop/design.md). The entrance room is also the extraction room. The objective sits in the room with the longest walk from the entrance.
9. **Extraction rules (torch-optional):** extraction is valid when the objective is complete and the player reaches the extraction zone. A lit torch is not required. Extraction ends the run successfully and returns the player to the hub; death ends the run as a failure.
10. **Generation.** A run takes `(seed, dungeon_type, difficulty)`. Seeded irregular chambers joined by winding corridors: a spanning tree plus loop edges, with some dead ends; every room is reachable. Levels by difficulty: below 0.25 one, below 0.5 two, below 0.75 three, else four, 8 m floor to floor; with more than one level, floors pass over each other. Separate streams drive layout, waves and loot. An invalid attempt retries with a derived sub-seed; exhaustion is an explicit error. A built map is rejected and the next attempt built if any room is off the navmesh or the longest navmesh walk misses the target by more than 10% (D-010).
11. **Construction.** Generated meshes only: floor, walls, ceiling and ledge shafts with collision, solid rock between stacked spaces, one shared rock shader. Ramps are at most 30°. Ledges are openings in an upper floor over a lower chamber: the player may drop, with no fall damage; enemies use ramps only. Ceiling at least 4.6 m; corridor clear width at least 3.5 m. The navmesh is baked from floor, walls and shafts. Rocks are visual only, with no collision.

## Formulas
- Usable visibility radius: `R_visible = R_emit(light_state) + R_edge`, where `R_emit` is owned by [equipment](../equipment/design.md) and `R_edge` is the silhouette cue band defined in Tuning Knobs below. With no carried light, `R_visible = R_edge` only — impaired, never blocked (D-001). Placed lights do not change `R_visible`; what they touch is visible beyond it (D-011, D-013).
- Room count `10 → 24` and walk time entrance → objective `30 → 60 s` at 5 m/s (within 10%, measured on the navmesh along ramps, no drops) scale linearly with difficulty `0.0 → 1.0` ([GDD difficulty](../../GDD.md#difficulty)).
- Cave scale anchors travel pacing: corridor and room sizes below feed the urgency-to-exit contract owned by [wave-director](../wave-director/design.md).
- R_edge is a readability cue only. It adds no emission, never counts as being lit, and reveals nothing beyond R_edge when the light is out (D-006).

## Edge Cases
- Light extinguished mid-dungeon: per D-001 the run continues with impaired sight; there is no soft-lock because movement remains possible and the torch can be relit or a backup light equipped.
- Extraction reached before the objective is complete: extraction is inactive; the objective stays the active goal.
- Camera clips into walls or low arches: pull in and fade near-occluders; the player never loses sight of themselves.
- Spawn point inside the player's own light radius: exploration waves re-pick per [wave-director](../wave-director/design.md) spawn validity. Points under placed lights are not rejected for that reason (D-011).
- Death on the same frame as crossing the extraction boundary: `[ASSUMPTION]` boundary crossing resolves first if already inside; otherwise death takes precedence.
- Widely varying display brightness: verify lit/dimmed contrast in a calibration pass.

## Dependencies
| Feature | Direction | Contract |
|---|---|---|
| [quest-loop](../quest-loop/design.md) | quest loop → dungeon crawl | Supplies the task, objective placement, and extraction zone |
| [equipment](../equipment/design.md) | equipment → dungeon crawl | Supplies the light source, its state, and emission radii |
| [monster-perception](../monster-perception/design.md) | dungeon crawl → perception | Exposes the torch state, placed lights, player position, and wall/cover occlusion |
| [wave-director](../wave-director/design.md) | wave director → dungeon crawl | Populates pre-placed groups, minor waves, and the escape surge |
| [adventurer-remains](../adventurer-remains/design.md) | dungeon crawl → remains | Places bodies along routes and side pockets |
| [combat](../combat/design.md) | dungeon crawl ↔ combat | Over-the-shoulder camera frames melee and light controls |

## Tuning Knobs
All values `[ASSUMPTION]`; ranges are starting guesses for playtest tuning.

| Knob | Category | Starting value | Intended range | Why |
|---|---|---|---|---|
| Edge silhouette band `R_edge` | feel | `[ASSUMPTION] 1 m` | 0.5–2 m | Threat readability before contact |
| Corridor width | feel | `[ASSUMPTION] 4.6 m` outline, at least 3.5 m clear | 3.5–5 m clear | Packs can flank without funnel-only movement |
| Corridor ceiling | feel | `[ASSUMPTION] 4.6–6.4 m` | 4–6.5 m | Reads as a cave vault; leaves rock under the floor above |
| Chamber radius | curve | `[ASSUMPTION] 5.5–7 m` | 5–9 m | Space for crowd control; leaves room for winding corridors |
| Run footprint | curve | `100 → 180 m` side by difficulty | 80–200 m | Sets travel time under escape pressure |
| Stealth-route share | curve | `[ASSUMPTION] 30%` | 20–40% | Bypassing packs stays a real choice |
| Camera distance / pull-in | feel | `[ASSUMPTION] 3.5 m / 1.5 m` | 2.5–4.5 m / 1–2 m | Corridors never obscure the player |

## Acceptance Criteria
- [ ] With a light equipped and active, the player traverses unlit corridors and rooms readable inside the visibility radius *(not proven: no code exists this round)*
- [ ] When the light goes out, the run continues: visibility drops, with no run-ending penalty and no hard movement clamp (D-001) *(not proven: no code exists this round)*
- [ ] Extraction succeeds with the objective complete and the extraction zone reached, torch extinguished *(not proven: no code exists this round)*
- [ ] Corridors, rooms, objective, and extraction zone read as cave-scale spaces at the built scale *(not proven: no code exists this round)*