> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Co-op

**Status:** idea · **Updated:** 2026-12-24 · [GDD](../../GDD.md)

Placeholder for a future 2–4 player cooperative mode after the single-player loop works. No technical design is settled here. The intent is to keep the same packed-dungeon premise: a shared task draws the party into the dungeon, the pre-placed groups and periodic waves challenge them together, and the escape surge turns extraction into a coordination problem.

## Scope intent
- **Shared quest and objective:** the party enters for the same task and completes the same objective before the escape phase; whether objectives and exits are shared or per-player is unresolved.
- **Shared wave escalation:** the [wave director](../wave-director/design.md) escalates for the group once the objective is secured, so size and density must account for party size.
- **Per-player light and equipment:** each player keeps their own six-slot [equipment](../equipment/design.md) loadout and their own light state, so one player's light or noise can draw monsters onto another — the tactical core of the mode.
- **Shared world interactions:** [adventurer remains](../adventurer-remains/design.md) and other dungeon discoveries must work for multiple players without loot duplication or griefing.
- **Authority boundary:** who owns hit validation, perception events, wave spawns, and loot rolls is deliberately unresolved and will be decided with the architecture before implementation.

## Open questions
- [ASSUMPTION] Is co-op online, local, or both, and how many players (2–4) are supported at launch of the mode?
- [ASSUMPTION] What is the authority model — peer host, dedicated server, or another split — and which events are client-predicted?
- [ASSUMPTION] Does a shared light pool exist, or is every player's light independent?
- [ASSUMPTION] Are sound and light detections attributed per player, or to the party as one blended signal?
- [ASSUMPTION] How does wave density and enemy health scale with party size?
- [ASSUMPTION] Who owns items from [adventurer remains](../adventurer-remains/design.md): first searcher, per-player instances, or shared inventory?
- [ASSUMPTION] Are there downed/revive rules, and what happens when one player dies during the escape wave?
- [ASSUMPTION] Can the party split up in the dungeon, and how does quest completion handle separated players?
- [ASSUMPTION] Does [combat](../combat/design.md) include friendly-fire or friendly-block interactions?

## History
- 2026-12-24: idea placeholder recorded.
