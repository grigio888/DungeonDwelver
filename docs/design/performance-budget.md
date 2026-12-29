# Performance Budget

**Version:** 0.3 · **Updated:** 2026-12-29 · [GDD](GDD.md) · [Visual direction](visual-direction.md)

Every number in this document is an `[ASSUMPTION]`: a starting target that has not been measured on target hardware (the VAT bench figures, measured on other hardware, are the one exception). Targets, budgets and caps change only when a measurement or a recorded decision says so.

Related feature docs: [wave-director](features/wave-director/design.md), [monster-perception](features/monster-perception/design.md), [combat](features/combat/design.md), [dungeon-crawl](features/dungeon-crawl/design.md), [equipment](features/equipment/design.md).

## Targets

| Target | Resolution | Frame time | Renderer | Role |
|---|---|---|---|---|
| Steam Deck (minimum) | `[ASSUMPTION] 1280×800` | `[ASSUMPTION] 16.7 ms` | Forward Plus | Pass/fail gate |
| Desktop, mid-range GPU | `[ASSUMPTION] 1280×720` | `[ASSUMPTION] 16.7 ms` | Forward Plus | Same ceilings; extra speed is quality headroom |

- A desktop pass never waives a Deck failure.
- **Peak load:** `[ASSUMPTION] 80` awake enemies. This is the shared cap on all platforms, with no density tier ([GDD](GDD.md) D-005, owned by [wave-director](features/wave-director/design.md)).
- Pre-placed dormant groups are not simulated and do not count toward the cap.

## Accounting rule

- CPU and GPU are budgeted in separate columns and are **never added together**. Each must fit `[ASSUMPTION] 16.7 ms` on its own.
- Pool figures are medians over `[ASSUMPTION] ≥3 s`.
- At peak load on Deck, with vsync off and under sustained load, wall-clock p99 must be `[ASSUMPTION] ≤16.7 ms`.

## Frame pools

Deck and desktop use the same pool ceilings.

### GPU

| Pool | Budget |
|---|---|
| Opaque geometry + depth prepass + lighting (incl. skinned enemies) | `[ASSUMPTION] 6.0 ms` |
| Shadow maps | `[ASSUMPTION] 1.5 ms` |
| Volumetric fog + god rays | `[ASSUMPTION] 2.0 ms` |
| Particles/VFX | `[ASSUMPTION] 1.0 ms` |
| Other selective effects | `[ASSUMPTION] 1.0 ms` |
| GPU skinning compute | `[ASSUMPTION] 0.5 ms` |
| Tonemap/UI/composite | `[ASSUMPTION] 1.0 ms` |
| Planned | `[ASSUMPTION] 13.0 ms` |
| Reserve | `[ASSUMPTION] 3.7 ms` |
| **Total** | `[ASSUMPTION] 16.7 ms` |

The effect layer is `[ASSUMPTION] ≤4 ms` cumulative: fog and rays `[ASSUMPTION] 2 ms`, particles `[ASSUMPTION] 1 ms`, other `[ASSUMPTION] 1 ms`. Individual passes do not waive the total ([visual direction: verification protocol](visual-direction.md#verification-protocol)).

### CPU

| Pool | Budget |
|---|---|
| Gameplay + AI + perception + navigation | `[ASSUMPTION] 3.0 ms` |
| Physics (one step) | `[ASSUMPTION] 3.5 ms` |
| Animation | `[ASSUMPTION] 2.0 ms` |
| Render culling + submission (incl. shadows) | `[ASSUMPTION] 4.0 ms` |
| Audio/particle control/UI/other | `[ASSUMPTION] 1.5 ms` |
| Planned | `[ASSUMPTION] 14.0 ms` |
| Reserve | `[ASSUMPTION] 2.7 ms` |
| **Total** | `[ASSUMPTION] 16.7 ms` |

## Count ceilings

| Count | Deck | Desktop |
|---|---|---|
| Shadow-pass draw calls | `[ASSUMPTION] ≤800` | `[ASSUMPTION] ≤1500` |
| Shadowed positional lights | `[ASSUMPTION] ≤2` | `[ASSUMPTION] ≤4` |

The shadowed-light limit is `lookdev-artist`'s decision. An earlier table from the performance side allowed `[ASSUMPTION] 4` on Deck; `[ASSUMPTION] 2` supersedes it. [Visual direction](visual-direction.md) carries the same Deck and desktop split.

## CPU techniques

### Animation LOD

- Advance `AnimationMixer` manually.
- Far rigs update at `[ASSUMPTION] 15 Hz`.
- Lit, on-screen enemies, including those beyond `[ASSUMPTION] 20 m`, keep animating at a low update rate, `[ASSUMPTION] 15 Hz` for far rigs (D-018). Only unlit or unseen enemies freeze.
- **Cost test required:** measure animation and skinning time on Deck at peak load with far enemies lit by placed lights and on screen, including dormant groups (they animate only and stay unsimulated, D-018, and may exceed the awake cap). Pass if the animation pool stays within budget.
- At most `[ASSUMPTION] 24` LOD0 rigs at once.
- Stop the `AnimationPlayer` on hidden variants.

### Time-sliced perception

See [monster-perception](features/monster-perception/design.md).

| Case | Latency |
|---|---|
| Stealth-strike alerts, damage, escape directive | Immediate (next physics tick) |
| Enemies within `[ASSUMPTION] 6 m` or already aware | `[ASSUMPTION] ≤0.1 s` |
| Distant or dormant enemies | `[ASSUMPTION] ≤0.5 s` |

- Stimuli are retained between slices.
- Debounce adds no latency (monster-perception Evaluation timing).

### Group behaviour

Rules: [combat](features/combat/design.md) (D-019) and [monster-perception](features/monster-perception/design.md) rules 12–13. All of it runs inside the `[ASSUMPTION] 3.0 ms` gameplay/AI pool; **its cost is unmeasured**.

- Separation: spatial hash with `[ASSUMPTION] 2 m` cells, max `[ASSUMPTION] 6` neighbours, `[ASSUMPTION] 10 Hz`.
- Slot assignment: per group at `[ASSUMPTION] 2–4 Hz`.
- Slot path checks share the `[ASSUMPTION] ≤2` path queries per frame below.

### Pathing and physics

- Stagger re-pathing: `[ASSUMPTION] ≤2` queries per frame.
- Shared flow field (deferred) and spatial grid (selective): triggers are in the [technique ledger](visual-direction.md#technique-ledger).
- Enemy physics diet: `[ASSUMPTION] 1` collision shape, no enemy-enemy collision, sleep unaware far enemies.
- A/B `physics/3d/physics_engine = "Jolt Physics"` against `"GodotPhysics3D"`.
- Set `physics/common/max_physics_steps_per_frame = [ASSUMPTION] 4`.

### Pooling and hot paths

- Pre-warmed, scene-owned enemy and emitter pools; no autoloads. Reset and disable rules: [technique ledger](visual-direction.md#technique-ledger).
- Shader precompilation and warm-up behind the loading screen: [technique ledger](visual-direction.md#technique-ledger).
- The `[ASSUMPTION] 25`-enemy escape burst is created during the `[ASSUMPTION] 1.5 s` telegraph and released together ([wave-director](features/wave-director/design.md)).
- No `print` in release hot paths.

## Asset budgets

Set by `modeler-expert`.

### Enemies

| Item | Budget |
|---|---|
| LOD0 triangles | `[ASSUMPTION] 5,000`, hard cap `[ASSUMPTION] 6,000` |
| Auto LOD ratios | `[ASSUMPTION] 1 / 0.5 / 0.25` |
| Max influences per vertex | `[ASSUMPTION] 4` |

| Archetype | LOD0 max bones | Far variant triangles | Far variant bones |
|---|---|---|---|
| Spider | `[ASSUMPTION] 40` | `[ASSUMPTION] 1,200` | `[ASSUMPTION] 24` |
| Dog | `[ASSUMPTION] 35` | `[ASSUMPTION] 1,200` | `[ASSUMPTION] 20` |
| Goblin | `[ASSUMPTION] 40` | `[ASSUMPTION] 1,200` | `[ASSUMPTION] 22` |

- The skinned far variant switches in at `[ASSUMPTION] 12 m` from the camera, with `[ASSUMPTION] 1 m` hysteresis.
- The far variant casts no shadows.
- **VAT is a fallback (D-017):** keep the skinned far variant; use Vertex Animation Textures only if far animation exceeds `[ASSUMPTION] 2.0 ms` on Steam Deck.
  - Evidence from `prototypes/vat_bench`, on a PS5 APU, **not a Deck**: animation + skinning CPU 1.23 ms skinned far vs 0.84 ms VAT; GPU 0.36 ms for both; VAT textures 4.12 MiB (4 clips); one walk-to-run blend distorted the goblin club.
  - Implementation if adopted: positions and normals textures baked on the CPU; a `ShaderMaterial` on one `MultiMeshInstance3D` per archetype; non-looping clips clamp. Adopting it needs an exception to the rule that enemies are not `MultiMesh`.

### Player, props and textures

| Item | Budget |
|---|---|
| Player triangles | `[ASSUMPTION] 8,000–12,000` |
| Player bones | `[ASSUMPTION] ≤60` |
| Player textures | `[ASSUMPTION] 2048²` |
| Props | `[ASSUMPTION] 500–2,000` triangles |
| Rubble (via `MultiMesh`) | `[ASSUMPTION] 50–300` triangles |
| Hero assets | `[ASSUMPTION] 10,000–25,000` triangles |
| Texture pool | `[ASSUMPTION] ≤1.0 GB` |

### Character GLB gates

- `[ASSUMPTION] 1` mesh, `[ASSUMPTION] ≤2` surfaces.
- UV0 present, single-sided.
- No `JOINTS_1`.
- No hair or strand geometry.
- Only clips used by the `AnimationTree`.

### Textures and import

- VRAM Compressed, mipmaps on.
- BC7 for albedo and normal; BC1 or BC4 for ORM; ORM kept linear.
- No ETC2, ASTC or Basis for the Deck.
- Skinned meshes use dynamic GI, never static. At the time of writing, `assets/models/player.glb.import` has `meshes/light_baking=1` (static) and needs to change.

## Pipeline

| Technique | Rule |
|---|---|
| Draw-call batching | One shared material per archetype |
| Light baking | Hub only; the carried torch stays `BAKE_DYNAMIC` ([light-state visual contract](visual-direction.md#light-state-visual-contract)) |
| Emitter pooling | Fixed, scene-owned pools |
| Quantization | Keep mesh compression on |
| Tree shaking | Ship Linux x86_64 addon binaries only |

Benchmarks must use shared enemy `Mesh` and `Material` resources. `scripts/debug_level.gd:133-138` currently creates a new mesh and material per stub, so it is not yet valid for draw-call measurement.

## Verification

1. Follow steps 1–3 of the [visual direction verification protocol](visual-direction.md#verification-protocol), using the Deck target above as the least capable target.
2. Record process-time and physics-time monitor deltas against a run with `[ASSUMPTION] 0` enemies.
3. Record p95 and p99 frame time on a release export on Deck, vsync off, under sustained load.
4. Record `RENDER_TOTAL_OBJECTS_IN_FRAME`, `RENDER_TOTAL_PRIMITIVES_IN_FRAME`, `RENDER_TOTAL_DRAW_CALLS_IN_FRAME` and shadow-pass draw calls.

### D1 gate

`[ASSUMPTION] 80` awake enemies with AI, combat and effects running on Deck, p99 `[ASSUMPTION] ≤16.7 ms`. Run it **before M2 tuning** ([GDD milestones](GDD.md#milestones)).

If it fails, reduce fidelity in this order:

1. Animation rate.
2. Perception slicing.
3. Physics.
4. Effects.
5. The shared enemy cap: not below `[ASSUMPTION] 64` without the user's approval.

## Open questions

- How to handle the Deck's 16:10 aspect (`[ASSUMPTION] 1280×800` against the `[ASSUMPTION] 1280×720` desktop framing).
- The Deck hardware run is pending.
- The debug level reports `[ASSUMPTION] 1018` objects in frame, which is unexplained.
- The Jolt against GodotPhysics3D A/B result.
