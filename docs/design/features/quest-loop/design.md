# Quest loop

**Status:** designed · **Updated:** 2026-12-26 · [GDD](../../GDD.md)

## Overview
The hub-to-dungeon-to-escape loop that gives every delve a reason to go in and a reason to leave. A quest board in the tavern hub offers a task — help someone, retrieve an item, or purge a monster — pointing to a specific dark dungeon; taking the objective flips the run into a desperate dash for extraction, and extraction feeds meta progression back at the hub. Serves *Every delve is a task with an exit* and *Density is the identity*.

## Player Fantasy
A hired hand in a grim frontier tavern: the board is a contract, the door is a commitment, and the walk back out with the prize is the story. Completion feels permanent and quitting feels costly — both on purpose.

## Detailed Rules
1. The hub is the safe between-run space, a lit walkable tavern. Combat, dodge, attacks, and torch cycling are off in the hub. The player uses the same controller and camera as the cave.
2. Three task types: **help someone**, **retrieve an item**, **purge a certain monster**. Each offered task states its target dungeon, objective, and extraction condition before the door will leave.
3. The quest board is the only select point. Interacting the door with no selected mission prompts the player to pick a board mission first; the dungeon does not load. Only one task may be active at once.
4. Objective completion is defined by task type: help = reach and perform the requested aid; retrieve = take the designated item; purge = defeat the designated monster. **Completion is recorded once and is irreversible** — it cannot be undone by dropping the item or by later events, and the escape trigger fires exactly once.
5. Completing the objective immediately raises the escape-state flag in [wave-director](../wave-director/design.md) and switches the run's goal to extraction; remains stay searchable per [adventurer-remains](../adventurer-remains/design.md).
6. Extraction is valid when the objective is complete and the player reaches the dungeon's extraction zone; a lit torch is not required (extraction rules owned by [dungeon-crawl](../dungeon-crawl/design.md)). Extraction shows a short result, then returns the player to the hub.
7. Death or abandoning the run ends it as a failure: run-collected gear is lost, meta progression banked in earlier runs is kept. There is no character permadeath.
8. **Quit = abandonment (anti-exploit):** quitting or closing the game mid-run is treated as abandonment with the death consequence, so quitting cannot bypass the escape wave as a free extraction.
9. After death or extract, the task is unselected; the board mission must be selected again before the door will leave.
10. Single-player first; co-op is a later `idea` feature with no mechanics specified (GDD feature index).

## Formulas
- Meta reward per completed task: `reward = base(task_type) × extraction_bonus`. All values `[ASSUMPTION]` placeholders pending the meta-progression form (open question).
- Loot kept on death: `kept = carried × loss_share`, with `loss_share = 0` as the starting value `[ASSUMPTION]`; banked meta is never lost.

## Edge Cases
- Player reaches the extraction zone before completing the objective: extraction is inactive; the objective stays the active goal.
- Objective item is dropped or destroyed, or the purge target dies to an unrelated source: the completion flag stays set once triggered; the escape wave never re-triggers.
- **Degenerate strategy — quit-to-avoid-penalty:** handled by rule 8; quitting carries the death consequence, so there is no free-exit exploit.
- Player dies on the same frame as crossing the extraction boundary: `[ASSUMPTION]` boundary crossing resolves first if already inside; otherwise death takes precedence.
- No usable light source remains in the dungeon: per D-001 the run continues with impaired sight (see [dungeon-crawl](../dungeon-crawl/design.md)); it is not a run failure.
- Door interact with no selected mission: prompt to pick the board mission first; the dungeon does not load.
- Task offer declined: hub stays available; offers refresh with no penalty `[ASSUMPTION]`.

## Dependencies
| Feature | Direction | Contract |
|---|---|---|
| [dungeon-crawl](../dungeon-crawl/design.md) | quest loop → dungeon crawl | Selects the dungeon, objective placement, and extraction zone |
| [wave-director](../wave-director/design.md) | quest loop → wave director | Sends the one-shot objective-complete / escape trigger |
| [equipment](../equipment/design.md) | equipment → quest loop | Light-source requirement gates dungeon navigation; extraction is torch-optional |
| [adventurer-remains](../adventurer-remains/design.md) | remains → quest loop | Scavenged loot is subject to the death/abandonment loss rule |

## Tuning Knobs
All values `[ASSUMPTION]`.

| Knob | Category | Starting value | Intended range | Why |
|---|---|---|---|---|
| Active tasks allowed at once | gate | `[ASSUMPTION] 1` | 1–2 | Task choice feels like a commitment |
| Task offers shown per hub visit | curve | `[ASSUMPTION] 3` | 2–4 | Choice without overwhelm |
| Loot-loss share on death | curve | `[ASSUMPTION] 0%` | 0–50% | Failure punishes but stays recoverable |
| Meta reward base per task type | curve | `[ASSUMPTION]` | TBD | Extraction must feel worth the escape wave |
| Task-type reward multiplier | curve | `[ASSUMPTION]` | TBD | No task type may dominate |
| Hub-to-dungeon transition delay | feel | `[ASSUMPTION]` | TBD | Retry pacing stays snappy |

## Acceptance Criteria
- [ ] Board selection gates the door: no mission selected means the dungeon does not load *(not proven: no code exists this round)*
- [ ] Objective completion is recorded once and cannot be undone by dropping the item; the escape trigger fires exactly once *(not proven: no code exists this round)*
- [ ] Extraction succeeds with the objective complete at the extraction zone without a lit torch *(not proven: no code exists this round)*
- [ ] Quitting mid-run applies the death consequence (abandonment), not a free extraction *(not proven: no code exists this round)*
- [ ] After death or extract, the task is unselected and the board must be used again *(not proven: no code exists this round)*