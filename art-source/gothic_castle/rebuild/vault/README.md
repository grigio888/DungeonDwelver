# Castle vaults (rebuild)

One vault per room and one barrel per corridor cell, in the exact shapes of `scripts/dungeon/castle/castle_builder.gd` (`_vault`, `_arch`). They replace `cs_vault_cross_2p3` and `cs_vault_barrel_2p3`.

- Exports: `assets/models/castle_kit/rebuild/cs_room_vault_*.glb` and `cs_vault_*.glb`
- `build_vaults.py` rebuilds the room vaults (`-- open`: only the `_open` ones, `-- all`: the heads and corridor pieces too). `check_vaults.py -- check render` tests the exports and renders `preview/`. Run them headless with an absolute script path; commands are at the top of each file.
- `report.json` has every size's triangles and bounds, `check.json` the test results.
- Slots: `castle_vault` (webs, wall heads), `castle_trim` (ribs, boss, corbels, curbs). Matte, no emission, masonry texture embedded, UVs in metres / 2.3. No AO or wear masks: leave `masks_enabled` false.
- No colliders. Collision stays with the greybox.

## Pieces

z/y = 0 is the **spring line** (floor + 5.2 m) in every piece.

| Piece | Tris | Place |
|---|---|---|
| `cs_room_vault_{X}x{Z}` | 1,760–2,016 | one per room without a balcony opening over it |
| `cs_room_vault_{X}x{Z}_open` | 3,024–5,016 before the open cells are dropped, plus 52–80 per curb | instead of the above, for a room with `open` cells |
| `cs_vault_head_2p3` | 292 | one per wall cell round each room, doors included |
| `cs_vault_corridor_end` | 348 | one per corridor mouth |
| `cs_vault_corridor_2p3` | 512 | one per corridor cell; over a flight the bays are level and stepped, with a `stair_vault_riser` between |

X and Z are the room's cells along Godot X and Z: the 41 pairs of 6 to 12 cells that `castle_generator.gd` `_size()` allows (radius 7.5–13.5 m), so not 10x11, 10x12, 11x11, 11x12, 12x12 or their turns. Only 7x12, 12x7 (2,008) and 8x11, 11x8 (2,016) pass 2,000 triangles.

## Placement

**Never scale a piece.** Godot multiplies a MultiMesh instance's normals by the plain instance matrix (no inverse transpose), so a stretched vault would be lit wrongly, and its ribs would change width. That is why there is one mesh per size. Transforms are pure translation and quarter turns, so shared edges get the same coordinates and need no overlap or seam cover.

- **Room vault:** `X = roundi(size.x / 2.3)`, `Z = roundi(size.y / 2.3)`; use the `room_vault` slot's transform as it is. No rotation. One MultiMesh per size and chunk.
- **Wall heads:** the kit wall stops at 5.2 m and the vault meets it at up to 7.2 m; heads close that. `castle_builder.gd` gives a `cs_vault_head_2p3` slot for each; use its transform as it is.
- **Corridor end:** the `cs_vault_corridor_end` slot's transform as it is.
- **Corridor vault:** the `cs_vault_barrel_2p3` slot's transform as it is. (The old GLB has its origin at the floor, so in that slot it would sit 5.2 m too high.)
- **Openings:** the `_open` GLB has the nodes `ring`, `cell_{x}_{z}` and `curb_{x}_{z}_{dir}` (x, z from the room's -X -Z cell; dir as `Generator.DIRS`). Keep `ring`, the cells that are not open, and the curbs of open cells whose neighbour in `dir` is not open. The curb frames the hole, covers the cut ribs, and lines the shaft up to 1 cm under the upper floor. Merge the kept nodes into one mesh, or they cost a draw each.

`scripts/dungeon/castle/castle_stone_kit.gd` does this placement (`_open_vault` for the openings).

## Things to know

- **Stair walls and vault bays** stand at their cell's upper end, as the builder slots them (1 m per cell).
- **Fixed in the meshes:** cell 2.3 m, rises 2.0 / 1.85 m, spring 5.2 m, level height 8 m (curbs), the room sizes above. If the castle type changes one, edit the constants at the top of `build_vaults.py` and rebuild. A missing size is a room without a ceiling: keep the greybox vault where no mesh is found.
- **Ribs hang under the greybox ceiling** the camera collides with: ribs up to 0.24 m, curbs 0.27 m, the boss 0.42 m (6.78 m over the floor). Corner corbels reach down to 0.25 m under the spring line in the largest rooms (4.95 m over the floor), corridor corbels 0.34 m under it (4.86 m over the floor).
- **The opening is slightly narrower than its cells:** 0.05 m a side at the shaft, 0.15 m at the curb.
- Where two heads cross in a room corner, their outer faces coincide outside the building. Nothing inside shows it.
- **A wider room has a flatter vault:** the rise is 2 m at every size, so a 27.6 m span looks close to a flat ceiling between its ribs. That is the builder's shape.

## The embedded texture in Godot

Blender 5.3 writes an sRGB image's colour profile into the GLB's JPEG as chunk **0** of 1. The ICC rule counts from 1, so Godot's libjpeg-turbo takes it for a bad marker, the image fails, and the material imports without its albedo. Of the kit's imported GLBs, all 94 JPEGs with a profile were missing in Godot; all 21 without one (the AO maps) and all PNGs were there. Found by comparing files and imports; a cleaned GLB has not been imported yet.

The room vaults here are exported without the profile. `glb_jpeg.py FILE.glb...` does the same to a finished GLB: it takes out the profile and leaves pixels, geometry and materials alone. The heads, corridor pieces and the rest of the kit still carry it.
