> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Dungeon crawl

**Status:** in progress · **Updated:** 2026-12-25 · [GDD](../../GDD.md) · [Implementation](implementation.md) · [Testing](testing.md)

All-3D, dark medieval Grimm dungeons seen from an over-the-shoulder third-person camera. Darkness is impassable without an equipped light, and the same light that lets you read a corridor makes you visible to its packed enemy population; navigation, stealth, and crowd survival are one continuous decision. Serves **Light is a lifeline and a beacon**, **Density is the identity**, and **The dungeon equips you**.

> **M1 state (2026-12-25):** one fixed-seed natural-rock cave with a generated faceted mesh, procedural noise, occlusion hiding, and carried torch. Camera pull-in/fade, HUD plus world tells, stronger chalice/exit glows, and no map are in code (D-015, D-016, D-020, D-021). See [Implementation](implementation.md) and D-006–D-009 in [GDD](../../GDD.md) §Decisions.

## Rules
1. The dungeon is fully 3D and viewed from an over-the-shoulder third-person camera; movement, melee, and the character's facing are oriented from that view ([combat](../combat/design.md)).
2. A light source must be equipped and active to enter and advance through unlit space. Without it, forward navigation is blocked or restricted to a short step-out distance — never an unplayable soft-lock; see Edge cases. Which equipment slot holds the light is owned by [equipment](../equipment/design.md).
3. The active light defines the player's usable visibility radius: layout, enemies, and [adventurer remains](../adventurer-remains/design.md) outside it are unreadable except for `[ASSUMPTION]` faint silhouette cues near the edge. The same emission feeds light-based detection in [monster perception](../monster-perception/design.md).
4. Dimming or shielding the light shrinks the visibility radius and enemy detection range while keeping enough light to move; full light maximizes sight and detection. Extinguishing removes light detection but leaves navigation unsafe. Light states and toggle delays are owned by [combat](../combat/design.md) and [equipment](../equipment/design.md).
5. Layouts are built for enemy density: interconnected rooms, chokepoints, and side pockets sized so pre-placed groups ([wave director](../wave-director/design.md)) can converge, while preserving alternate routes for light/sound stealth. Dead adventurers' bodies are static environmental landmarks along the main route and in side pockets ([adventurer remains](../adventurer-remains/design.md)).
6. Spatial readability under limited light is a hard requirement: floor edges, walls, interactable bodies, the objective, and the extraction zone must read inside the active light radius; occlusion of distant threats around corners is intentional. M1 uses no map or compass. The chalice has a stronger diegetic glow, and the extraction beacon lights after pickup (D-016). Glow and beacon energies stay `[ASSUMPTION]`.
7. Each dungeon hosts one task's objective and one extraction zone selected by [quest loop](../quest-loop/design.md); the extraction zone is reachable from the objective under escape-wave pressure.
8. M1 shows a thin HUD plus world tells for health, stamina, light state, and objective/escape (D-016). HUD layout and tell details stay `[ASSUMPTION]`.
9. The cave uses the shared ACES visual rig (D-019): ACES tone mapping, HDR bloom, SSAO on, volumetric fog from a `FogVolume` with global density 0, and one shadow-casting directional key. Point-light shadows stay off. Visual toggles respect the authored SSAO/fog intent stored as Environment meta.
10. Procedural noise adds two-scale rock and character detail when the persisted toggle is On (D-020). Default is On.
11. The play camera draws only rock, monsters, and props it can see through cave rock. Hidden monsters keep AI, physics, animation, and perception (D-021).

## Numbers
Every value below is a starting placeholder to be set before prototyping; none is settled. Source-specific radii are owned by [equipment](../equipment/design.md); the values here describe the navigational envelope.

| Name | Value | Unit | What to watch in playtests |
|---|---|---|---|
| Fully lit navigation radius | `[ASSUMPTION] 8 m` | m | Whether corridors read without feeling like a spotlight |
| Dimmed/shielded minimum navigation radius | `[ASSUMPTION] 2 m` | m | Whether dimming stays usable for movement |
| Camera distance behind player | `[ASSUMPTION] 3.5 m` | m | Whether close walls clip the view of the light |
| Camera shoulder offset / eye height | `[ASSUMPTION] 0.6 m / 1.7 m` | m | Framing of strikes and nearby threats |
| Camera minimum pull-in distance | `[ASSUMPTION] 1.5 m` | m | Whether tight corridors obscure the character |
| Dungeon playable footprint per run | `[ASSUMPTION] 120 × 120 m` | m | Travel time to the objective and back under escape pressure |
| Typical corridor width | `4.0 m` | m | Whether packs can flank or only funnel |
| Typical corridor ceiling | `5.0 m` | m | Whether the roof feels like a cave vault rather than a hallway |
| Typical room footprint | `[ASSUMPTION] 13–17 m` | m | Space for melee crowd control and multi-route entry |
| Share of routes offering a stealth alternative | `[ASSUMPTION] 30%` | % | Whether bypassing packs is a real choice |
| Distance at which silhouettes read at the light edge | `[ASSUMPTION] 1 m` | m | Threat readability before contact |
| ACES exposure / white | `1.0` / `1.0` | — | Whether torch highlights clip or the cave goes muddy |
| HDR bloom threshold / scale | `1.15` / `1.60` | — | Whether HUD stays out of bloom while the flame still blooms |
| HDR bloom levels | `[0, 0.35, 0.55, 0.30, 0.12, 0.04, 0]` | — | Halo width around the torch and chalice |
| SSAO detail / horizon / sharpness | `0.25` / `0.04` / `0.85` | — | Contact darkening in corners without crawling noise |
| Volumetric fog global density / length | `0.0` / `24.0` | — | Scatter comes only from the cave `FogVolume` |
| Cave `FogVolume` density | `[ASSUMPTION] 0.045` | — | Whether torch shafts read without filling the dark |
| Soft-shadow blur / opacity / bias | `1.5` / `0.75` / `0.03` | — | Soft contact vs acne on the faceted rock |
| Cave key energy | `[ASSUMPTION] 0.18` | — | Whether the key gives form without lighting the dark |

## Interactions
| Feature | Direction | Contract |
|---|---|---|
| [Quest loop](../quest-loop/design.md) | quest loop → dungeon crawl | Supplies the task, objective placement, and extraction zone |
| [Equipment](../equipment/design.md) | equipment → dungeon crawl | Supplies the equipped light source and its active dimming state |
| [Monster perception](../monster-perception/design.md) | dungeon crawl → perception | Exposes light emission, player position, and wall occlusion |
| [Wave director](../wave-director/design.md) | wave director → dungeon crawl | Populates pre-placed groups, minor waves, and the escape surge |
| [Adventurer remains](../adventurer-remains/design.md) | dungeon crawl → remains | Provides placement along routes and in side pockets |
| [Combat](../combat/design.md) | dungeon crawl ↔ combat | Over-the-shoulder camera frames melee and light-state controls |

## Edge cases
- Light source lost, extinguished with no relight, or unequipped mid-dungeon: `[ASSUMPTION]` ends the run as a failure via [quest loop](../quest-loop/design.md) to prevent a soft-lock; alternative is a limited dark-step retreat to extraction.
- Camera clips into walls or low arches: pull in and fade near-occluders rather than losing sight of the player. M1 must keep the over-the-shoulder view in corridors and the chalice room. Pull-in distance stays `[ASSUMPTION]`.
- Pointer capture cannot latch (headless or a display server that cannot grab the pointer): mouse look gates on the player's own capture state, set by the same click that requests engine capture, and self-heals when the mode changes outside the player — a CAPTURED→VISIBLE transition clears the flag and the next left click re-captures, while a live CAPTURED mode also opens the gate so a death reload keeps look without an extra click; ESC releases even while dead. Click-to-capture behaviour is unchanged in real windows.
- Spawn point lands inside the player's lit radius: exploration waves re-pick a valid point outside it; the escape wave may spawn closer but never inside solid geometry or on top of the player ([wave director](../wave-director/design.md)).
- Player stands in a doorway or beside a body: interaction prompts stay reachable and the camera does not lock behind the doorframe.
- Display brightness varies widely between players: verify lit/dimmed contrast in a `[ASSUMPTION]` calibration pass; no difficulty setting is assumed.
- Future co-op: `[ASSUMPTION]` shared camera framing and multiple simultaneous light sources are unresolved in [co-op](../co-op/design.md).

## Open questions
- [ASSUMPTION] Confirm light radius, dimmed radius, camera distance/offset, dungeon footprint, grown room size, vault rise, and stealth-route share. Corridor width 4.0 m and corridor ceiling 5.0 m were confirmed 2026-12-24.
- [ASSUMPTION] Is navigation in total darkness strictly blocked, or limited to a short blind shuffle before the run fails?
- [ASSUMPTION] Which equipment slot holds the light, and can a backup light be swapped in during darkness ([equipment](../equipment/design.md))?
- [ASSUMPTION] Are dungeons hand-authored, procedurally assembled, or a mix, and can a run span multiple connected floors?
- [ASSUMPTION] Where is the extraction zone placed (near entry, fixed exit, or objective-relative)? M1 signposts it with a stronger beacon after pickup (D-016); beacon energy stays `[ASSUMPTION]`.
- [ASSUMPTION] HUD layout, world-tell details, and chalice glow energy. M1 uses HUD plus world tells, stronger glows, and no map (D-016).

## History
- 2026-12-24: designed.
- 2026-12-24: status set to `in progress` after MVP cave, camera, and torch code sync; `implementation.md` and `testing.md` added (D-006, D-007, D-008, D-009).
- 2026-12-24: fixed mouse-look gating — the player tracks its own pointer-capture state instead of relying on the DisplayServer-owned `Input.mouse_mode`, which silently stays visible when the display server cannot grab the pointer (e.g. headless); click-to-capture behaviour unchanged. Regression test `test_dungeon_flow.gd › test_mouse_look`.
- 2026-12-24: mouse-look self-healing reconciliation — an external CAPTURED→VISIBLE mode change clears the owned flag, a live CAPTURED mode opens the look gate (death reload keeps look), ESC releases even while dead; `test_mouse_look` extended to 14 checks.
- 2026-12-24: player body yaw follows camera look so the adventurer faces the view direction.
- 2026-12-24: monsters stand on the cave floor and collide with the player and each other (D-013).
- 2026-12-24: cave scale raised so the dungeon reads as a cave — corridor width 2.5 → 4.0 m and ceiling 3.7 → 5.0 m (user confirmed); chambers grow to `[ASSUMPTION] 13–17 m` with vaulted, irregular rock (D-014).
- 2026-12-24: M1 readability confirmed — HUD plus world tells, stronger chalice/exit glows, no map, camera must keep the player visible (D-015, D-016). Status set to `changed — code pending`.
- 2026-12-24: M1 camera pull-in/fade, HUD plus world tells, and stronger chalice/exit glows landed in code. Status returned to `in progress`.
- 2026-12-25: cave joins the shared ACES visual rig — HDR bloom, SSAO on, FogVolume scatter, and a dim shadow-casting key; torch point-light shadows turn off (D-019).
- 2026-12-25: procedural noise, occlusion hiding, and packed-cave FPS recovery landed (D-020, D-021, D-022).
- 2026-12-25: dungeon `player.glb` replaced with BlendSwap #21680 low-poly male mesh (CC-BY) on the existing player rig and clips.
