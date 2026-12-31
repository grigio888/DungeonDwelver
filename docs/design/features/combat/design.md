# Combat

**Status:** designed · **Updated:** 2026-12-31 · [GDD](../../GDD.md)

## Overview
Over-the-shoulder melee fighting in a dungeon packed with enemies. A fair duel is a losing proposition against a pack, so light and noise are tactical levers: dim or shield your light and move quietly to slip past a group or set up a first strike, then commit to melee only on terms you chose. Serves *Density is the identity* and *Sound is a weapon and a tell*.

## Player Fantasy
A disciplined blade in the dark: the player feels clever for engineering an ambush and punished for trading hits with a pack. Every swing is also a decision about who hears it.

## Detailed Rules
1. Player melee actions are light attack, heavy attack, block/parry, and dodge, performed from the over-the-shoulder camera with a forward-facing strike arc. Attacks consume stamina; blocking and dodging consume stamina or carry a recovery window.
2. Every melee action emits a **sound event** (swing, impact, block, parry) with a radius determined by the action and scaled by the worn gear's noise multiplier (owned by [equipment](../equipment/design.md)). Sound events are consumed by [monster-perception](../monster-perception/design.md).
3. The player's equipped light has three deliberate states: **lit**, **dimmed/shielded**, and **extinguished** (states owned by [equipment](../equipment/design.md)). Dimming reduces emitted light and leaves the player only barely visible to enemies while also reducing the player's own visibility; extinguishing leaves the player unlit unless a placed light reaches them, and leaves navigation unsafe (D-001: impaired, not run-ending). Enemy sight follows [monster-perception](../monster-perception/design.md) rule 2 (D-012). Any attack while dimmed still emits its normal sound event.
4. Striking an enemy that is unaware or investigating (curious), not in direct pursuit, is a **stealth strike** (D-014). Every stealth strike is a **critical hit** (D-027): `[ASSUMPTION] 3×` the normal damage of the attack used, plus a `[ASSUMPTION] 1 s` stagger. There is no instant-kill rule: tougher enemies survive, staggered. Every eligible enemy the swing hits (up to the cleave cap) is critically hit, light or heavy. Heavy attacks and parries stagger (D-026); a non-critical light attack does not. The strike immediately alerts a surviving target and emits a sound event that can pull nearby packs, whose reactions follow perception's evaluation timing.
5. Once detected, survival depends on creating separation: break line of sight or leave the enemy's view, cut the torch and leave placed light, stop making noise, and relocate before the pack converges. Standing and trading with a full pack is intended to be lethal.
6. During the escape surge (D-002), disengagement is the primary combat goal: the surge is sheddable early via light/sound discipline but ramps with delay, so fighting longer compounds pressure.
7. Swapping to a two-hand weapon stows the light (D-003, owned by [equipment](../equipment/design.md)): attacking without a light is a real tactical cost. Extraction never requires a lit torch (rule owned by [dungeon-crawl](../dungeon-crawl/design.md)).
8. [Equipment](../equipment/design.md) supplies the weapon's reach, damage, and swing noise, the armor's protection and movement noise, and the light's emission and handling. No combat skill tree: gear and player execution are the only inputs.

### Group combat (D-019 to D-023)
9. **Separation.** Awake enemies push each other apart with a soft steering force, not physics collision. It never overrides pathfinding or pushes anyone off the navmesh. Staggered or attacking enemies are not moved but still push. Crowded enemies queue rather than jitter. Spacing: goblin `[ASSUMPTION] 1.0 m`, spider `[ASSUMPTION] 1.4 m`, dog `[ASSUMPTION] 1.2 m`; a dog gives way sideways. Only same-level neighbours count ([monster-perception](../monster-perception/design.md) rule 12).
10. **Attack tokens.** Flanking and attacking apply in direct pursuit while the player is perceived; otherwise the enemy goes to the last known position. At most `[ASSUMPTION] 3` enemies hold attack tokens at once: goblins up to `[ASSUMPTION] 2`, spiders up to `[ASSUMPTION] 2`, dogs up to `[ASSUMPTION] 1`. Others hold at about `[ASSUMPTION] 3 m`.
11. **Slots.** Up to `[ASSUMPTION] 8` slots on a `[ASSUMPTION] 1.8 m` ring around the player, on the same level. Drop a slot that is off the navmesh or whose path is longer than `[ASSUMPTION] 2×` the straight distance.
    - Goblin: front and sides; rear only when `[ASSUMPTION] 3` or more goblins take part.
    - Spider: rushes the noise position; no flanking.
    - Dog: circles to the rear, growls for `[ASSUMPTION] 0.6 s`, then lunges.
12. **Escape gap (D-020).** A gap of `[ASSUMPTION] 90°` in the ring takes no slots or holding positions while exploring and early in the escape, then closes to full encirclement as the escape drags on (see Formulas). The gap overrides species slot preferences `[ASSUMPTION]`. It is centred on the route to extraction during the escape, and opposite the first attacker while exploring `[ASSUMPTION]`.
13. **Off-camera attacks (D-021)** are allowed with warning: an audio cue and a wind-up `[ASSUMPTION] 50%` longer. The cue is for the player and is not a perception stimulus `[ASSUMPTION]`.
14. **Chase speed (D-022).** Goblin `[ASSUMPTION] 6 m/s`, spider `[ASSUMPTION] 7 m/s`, dog `[ASSUMPTION] 8 m/s`, all below player sprint. **Code mismatch:** `scripts/movement_config.gd` still sets one enemy chase speed of `[ASSUMPTION] 10 m/s`.
15. **Body blocking (D-023).** Enemies block the player's movement; a dodge passes through them.

## Formulas
- **Transitive sound-cost balance** (emission radii, owned here; detection side owned by [monster-perception](../monster-perception/design.md)): `effective_radius = base_radius × gear_noise_multiplier`. Base radii `[ASSUMPTION]`: walk 4 m, sprint 10 m, swing 10 m, impact 22 m, block 8 m, parry 14 m. Transitive chain: impact > parry > sprint = swing > block > walk — louder actions buy tactical value (damage, alert control) at aggro cost, so no single action is both cheapest and strongest.
- Stagger (D-026, D-027): heavy attack or parry `[ASSUMPTION] 1.5 s`; light stealth critical `[ASSUMPTION] 1 s`; non-critical light attack none. A heavy stealth critical staggers `[ASSUMPTION] 1.5 s`.
- Clash rule (D-028): when multiple values clash, the highest is used; durations do not add. Stacking modifiers, such as gear noise multipliers, are not a clash `[ASSUMPTION]`.
- Stealth critical (D-027): `damage = base_damage × 3` `[ASSUMPTION]`: light `[ASSUMPTION] 66`, heavy `[ASSUMPTION] 108`; not available once the target is in direct pursuit.
- Escape gap (D-020), with `e` = time since the escape began and `T` = the difficulty's overwhelm time (`[ASSUMPTION] 60–120 s`): `gap = 90° × clamp((T − e) / (0.5 × T), 0, 1)` `[ASSUMPTION]`. It stays fully open until `[ASSUMPTION] 0.5 × T` and is closed at `[ASSUMPTION] T`.
- Off-camera wind-up: `base_windup × 1.5` `[ASSUMPTION]`.
- Damage and TTK: player light-attack damage `[ASSUMPTION] 22`, heavy-attack damage `[ASSUMPTION] 36`, standard enemy health `[ASSUMPTION] 66` → time-to-kill of `[ASSUMPTION] 3` light or `[ASSUMPTION] 2` heavy hits, so any stealth critical kills a standard enemy; player health `[ASSUMPTION] 100`.
- Stamina: pool `[ASSUMPTION] 100`, regeneration `[ASSUMPTION] 15 pts/s`, costs light attack `[ASSUMPTION] 15`, heavy attack `[ASSUMPTION] 25`, dodge `[ASSUMPTION] 20` `[ASSUMPTION]`.
- Cleave: a swing hits at most `[ASSUMPTION] 3` targets inside the forward arc and reach.

## Edge Cases
- Late encirclement plus body blocking can trap the player; a dodge is then the only way out, and it needs stamina (known risk).
- A dodge that would end inside an enemy places the player at the nearest free navmesh position `[ASSUMPTION]`.
- No free slot, or no attack token: the enemy holds or queues without jittering.
- Dimming or extinguishing the torch while already detected: does not erase existing aggro at once. A sight pursuit persists while the player stays visible or barely visible in view, then follows the pursuit grace ([monster-perception](../monster-perception/design.md)).
- Stamina at zero mid-swing or mid-block: `[ASSUMPTION]` the action completes weakened or is interrupted, and guard breaks; readable within the action itself.
- Multiple attackers landing in the same frame: `[ASSUMPTION]` damage ordering and hit-stop cap prevent one-frame unavoidable death.
- Stealth strike on a target alerted by another source (including a call): the critical still applies while it is only investigating; none once it is in direct pursuit (D-014).
- Player death mid-attack or mid-dim: no sound event after death; the light state freezes or extinguishes `[ASSUMPTION]`.
- Swing cleave into a packed group: capped by the maximum enemies per swing so one attack cannot delete a wave.

## Dependencies
| Feature | Direction | Contract |
|---|---|---|
| [monster-perception](../monster-perception/design.md) | combat → perception | Emits the torch light state and sound events with position and radius |
| [equipment](../equipment/design.md) | equipment → combat | Supplies damage, reach, protection, stamina, swing-noise, and light modifiers; owns the left-hand light rule (D-003) |
| [wave-director](../wave-director/design.md) | wave director → combat | Raises concurrent pack pressure during escape; disengagement is the goal (D-002) |
| [dungeon-crawl](../dungeon-crawl/design.md) | dungeon crawl ↔ combat | Camera frames melee and light controls; extraction is torch-optional |

## Tuning Knobs
All values `[ASSUMPTION]`.

| Knob | Category | Starting value | Intended range | Why |
|---|---|---|---|---|
| Sound radii (walk/sprint/swing/impact/block/parry) | feel | `[ASSUMPTION] 4/10/10/22/8/14 m` | ±40% | Stealth and melee must coexist |
| Stealth critical multiplier / light-crit stagger | feel | `[ASSUMPTION] ×3 / 1 s` | TBD | Ambush must be worth the setup |
| Heavy and parry stagger | feel | `[ASSUMPTION] 1.5 s` | 1–2 s | Committed actions buy control |
| Light / heavy damage | curve | `[ASSUMPTION] 22 / 36` | — | Light critical still kills a standard enemy |
| Attack tokens, total | gate | `[ASSUMPTION] 3` | TBD | A pack stays readable |
| Separation spacing goblin / spider / dog | feel | `[ASSUMPTION] 1.0 / 1.4 / 1.2 m` | TBD | Enemies do not stack |
| Slot ring radius / count | feel | `[ASSUMPTION] 1.8 m / 8` | TBD | Surrounding without crowding |
| Escape gap / closing start | curve | `[ASSUMPTION] 90° / 0.5 × T` | TBD | Early escape stays outplayable (D-002) |
| Chase speed goblin / spider / dog | feel | `[ASSUMPTION] 6 / 7 / 8 m/s` | below sprint | The player can outrun a pack |
| Player health / enemy health | curve | `[ASSUMPTION] 100 / 66` | — | Sets pack lethality and 3-hit TTK |
| Stamina pool / regen / costs | curve | `[ASSUMPTION] 100 / 15 / 15–25` | — | Disengaging must be viable |
| Cleave cap | gate | `[ASSUMPTION] 3` | 2–4 | Crowd control must not trivialize density |
| Attack reach / forward arc | feel | `[ASSUMPTION]` | TBD | Whiff rate in over-the-shoulder view |
| Windups, dodge, block/parry windows | feel | `[ASSUMPTION]` | TBD | Readability and punish timing |

## Acceptance Criteria
- [ ] Enemies keep separation without physics collision or leaving the navmesh, and no more than `[ASSUMPTION] 3` hold attack tokens (D-019) *(not met: not implemented)*
- [ ] The escape gap stays open early and closes late (D-020); off-camera attacks warn (D-021); enemies block the player and dodge passes through (D-023) *(not met: not implemented)*
- [ ] Every eligible enemy in a swing (cleave cap) takes a `[ASSUMPTION] 3×` critical, light or heavy; not in direct pursuit (D-014, D-027) *(not met: not implemented; the attack is an animation with no hit or damage)*
- [ ] Stagger durations follow D-026 and D-027 and never add; the highest applies (D-028) *(not met: not implemented)*
- [ ] Cleave is capped at the maximum target count and excludes behind-arc and out-of-reach targets *(not met: not implemented; the attack is an animation with no hit or damage)*
- [ ] Every sound event's effective radius scales with the gear noise multiplier *(not met: not implemented; no sound events)*
- [ ] Stamina costs, regeneration, and the pool behave per the formulas *(not met: not implemented)*
- [ ] Early escape surges are sheddable via light/sound discipline while pressure ramps with delay (D-002) *(not met: not implemented; needs playtest)*