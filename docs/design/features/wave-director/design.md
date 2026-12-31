# Wave director

**Status:** designed · **Updated:** 2026-12-31 · [GDD](../../GDD.md)

## Overview
The system that makes every dungeon feel packed and turns objective retrieval into a flight for survival. It runs three distinct spawn behaviors — static pre-placed groups, minor periodic waves during exploration, and a massive escape surge once the task objective is taken — while [monster-perception](../monster-perception/design.md) decides which enemies notice the player. Serves *Density is the identity* and *Every delve is a task with an exit*.

## Player Fantasy
The dungeon feels alive and deliberate: crowds you planned around, reinforcements that keep a careful player honest, and a surge that reads as the dungeon turning against you the moment you take the prize — beatable if you move.

## Detailed Rules
1. **State 1 — Pre-placed groups (static population).** Groups are placed during dungeon assembly at rooms, chokepoints, and side pockets before the run starts. They do not spawn during play and do not respawn after being cleared; their aggro is governed solely by [monster-perception](../monster-perception/design.md). They establish baseline density even if the player never makes a sound.
2. **State 2 — Minor periodic waves (exploration pressure).** While the objective is incomplete, small reinforcement groups spawn on a timer from valid off-screen spawn points outside the player's own light radius and at least the minimum spawn distance away. Cadence tightens with elapsed run time up to a floor; total active enemies are capped.
3. **State 3 — Massive escape surge (post-objective).** Completing the objective via [quest-loop](../quest-loop/design.md) stops minor waves and raises the escape-state flag exactly once. The director releases a large immediate burst followed by sustained follow-up spawns biased toward the player's route to the extraction zone, with a higher active cap. Escape spawns receive a direct pursuit directive ([monster-perception](../monster-perception/design.md)) so hiding in the dark is not a stable solution.
4. **Urgency-to-exit contract.** The time to travel from the objective to extraction at normal movement speed must be shorter than the escape wave's time to overwhelm a stationary player, yet long enough that the player must keep moving and may still choose to fight or search remains. All pacing derives from those two target times.
5. **Spawn validity.** Every spawn is off-screen: pre-placed groups aside, this covers minor waves, the escape burst and escape follow-ups (D-016); off-screen points under placed lights remain valid. A spawn point must be clear of solid geometry, outside the extraction zone, and outside the player's light radius during States 1–2; if none qualifies, the wave is held and retried instead of spawning on top of the player. Only the player's own light radius blocks spawns: placed lights (environment or player) do not, so enemies may appear under them (D-011). When the player's light is extinguished (D-001), the light-radius condition is trivially satisfied; minimum distance and geometry validity still apply.
   **Entrance exclusion (hard rule):** no enemy ever spawns in the entrance room, which is also the extraction room: pre-placed groups, minor waves, the escape burst and follow-ups. Every pre-placed anchor and member is also more than 25 m (horizontal) from the player start, so no group wakes at run start. Enemies spawned elsewhere may walk in. If no valid point exists, hold-and-retry applies.
6. All pending timers and spawned-wave obligations cancel immediately on death or extraction; pre-placed groups simply despawn with the run.
7. **Sheddable but escalating (D-002).** The surge is not near-inevitable: early on, light/sound discipline (including staying out of view) can shed individual pursuers per [monster-perception](../monster-perception/design.md) rule 6. Pressure ramps the longer the player delays extraction — follow-up rate and pursuit persistence increase with escape elapsed time — so hesitation converts an outplayable surge into an overwhelming one. Alert calls are off during the surge, and the encirclement gap closes late ([combat](../combat/design.md) rule 12, D-020).
8. **Active cap.** Active means awake, whatever the source. Dormant pre-placed enemies are not simulated and do not count. Waking groups take priority over director spawns; at the cap, the farthest off-screen non-pursuing wave enemy is removed, and if none qualifies the group waits. A wave larger than the free room spawns only what fits. Dormant enemies woken by a stimulus, including an ally's call ([monster-perception](../monster-perception/design.md) rule 13), take cap priority over director spawns (`[ASSUMPTION] 80` ceiling, `[ASSUMPTION] 40` exploring). The cap is the same on all platforms (D-005).
9. **Dormancy.** A group wakes when the player is within `[ASSUMPTION] 25 m` or a stimulus reaches it. It may sleep again when all members are unaware and beyond `[ASSUMPTION] 30 m`, keeping position, health and deaths.
10. **Escape burst.** Objective completion sets the escape flag, stops minor waves, starts the telegraph and reserves the burst's cap slots. The burst is created over the telegraph, out of camera sight, and held inert (not visible, colliding, perceiving or attacking). It is released all at once, with the pursuit directive, when the telegraph ends. Death or extraction cancels it.

## Formulas
- Minor-wave cadence: `interval(t) = max(floor, start × (1 − escalation_rate × t / 60s))` with start `[ASSUMPTION] 75 s`, floor `[ASSUMPTION] 30 s`, escalation `[ASSUMPTION] 10% per 60 s`.
- Minor-wave size `2 → 4` enemies by difficulty; minimum spawn distance `[ASSUMPTION] 15 m`; active cap while exploring `[ASSUMPTION] 40`.
- Pre-placed groups: one per `136 → 157 m²` of room floor by difficulty (about `12 → 23` in the cave, `37 → 58` in the castle), `3–6` enemies each. Room floor only, entrance room excluded (D-031). The castle's other enemy values are placeholders equal to the cave's.
- Difficulty-scaled values (`0.0 → 1.0`, linear, counts rounded; [GDD difficulty](../../GDD.md#difficulty)): groups by floor area (above), minor wave size `2 → 4`, escape burst `15 → 35`, overwhelm time `60 → 120 s`, walk to objective `30 → 60 s` (castle `42 → 84 s`). Active caps do not scale.
- Escape surge: initial burst `15 → 35` enemies by difficulty; telegraph `[ASSUMPTION] 1.5 s`; follow-up interval `[ASSUMPTION] 10 s`; active cap `[ASSUMPTION] 80`; minimum spawn distance `[ASSUMPTION] 6 m`.
- D-002 ramp: `followup_interval(t) = max(min_interval, base − ramp × escape_elapsed)` `[ASSUMPTION]`; pursuit persistence ramps per [monster-perception](../monster-perception/design.md) formula.
- Urgency-to-exit contract: `travel_time(objective → extraction)` must be `< time_to_overwhelm(stationary player)`. Targets: travel time `30 → 60 s` (castle `42 → 84 s`), overwhelm time `60 → 120 s` for a stationary player, by difficulty.
- Hold-and-retry: when no valid spawn point exists, retry after `[ASSUMPTION] 2 s`; abandon the wave after `[ASSUMPTION] 3` failed retries.

## Edge Cases
- Objective completed twice (item re-taken, purge target resurrected by some event): the escape trigger is one-shot; the flag stays set (see [quest-loop](../quest-loop/design.md) rule 4).
- Player returns toward spawn-heavy areas during the surge: follow-up spawns bias toward the extraction route, not the player's current position, so backtracking does not farm spawns.
- Player camps unlit (torch out, no placed light) in a corner, making no noise: the D-002 ramp and pursuit directive (rule 7) prevent an infinite stalemate; the surge becomes overwhelming.
- All spawn points invalid (player blocks every valid point): hold-and-retry per rule 5; the wave is dropped after 3 failed retries rather than spawning on top of the player.
- Extraction reached mid-surge: all pending timers and spawned-wave obligations cancel immediately (rule 6).
- Death mid-surge: same cancellation; pre-placed groups despawn with the run.

## Dependencies
| Feature | Direction | Contract |
|---|---|---|
| [quest-loop](../quest-loop/design.md) | quest loop → wave director | Sends the one-shot objective-complete / escape trigger |
| [dungeon-crawl](../dungeon-crawl/design.md) | dungeon crawl → wave director | Supplies layout, valid spawn points, chokepoints, and the extraction zone |
| [monster-perception](../monster-perception/design.md) | wave director ↔ perception | Supplies archetype mix and the escape pursuit directive; receives awareness state for pacing |
| [combat](../combat/design.md) | wave director → combat | Raises concurrent pack pressure during escape; disengagement is the goal (D-002) |

## Tuning Knobs
All values `[ASSUMPTION]`.

| Knob | Category | Starting value | Intended range | Why |
|---|---|---|---|---|
| Pre-placed group count / size | curve | cave `≈12 → 23`, castle `≈37 → 58` groups of `3–6`, by room floor area | — | Baseline density without spawning |
| Minor-wave start / floor / escalation | curve | `[ASSUMPTION] 75 s / 30 s / 10%` | 60–120 s / 20–45 s / 5–20% | Exploration pressure must stay survivable |
| Minor-wave size | curve | `2 → 4` | 1–6 | Reinforcement reads as pressure, not a pack |
| Active caps (explore / escape) | gate | `[ASSUMPTION] 40 / 80` | — | Density is the identity but must stay renderable and fair |
| Escape burst / telegraph / follow-up | feel | `15 → 35 / [ASSUMPTION] 1.5 s / 10 s` | — | Surge must read as the dungeon turning against you |
| Spawn distances (explore / escape) | feel | `[ASSUMPTION] 15 m / 6 m` | — | Never spawn on top of the player |
| Travel / overwhelm targets | curve | `30 → 60 s` (castle `42 → 84 s`) `/ 60 → 120 s` | — | Urgency-to-exit contract anchors all escape pacing |
| D-002 ramp rate | curve | `[ASSUMPTION]` | TBD | Hesitation must cost shedding effectiveness |
| Hold-and-retry delay / max retries | feel | `[ASSUMPTION] 2 s / 3` | — | No spawn-on-player, no silent wave loss |

## Acceptance Criteria
- [ ] Pre-placed groups exist at assembly, do not spawn during play, and do not respawn once cleared *(partial: the generator places groups at assembly, shown as static placeholders; clearing and respawning cannot be tested without enemies)*
- [ ] Minor waves spawn only from valid off-screen points outside the player's own light radius (placed lights do not block) and minimum distance; invalid points hold-and-retry instead of spawning on the player *(not met: not implemented; only wave spawn points are placed)*
- [ ] Completing the objective fires the escape trigger exactly once, stops minor waves, and releases burst + follow-ups biased toward the extraction route, all off-screen (D-016), *(not met: not implemented)*
- [ ] Travel time from objective to extraction is shorter than the stationary-overwhelm time *(partial: walk time is measured (castle 94–106% of target); no escape or overwhelm exists; needs playtest)*
- [ ] Early surge is sheddable via light/sound discipline while follow-up rate and pursuit persistence ramp with escape elapsed time (D-002) *(not met: not implemented; needs playtest)*
- [ ] All pending timers and spawned-wave obligations cancel on death or extraction *(not met: not implemented)*