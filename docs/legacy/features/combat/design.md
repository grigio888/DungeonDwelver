> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Combat

**Status:** in progress · **Updated:** 2026-12-24 · [GDD](../../GDD.md) · [Implementation](implementation.md) · [Testing](testing.md)

Over-the-shoulder melee fighting in a dungeon packed with enemies. A fair duel is a losing proposition against a pack, so light and noise are tactical levers: dim or shield your light and move quietly to slip past a group or set up a first strike, then commit to melee only on terms you chose. Serves the core pillar of enemy density as a survival threat and the light-based stealth fantasy.

> **MVP state (2026-12-24):** all core actions implemented against starter gear; see [Implementation](implementation.md) and D-008, D-011 in [GDD](../../GDD.md) §Decisions.

## Rules
1. Player melee actions are light attack, heavy attack, block/parry, and dodge, all performed from the over-the-shoulder camera with a forward-facing strike arc. Attacks consume stamina; blocking and dodging consume stamina or have a recovery window.
2. Every melee action emits a **sound event** (swing, impact, block, parry) with a radius determined by the action and worn gear. Sound events are consumed by [monster perception](../monster-perception/design.md); light hunters additionally react to the player's current light emission.
3. The player's equipped light has three deliberate states: **lit**, **dimmed/shielded**, and **extinguished**. Dimming reduces emitted light and enemy detection range while also reducing the player's own visibility; extinguishing removes light detection entirely but leaves navigation in darkness. Any attack while dimmed still emits its normal sound event.
4. Striking an enemy that has not detected the player (from behind, from darkness, or out of its sense range) is a **stealth strike** with a damage or stagger advantage. The strike immediately alerts the target and emits a sound event that can pull nearby packs.
5. Once detected, survival depends on creating separation: break line of sight, cut light, stop making noise, and relocate before the pack converges. Standing and trading with a full pack is intended to be lethal rather than a sustainable tactic.
6. [Equipment](../equipment/design.md) supplies the weapon's reach, damage and swing noise, the armor's protection and movement noise, and the light source's emission and handling. No separate combat skill tree: gear and player execution are the only inputs.

## Numbers
Every value below is a starting placeholder to be set before prototyping; none is settled.

| Name | Value | Unit | What to watch in playtests |
|---|---|---|---|
| Player health | `[ASSUMPTION]` | HP | How many pack hits end a run |
| Stamina pool and regeneration | `[ASSUMPTION]` | points, points/s | Whether disengaging is viable |
| Light / heavy attack damage | `[ASSUMPTION]` | damage | TTK on a single basic enemy |
| Attack reach and forward arc | `[ASSUMPTION]` | m, degrees | Whiff rate in over-the-shoulder view |
| Attack windup and recovery | `[ASSUMPTION]` | s | Readability and punish timing |
| Dodge duration and invulnerability | `[ASSUMPTION]` | s | Whether dodging replaces positioning |
| Block damage mitigation and parry window | `[ASSUMPTION]` | %, s | Whether parrying a pack is degenerate |
| Stealth strike damage / stagger advantage | `[ASSUMPTION]` | ×, s | Whether ambush is worth the setup |
| Sound radius per action (walk, sprint, swing, impact, block, parry) | `[ASSUMPTION]` | m | Whether stealth and melee coexist |
| Dim / relight / extinguish delay | `[ASSUMPTION]` | s | Whether toggling light mid-chase is exploitable |
| Maximum enemies cleaved per swing | `[ASSUMPTION]` | count | Whether crowd control trivializes density |

## Interactions
| Feature | Direction | Contract |
|---|---|---|
| [Monster perception](../monster-perception/design.md) | combat → perception | Emits light-emission state and sound events with position and radius |
| [Equipment](../equipment/design.md) | equipment → combat | Supplies weapon, armor and light attributes that gate or modify every combat number above |
| [Wave director](../wave-director/design.md) | wave director → combat | Raise concurrent pack pressure during the escape phase, making disengagement the primary combat goal |

## Edge cases
- Dimming or extinguishing light while already detected: reduces further light-based tracking but does not erase existing aggro; handled by [monster perception](../monster-perception/design.md).
- Stamina at zero mid-swing or mid-block: `[ASSUMPTION]` attack completes with weakened effect or is interrupted, and guard breaks; must be readable within the action itself.
- Multiple attackers landing in the same frame: `[ASSUMPTION]` damage ordering and hit-stop cap to avoid one-frame unavoidable death.
- Stealth strike on a target already alerted by another player or enemy: `[ASSUMPTION]` no stealth bonus once the target's alert state is raised.
- Player death mid-attack or mid-dim: no sound event after death, light state freezes or extinguishes `[ASSUMPTION]`.
- Swing cleave into a packed group: capped by maximum enemies per swing above so one attack cannot delete a wave.

## Open questions
- [ASSUMPTION] Is blocking a directional parry-timed mechanic, a hold-to-block damage reducer, or both?
- [ASSUMPTION] Does stamina exist as a resource bar, or are attacks gated only by animation recovery?
- [ASSUMPTION] Can the player attack while holding a hand-held light, and does attacking force the light to flare, drop, or stay lit?
- [ASSUMPTION] Is there a dedicated stealth state (crouch) with separate speed and noise, or only light discipline plus movement speed?
- [ASSUMPTION] How lethal should a single pack engagement be (target time-to-death when surrounded)?
- [ASSUMPTION] Does the over-the-shoulder camera lock onto a target, stay free-aim, or offer both?
- [ASSUMPTION] Are all combat numbers above to be moved into external data files before the first prototype?

## History
- 2026-12-24: designed.
- 2026-12-24: status set to `in progress` after MVP melee and sound-event code sync; `implementation.md` and `testing.md` added (D-008, D-011).
- 2026-12-24: any strike now alerts the target, matching rule 4.
