# Equipment

**Status:** designed · **Updated:** 2026-12-31 · [GDD](../../GDD.md)

## Overview
Six equipment slots — **head, torso, left hand, right hand, legs, shoes** — that define what the player can survive, how loud they are, and how they see and are seen. Because dungeons are dark and monsters see lit players and track sound, choosing gear is a tactical decision about visibility and noise as much as about protection and damage. Items come primarily from [adventurer remains](../adventurer-remains/design.md). The torch occupies the left hand (D-003).

## Player Fantasy
A scavenger in a dead world: everything you wear was someone else's last belongings. Gear is not stat padding — it is a statement about how you move through the dark and how loud you are.

## Detailed Rules
1. Every equippable item occupies exactly one of the six slots: **head, torso, left hand, right hand, legs, shoes**. One item per slot; swapping replaces the current item, which drops to the ground or stows per rules 4 and 8.
2. Items provide stat modifiers (protection, damage, reach, stamina), noise modifiers (movement and swing noise multipliers), and — for light sources — emission states and radii. All values are owned in Formulas below.
3. **Left-hand rule (D-003):** the torch occupies the **left_hand** slot. The left hand can hold a light source or a one-handed weapon/shield, never both.
4. **Two-hand weapon stow (D-003):** equipping a two-hand weapon in the right hand **drops or stows the light** from the left hand. The player fights without a light until the torch is re-equipped — a real tactical cost (visibility loss per [dungeon-crawl](../dungeon-crawl/design.md) D-001, no run-ending penalty).
5. **Light states:** a carried light has three deliberate states — **lit** (full emission), **dimmed/shielded** (reduced emission; the player is only barely visible to enemies; enough light to move), and **extinguished** (no emission). Cycling states is a player action; states are consumed by [monster-perception](../monster-perception/design.md) and [combat](../combat/design.md).
6. **Gear noise multiplier:** worn gear scales all emitted sound events (movement, swings, impacts, blocks, parries) by a multiplier owned by the item; base emission radii are owned by [combat](../combat/design.md).
7. Found items come from [adventurer remains](../adventurer-remains/design.md); the six-slot model means every body is a potential upgrade in one slot, and equipping mid-run is a real decision (time cost, slot choice).
8. Swap time: equipping or stowing takes a `[ASSUMPTION]` short action time during which the player is vulnerable; this makes mid-combat gear swaps a commitment.

## Formulas
- **Light emission radii** (navigation/emission side; detection ranges are owned by [monster-perception](../monster-perception/design.md)): lit `[ASSUMPTION] 8 m`, dimmed `[ASSUMPTION] 2 m`, extinguished `[ASSUMPTION] 0 m`. These feed the usable visibility radius formula in [dungeon-crawl](../dungeon-crawl/design.md).
- **Gear noise multiplier:** `effective_radius = base_radius(action) × gear_noise_multiplier`, where base radii are owned by [combat](../combat/design.md). Starting values: light armor `[ASSUMPTION] ×0.8`, heavy armor `[ASSUMPTION] ×1.2`, quiet shoes `[ASSUMPTION] ×0.7`, heavy boots `[ASSUMPTION] ×1.3`.
- **Stat modifiers:** protection reduces incoming damage by a `[ASSUMPTION]` percentage per piece; damage/reach/stamina modifiers are per-item `[ASSUMPTION]` values. All range from placeholder until the progression form is confirmed.
- **Light fuel/burn:** a torch consumes fuel over time `[ASSUMPTION]`; at zero fuel it extinguishes. Re-lighting or replacing is an action. Fuel values `[ASSUMPTION]` placeholders.
- **Carry capacity:** the player carries a `[ASSUMPTION]` limited number of items; overload slows movement and increases noise `[ASSUMPTION]`.

## Edge Cases
- Two-hand weapon equipped with no light in the left hand: nothing to stow; the rule is a no-op.
- Light extinguished by fuel burn mid-room: per D-001 the run continues with impaired sight; no run-ending penalty, no hard clamp.
- Dropping a stowed torch: the stowed light remains in inventory until re-equipped; it is not lost.
- Equipping a two-hand weapon mid-swing: `[ASSUMPTION]` the swap completes after the current action; no interruption exploit.
- Identical items in the same slot: swapping replaces; the dropped item stays at the swap position and is retrievable.
- Noise multiplier stacking across multiple pieces: `[ASSUMPTION]` multipliers multiply, not add, so heavy armor + heavy boots compound — a deliberate loud-build choice.

## Dependencies
| Feature | Direction | Contract |
|---|---|---|
| [adventurer-remains](../adventurer-remains/design.md) | remains → equipment | Supplies found items for the six slots |
| [combat](../combat/design.md) | equipment → combat | Supplies damage, reach, protection, stamina, swing-noise, and light modifiers; owns the left-hand light rule (D-003) |
| [monster-perception](../monster-perception/design.md) | equipment → perception | Supplies light-emission state and gear noise modifiers |
| [dungeon-crawl](../dungeon-crawl/design.md) | equipment → dungeon crawl | Supplies the light source, its state, and emission radii; extraction is torch-optional |
| [quest-loop](../quest-loop/design.md) | equipment → quest loop | Light-source requirement gates navigation; loot-loss rules apply to carried gear |

## Tuning Knobs
All values `[ASSUMPTION]`.

| Knob | Category | Starting value | Intended range | Why |
|---|---|---|---|---|
| Light emission, lit / dimmed / extinguished | feel | `[ASSUMPTION] 8 / 2 / 0 m` | 6–12 / 1–4 / 0 | Dimming must be a usable bypass, not a coin flip |
| Gear noise multipliers | curve | `[ASSUMPTION] ×0.7–1.3` | ×0.5–1.5 | Quiet vs. loud builds must be real choices |
| Stat modifier ranges | curve | `[ASSUMPTION]` | TBD | No slot may become strictly dominant |
| Light fuel / burn rate | curve | `[ASSUMPTION]` | TBD | Torch duration must pressure route choice |
| Carry capacity | gate | `[ASSUMPTION]` | TBD | Scavenging must involve trade-offs, not hoarding |
| Swap time | feel | `[ASSUMPTION]` | TBD | Mid-combat swaps must be a commitment |

## Acceptance Criteria
- [ ] Each equippable item occupies exactly one of the six slots and replaces the current item on swap *(not met: not implemented; no inventory or slots)*
- [ ] The torch occupies left_hand; equipping a two-hand weapon stows the light with a real visibility cost (D-003) *(partial: the levels have a torch in the left hand that L lights and puts out; no two-hand weapons exist)*
- [ ] Light states (lit / dimmed / extinguished) emit the defined radii and are consumed by perception and combat *(partial: lit and extinguished exist on the player; no dimmed state, and no perception or combat uses them)*
- [ ] Gear noise multipliers scale all emitted sound events per the formula *(not met: not implemented; no sound events)*
- [ ] Found items from remains equip into the six slots mid-run *(not met: not implemented; no remains loot or slots)*