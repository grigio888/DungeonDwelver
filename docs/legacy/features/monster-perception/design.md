> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Monster perception

**Status:** in progress · **Updated:** 2026-12-25 · [GDD](../../GDD.md) · [Implementation](implementation.md) · [Testing](testing.md)

Archetype-specific senses that make light and noise two separate tactical channels. Some monsters hunt light, some hunt sound, and some use both; dimming your light, moving quietly, or breaking line of sight therefore changes *which* enemies notice you rather than nudging one global stealth stat. Serves **Light is a lifeline and a beacon**, **Sound is a weapon and a tell**, and **Density is the identity** (packs converging on a stimulus).

> **MVP state (2026-12-24):** spider = sound, dog = dual, goblin = light; see [Implementation](implementation.md) and D-008, D-010 in [GDD](../../GDD.md) §Decisions.

## Rules
1. Each monster archetype has one sensory profile: **light hunter** (detects emitted light only), **sound hunter** (detects noise events only), or **dual sense** (detects both). No archetype is omniscient; unperceived enemies remain on patrol/idle per [wave director](../wave-director/design.md).
2. **Light channel.** The player's equipped light state — lit, dimmed/shielded, extinguished — supplies an emission level and position from [dungeon crawl](../dungeon-crawl/design.md) and [equipment](../equipment/design.md). Light hunters require line of sight to the emitting light; walls and solid cover block detection. Dimming shortens detection range; extinguishing removes the stimulus entirely.
3. **Sound channel.** Movement, melee actions, corpse searches, and other player actions emit sound events with position, radius, and timestamp ([combat](../combat/design.md), [adventurer remains](../adventurer-remains/design.md)). Sound hunters detect an event within hearing range, attenuated through walls `[ASSUMPTION]`; sound can travel around corners where light cannot.
4. **Dual sense** evaluates both channels and locks onto the stronger or closer stimulus; a confirmed lock on either channel promotes the monster to direct pursuit. If one channel is cut, a dual-sense monster continues using the other.
5. **States.** Each monster is in one of three states: **unaware** (patrol/idle), **investigating** (moving to the last stimulus position, searching briefly, then returning), or **direct pursuit** (tracking the player's current position while the stimulus persists). Repeated or strong stimuli promote unaware → investigating → direct pursuit; loss of stimulus downgrades direct pursuit → investigating after a grace period → unaware.
6. **Escape-state override.** When [wave director](../wave-director/design.md) enters the massive escape wave, newly spawned enemies receive a direct pursuit directive toward the player's last known position and the extraction route. Perception still governs re-acquisition so cutting light and noise can shed individual pursuers, but cannot stop the surge.
7. Perception does not deal damage or decide hits; once in direct pursuit, engagement follows [combat](../combat/design.md).
8. M1 gives no HUD pip or extra diegetic cue for which sense detected the player. The player reads detection from archetype behavior: goblin light, spider sound, dog either (D-016).

## Numbers
Every value below is a starting placeholder to be set before prototyping; none is settled. These are detection thresholds on the receiving side; emission radii for player actions are owned by [combat](../combat/design.md), [equipment](../equipment/design.md), and [adventurer remains](../adventurer-remains/design.md).

| Name | Value | Unit | What to watch in playtests |
|---|---|---|---|
| Light-hunter detection range, fully lit | `[ASSUMPTION] 18 m` | m | Whether carrying a torch is genuinely dangerous |
| Light-hunter detection range, dimmed/shielded | `[ASSUMPTION] 6 m` | m | Whether dimming creates a usable bypass |
| Sound-hunter hearing range, quiet movement | `[ASSUMPTION] 4 m` | m | Whether slow movement is worth its cost |
| Sound-hunter hearing range, normal movement | `[ASSUMPTION] 10 m` | m | Baseline caution around sound packs |
| Sound-hunter hearing range, combat events | `[ASSUMPTION] 22 m` | m | Whether fighting pulls the whole room |
| Wall attenuation of sound range | `[ASSUMPTION] 50%` | % reduction per wall | Whether sound leaks through too many rooms |
| Dual-sense effective range | `[ASSUMPTION] max(active light range, sound range)` | m | Whether dual-sense archetypes are strictly dominant |
| Investigation search time at last stimulus | `[ASSUMPTION] 8 s` | s | Whether losing a chase feels fair |
| Pursuit grace period after stimulus stops | `[ASSUMPTION] 3 s` | s | Whether light toggling is exploitable |
| Stimulus debounce on repeated events | `[ASSUMPTION] 0.5 s` | s | Whether rapid hits jitter a pack between positions |
| Light-hunter range to an extinguished light | `[ASSUMPTION] 0 m` | m | Confirm no residual light detection |

## Interactions
| Feature | Direction | Contract |
|---|---|---|
| [Equipment](../equipment/design.md) | equipment → perception | Supplies light-emission state and gear noise modifiers |
| [Combat](../combat/design.md) | combat → perception | Supplies sound events and light-state changes |
| [Adventurer remains](../adventurer-remains/design.md) | remains → perception | Supplies search noise events |
| [Dungeon crawl](../dungeon-crawl/design.md) | dungeon crawl → perception | Supplies positions and wall occlusion for light and sound |
| [Wave director](../wave-director/design.md) | wave director ↔ perception | Supplies archetype mix and escape-state directive; receives awareness/pursuit state for pacing |
| [Co-op](../co-op/design.md) | co-op → perception | Later: how multiple players' light and sound stimuli combine is unresolved |

## Edge cases
- Player extinguishes light while a sound hunter is pursuing: the sound hunter keeps tracking noise; the light hunter drops to investigating at the last lit position.
- Player makes no sound and hides in darkness: unaware monsters stay on patrol, but [wave director](../wave-director/design.md) minor waves still spawn on timers so the dungeon cannot stall; the escape wave still pursues via the escape-state directive.
- Repeated identical sound events (melee cleave, repeated searches): debounce and re-place at the latest position rather than flip-flopping between two old points.
- Monster loses line of sight to the light around a corner: the light hunter investigates the last lit position instead of tracking through walls.
- Two competing stimuli (bright light nearby vs. loud fight farther away): dual sense picks the higher-priority or closer channel `[ASSUMPTION]`; there is no hidden priority override.
- Stimulus resolves inside solid geometry or outside dungeon bounds: clamp to the nearest valid position before investigating.
- Future co-op: `[ASSUMPTION]` whether multiple lights stack emission or use the brightest source is unresolved in [co-op](../co-op/design.md).

## Open questions
- [ASSUMPTION] Confirm all detection ranges, wall attenuation, search time, pursuit grace, and debounce values above.
- [ASSUMPTION] How many monsters of each archetype appear in a typical dungeon, and are archetypes visually distinguishable before they detect the player?
- [ASSUMPTION] Does dimming the light reduce detection continuously with radius, or in discrete lit / dimmed / extinguished steps?
- [ASSUMPTION] Can monsters communicate an alert to nearby packs (a shriek or howl sound event), or is aggro strictly individual?
- [ASSUMPTION] Does sound travel around corners with a fixed attenuation, or follow corridor path length?
- [ASSUMPTION] What happens when two equal-priority stimuli hit a dual-sense monster in the same frame?

## History
- 2026-12-24: designed.
- 2026-12-24: status set to `in progress` after MVP perception and monster code sync; `implementation.md` and `testing.md` added (D-008, D-010).
- 2026-12-24: monster bodies grounded and given player/pack/floor collision (D-013).
- 2026-12-24: live AI synced to rules 2–6 — light detection uses 18 / 6 m rather than the 8 / 2 m torch navigation radii, pursuit tracks the player while the stimulus persists, and escape pursuers can be shed.
- 2026-12-24: M1 confirmed no extra light-vs-sound detection cue; the player learns from monster behavior (D-016).
- 2026-12-25: packed live AI keeps the same sense rules while staggering think ticks for cave FPS (D-022).
