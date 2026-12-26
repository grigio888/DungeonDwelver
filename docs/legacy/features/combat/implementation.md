> ⚠️ **LEGACY REFERENCE — STALE.** Copied from `new_project` on 2026-12-26. Contains old, possibly wrong decisions. Reference only; do not treat as current truth. Fresh docs live elsewhere.

# Combat: implementation

**Updated:** 2026-12-24 · [Design](design.md) · [Testing](testing.md) · [Architecture](../../ARCHITECTURE.md)

## Approach
`CombatRules` holds pure static formulas and `[ASSUMPTION]` constants; `Player` handles raw-input actions, stamina, animations, and forward-arc cleave; `Monster` owns HP, hurt clips, and `attack_player`. Every swing, hit, block, parry, footstep, and dodge routes through `DungeonRoot.emit_sound()` into [monster perception](../monster-perception/implementation.md). No InputMap actions or autoloads are used (see [Architecture](../../ARCHITECTURE.md) §2).

## Code map
| File / module | Role in this feature |
|---|---|
| `scripts/systems/combat_rules.gd` (`CombatRules`) | Sound events, stealth bonus, cleave cap, stamina, damage mitigation, monster stats |
| `scripts/player/player.gd` (`Player`) | Light/heavy attack, Q/LB block + parry, Space/A dodge, C quiet, health/stamina, `_apply_melee_hit()` |
| `scripts/dungeon_root.gd` (`DungeonRoot`) | `sound_event`, `get_monsters()`, `_on_monster_attack_player()`, `player_died` |
| `scripts/systems/monster.gd` (`Monster`) | `take_damage()`, `attack_player`, `died`, GLB `idle`/`walk`/`attack`/`hurt` clips |

**Signals:** `DungeonRoot.sound_event(position, radius, kind)`, `DungeonRoot.player_died()`, `Monster.attack_player(amount)`, `Monster.died(archetype, position)`.
**Public API:** `CombatRules.sound_radius()`, `sound_kind()`, `sound_event_dict()`, `is_stealth_strike()`, `stealth_damage()`, `stealth_stagger()`, `cleave_targets()`, `stamina_cost()`, `can_afford()`, `spend_stamina()`, `regenerate_stamina()`, `mitigate_damage()`, `monster_max_health()`, `monster_attack_damage()`, `monster_speed()`; `Player.take_damage(amount)`, `get_health()`, `get_stamina()`, `is_dead()`, `cycle_light()`, `get_light_state()`, `get_light_radius()`.

## Data and config
- **`[ASSUMPTION]` constants in `scripts/systems/combat_rules.gd`:** `PLAYER_HEALTH := 100.0`, `STAMINA_POOL := 100.0`, `STAMINA_REGEN_PER_SEC := 15.0`, `STAMINA_COST := {"light_attack": 18.0, "heavy_attack": 34.0, "block": 12.0, "dodge": 25.0}`, `LIGHT_ATTACK_DAMAGE := 22.0`, `HEAVY_ATTACK_DAMAGE := 42.0`, `ATTACK_REACH := 2.4`, `ATTACK_ARC_DEGREES := 100.0`, `LIGHT_WINDUP := 0.25`, `LIGHT_RECOVERY := 0.45`, `HEAVY_WINDUP := 0.55`, `HEAVY_RECOVERY := 0.75`, `DODGE_DURATION := 0.45`, `DODGE_INVULNERABILITY := 0.30`, `BLOCK_MITIGATION := 0.60`, `PARRY_WINDOW := 0.25`, `DIM_DELAY := 0.30`, `STEALTH_DAMAGE_MULTIPLIER := 2.0`, `STEALTH_STAGGER_SECONDS := 1.5`, `MAX_CLEAVE_PER_SWING := 3`, `SOUND_RADIUS`, `MONSTER_MAX_HEALTH`, `MONSTER_ATTACK_DAMAGE`, `MONSTER_SPEED`, `MONSTER_ATTACK_RANGE := 2.0`, `MONSTER_ATTACK_COOLDOWN := 1.2`.
- **`[ASSUMPTION]` constants in `scripts/player/player.gd`:** `SPEED_WALK := 3.0`, `SPEED_SPRINT := 4.8`, `SPEED_QUIET := 1.6`, `FOOTSTEP_INTERVAL := 0.55`, `STAMINA_REGEN_DELAY := 0.6`, `HURT_CLIP_LOCKOUT := 0.45`, `GEAR_NOISE_MULTIPLIER := 1.0`; heavy attack uses inline `[ASSUMPTION]` reach `+0.4` m and arc `×0.75`.
- **Persistence:** none; health and stamina reset when a new dungeon run starts. M1 `RunHud` and shoulder world tells read `Player.get_health()` / `get_stamina()`.

## Deviations from design
- All numbers are hardcoded in GDScript rather than `assets/data/` (an unconfirmed proposal in [Architecture](../../ARCHITECTURE.md) §4); starter gear supplies `GEAR_NOISE_MULTIPLIER := 1.0` and fixed damage (D-011).
- `Monster.take_damage()` sets `_hurt_timer = maxf(0.45, CombatRules.stealth_stagger(from_stealth))`, so a stealth strike applies the 1.5 s stagger (suppressing walk/idle clips and attack permission) while a non-stealth hit keeps the 0.45 s hurt window. Any strike calls `perception.force_alert()` so the target is immediately alerted.
- Dodge emits a `"walk"` sound; blocking spends `stamina_cost("block") * 0.5` per hit (`[ASSUMPTION]`); no target lock-on or external tuning files.

## History
- 2026-12-24: implementation notes written against the MVP code.
- 2026-12-24: synced stealth stagger application in `Monster.take_damage()` to the QA fix pass; removed the stale "no caller" bug note.
- 2026-12-24: removed the refuted `Player._update_animation()` mismatch bug note; `_start_attack()` assigns `_action = anim_action` (`"light"` / `"heavy"`), so `_update_animation()` matches and `CLIP_ATTACK` plays for both attacks (runtime probe confirmed `_current_clip = "attack"` and `animator.is_playing() = true`).
- 2026-12-24: any strike now alerts the target, matching combat rule 4.
- 2026-12-24: M1 HUD and shoulder world tells read player health and stamina.
