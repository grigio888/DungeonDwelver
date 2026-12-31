# Castle materials (slot names)

Named materials for the gothic castle kit. Assign by slot name; do not rename.
Starting values are `[ASSUMPTION]`, not measured on Steam Deck.

| Slot | File | Type | Use |
|---|---|---|---|
| `castle_wall` | `castle_wall.tres` | ShaderMaterial (`castle_stone.gdshader`, kit mode) | Walls, doorway, pillar shaft |
| `castle_floor` | `castle_floor.tres` | ShaderMaterial (kit mode) | Floor flags |
| `castle_vault` | `castle_vault.tres` | ShaderMaterial (kit mode) | Vault shells and ribs |
| `castle_trim` | `castle_trim.tres` | ShaderMaterial (kit mode) | Voussoirs, pillar base and capital, rib sections |
| `castle_metal` | `castle_metal.tres` | StandardMaterial3D | Iron (dressing; do not bind to the shader) |
| `castle_cloth` | `castle_cloth.tres` | StandardMaterial3D | Banner (dressing) |
| `castle_moss` | `castle_moss.tres` | ShaderMaterial (`castle_moss.gdshader`) | Moss patch meshes (dressing) |
| `castle_soot` | `castle_soot.tres` | StandardMaterial3D | Soot-black matte (dressing) |

## Kit mode and the shared stone shader

`castle_stone.gdshader` has two modes:

- **Procedural** (`mortar_enabled = true`): joints drawn in the shader. The
  earlier standalone variant. No kit slot uses it now.
- **Kit** (`mortar_enabled = false`): joints are geometry, so no mortar is drawn.
  Base colour comes from the embedded masonry albedo (UV0). Baked AO comes from
  the piece's own image (UV2). With `masks_enabled = true`, the worn masks in
  `COLOR_0` add breakup.

Mask channels (`COLOR_0`, linear):

- **R**: edge wear. Worn arrises read lighter.
- **G**: cavity and grime. Patchy grime, plus soot in the deepest cavities.
- **B**: damp and moss. Damp darkens colour only. Moss is the floor band in breakup patches.

Roughness is never changed by any mask. It stays at the slot value (0.90–0.95)
plus a small grain breakup (`rough_breakup`, ±0.03 by default), clamped to ≥ 0.85.

## Stone relief and per-block tone (all kit surfaces)

- **Grain and pits:** a triplanar height field (`grain_scale`, `grain_amp_m`,
  `pit_scale`, `pit_amp_m`, `pit_lo`/`pit_hi`) drives a surface-gradient normal
  perturbation. Pits also darken albedo slightly (`pit_darken`). No gloss, no
  emission, no parallax. The field is world-anchored, so nothing crawls. It fades
  with camera distance (`detail_fade_start_m` 8 m to `detail_fade_end_m` 18 m)
  and when one grain cycle covers under about half a pixel. All values are
  `[ASSUMPTION]`, unmeasured.
- **Per-block tone:** `block_layout` picks the joint layout. It is set per piece
  by `castle_kit_bind.gd` from the mesh name, never by a drawn grid:
  - `1` walls (`cs_wall*`) and the vault head (`cs_vault_head_2p3`): 0.52 m courses from floor level, 1.15 m blocks, odd
    courses offset 0.575 m. Matches `art-source/gothic_castle/tools/build_castle_kit.py` and `stone/walls/build_stone_walls.py` (`head()`). The head is placed 5.2 m up (10 courses), so its course lines stay on world multiples of 0.52 m.
  - `4` corridor end panel (`cs_vault_corridor_end`): same courses, 1.2 m blocks, even joints at x = 0.5 + 1.2n, odd at 1.1 + 1.2n. Matches `corridor_end()` in `stone/walls/build_stone_walls.py`.
  - `2` floor flags (`cs_floor*`): 1.15 m grid.
  - `3` pillar shaft drums (`cs_pillar*`, `castle_wall` surfaces only): one tone per drum, joints every 1.04 m from the base. Matches `art-source/gothic_castle/stone/pillar/build_stone_pillar.py`. Base, bell and abacus (`castle_trim`) stay at `0`.
  - `0` ledges, stairs, trim, anything else.
  Tone spread is `block_tone_strength` (±6 % by default). Blocks are tinted,
  not the joints.
- Baked AO (UV2) and the masks are unchanged.
- **Stone kit masks:** every mesh in `assets/models/castle_kit/stone/` carries COLOR_0 masks. The bind script sets `masks_enabled = true` for any mesh whose `resource_path` contains `castle_kit/stone/`. If that path is empty on import, the export value applies, so set `masks_enabled` on those pieces by hand. Unverified.
- The head and corridor-end joint positions are from the generator's source, not from a measured GLB. Confirm on a seam still.

The shader has one runtime domain warp, shared by grime, soot and moss breakup.
It is skipped entirely when `masks_enabled` is false.

## Per-piece binding (`castle_kit_bind.gd`)

Each kit piece needs its own AO image, so the shared shader cannot hold one AO
texture. Attach `castle_kit_bind.gd` to the piece root (or call `bind_piece()` on
it). It duplicates each surface's castle slot into its own `ShaderMaterial`
instance and copies in that piece's `ao_texture` and `albedo_texture` from the
imported `StandardMaterial3D`. Only those textures are per instance. Shader and
slots are shared.

- Set `masks_enabled = true` on worn pieces (`assets/models/castle_kit/worn/`).
- Leave it false for stairs, ledges and other pieces without masks.
- Do not bind dressing or markers (`prop_*`, `marker_*`).

## Not yet verified

- Nothing has been compiled or run in Godot. The GLSL and the GDScript are unchecked.
- The Godot glTF importer is assumed to map `occlusionTexture` to `ao_texture` and set `ao_on_uv2`. Confirm this on import. The bind script reads `ao_texture` and falls back to white (no occlusion) if it is empty.
- The bind script assumes the importer names each imported material after its glTF material (e.g. `castle_wall`). Confirm `resource_name` on import.
- Assumes `COLOR_0` reaches the shader linearly and unmodified. Confirm on import.
- Render cost is unmeasured. The masked path adds one domain warp (about nine value-noise evaluations per fragment) and one AO and one albedo sample; per-piece material instances break batching. Budget check owed under the ledger's warp row (≤ 0.3 ms A/B delta).
- Grain and pit relief (six analytic-gradient value-noise samples per fragment, all kit surfaces) is unmeasured. Budget check owed (estimate: about 0.1–0.2 ms at 1280×800, unverified). Shimmer and crawl are untested in a 5 s pan.
- Block tone assumes the piece origin sits at world Y 0 (floor level), that walls and floor flags start on world multiples of 1.15 m, and that pillar drum joints fall at world Y = 1.04·k. Confirm with a seam still and a measured pillar, since the generators state piece-local joints only.
- The 7p00 and 7p10 pillar variants are not checked against the 1.04 m joints; the stone sample copies the doorway pillar joints, so confirm on import.
- Bevel and joint appearance comes from the modeler's geometry. The shader adds grain and pit relief on top, but no joint geometry.
- The `castle_wall`/`castle_floor`/`castle_vault`/`castle_trim` slot files were changed from the earlier procedural variant to kit mode. The procedural path is still available by setting `mortar_enabled = true`.
