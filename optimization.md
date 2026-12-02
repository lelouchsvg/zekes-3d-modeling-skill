# Game optimization

`optimize.run(objs, budget, part_max)` then the pipeline re-scores the silhouettes.

## Steps
1. **Optionally remove buried faces** (`--remove-buried`, disabled by default): faces whose vertices all sit deeper than 2 mm inside another part (body under a coat,
   hidden layers). The inside test uses the nearest surface point and its normal, so the other part must be a
   closed outward shell. Check the counts it prints; a big number on an open sheet means the test misfired.
2. **Decimate per part**: all parts scaled by one ratio to meet the whole budget, each capped at `part_max`.
3. **Re-score**: the max registered IoU drop must stay at or under 0.01, all parts must remain nonempty and actual budgets must be met. Otherwise the candidate is rolled back and export blocked. Increase the budget or revise the part.
4. Recompute curvature (edge highlights) after decimation.

## Budgets that worked
- Small stylized companion: 108k dense -> 8.4k total, largest part under 2k, IoU change within 0.003.
- Roblox: verify current MeshPart importer limits; aim far lower for characters on screen in numbers.
- Textures, not geometry, carry the look once triangles are this low: spend on texture size for the face.

## Thin parts
Decimate cannot collapse a slab one voxel thick. Build thin layers as thick solids buried in the base shell
(their inner faces then get removed as buried), or as explicit sheets with few rows.

## Hard edges
Folded or faceted parts: flat shading (`FLAT_SHADED`). Smooth parts: auto-smooth by angle (`to_object` sets
sharp edges above 48 degrees).

## Export
`--export path.fbx` or `.glb` exports the part meshes (outline modifiers are not applied). Export uses simplified palette PBR materials; procedural nodes are not baked. Check scale and axes
in the engine once: the model is in metres, faces -Y, Z up. Collision in the engine: simple invisible hitbox
parts, never the render meshes.
