# Gothic Castle Kit: contract

Status: **draft v2 (2026-12-29)**. Design values are listed here. The build fills in measured values in section 9.
Sources: `art-source/gothic_castle/` · Exports: `assets/models/castle_kit/*.glb` · Reference (read only): `art-source/gothic_cave/`, `assets/models/cave_sample/`.
Architecture and handoff: `art-source/gothic_castle/ARCHITECTURE.md`.

Ownership of pieces:

| Owner | Pieces | Section |
|---|---|---|
| **A** (live Blender session, this file's author) | walls, doorway with voussoirs, pillar, floor flags, vault bays | 4 |
| **B** (headless Blender) | stairs, balcony and broken-floor edges, ledge face | 5 (append) |
| **C** (headless Blender) | dressing and markers | 6 (append) |

Everyone follows sections 1 to 3, 7 and 8. Append your pieces to your own section and do not change the shared rules without a note here.

## 1. Units, axes, grid

- 1 Blender unit = 1 m. Export at scale 1, Y-up (glTF default). No LOD chain in this kit.
- **Grid cell G = 2.3 m.** Every placement snaps to G.
- **Wall thickness T = 0.55 m.** Walls sit *inside* their cell's edge strip, not straddling it. A cell's footprint is its exact outline.
- **Wall height H_W = 5.2 m** (floor to spring line). Ceiling is never lower than 5.2 m, so the 4.6 m minimum holds everywhere.

Axis mapping (Blender to Godot, applied by the glTF exporter):

| Blender | Godot (after import) | Meaning |
|---|---|---|
| +X | +X | east |
| +Y | **-Z** | "forward": a room-facing wall faces +Y in the piece's own frame, so it faces -Z after import |
| +Z | +Y | up |

A cell at grid index (i, j), SW corner at Blender (i·G, j·G), lands at Godot (i·G, 0, -j·G).

## 2. Room and corridor sizes

| Module | Outline (outer) | Clear interior | Half outer ("radius") | Notes |
|---|---|---|---|---|
| Room | nx·G × nz·G, nx, nz ∈ {4, 5, 6, 7, 8} → 9.2, 11.5, 13.8, 16.1, 18.4 m | outer − 2T → 8.1, 10.4, 12.7, 15.0, 17.3 m | 4.6 – 9.2 m | Approved range is 4–8 cells per side. Built from cells, so no size needs its own piece. A 4-cell room is 9.2 m outside, just under the brief's ~10 m across (5 m radius); 5 cells (11.5 m) is the smallest that meets it. |
| Corridor | 2G = **4.6 m** wide, n·G long (n ≥ 1) | **3.5 m** clear across (2G − 2T) | n/a | Two cells across. The two cells share no wall. |

Corridor clear width is 3.5 m, the minimum the brief allows. The doorway opening is the same 3.5 m clear.

## 3. Naming, pivots, rotation

- Naming: `cs_<kind>_<size>[_variant]`. Each piece is one visible mesh object with the same name as its file (`<name>.glb`). Collision proxies are extra objects in the same GLB (section 8).
- **Pivot rule: origin at the SW corner of the footprint, at floor level z = 0**, unless a row says otherwise. The footprint is the X×Y extent starting at (0, 0).
- Rotation: the generator rotates by k·90° about the origin, then adds the offset that keeps the piece in its cell. Footprints are listed so that offset is easy to compute.
- Material slots: fixed names (section 7). Every piece is one visible mesh, one or two materials.

## 4. Owner A pieces (walls, doorway, pillar, floors, vaults)

| Piece | Footprint X×Y | Z range | Geometry | Pivot / placement |
|---|---|---|---|---|
| `cs_wall_2p3` | 2.3 × 0.55 | 0 → 5.2 | Solid wall: 10 courses of 0.52 m bevelled ashlar blocks on both faces, joints 0.03 m, recessed mortar bed between the block faces. Joints alternate between 2-block and 3-block courses. Edges on the cell boundary are not bevelled, so neighbours tile without a seam. | SW corner. Room face on +Y. |
| `cs_wall_2p3_slit` | 2.3 × 0.55 | 0 → 5.2 | As above, with a 0.25 m wide, 1.6 m tall arrow slit (recessed, empty) | As above |
| `cs_wall_2p3_niche` | 2.3 × 0.55 | 0 → 5.2 | As above, with a 0.8 m wide, 0.25 m deep niche at 2.0 m high | As above |
| `cs_wall_2G_doorway` | 4.6 × 0.67 (Y −0.06 → 0.61: 0.55 wall plus voussoirs 0.06 on each face) | 0 → 5.2 | Wall with a 3.5 m clear pointed-arch opening (spring 3.15 m, apex 5.05 m, so clear height at the spring is 3.15 m). Bevelled jambs, one spandrel stone and 8 bevelled voussoirs on each face. | SW corner. Opening centre at X = 2.3. |
| `cs_pillar_round` | Ø 0.9 (box 0.9 × 0.9) | 0 → 5.2 | Lathed column: base, shaft, capital | **Origin at column centre** (a cell vertex), not the SW corner. Keep out of the corridor clear zone. |
| `cs_floor_flag_2p3` | 2.3 × 2.3 | blocks −0.5 → 0, top at 0 | Four bevelled full-depth flags per cell (2×2), joints 0.03 m at G/2 | SW corner |
| `cs_floor_flag_2p3_cracked` | 2.3 × 2.3 | as above | Same four flags, one sunk 0.03 m (crack) | SW corner |
| `cs_vault_cross_2p3` | 2.3 × 2.3 | underside spring 5.2 → crown 7.2; solid shell 0.15 m, top 7.35 | Closed groin vault over one room cell, with two diagonal ribs | SW corner. Spring at 5.2 m. |
| `cs_vault_barrel_2p3` | 2.5 (X −0.11 → 2.41, ribs) × 3.5 (Y 0.55 → 4.05) | underside spring 5.2 → crown 7.05; solid shell 0.15 m, top 7.2 | Closed pointed barrel vault over one corridor cell, with transverse ribs at both ends | Origin = cell SW corner. Spring points sit on the inside faces of the walls. |

Notes:
- Vault and arch profile: two-centre pointed arch, half-span a, rise h. **A pointed arch needs h > a**, otherwise the arc bulges above its apex. Corridor barrel: a = 1.75, h = 1.85. Doorway: a = 1.75, h = 1.9. Room groin: a = 1.15 per barrel, h = 2.0.
- Doorway voussoirs: 8 blocks around the arch, protruding 0.06 m, radial depth 0.14 m. They are part of the doorway mesh (castle_trim). The outer arc is clamped at 5.19 m so the crown stays under the 5.2 m wall top.
- Pillar and room-vault spring points sit on cell vertices.
- Clear height under the doorway at the spring is 3.15 m (not 3.9 m). See section 9.

## 5. Owner B pieces (stairs, edges, balconies) — append here

Rebuilt 2026-12-29 for the real level height: **levels are 8.0 m apart** (`scripts/dungeon/dungeon_type.gd`, `level_height_m`). The 1.5 / 3.0 / 4.5 m stairs, the 1.5 m ledge face and the stair landing no longer exist.

Source: `art-source/gothic_castle/stairs/`. `build_stairs_ledges.py` rebuilds every `stair_*` and `ledge_*` GLB, `stairs_ledges.blend` and `previews/`; re-run it if the masonry texture changes (each GLB embeds a copy). `-- --only PIECE...` exports just the named GLBs and leaves the other pieces, `stairs_ledges.blend` and `previews/` as they are. `check_stair_corridor.py` assembles a stair corridor from the GLBs and measures headroom.

Stair numbers follow the castle settings in `dungeon_type.gd` (`stair_landing_cells` 1, `stair_run_cells` 8). No castle generator existed when this was built, so the ramp is **assumed** to run straight from (start of first flight cell, lower floor) to (end of last flight cell, lower floor + 8). That is 8.0 m over 18.4 m = **23.50°** (limit 26°). Each 2.3 m cell rises 1.0 m in 6 steps (riser 0.167, tread 0.383); the ramp cuts every step at mid height (±0.083 m).

| Piece | Footprint X×Y | Z range | Geometry | Tris | Pivot / placement |
|---|---|---|---|---|---|
| `stair_flight_2p3` | 4.6 × 2.3 | −0.5 → 1.0 | Corridor module: 6 steps (X 0.55 → 4.05), soffit, side plinths that carry owner A walls | 240 | SW corner, at the low floor |
| `stair_flight_8m` | 4.6 × 18.4 | −0.5 → 8.0 | Eight of the above as one mesh | 1920 | SW corner |
| `stair_flight_2p3_open` | 4.6 × 2.3 | −0.5 → 1.33 | Open-sided raking module: two courses of block faces, coping parapet | 404 | SW corner |
| `stair_flight_8m_open` | 4.6 × 18.4 | −0.5 → 9.15 | Open flight, solid to the floor: coursed stone sides, coping, newels | 4880 | SW corner. Over budget on purpose (accepted by the user). |
| `stair_vault_riser` | 3.7 across × 0.18 (3.5 visible, ends hidden in the walls) | 5.2 → 8.2 | Infill arch between two barrel bays 1 m apart; strips inside the joints and at both walls keep light out | 580 | Cell SW corner on the boundary plane, at that boundary's floor height |
| `ledge_balcony_2p3` / `_gap` | 2.3 × 2.3 | −1.1 → 1.21 | Rim on corbels, iron rail / 1.58 m opening | 812 / 732 | SW corner, z = upper floor |
| `ledge_balcony_4p6_gap` | 4.6 × 2.3 | −1.1 → 1.21 | Railed, 1.6 m opening | 1488 | As above |
| `ledge_broken_2p3` / `_4p6_gap` | 2.3 or 4.6 × 2.3 | −0.82 → 1.21 | Ragged rim, snapped rail, 1.58 / 1.64 m opening | 860 / 1696 | As above |
| `ledge_face_2p3_8m` | 2.3 × 0.55 | −8.0 → 0 | Full-drop masonry face with rim, face on +Y | 1288 | SW corner, z = upper floor |
| `ledge_face_2p3_under` | 2.3 × 0.55 | −8.0 → −0.5 | Same without rim, to stand under a balcony or broken cell | 1200 | SW corner, z = upper floor |
| `ledge_shaft_2p3` / `_4p6` | 2.3² / 4.6² | −2.8 → 0 | Broken hole through floor and vault zone, 1.7 / 4.0 m opening, down to the lower room's spring line | 1760 / 2640 | SW corner, z = upper floor |

Blender coordinates below; a stair climbs +Y (Godot −Z). Ledge drop edges are at Y = 2.3.

**Stair corridor recipe** (cell k = 0…7, lower floor z = 0, flight starts at y = 0):
- Lower landing (y −2.3 → 0): floor flags, walls and barrel vault at z = 0.
- Flight cell k: `stair_flight_2p3` at (y = 2.3k, z = k), or one `stair_flight_8m` at y = 0. **Walls and barrel vault at z = k + 1** (they stand on the plinth tops). `stair_vault_riser` at (y = 2.3k, z = k).
- Upper landing (y 18.4 → 20.7): floor flags, walls and barrel vault at z = 8.
- Walls: left is `cs_wall_2p3` turned −90° at (0, y + 2.3); right turned +90° at (4.6, y). Vault: turned +90° at (4.6, y).

**Other flight lengths** (n cells, n ≥ 8; fewer breaks the 26° limit): place modules at (y = 2.3k, z = 8k/n) with vertical scale 8/n, keep horizontal scale 1; walls and vault at z = 8(k+1)/n; risers unscaled at (2.3k, 8k/n). n = 9 gives 21.1°, n = 10 gives 19.2°. Do not scale along the run. Winding (non-grid) ramps cannot use these straight modules. A mid landing is two ordinary floor flags and adds one cell; it cannot fit inside the 8-cell run.

**Headroom** (ray-cast on the assembled n = 8 corridor): minimum 4.96 m above the ramp, at a transverse rib; no holes found in the ceiling. The stair corridor's vault reaches 8 + 7.05 = 15.05 m above the lower floor, so keep other spaces out of that volume.

**8 m drops**
- Balcony or broken edge over a lower hall: place the ledge cell, then `ledge_face_2p3_under` with its Y origin at cell Y + 0.97 so the face sits behind the corbels. The lower cells under the open side must be tall enough: corbels hang to 6.9 m above the lower floor, so omit any vault in cells that would cross them (room crown 7.24).
- Plain edge without a balcony: `ledge_face_2p3_8m`.
- Hole over a vaulted room: `ledge_shaft_*` in the upper floor cell(s); omit the floor flags there and the lower room's vault in the cell(s) below. `_4p6` covers 2 × 2 cells.

**Collision** (`<piece>-colonly`): stair pieces carry **no ramp** (the generator builds it). `stair_flight_2p3` / `_8m` have only the two side plinth solids; `_open` pieces have side solids up to 1.1 m above the ramp line; the riser has none. Ledges: floor slab (ragged on broken pieces) plus a 1.1 m box per railed span or newel; openings are clear. Faces: one box. Shafts: rim and lining boxes. Do not also give a flight a wall-height proxy under its plinths.

Not verified: no Godot import or run.

## 6. Owner C pieces (dressing and markers) — append here

Built 2026-12-29 (table at the end of this section). Rules that apply (from the brief):
- Dressing must not snag player or enemies, and must not block the camera.
- Nothing below 1.0 m has collision except as listed in section 8.
- Wall-mounted dressing protrudes at most 0.3 m. Hanging dressing is above 2.6 m, or ends no lower than 3.2 m.
- No emission and no lights on any dressing.

Source: `art-source/gothic_castle/dressing/` (`build_dressing.py` rebuilds every GLB and `dressing.blend`; `preview.py` renders `preview/{floor,standing,wall}.png`). All geometry is script-made in this repo; no external assets or textures.

Pivots: floor pieces = footprint centre at floor level. Wall pieces = the mount point on the wall plane, protruding toward Godot +Z (rotate so +Z points into the room). Ceiling pieces = the top mount point, hanging down. **This differs from the SW-corner rule in section 3.**

| Piece | Size X × Y(up) × Z, m (Godot) | Y range | Tris | Slots | Pivot / placement |
|---|---|---|---|---|---|
| `prop_rubble_chunk_a` | 0.46 × 0.24 × 0.37 | 0 → 0.24 | 152 | trim | floor; MultiMesh rubble |
| `prop_rubble_chunk_b` | 0.37 × 0.18 × 0.27 | 0 → 0.18 | 132 | trim | floor; MultiMesh rubble |
| `prop_rubble_chunk_c` | 0.56 × 0.22 × 0.40 | 0 → 0.22 | 108 | trim | floor; MultiMesh rubble |
| `prop_rubble_a` | 0.90 × 0.26 × 0.80 | 0 → 0.26 | 804 | trim | floor; wall foot or corner |
| `prop_rubble_b` | 1.29 × 0.41 × 0.98 | 0 → 0.41 | 1108 | trim | floor; corner |
| `prop_rubble_c` | 2.18 × 0.37 × 0.81 | 0 → 0.37 | 1260 | trim | floor; long axis X, along a wall foot |
| `prop_moss_floor_a` | 1.06 × 0.08 × 0.77 | 0 → 0.08 | 680 | moss | floor |
| `prop_moss_floor_b` | 1.52 × 0.06 × 1.27 | 0 → 0.06 | 960 | moss | floor |
| `prop_moss_wall_a` | 1.83 × 0.82 × 0.10 | −0.75 → 0.07 | 1160 | moss | wall; top centre, under a ledge |
| `prop_soot_floor_a` | 1.64 × 0 × 1.39 | 0.008 | 544 | soot | floor decal, alpha blend |
| `prop_soot_wall_a` | 1.08 × 1.29 × 0 | −0.33 → 0.96 | 544 | soot | wall decal, alpha blend; about 0.5 m above a sconce pivot |
| `prop_chain_a` | 0.28 × 2.34 × 0.27 | −2.34 → 0 | 1844 | metal | ceiling; at 5.2 m it ends at 2.86 m |
| `prop_chain_b` | 2.28 × 0.85 × 0.27 | −0.85 → 0 | 1968 | metal | swag; mounts at X = ±1.0, pivot midway |
| `prop_chain_c` | 0.34 × 1.31 × 0.27 | −1.31 → 0 | 1184 | metal | ceiling; hook end |
| `prop_skull_a` | 0.30 × 0.30 × 0.36 | 0 → 0.30 | 620 | trim (bone), soot | floor; faces +Z |
| `prop_bones_a` | 1.00 × 0.33 × 0.62 | 0 → 0.33 | 1260 | trim (bone), soot | floor |
| `prop_bones_b` | 1.33 × 0.16 × 0.69 | 0 → 0.16 | 956 | trim (bone) | floor |
| `prop_banner_a` | 1.28 × 2.47 × 0.17 | −2.41 → 0.06 | 1666 | cloth, metal | wall; rod centre, suggested Y = 4.6 |
| `prop_banner_b` | 1.10 × 1.77 × 0.18 | −1.71 → 0.06 | 1750 | cloth, metal | wall; rod centre, suggested Y = 4.2 |
| `prop_sconce_a` | 0.24 × 0.73 × 0.29 | −0.21 → 0.52 | 792 | metal, soot, cloth | wall; back-plate centre, suggested Y = 2.6. Flame/light point: (0, 0.48, 0.18) |
| `prop_brazier_a` | 0.77 × 1.07 × 0.80 | 0 → 1.07 | 1086 | metal, soot | floor, against a wall. Flame point: (0, 1.05, 0) |
| `prop_brazier_b` | 1.00 × 0.49 × 0.99 | 0 → 0.49 | 1092 | trim, metal, soot | floor. Flame point: (0, 0.45, 0) |
| `marker_entrance_a` | 2.09 × 0.06 × 2.10 | 0 → 0.06 | 1088 | trim, metal, cloth | floor; chevrons point −Z |
| `marker_objective_a` | 2.23 × 0.15 × 2.23 | 0 → 0.15 | 1552 | trim, cloth, metal | floor |

Collision (section 8): **no proxies in any owner C GLB**; the generator must not add any. Keep braziers out of the 3.5 m corridor clear width and doorway openings.

Material notes:
- Each GLB embeds flat matte colours named by slot, multiplied by vertex colour (`COLOR_0`, shading variation). `castle_trim` here does **not** embed the masonry texture; box UVs at 2.3 m per tile are present.
- Overriding with `assets/materials/castle/*.tres` drops the vertex colour. **Do not override** `prop_soot_*` (the opaque `castle_soot.tres` would turn the soft patches into solid black shapes) or `castle_trim` on skull and bones (they would become pale masonry).
- Not verified: no Godot import or run, so vertex colour, alpha blend and culling after import are unchecked.

## 7. Materials (fixed slot names, shared)

| Material slot | Used by | Setup |
|---|---|---|
| `castle_wall` | Walls, doorway, pillar shaft (A) | Base colour `castle_masonry_albedo.png` (1024², tile 2.3 m, plain stone; mortar and joints are geometry, not texture). Roughness 0.92, metallic 0. No emission. Backface culling on; every piece is a closed solid. |
| `castle_floor` | Floor flags (A) | Same texture, roughness 0.95. |
| `castle_vault` | Vault shells and ribs (A) | Same texture, roughness 0.95. |
| `castle_trim` | Voussoirs, pillar base and capital, rib sections (A); C may reuse for markers | Same texture, roughness 0.9. |
| `castle_metal` | Iron (C) | Dark iron, roughness 0.85, metallic 0. **Not built by A.** |
| `castle_cloth` | Banner (C) | Crimson, roughness 0.95, double-sided. **Not built by A.** |
| `castle_moss` | Moss (C) | Dark moss, roughness 0.95. **Not built by A.** |
| `castle_soot` | Niche back (A), brazier coals (C) | Near-black, no texture, roughness 0.95. |

Texture rules:
- UVs are world-space box projection in metres, divided by the 2.3 m tile. Repeats are intended (wrap on).
- Albedo only, sRGB. No ORM this round. The materials currently share one texture with no tint; tint is a later option.
- Each GLB embeds its own copy of the texture (JPEG from the exporter). See section 9.

## 8. Collision

| Piece kind | Proxy in the GLB | Godot suffix (to verify against the Godot 4.7 glTF import docs) |
|---|---|---|
| Walls and floor flags (owner A) | One full box, convex (the wall slit and niche are a shallow recess, so the proxy stays solid) | `-convcolonly` |
| Doorway (owner A) | 3 boxes: left jamb, right jamb, lintel above the 3.15 m spring line. Not convex. | `-colonly` (trimesh, static) |
| Pillar (owner A) | 12-sided prism, radius 0.36 | `-convcolonly` |
| Vaults (owner A) | None (the vaults are closed solids, so no proxy is needed) | none |
| B and C | Listed in their sections | — |

Proxy object name: `<piece>-convcolonly` or `<piece>-colonly`. It sits in the same GLB as the visible mesh. Check the Godot 4.7 import docs before relying on the suffix.


## 9. Build log

### Owner A, v2 (current), built 2026-12-29 (Blender 5.3, live session, `tools/build_castle_kit.py`)

v2 replaces v1 (v1 counts are superseded). Changes: bevelled ashlar blocks on both wall faces with recessed mortar; doorway jambs, spandrel and voussoirs bevelled on both faces; floor flags are full-depth bevelled blocks (no bed slab); vault shells are closed solids (the single-sided v1 shells let sunlight through in the shadow pass, which read as translucent panels); pillar base and capital bevelled. Each solid is built and normal-fixed on its own before merging.

Exports: `assets/models/castle_kit/<piece>.glb`. Each GLB has the visible mesh (node name = file name) plus its collision proxy node, one embedded texture, and only the stone material slots it uses. Tri counts include proxies.

| Piece | Tris (visible + proxy) | Measured bbox (X × Y × Z, m) | Materials | GLB size |
|---|---|---|---|---|
| `cs_wall_2p3` | 1,412 + 12 = 1,424 | 2.30 × 0.55 × 5.20, origin SW | castle_wall | 121 KB |
| `cs_wall_2p3_slit` | 1,728 + 12 = 1,740 | 2.30 × 0.55 × 5.20 | castle_wall | 143 KB |
| `cs_wall_2p3_niche` | 1,740 + 12 = 1,752 | 2.30 × 0.55 × 5.20 | castle_wall, castle_soot | 145 KB |
| `cs_wall_2G_doorway` | 1,792 + 36 = 1,828 | 4.60 × 0.67 × 5.20, origin SW (back voussoirs at Y −0.06) | castle_wall, castle_trim | 149 KB |
| `cs_pillar_round` | 372 + 44 = 416 | 0.92 × 0.92 × 5.20, origin at column centre | castle_wall, castle_trim | 55 KB |
| `cs_floor_flag_2p3` | 112 + 12 = 124 | 2.30 × 2.30 × 0.50, top at z = 0, origin SW | castle_floor | 36 KB |
| `cs_floor_flag_2p3_cracked` | 112 + 12 = 124 | 2.30 × 2.30 × 0.50, top at z = 0 | castle_floor | 36 KB |
| `cs_vault_cross_2p3` | 1,544 (no proxy) | 2.43 × 2.43 × 2.39, z 4.96 → 7.35 | castle_vault, castle_trim | 101 KB |
| `cs_vault_barrel_2p3` | 1,288 (no proxy) | 2.52 × 3.50 × 2.20, z 5.00 → 7.20, y 0.55 → 4.05 | castle_vault, castle_trim | 75 KB |

All nine are under the 2,000-triangle prop ceiling in `docs/design/performance-budget.md`. The wall and doorway pieces are the heaviest; if the budget is tightened, the first candidate to simplify is the doorway (1,828).

Notes on the measured values:
- Vault ribs stick out of the cell by 0.06–0.11 m on the sides, and hang 0.24 m below the spring line (the lowest point is 4.96 m, still above the 4.6 m minimum).
- Doorway: pointed arch, clear width 3.5 m, clear height 3.15 m at the spring, apex 5.05 m. Voussoir crown clamped at 5.19 m.

Previews (EEVEE, saved in `preview/`). Current v2 renders: `castle_a_wall_close.png`, `castle_a_wall_niche_close.png`, `castle_a_pillar_close.png`, `castle_a_floor_close.png`, `castle_a_doorway_close.png` (raking sun, close enough to judge bevels and mortar), `castle_a_seam_close.png` and `castle_a_seam_wide.png` (three walls and flags from adjacent cells, to check tiling), and `castle_a_room_3x3.png` (3×3 room from above: the closed vault roof bays; the interior is hidden under the roof from this angle). Older v1 renders still in the folder (`castle_a_row_front.png`, `castle_a_walls_doorway.png`, `castle_a_pillar_floors_vaults.png`, `castle_a_corridor_2x4.png`, `castle_a_corridor_inside_cross.png`, `castle_a_slit_niche_closeup.png`, `castle_a_room_inside.png`, `castle_a_wall_slit_close.png`) predate v2 and are stale. Diagnostic renders `diag_room_no_culling.png` and `diag_room_south_only.png` are kept for reference.

Preview scene note: the export masters in `CASTLE_KIT_A_SOURCE` sit at the origin and show in preview renders unless that collection is hidden for rendering. It is hidden now; it does not affect exports.

Tiling check (seam renders): block courses and vertical joints run across the cell boundary without a visible break. On even courses the 0.03 m joint sits at the boundary, so a thin mortar line shows where two walls meet. This is expected, not a fault.

Source: `castle_kit_owner_a.blend` (a copy of the session, so the open file path is unchanged), `tools/build_castle_kit.py`, `textures/castle_masonry_albedo.png` (1024², tile 2.3 m).

### Open issues and decisions for the caller

1. **Doorway clear height is 3.15 m, not 3.9 m. Decided: (a), keep the 3.15 m pointed arch** (user decision, 2026-12-29). A pointed arch needs rise > half-span (1.75 m). With the apex at 5.05 m (under the 5.2 m wall top), the spring must sit at 3.15 m. Other options (not taken): (b) round or segmental top at 3.9 m spring; (c) wall height about 5.5 m for a pointed 3.9 m spring.
2. **Corridor underside crown is 7.05 m** (top 7.2 m with the 0.15 m shell), so the corridor arch is truly pointed. Room groin underside crown is 7.2 m (top 7.35 m).
3. **Each GLB embeds its own copy of the masonry texture. Decided: keep embedded** (user decision, 2026-12-29). Shared external textures would need one import setting and fewer VRAM copies; revisit if VRAM becomes a concern.
4. **Godot collision suffixes are not verified.** `-convcolonly` and `-colonly` are used as named in section 8. The code agent must confirm them against the Godot 4.7 glTF import docs before the generator relies on them.
5. **Wall slit and niche collision.** The slit is a through-opening in the visual mesh, but its collision proxy is a solid box (the slit is too narrow to walk through and collision stays simple). The niche is a 0.25 m recess, so its proxy stays solid.
6. **No tint variation yet.** All four stone slots share one texture; per-slot tint is a later option.
7. **No LOD.** Vault pieces are about 0.8–0.9k tris each. The caller may want LOD1 for vaults if the room count grows.

Owners B and C are not built here. Their sections (5, 6) are left for them to append.
