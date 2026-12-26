> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Equipment

**Status:** in progress · **Updated:** 2026-12-24 · [GDD](../../GDD.md) · [Implementation](implementation.md) · [Testing](testing.md)

Six equipment slots — **head, torso, left hand, right hand, legs, shoes** — that define what the player can survive, how loud they are, and how they see and are seen. Because dungeons are dark and monsters track light and sound, choosing gear is a tactical decision about visibility and noise as much as about protection and damage. Found items come primarily from [adventurer remains](../adventurer-remains/design.md).

> **MVP scope (2026-12-24):** starter loadout only — `left_hand` torch and `right_hand` short sword in a six-slot dictionary; item definitions, inventory, equip/unequip, and remains loot are unimplemented (see [Implementation](implementation.md) and D-011 in [GDD](../../GDD.md) §Decisions).

## Rules
1. Every equippable item occupies exactly one of the six named slots: head, torso, left hand, right hand, legs, shoes. There are no other slots in the first design.
2. Each item carries a slot, a set of stat modifiers, a noise profile, and optionally a light-emission profile or weapon profile. Equipping replaces the item in that slot and returns the previous item to the player's inventory; unequipping leaves the slot empty unless blocked by a rule below.
3. The player must have a light source equipped and active to navigate the dark dungeon. Whether a torch or lamp occupies left hand, right hand, or a dedicated light attachment is `[ASSUMPTION]` and listed in Open questions.
4. Light emission from equipped gear is the input to light-based monster detection: lit, dimmed/shielded, and extinguished states modulate the emitted radius; dimming or shielding is a player-controlled state of the equipped light.
5. Movement and action noise are modified by equipped gear — for example heavier torso or leg armor is louder, lighter footwear is quieter — and feed the sound events used by [monster perception](../monster-perception/design.md) and [combat](../combat/design.md).
6. Equipping from a found item happens at a corpse interaction (inventory or direct swap) with the same noise and time exposure as searching; see [adventurer remains](../adventurer-remains/design.md).
7. No crafting, upgrade forging, or durability loss is in scope for the first design; these are `[ASSUMPTION]` exclusions.

## Numbers
Every value below is a starting placeholder to be set before prototyping; none is settled.

| Name | Value | Unit | What to watch in playtests |
|---|---|---|---|
| Stat modifier ranges per slot | `[ASSUMPTION]` | points or % | Whether any slot is mandatory or ignorable |
| Noise modifier per item or armor class | `[ASSUMPTION]` | multiplier or m added | Whether quiet kits make stealth dominant |
| Light radius per light source tier | `[ASSUMPTION]` | m | Readability vs. enemy detection distance |
| Dimmed/shielded light radius | `[ASSUMPTION]` | m | Whether dimming is always strictly better |
| Torch light energy (lit / dimmed) | 4.4 / 1.04 — user-confirmed 2026-12-24, 20% dimmer than the 5.5 / 1.3 placeholders | — | Whether the dimmed state still reads as a clear brightness drop |
| Light fuel or burn duration | `[ASSUMPTION]` | s or none | Whether light scarcity drives the loop |
| Player carry / inventory capacity | `[ASSUMPTION]` | item count | Whether hoarding found gear stalls exploration |
| Equip or swap time | `[ASSUMPTION]` | s | Whether swapping mid-chase is a free action |

## Interactions
| Feature | Direction | Contract |
|---|---|---|
| [Adventurer remains](../adventurer-remains/design.md) | remains → equipment | Supplies discovered items mapped to the six slots |
| [Combat](../combat/design.md) | equipment → combat | Supplies damage, reach, protection, stamina and swing-noise modifiers |
| [Monster perception](../monster-perception/design.md) | equipment → perception | Supplies current light-emission state and gear noise modifiers |
| [Dungeon crawl](../dungeon-crawl/design.md) | dungeon → equipment | Darkness gating requires a light source to advance safely |

## Edge cases
- Unequipping the only light source inside an unlit area: `[ASSUMPTION]` blocked, or allowed with an immediate visibility penalty and a warning; must not soft-lock movement.
- Both hand slots filled with weapons while a hand-held light is required: `[ASSUMPTION]` one-handed weapon restriction or a separate light attachment resolves the conflict.
- Swapping equipment while attacking, dodging, or being hit: `[ASSUMPTION]` locked during action windup, or allowed with a brief recovery.
- Inventory full when searching a body: `[ASSUMPTION]` drop-to-pickup prompt, leave item, or auto-replace.
- Two items in the same slot with opposing light or noise effects: last-equipped wins; no hidden stacking.
- Zero or negative resulting stat after modifiers: clamp to `[ASSUMPTION]` minimum so the player is never immobilized by gear.

## Open questions
- [ASSUMPTION] Which slot holds the equipped light source: left hand, right hand, or a dedicated light attachment outside the six slots?
- [ASSUMPTION] Can the player carry a backup light in inventory and swap it in darkness, and how long does that take?
- [ASSUMPTION] Are two-handed weapons allowed, and if so do they preclude a hand-held light?
- [ASSUMPTION] Do light sources burn fuel, have limited charges, or last indefinitely?
- [ASSUMPTION] Are items indistinguishable by rarity tiers, or is there a rarity system with `[ASSUMPTION]` drop weights?
- [ASSUMPTION] Do equipment stats change health/stamina pools directly, or only derived combat numbers?
- [ASSUMPTION] Are heavy armor and quiet movement mutually exclusive, or can specialized light armor provide both protection and silence?

## History
- 2026-12-24: designed.
- 2026-12-24: status set to `in progress` after MVP starter-loadout and torch-state code sync; `implementation.md` and `testing.md` added (D-011).
- 2026-12-24: torch light energies confirmed by the user at 4.4 lit / 1.04 dimmed (20% dimmer than the 5.5 / 1.3 placeholders); light radii, range multiplier, and perception ranges unchanged.
