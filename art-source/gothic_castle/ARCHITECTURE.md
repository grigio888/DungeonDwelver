# Gothic Castle Kit: architecture

Read with `KIT.md` (the contract). This file covers how the pieces are produced and handed off.

## Pipeline

1. **Source** (`art-source/gothic_castle/`): one Blender file per owner, plus `tools/build_castle_kit.py`, which builds the owner's pieces and exports them.
2. **Export**: one GLB per piece to `assets/models/castle_kit/<piece>.glb`. Each GLB holds one visible mesh (same name as the file), its collision proxies (`-colonly` / `-convcolonly`), and its materials (fixed slot names from KIT section 7).
3. **Import** (Godot, code agent): the generator reads KIT sections 1–3 and 8. Nothing here runs Godot.

## Handoff

- The generator snaps cells to G = 2.3 m and places pieces by the pivot rule (KIT section 3).
- Rooms are composed from cells: floor flags on every cell, walls on the outer edges, vault bays on every cell. Corridors are two cells across with barrel vaults.
- Stairs and ledges (owner B) change the floor level by 8.0 m (`level_height_m`; see KIT section 5). Dressing (owner C) is placed afterwards and never changes collision.

## Build order

1. Owner A: walls, doorway, pillar, floor flags, vault bays. Previews, then export.
2. Owner B: stairs, ledge face, broken floor, balcony.
3. Owner C: dressing and markers.

## Shared rules

- Only the KIT.md sections for your own pieces change. Shared rules change only by a dated note in KIT.md.
- Material slot names and the 1024² masonry texture are fixed. Do not add new slot names without a note.
- Triangle budgets per `docs/design/performance-budget.md`: props 500–2,000, rubble 50–300.
