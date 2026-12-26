> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Adventurer remains

**Status:** designed · **Updated:** 2026-12-24 · [GDD](../../GDD.md)

Dead bodies of other adventurers placed throughout the dungeon. Searching them is the primary way the player finds equippable gear for the six [equipment](../equipment/design.md) slots, and each body tells a quiet, Grim-dark story through posture, scattered belongings, and what killed its owner — environmental storytelling rather than authored lore dumps. A body is also a risk/reward beat: the search costs time and makes noise in a dungeon already full of enemies, and becomes an acute gamble once the escape wave begins.

## Rules
1. Bodies are static world objects placed along and off the [dungeon crawl](../dungeon-crawl/design.md) route, including side pockets that reward detours away from the safest path.
2. The player interacts with a body to search it. Searching takes `[ASSUMPTION]` time and emits a `[ASSUMPTION]` noise event; [monster perception](../monster-perception/design.md) consumes that event like any other player-made sound.
3. A search yields zero to several equippable items, each mapped to one of the six slots in [equipment](../equipment/design.md). A body may also yield a light source if that is a separate item type. Exact item counts and rarity weights are `[ASSUMPTION]`.
4. A body can be searched once; after that it is marked looted and shows no further interaction prompt. Loot is generated at placement or first search using `[ASSUMPTION]` deterministic seeding.
5. Remains convey how previous parties died through staging and the condition of their gear — for example a dropped light, a weapon still in hand, or a body clustered with others — giving the player diegetic cues about local threats without explicit tutorial text.
6. During the escape phase, remains remain searchable, so stopping to upgrade gear directly trades against the [wave director](../wave-director/design.md) pressure to leave the dungeon quickly.

## Numbers
Every value below is a starting placeholder to be set before prototyping; none is settled.

| Name | Value | Unit | What to watch in playtests |
|---|---|---|---|
| Bodies placed per dungeon | `[ASSUMPTION]` | count | Whether detours feel worthwhile or mandatory |
| Search duration | `[ASSUMPTION]` | s | Whether searching during escape is ever rational |
| Search noise radius | `[ASSUMPTION]` | m | Whether bodies become aggro traps |
| Items per body | `[ASSUMPTION]` | min–max count | Whether any slot stays permanently empty |
| Rarity weights and slot distribution | `[ASSUMPTION]` | weights | Whether upgrades feel earned or random |
| Share of bodies carrying a light source | `[ASSUMPTION]` | % | Whether light scarcity eases too fast |
| Chance of a body yielding no usable item | `[ASSUMPTION]` | % | Whether empty searches feel punishing or atmospheric |

## Interactions
| Feature | Direction | Contract |
|---|---|---|
| [Equipment](../equipment/design.md) | remains → equipment | Produces items with slot, stats, light and noise attributes |
| [Dungeon crawl](../dungeon-crawl/design.md) | dungeon → remains | Places bodies along main route and optional side pockets |
| [Wave director](../wave-director/design.md) | wave director → remains | Escape escalation raises the cost of delaying to search |
| [Monster perception](../monster-perception/design.md) | remains → perception | Search emits a localized sound event |

## Edge cases
- Player is attacked or killed mid-search: `[ASSUMPTION]` search aborts with no loot, or completes and then applies damage; loot state must never duplicate.
- Inventory is full when loot is found: `[ASSUMPTION]` allow direct equip-into-slot, drop-to-replace, or leave item on the body.
- Body placed in a dark pocket with no light source found yet: ensure the body is discoverable by touch/interaction prompt within `[ASSUMPTION]` range so it cannot become a hidden soft-lock.
- Body already looted: no repeat sound event, no repeat prompt, no duplicate items.
- Body adjacent to a pre-placed enemy pack: `[ASSUMPTION]` either intentional bait staging or a placement rule forbidding unavoidable aggro on interaction.
- Future co-op: `[ASSUMPTION]` per-player loot ownership vs. shared corpse pool; unresolved in [co-op](../co-op/design.md).

## Open questions
- [ASSUMPTION] Are items bound to specific named bodies (curated), rolled from tables, or a mix?
- [ASSUMPTION] Should a body ever give a strictly better item than the player currently has, or only sidegrades that change light/noise trade-offs?
- [ASSUMPTION] Does searching require kneeling or holding an input, and can the player cancel instantly?
- [ASSUMPTION] Do bodies include any consumables, keys, or quest items, or strictly equippable six-slot gear?
- [ASSUMPTION] How much narrative text, if any, appears on search (one line, an item description, or none — pure staging)?
- [ASSUMPTION] Can the same body type or staging repeat across dungeons, or are bodies unique per run?

## History
- 2026-12-24: designed.
