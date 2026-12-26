> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Combat: testing

**Updated:** 2026-12-24 · [Design](design.md) · [Implementation](implementation.md)

Run: `godot --headless --path . --script res://tests/test_systems_combat.gd`, `... --script res://tests/test_dungeon_flow.gd`, `... --script res://tests/test_systems_monster.gd` (exit 0 = pass).

## Acceptance criteria
- [x] Sound radii and categories match the rules (walk 4, sprint 10, swing 10, impact 22, block 8, parry 14 m) and a gear multiplier scales radius (`tests/test_systems_combat.gd › test_sound_radii_and_events`)
- [x] Stealth strike doubles damage (22 → 44) on unaware targets, returns 1.5 s stagger from rules, and is negated once alerted (`tests/test_systems_combat.gd › test_stealth_advantage`)
- [x] Cleave is capped at 3 targets and excludes behind-arc and out-of-reach targets (`tests/test_systems_combat.gd › test_cleave_cap_and_arc`)
- [x] Stamina costs, 15 pts/s regeneration, and 100-point pool cap hold (`tests/test_systems_combat.gd › test_stamina`)
- [x] Block mitigates 60%, parry negates damage, and archetype HP/damage/speed values apply (`tests/test_systems_combat.gd › test_mitigation_and_monster_stats`)
- [x] Monster `attack_player` damages the player; death emits `player_died` once and extinguishes the light (`tests/test_dungeon_flow.gd › test_monster_and_damage`)
- [x] Monster takes damage, stealth strikes alert it, and duplicate death events are suppressed (`tests/test_systems_monster.gd › test_stimulus_and_damage`)
- [x] A non-stealth hit also alerts the target (`tests/test_systems_monster.gd › test_live_light_radius_and_hit_alert`)
- [x] Applied 1.5 s stealth stagger on hit monsters, suppressing walk/idle clips and attack permission until expiry (`tests/test_systems_monster.gd › test_stealth_stagger`)
- [ ] Melee feel, block/parry timing, and pack lethality in a live window (`not proven: headless tests only; needs a playtest`)

Covered in [monster perception](../monster-perception/testing.md): how emitted sounds and light are detected.

## Playtest checks
1. Accept retrieve from the hub and strike an unaware monster from behind or darkness; expect double damage and immediate alert of that target.
2. Fight a pre-placed pack with light attack, heavy attack, Q block, Space dodge, and C quiet movement; note whiff rate from the over-the-shoulder camera and whether stamina regeneration allows disengagement.

## History
- 2026-12-24: criteria written against the MVP headless tests.
- 2026-12-24: ticked applied stealth stagger on `test_stealth_stagger` proof from the QA regression pass.
- 2026-12-24: narrowed the unproven live-playtest criterion after the runtime probe confirmed `CLIP_ATTACK` plays for both light and heavy attacks; removed the refuted animation-mismatch bug claim.
- 2026-12-24: ticked non-stealth hit alerts on `test_live_light_radius_and_hit_alert`.
