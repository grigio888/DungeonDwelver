> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Wave director

**Status:** in progress · **Updated:** 2026-12-24 · [GDD](../../GDD.md) · [Implementation](implementation.md) · [Testing](testing.md)

The system that makes every dungeon feel packed and turns objective retrieval into a flight for survival. It runs three distinct spawn behaviours — static pre-placed groups, minor periodic waves during exploration, and a massive escape surge once the task objective is taken — while [monster perception](../monster-perception/design.md) decides which of those enemies notice the player. Serves **Density is the identity** and **Every delve is a task with an exit**.

> **MVP state (2026-12-24):** all three spawn states implemented against the fixed-seed cave; see [Implementation](implementation.md) and D-009, D-010 in [GDD](../../GDD.md) §Decisions.

## Rules
1. **State 1 — Pre-placed groups (static population).** Groups are placed during dungeon assembly at rooms, chokepoints, and side pockets before the run starts. They do not spawn during play and do not respawn after being cleared; their aggro is governed solely by [monster perception](../monster-perception/design.md). They establish baseline density even if the player never makes a sound.
2. **State 2 — Minor periodic waves (exploration pressure).** While the objective is incomplete, small reinforcement groups spawn on a timer from valid off-screen spawn points outside the player's lit radius and at least the minimum spawn distance away. Cadence tightens with elapsed run time up to a floor; total active enemies are capped. These waves keep a careful player under pressure without replacing the pre-placed layout.
3. **State 3 — Massive escape wave (post-objective surge).** Completing the objective via [quest loop](../quest-loop/design.md) stops minor waves and raises the escape-state flag exactly once. The director releases a large immediate burst followed by sustained follow-up spawns biased toward the player's route to the extraction zone, with a higher active cap. Escape spawns receive a direct pursuit directive ([monster perception](../monster-perception/design.md)) so hiding in the dark is not a stable solution.
4. **Urgency-to-exit contract.** The time to travel from the objective to extraction at normal movement speed must be shorter than the escape wave's time to overwhelm a stationary player, yet long enough that the player must keep moving and may still choose to fight or search remains ([adventurer remains](../adventurer-remains/design.md)). All pacing derives from those two target times.
5. Spawn validity: a spawn point must be clear of solid geometry, outside the extraction zone `[ASSUMPTION]`, and outside the player's light radius during States 1–2; if none qualifies, the wave is held and retried instead of spawning on top of the player.
6. All pending timers and spawned-wave obligations cancel immediately on death or extraction; pre-placed groups simply despawn with the run.

## Numbers
Every value below is a starting placeholder to be set before prototyping; none is settled.

| Name | Value | Unit | What to watch in playtests |
|---|---|---|---|
| Pre-placed groups per dungeon | `[ASSUMPTION] 12` | groups | Whether rooms feel packed rather than evenly spaced |
| Enemies per pre-placed group | `[ASSUMPTION] 3–6` | enemies | Whether a single pack can be bypassed or fought |
| Minor wave interval (start → floor) | `[ASSUMPTION] 75 → 30 s` | s | Whether quiet play still feels pressured |
| Minor wave size | `[ASSUMPTION] 2–4` | enemies | Whether waves read as reinforcements, not a new pack |
| Escalation rate of minor interval | `[ASSUMPTION] -10% per 60 s` | %/min | Whether the run ramps without a sudden spike |
| Active enemy cap while exploring | `[ASSUMPTION] 40` | enemies | Whether density stays readable and performant |
| Minimum spawn distance from player (minor waves) | `[ASSUMPTION] 15 m` | m | Whether spawns ever feel like teleporting |
| Escape wave initial burst | `[ASSUMPTION] 25` | enemies | Whether the objective moment reads as a surge |
| Escape wave follow-up interval | `[ASSUMPTION] 10 s` | s | Whether running out of the dungeon stays urgent |
| Escape wave active cap | `[ASSUMPTION] 80` | enemies | Peak density vs. frame-rate and legibility budget |
| Escape wave telegraph before first spawns | `[ASSUMPTION] 1.5 s` | s | Whether the player understands the objective changed the run |
| Minimum spawn distance from player (escape wave) | `[ASSUMPTION] 6 m` | m | Prevent unavoidable point-blank spawns |
| Objective-to-exit travel time target | `[ASSUMPTION] 45–75 s` | s | Baseline for the urgency-to-exit contract |
| Stationary survival time once escape starts | `[ASSUMPTION] 30–45 s` | s | Standing still must be fatal, moving must be viable |

## Interactions
| Feature | Direction | Contract |
|---|---|---|
| [Quest loop](../quest-loop/design.md) | quest loop → wave director | Sends the dungeon task and the one-shot objective-complete / escape trigger |
| [Monster perception](../monster-perception/design.md) | wave director → perception, perception → wave director | Supplies archetype mix and escape-state pursuit directive; receives awareness/pursuit state for pacing |
| [Dungeon crawl](../dungeon-crawl/design.md) | dungeon crawl → wave director | Provides layout, spawn points, player position, lit radius, and extraction zone |
| [Adventurer remains](../adventurer-remains/design.md) | wave director → remains | Escape escalation raises the cost of stopping to search bodies |
| [Combat](../combat/design.md) | wave director → combat | Sets concurrent pack pressure and makes disengagement the escape goal |

## Edge cases
- Objective completes during an active minor wave: cancel remaining minor timers immediately, start State 3 once, never overlap State 2 and State 3.
- Player clears every pre-placed group before finding the objective: minor waves continue so the dungeon never becomes empty.
- Player camps in one room: minor waves keep escalating and spawn just outside the lit radius `[ASSUMPTION]` until moving is necessary.
- No valid spawn point available: hold the wave and retry after `[ASSUMPTION]` delay; never bypass the minimum distance or spawn inside geometry.
- Death or extraction mid-spawn: cancel all timers; do not emit post-run sound events to perception.
- Escape wave while the player is hiding in darkness: direct pursuit toward last known position and the exit path prevents an infinite stalemate ([monster perception](../monster-perception/design.md)).
- Purge task where the target monster dies to the escape wave or the environment: objective still counts as complete and still triggers State 3.
- Future co-op: `[ASSUMPTION]` party-scaled counts and spawn points are unresolved in [co-op](../co-op/design.md).

## Open questions
- [ASSUMPTION] Confirm pre-placed group count, group size, minor wave interval/size, escalation rate, active caps, escape burst/follow-up, telegraph, and spawn distances.
- [ASSUMPTION] Should minor waves stop after a fixed run time, or continue escalating until objective completion?
- [ASSUMPTION] How is the archetype mix (light hunters, sound hunters, dual sense) chosen per group and per wave?
- [ASSUMPTION] Do wave spawns emit an audible or visual cue the player can read, and does that cue feed [monster perception](../monster-perception/design.md) or stay purely presentational?
- [ASSUMPTION] Is the objective-to-exit route the same path used for the escape surge, or do spawns cut off shortcuts?
- [ASSUMPTION] What is the hard performance cap on active enemies, and how are distant enemies culled?
- [ASSUMPTION] Should a failed escape be recoverable through stealth or gear at all, or is the surge deliberately near-inevitable if the player hesitates?

## History
- 2026-12-24: designed.
- 2026-12-24: status set to `in progress` after MVP wave director code sync; `implementation.md` and `testing.md` added (D-009, D-010).
- 2026-12-24: escape directives apply to newly spawned surge monsters only; pre-placed packs keep perception-only aggro.
