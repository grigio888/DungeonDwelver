> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Quest loop

**Status:** in progress · **Updated:** 2026-12-25 · [GDD](../../GDD.md) · [Implementation](implementation.md) · [Testing](testing.md)

A hub-to-dungeon-to-escape loop that gives every delve a reason to go in and a reason to leave. A quest giver in the hub offers a task — help someone, retrieve an item, or purge a certain monster — that points to a specific dark dungeon; taking the objective flips the run into a desperate dash for extraction and feeds meta progression back at the hub. Serves **Every delve is a task with an exit** and **Density is the identity**.

> **M1 scope (2026-12-24):** walkable tavern hub; board selects retrieve; door leaves for the cave; chalice retrieve → escape → entrance extract; short result, then tavern at the door. Help/purge, meta progression, and save/load stay later (D-015, D-017, D-018).

## Rules
1. The hub is the safe between-run space. The full design offers three task types: **help someone**, **retrieve an item**, and **purge a certain monster**. M1 uses a walkable tavern that offers the retrieve task only (D-015, D-018). Each offered task states its target dungeon, objective, and extraction condition before the door will leave.
2. The M1 tavern is one walkable floor, interior **24.0 × 16.0 m**, ceiling **6.0 m**. It is lit. The player uses the same controller, over-the-shoulder camera, and locomotion as the cave. Combat, dodge, attacks, and torch cycling stay off in the hub. The hub loads `player_hub.glb`; the dungeon keeps `player.glb`. Both use the same BlendSwap #21680 mesh on the player rig. The tavern uses the shared ACES visual rig with SSAO authored off, volumetric fog length **96.0**, and a room `FogVolume` (D-019).
3. First launch spawns at the tavern door. After death or extract, a short result plays, then the player spawns in the tavern at the door. Retrieve does not stay selected; the board mission must be selected again before the door will leave.
4. The taverner stands behind the raised bar with rail. Interacting with the taverner only points to the board. The taverner does not accept the quest. The quest board is the only select point. Interact board to select retrieve. Interact door to leave. Door, board, and taverner use raw E / right-shoulder interact, not walk-in. A door interact with no mission prompts the player to pick the board mission first and does not load the cave.
5. Selecting retrieve loads the designated dungeon with the objective and task-specific monster composition attached, and starts one run. Only one task may be active at once. Entering and advancing through the dungeon requires an equipped light source per [dungeon crawl](../dungeon-crawl/design.md) and [equipment](../equipment/design.md).
6. Objective completion is defined by task type: **help** = reach and perform the requested aid; **retrieve** = take the designated item; **purge** = defeat the designated monster. Completion is recorded once and cannot be undone by dropping the item or by later events.
7. Completing the objective immediately raises the escape-state flag in [wave director](../wave-director/design.md) and switches the run's goal to extraction. From that point the pressure comes from density and urgency, not further objective work; remains stay searchable per [adventurer remains](../adventurer-remains/design.md).
8. M1 extraction is valid when the objective is complete and the player reaches the dungeon's extraction zone. A lit torch is not required (D-017). Extraction shows a short result, then returns the player to the tavern. Meta rewards stay later.
9. Death or abandoning the run ends it as a failure: objective progress and `[ASSUMPTION]` run-collected gear are lost, while meta progression already banked in earlier runs is kept. M1 shows a short result, then returns to the tavern, where the player can select retrieve again (D-017, D-018). There is no character permadeath.
10. Single-player first; 2–4 player co-op is a later `idea` feature ([co-op](../co-op/design.md)) whose shared objective and extraction rules are not defined yet.

## Numbers
| Name | Value | Unit | What to watch in playtests |
|---|---|---|---|
| Tavern interior width | 24.0 | m | Whether the room reads as a tavern, not a hall |
| Tavern interior depth | 16.0 | m | Whether the door-to-bar walk stays short |
| Tavern ceiling | 6.0 | m | Whether the lit room stays readable from the OTS camera |
| Tavern volumetric fog length | 96.0 | m | Whether the room haze stays thin at the OTS camera |
| Tavern `FogVolume` density | `[ASSUMPTION] 0.012` | — | Whether furniture still reads through the haze |
| Hub tables | 4 | count | Whether the floor feels furnished without blocking the door-to-board path |
| Active tasks allowed at once | `[ASSUMPTION] 1` | count | Whether task choice feels like a commitment |
| Task offers shown per hub visit | `[ASSUMPTION] 3` | count | M1 shows the one retrieve mission |
| Door spawn offset inside the tavern | `[ASSUMPTION] 4.0` | m | Whether return spawn feels at the door and keeps the OTS camera readable |
| Hub interact range | `[ASSUMPTION] 2.4` | m | Whether board, door, and taverner are reachable without walking through furniture |
| Meta-progression reward per completed task | `[ASSUMPTION]` | currency or points | Whether extraction feels worth the escape wave |
| Reward multiplier by task type (help / retrieve / purge) | `[ASSUMPTION]` | × | Whether one task type dominates |
| Share of run-collected loot kept on death | `[ASSUMPTION]` | % | Whether failure is punishing but recoverable |
| Share of banked meta progression lost on death | `[ASSUMPTION]` | % | Whether prior progress feels safe |
| Hub-to-dungeon transition delay | `[ASSUMPTION]` | s | Whether retry pacing stays snappy |

## Interactions
| Feature | Direction | Contract |
|---|---|---|
| [Dungeon crawl](../dungeon-crawl/design.md) | quest loop → dungeon crawl | Selects the dungeon, objective placement, and extraction zone |
| [Wave director](../wave-director/design.md) | quest loop → wave director | Objective completion sends the one-shot escape trigger |
| [Equipment](../equipment/design.md) | equipment → quest loop | Light-source requirement gates dungeon entry and navigation; M1 extraction does not require a lit torch (D-017) |
| [Adventurer remains](../adventurer-remains/design.md) | remains → quest loop | Scavenged loot is subject to the death/extraction loss rule |
| [Co-op](../co-op/design.md) | quest loop ↔ co-op | Later: shared objective completion and extraction eligibility are unresolved |

## Edge cases
- Player reaches the extraction zone before completing the objective: extraction is inactive and the objective stays the active goal.
- Objective item is dropped or destroyed, or the purge target dies to an unrelated source: the completion flag stays set once triggered; the escape wave never re-triggers.
- Player dies on the same frame as crossing the extraction boundary: `[ASSUMPTION]` death takes precedence if health reaches zero first; boundary crossing resolves first if already inside.
- Player quits or closes the game mid-run: treated as abandonment with the death consequence, so quitting cannot bypass the escape wave as a free extraction.
- No usable light source remains inside the dungeon: handled as a run failure / soft-lock exit in [dungeon crawl](../dungeon-crawl/design.md) so the player can return to the hub.
- Door interact with no selected mission: prompt to pick the board mission first; the cave does not load.
- After death or extract, retrieve is unselected even if it was selected for the previous run.
- Task offer is declined: hub stays available with `[ASSUMPTION]` no penalty and unchanged or refreshed offers.

## Open questions
- [ASSUMPTION] Is run-collected gear from adventurer remains lost on death, partially kept, or kept only if equipped?
- [ASSUMPTION] What form does meta progression take (currency, permanent stats, hub upgrades, unlocked dungeons or tasks)?
- [ASSUMPTION] How often should a run fail? M1 recovery is a short result, then hub (D-017); result copy and timing stay `[ASSUMPTION]`.
- [ASSUMPTION] Can a task be abandoned voluntarily, and does doing so refresh the hub's offers?
- [ASSUMPTION] Does the quest giver supply the starting light source, or must the player bring one from a previous run?
- [ASSUMPTION] Hub prompt copy, board-mesh versus inspect readout, spawn offset, lighting, hub outfit/gear visibility, extra clips, furniture placement, bar/rail height, and door size.

## History
- 2026-12-24: designed.
- 2026-12-24: status set to `in progress` after MVP chalice-retrieval and escape code sync; `implementation.md` and `testing.md` added (D-009, D-011).
- 2026-12-24: M1 stub hub, torch-optional extraction, and short result then hub confirmed (D-015, D-017). Status set to `changed — code pending`.
- 2026-12-24: M1 stub hub, torch-optional extract, and result-then-hub landed in code. Status returned to `in progress`.
- 2026-12-24: stub hub replaced by the walkable 24 × 16 × 6 m tavern; board select then door interact (D-018). Status remains `in progress`.
- 2026-12-24: tavern floor collision and door-end spawn keep the player walking on the visible floor. Spawn offset stays `[ASSUMPTION]`.
- 2026-12-25: tavern joins the shared ACES visual rig with SSAO authored off, volumetric fog length 96, and a room FogVolume (D-019).
