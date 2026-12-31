# Monster perception

**Status:** designed · **Updated:** 2026-12-31 · [GDD](../../GDD.md)

## Overview
Archetype-specific senses that make light and noise two separate tactical channels. Some monsters hunt by sight, some hunt sound, and some use both; sight finds the player, not the light, and works only on a player who is lit and inside the enemy's view (D-012). Dimming your light, moving quietly, staying out of view, or breaking line of sight changes *which* enemies notice you rather than nudging one global stealth stat. Serves *Light is a lifeline and a beacon*, *Sound is a weapon and a tell*, and *Density is the identity* (packs converging on a stimulus).

## Player Fantasy
A predator-reader: the player learns which creature watches which channel and manipulates light, facing and noise to decide who notices them. Detection should feel earned, explainable from creature behavior alone, and never omniscient.

## Detailed Rules
1. Each monster archetype has one sensory profile: **light hunter** (sight only: detects the lit player, not the light itself), **sound hunter** (detects noise events only), or **dual sense** (detects both). Mapping: spider = sound, dog = dual, goblin = light. No archetype is omniscient; unperceived enemies remain on patrol/idle per [wave-director](../wave-director/design.md).
2. **Light channel (sight, D-012).** Applies to the goblin and to the dog's light channel. Sight detects the player, not the light: a light with no player in it is no stimulus. The player must be visible in light **and** inside the enemy's view: within view angle, within view range and in line of sight (walls and solid cover block sight). The player's light condition comes from the torch state ([equipment](../equipment/design.md)) and placed lights (environment or player, D-011; the objective glow and extraction beacon count, D-013); the best condition that applies wins:
   - **Visible:** torch lit, or inside a placed light.
   - **Barely visible:** torch dimmed, or only in the outer `[ASSUMPTION] 25%` of a placed light's radius.
   - **Unlit:** torch out or stowed and in no placed light. Solid cover between a placed light and the player blocks that light. The R_edge cue never counts as being lit (D-006).

   | Player, as seen by the enemy | Response |
   |---|---|
   | Outside its view (for example behind it) | No reaction to sight |
   | Visible, in view, farther than engage range `[ASSUMPTION] 8 m`, up to view range `[ASSUMPTION] 18 m` | **Investigating:** curious, walks toward the player, no running |
   | Visible, in view, within engage range `[ASSUMPTION] 8 m` | **Direct pursuit** |
   | Barely visible, in view, farther than too-close range `[ASSUMPTION] 4 m`, up to view range `[ASSUMPTION] 6 m` | **Investigating** |
   | Barely visible, in view, within too-close range `[ASSUMPTION] 4 m` | **Direct pursuit** |
   | Unlit, directly in front (front cone `[ASSUMPTION] ±30°`), within arm's reach `[ASSUMPTION] 1.5 m`, in line of sight | Noticed: **direct pursuit** `[ASSUMPTION]` |

   Repeated curious sightings do not by themselves promote investigating to direct pursuit `[ASSUMPTION]`. A sight pursuit persists while the player stays visible or barely visible in view `[ASSUMPTION]`; after that the pursuit grace of rule 5 applies.
3. **Sound channel.** Movement, melee actions, corpse searches, and other actions emit sound events with position, radius, and timestamp (radii owned by [combat](../combat/design.md) and [adventurer-remains](../adventurer-remains/design.md)). Sound hunters detect events within the emitted radius, attenuated through walls; sound travels around corners where light cannot.
4. **Dual sense (D-004).** A dual-sense monster evaluates both channels, so countering it requires countering **both** quiet movement **and** dim light simultaneously; either channel alone still triggers it. No archetype is strictly dominant: light discipline and staying out of view counter goblins, quiet movement counters spiders, and countering a dog costs both — an intransitive balance where each channel carries its own cost (light fuel and visibility versus slower quiet movement).
5. **Three states.** Each monster is in one of: **unaware** (patrol/idle), **investigating** (walks to the last stimulus position, searches briefly, then returns; no running), or **direct pursuit** (tracks the player's current position while the stimulus persists). Repeated or strong stimuli promote unaware → investigating → direct pursuit (curious sightings excepted, rule 2); loss of stimulus downgrades direct pursuit → investigating after a grace period → unaware.
6. **Escape-state override.** When [wave-director](../wave-director/design.md) enters the escape surge, newly spawned enemies receive a direct pursuit directive toward the player's last known position and the extraction route. Perception still governs re-acquisition, so leaving a pursuer's view or light (torch out and in no placed light) and staying quiet can shed individual pursuers — early in the surge this is reliably outplayable (D-002) — but shedding cannot stop the surge, and pursuit persistence ramps the longer extraction is delayed (D-002).
7. Perception does not deal damage or decide hits; once in direct pursuit, engagement follows [combat](../combat/design.md).
8. No HUD pip or extra diegetic cue marks which sense detected the player; the player reads detection from archetype behavior.
9. **Evaluation timing.** Stealth-strike alerts, damage to an enemy and the escape directive apply by the next physics tick. Enemies within `[ASSUMPTION] 6 m` or already aware are evaluated at least every `[ASSUMPTION] 0.1 s`; all others, including dormant groups, every `[ASSUMPTION] 0.5 s`. Sound events and sightings of the player since the last evaluation are retained until evaluated. Debounce merges repeated stimuli and adds no delay.
10. **Silhouette aid.** The R_edge cue is not light emission, never counts as being lit and never affects detection (D-006).
11. **Sight asymmetry.** The visible view range intentionally exceeds the player's visibility radius; flag for playtest. If players feel attacked from nowhere, try the visible view range at `[ASSUMPTION] 14–15 m` first.
12. **Group knowledge (D-019).** An enemy knows only what its own senses or an ally's call told it. After losing the player it never reads their live position, only the last known one. Group movement positions stay on the navmesh, levels are joined by ramps only, and neighbours and attack slots count only on the same level (height difference `[ASSUMPTION] <2 m`).
13. **Alert calls (D-019).**
    - Only an enemy in direct pursuit calls, after a `[ASSUMPTION] 1.0 s` wind-up. Stagger pauses the wind-up; death cancels it.
    - The call carries the caller's last known player position, captured when the wind-up ends.
    - Calls cross species: every non-spider responds to any non-spider call (goblins and dogs answer each other). Spiders neither call nor respond; they still hear ordinary player noise. A call is its own stimulus, so goblins answer it although they do not hunt player noise (D-004).
    - A receiver only **investigates** the captured position. It pursues only on its own detection, so it can still be stealth struck (D-014).
    - No relay: a called enemy calls only once it detects the player itself.
    - At most one call per group per `[ASSUMPTION] 8 s` (a group is one pre-placed group or one spawned wave `[ASSUMPTION]`).
    - Radius: goblin shout `[ASSUMPTION] 10 m`, dog bark `[ASSUMPTION] 15 m`, reduced through walls by the sound `wall_factor` (one wall halves it `[ASSUMPTION]`).
    - Calls are off during the escape surge.

## Formulas
- Sight (rule 2): view angle `[ASSUMPTION] 120°`, front cone `[ASSUMPTION] ±30°`; view range `[ASSUMPTION] 18 m` visible, `[ASSUMPTION] 6 m` barely visible; engage `[ASSUMPTION] 8 m`; too close `[ASSUMPTION] 4 m`; arm's reach `[ASSUMPTION] 1.5 m` (the only sight of an unlit player). These are receiving-side thresholds, distinct from the navigation/emission radii owned by [equipment](../equipment/design.md). Line of sight required.
- Sound detection: `heard_radius = emission_radius(action) × wall_factor`, where `wall_factor = 1 − 0.5 × walls_interposed` `[ASSUMPTION]`, capped by the archetype's hearing sensitivity. Emission radii are owned by [combat](../combat/design.md).
- Dual-sense effective range: `max(active view range, sound heard_radius)`, where the sight part applies only inside view and line of sight `[ASSUMPTION]`.
- Competing stimuli on a dual sense: the stronger or closer channel wins; ties pick the closer `[ASSUMPTION]`.
- Timers: investigation search `[ASSUMPTION] 8 s`; pursuit grace after stimulus loss `[ASSUMPTION] 3 s`; stimulus debounce `[ASSUMPTION] 0.5 s`.
- D-002 ramp: `pursuit_persistence(t) = base × (1 + ramp_rate × escape_elapsed)` `[ASSUMPTION]` — shedding works early, effectiveness decays with delay.

## Edge Cases
- A caller is staggered mid wind-up: the wind-up resumes afterwards `[ASSUMPTION]`. If it dies or leaves direct pursuit, no call is made `[ASSUMPTION]`.
- A call reaches a dormant spider: it does not wake it.
- Player extinguishes the torch during a chase: the sound hunter keeps tracking noise. A light hunter loses sight unless the player is in a placed light or within arm's reach in front, and after the pursuit grace drops to investigating at the last seen position.
- Player makes no sound and hides unlit (torch out, no placed light): unaware monsters stay on patrol, but [wave-director](../wave-director/design.md) minor waves still spawn on timers; the escape override still pursues, with the D-002 ramp preventing an infinite dark stalemate.
- Repeated identical sound events (melee cleave, repeated searches): debounce re-places at the latest position rather than flip-flopping between old points.
- Monster loses line of sight to the player around a corner: it investigates the last seen position instead of tracking through walls.
- A torch or placed light with no player in it (dropped, or visible around a corner): no stimulus.
- A lit player behind an enemy: no sight reaction; sound and damage still apply.
- Stimulus resolves inside solid geometry or outside dungeon bounds: clamp to the nearest valid position before investigating.
- Two equal-priority stimuli hit a dual-sense monster in the same frame: resolve by closeness `[ASSUMPTION]`.

## Dependencies
| Feature | Direction | Contract |
|---|---|---|
| [equipment](../equipment/design.md) | equipment → perception | Supplies the torch light state and gear noise modifiers |
| [combat](../combat/design.md) | combat → perception | Supplies sound events and torch light-state changes |
| [adventurer-remains](../adventurer-remains/design.md) | remains → perception | Supplies search noise events |
| [dungeon-crawl](../dungeon-crawl/design.md) | dungeon crawl → perception | Supplies positions, placed lights and wall/cover occlusion for sight, light and sound |
| [wave-director](../wave-director/design.md) | wave director ↔ perception | Supplies archetype mix and the escape-state directive; receives awareness/pursuit state for pacing |

## Tuning Knobs
All values `[ASSUMPTION]`.

| Knob | Category | Starting value | Intended range | Why |
|---|---|---|---|---|
| Call wind-up / group cooldown | feel | `[ASSUMPTION] 1.0 s / 8 s` | TBD | The player can stop a call; calls do not spam |
| Call radius, goblin / dog | curve | `[ASSUMPTION] 10 m / 15 m` | TBD | Alerting stays local |
| View range, visible / barely visible | feel | `[ASSUMPTION] 18 m / 6 m` | 12–25 m / 4–10 m | Carrying a torch is dangerous; dimming is a usable bypass |
| View angle / front cone | feel | `[ASSUMPTION] 120° / ±30°` | TBD | Passing behind an enemy is a real route |
| Engage / too-close range | feel | `[ASSUMPTION] 8 m / 4 m` | TBD | A distant sighting gives the player time to react |
| Arm's reach (unlit) | gate | `[ASSUMPTION] 1.5 m` | TBD | Darkness hides, but not from a face-to-face enemy |
| Barely-visible band of a placed light | curve | `[ASSUMPTION]` outer `25%` of radius | TBD | Light edges are a usable margin |
| Wall attenuation of sound | curve | `[ASSUMPTION] 50%` per wall | 30–70% | Sound must not leak through too many rooms |
| Dual-sense effective range | curve | `[ASSUMPTION] max(light, sound)` | — | D-004: dual must never be strictly dominant |
| Investigation search time | feel | `[ASSUMPTION] 8 s` | 5–12 s | Losing a chase feels fair |
| Pursuit grace period | feel | `[ASSUMPTION] 3 s` | 2–5 s | Light toggling is not exploitable |
| Stimulus debounce | feel | `[ASSUMPTION] 0.5 s` | 0.2–1 s | Rapid hits don't jitter a pack between positions |
| D-002 pursuit ramp rate | curve | `[ASSUMPTION]` | TBD | Hesitation must cost shedding effectiveness |

## Acceptance Criteria
- [ ] Archetype sense mapping holds: spider = sound, dog = dual, goblin = light *(partial: archetypes and sense labels are on placeholders; no senses run)*
- [ ] Sight detects the player only when visible or barely visible, inside view angle, range and line of sight (unlit: only in front within arm's reach); a light with no player in it causes no reaction *(not met: not implemented)*
- [ ] A visible player farther than engage range is only investigated (walking); within it, or barely visible and too close, is pursued directly (D-012) *(not met: not implemented)*
- [ ] Leaving view or light and staying quiet sheds individual escape pursuers early in the surge (D-002), while pursuit persistence ramps with extraction delay *(not met: not implemented)*
- [ ] Each archetype has distinct viable counter-play and no archetype is strictly dominant (D-004) *(not met: not implemented; needs playtest)*
- [ ] Only direct pursuers call; receivers (every non-spider) only investigate the captured position, do not relay, and no call happens during the escape surge (D-019) *(not met: not implemented)*
- [ ] Unaware monsters stay on patrol when the player is silent and unlit; minor waves still spawn *(not met: not implemented; placeholders do not move and there are no waves)*