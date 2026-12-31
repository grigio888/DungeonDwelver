# Dungeon crawl

**Status:** designed · **Updated:** 2026-12-31 · [GDD](../../GDD.md)

## Overview
The dark 3D dungeon every run takes place in, a cave or a castle: interconnected rooms and corridors seen from an over-the-shoulder third-person camera. A carried light is required to read the space, and the same light lets its packed enemy population see the player, so navigation, stealth, and crowd survival are one continuous decision. Serves the pillars *Light is a lifeline and a beacon* and *Density is the identity*.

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
10. **Generation.** A run takes `(seed, dungeon_type, difficulty)`; the types are `cave` and `castle`. Both build the same seeded room graph: a spanning tree plus loop edges, with some dead ends; every room is reachable. Cave rooms are irregular chambers placed freely (no grid) and joined by short winding corridors. Castle rooms are rectangles on a 2.3 m cell grid joined by straight corridors along X or Z, with doors offset so no two face each other, and pillars inside the rooms to break sightlines. Levels by difficulty: below 0.25 one, below 0.5 two, below 0.75 three, else four (a castle above difficulty 0 has at least two, and at least one balcony), 8 m floor to floor; with more than one level, floors pass over each other. Separate streams drive layout, waves and loot. An invalid attempt retries with a derived sub-seed; exhaustion is an explicit error. A built map is rejected and the next attempt built if any room is off the navmesh or the longest navmesh walk misses the target by more than 10% (D-010).
11. **Construction.** Generated meshes only, with collision; solid stone between stacked spaces. Ramps are at most 30°. Ledges are openings in an upper floor over a lower room: the player may drop, with no fall damage; enemies use ramps only. Corridor clear width at least 3.5 m. The navmesh is baked from the collision surfaces.
    - **Cave:** floor, walls, ceiling and ledge shafts with one shared rock shader; ceiling at least 4.6 m; rocks are visual only, with no collision.
    - **Castle (greybox):** walls, pillars, one cross vault per room (springing at its four corners), barrel vaults over corridors, and pointed doorway arches. Stairs show steps over a smooth collision ramp. A ledge is a balcony opening (2×2 cells, or 1×1 where no more fits), railed on all sides but for one gap (about 1.7 m between posts). The rail can be jumped, which is accepted as a shortcut. A dark backing under the floor art closes the flags' joints. Ceiling at least 4.6 m everywhere, doorway arches included. Castle art replaces the greybox through `scripts/dungeon/castle/castle_visual_kit.gd`; `castle_stone_kit.gd` draws the stone walls, doorways, floors, balconies, stairs (8-cell flights), vaults and pillars; only the shafts under balconies stay greybox. A flight is 8 cells long for the 8 m rise (23.5°), with a 1-cell landing at each end; over it the vault is level bays stepped up 1 m per cell, and the stone walls run down to the steps on level courses (the stair model's side plinths are not drawn). A pillar of a height no kit piece has stays greybox. The castle has the cave's torch, camera controls, fog and loading screen, and no decals or rocks. Its enemy values are placeholders equal to the cave's.

## Formulas
- Usable visibility radius: `R_visible = R_emit(light_state) + R_edge`, where `R_emit` is owned by [equipment](../equipment/design.md) and `R_edge` is the silhouette cue band defined in Tuning Knobs below. With no carried light, `R_visible = R_edge` only — impaired, never blocked (D-001). Placed lights do not change `R_visible`; what they touch is visible beyond it (D-011, D-013).
- Room count `15 → 30` and walk time entrance → objective `30 → 60 s` at 5 m/s (within 10%, measured on the navmesh along ramps, no drops) scale linearly with difficulty `0.0 → 1.0` ([GDD difficulty](../../GDD.md#difficulty)). The castle never has fewer than 18 rooms (15-room maps had too little floor), so it is 18 up to difficulty 0.2. Castle rooms are about half as wide again with the same room count, so its walk time is `42 → 84 s`, a `210 → 420 m` walk (`walk_scale` 1.4).
- Pre-placed groups = total room floor area ÷ area per group (`136 → 157 m²` by difficulty), so enemies per room floor area stay as before the rooms changed (D-031; corridor floor and the entrance room are not counted). Active caps do not change.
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
| Corridor ceiling | feel | `[ASSUMPTION] 4.6–6.4 m` (castle vault apex 7.05 m) | 4–7 m | Reads as a vault; leaves stone under the floor above |
| Flat corridor length | feel | `[ASSUMPTION]` median 5 m door to door (castle 4.6 m; castle loop corridors up to 13.8 m); ramps as long as the rise needs | 3–8 m | Rooms follow each other closely |
| Room radius (circle of the same floor area) | curve | cave `5–9 m`; castle `7.5–13.5 m`, as a rectangle with sides of 6–12 cells; both weighted to small | cave 5–9 m, castle 7.5–13.5 m | Small and large rooms read as different; space for crowd control |
| Run footprint | curve | side by difficulty: cave `100 → 180 m`, castle `150 → 270 m` | cave 80–200 m | Sets travel time under escape pressure |
| Stealth-route share | curve | `[ASSUMPTION] 30%` | 20–40% | Bypassing packs stays a real choice |
| Camera distance / pull-in | feel | `[ASSUMPTION] 3.5 m / 1.5 m` | 2.5–4.5 m / 1–2 m | Corridors never obscure the player |

## Acceptance Criteria
- [ ] With a light equipped and active, the player traverses unlit corridors and rooms readable inside the visibility radius *(partial: generated levels and the carried torch exist and automated walks pass; readability has no human playtest sign-off)*
- [ ] When the light goes out, the run continues: visibility drops, with no run-ending penalty and no hard movement clamp (D-001) *(partial: the torch can be put out and no code ends the run or clamps movement; visibility in the dark is not verified)*
- [ ] Extraction succeeds with the objective complete and the extraction zone reached, torch extinguished *(not met: not implemented; no objective completion or extraction, only markers)*
- [ ] Corridors, rooms, objective, and extraction zone read as cave-scale spaces at the built scale *(partial: castle sizes are measured (room radius 7.8–13.5 m, lowest ceiling 6.05 m); how they read has no human sign-off and visual issues are open (below))*

**Verification (2026-12-31, wider castle):** automated checks pass: generator, build and seal (but for the [accepted single-ray cases](../../deferred.md#known-castle-seal-failures)), smoke, loading and camera; no stuck spots; room radius 7.8–13.5 m, walk 94–106% of target, lowest ceiling 6.05 m. No human playtest sign-off. Open issues:
- Where two balcony rails meet, their corner posts stand side by side (cosmetic).
- The vault rim of the room below pokes into balcony holes, about 0.8 m under the upper floor (cosmetic).
