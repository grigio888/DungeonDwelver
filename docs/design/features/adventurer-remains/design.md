# Adventurer remains

**Status:** designed · **Updated:** 2026-12-31 · [GDD](../../GDD.md)

## Overview
Dead bodies of other adventurers placed throughout the dungeon. Searching them is the primary way the player finds equippable gear for the six [equipment](../equipment/design.md) slots, and each body tells a quiet, Grim-dark story through posture, scattered belongings, and what killed its owner — environmental storytelling rather than authored lore dumps. A body is also a risk/reward beat: the search costs time and makes noise in a dungeon already full of enemies, and becomes an acute gamble once the escape wave begins.

## Player Fantasy
A grave-robber with a conscience: every body was someone like you. The player feels the weight of scavenging the dead — gear is salvation, but each search is a small desecration that the dungeon's packed enemies will hear.

## Detailed Rules
1. Bodies are static world objects placed along and off the [dungeon-crawl](../dungeon-crawl/design.md) route, including side pockets that reward detours away from the safest path.
2. The player interacts with a body to search it. Searching takes `[ASSUMPTION]` time and emits a `[ASSUMPTION]` noise event (radius owned by this feature's Tuning Knobs; consumed by [monster-perception](../monster-perception/design.md)).
3. A search yields `[ASSUMPTION]` items for the six [equipment](../equipment/design.md) slots, drawn from rarity weights; some searches yield nothing (empty-search chance `[ASSUMPTION]`).
4. A meaningful share of bodies yield light sources (torchs, lanterns) so the player can relight or replace a lost light — supporting D-001's impaired-not-ending light loss. Light-source share `[ASSUMPTION]`.
5. Each body carries environmental story cues (posture, scattered belongings, wound patterns) readable at interaction time; no lore dumps, no HUD text.
6. Searching is allowed during exploration and during the escape surge ([wave-director](../wave-director/design.md)); during escape it is an acute time/noise gamble against the D-002 ramp.
7. A searched body is marked searched and cannot be re-searched; its items are not duplicated.
8. Bodies are not protected: enemies do not guard them, but the noise of searching can pull a pack — the risk is systemic, not scripted.

## Formulas
- Search time: `[ASSUMPTION]` seconds per body; longer searches for rarer bodies `[ASSUMPTION]`.
- Search noise: emits a sound event with radius `[ASSUMPTION]`; scaled by gear noise multiplier per [equipment](../equipment/design.md).
- Loot table: `[ASSUMPTION]` items per search, drawn by rarity weights `[ASSUMPTION]`; empty-search chance `[ASSUMPTION]`.
- Pity: `[ASSUMPTION]` — if a body yields no light source after `[ASSUMPTION]` consecutive light-less searches, the next yields one (exact policy TBD).
- No formulas beyond these placeholders are specified this round; the system is concept-level until the meta-progression and loot form are confirmed.

## Edge Cases
- Search interrupted by damage: `[ASSUMPTION]` the search cancels and the noise event still fires; the body remains searchable.
- Search completed on the same frame as an enemy stimulus: the noise event resolves before the enemy's investigation begins.
- Body placed inside solid geometry or outside bounds: clamp to the nearest valid position at assembly (see [wave-director](../wave-director/design.md) spawn validity).
- Empty search: the body is still marked searched; no retry exploit.
- All light-source bodies searched and no light remains: per D-001 the run continues with impaired sight; not a run failure.
- Escape surge active: searching is allowed but the D-002 ramp makes prolonged searching increasingly punishing.

## Dependencies
| Feature | Direction | Contract |
|---|---|---|
| [dungeon-crawl](../dungeon-crawl/design.md) | dungeon crawl → remains | Places bodies along routes and side pockets |
| [equipment](../equipment/design.md) | remains → equipment | Supplies found items for the six slots |
| [monster-perception](../monster-perception/design.md) | remains → perception | Supplies search noise events |
| [wave-director](../wave-director/design.md) | wave director → remains | Escape surge makes searching an acute gamble; bodies are not spawn-protected |

## Tuning Knobs
All values `[ASSUMPTION]`.

| Knob | Category | Starting value | Intended range | Why |
|---|---|---|---|---|
| Bodies per dungeon | curve | `[ASSUMPTION]` | TBD | Scavenging must be a real option, not a tour |
| Search duration | feel | `[ASSUMPTION]` | TBD | Must cost time without feeling like padding |
| Search noise radius | feel | `[ASSUMPTION]` | TBD | Must pull packs at a readable distance |
| Items per body / rarity weights | curve | `[ASSUMPTION]` | TBD | Loot must feel earned, not sprinkled |
| Empty-search chance | curve | `[ASSUMPTION]` | TBD | Some misses keep searching tense |
| Light-source share | curve | `[ASSUMPTION]` | TBD | D-001 recovery must be possible from remains |
| Pity threshold | gate | `[ASSUMPTION]` | TBD | Prevent light-starvation runs |

## Acceptance Criteria
- [ ] Bodies are placed along routes and side pockets at assembly, and are static world objects *(partial: the generator places remains positions on the route, in side pockets and in side rooms, shown as markers; there are no body objects)*
- [ ] Searching a body takes the defined time, emits a noise event consumed by perception, and yields items by the loot table *(not met: not implemented)*
- [ ] A searched body cannot be re-searched; no duplicate loot *(not met: not implemented)*
- [ ] A meaningful share of bodies yield light sources, supporting D-001 recovery *(not met: not implemented; no loot)*
- [ ] Searching during the escape surge is an acute time/noise gamble against the D-002 ramp *(not met: not implemented; needs playtest)*