# Pitfalls that cost real passes

| Symptom | Cause | Fix |
|---|---|---|
| Every pixel counts as "model" in the IoU | Render saved RGB without alpha | `color_mode = "RGBA"`, `film_transparent = True` (done in `setup_scene`) |
| Parallel Blender runs read each other's frames | Shared temp render file | Per-process temp names (done in `render`) |
| A 2 m cube appears in the silhouette | Factory scene default objects | Clear all objects at script start (done in `pipeline.py`) |
| Mesh full of NaN, 70k broken triangles | `x ** 1.5` of a tiny negative value | Clamp before fractional powers: `max(0, x) ** p` |
| Legs silently vanished | A sed edit appended `# comment` to a `;`-joined line | Never append comments to `;` lines; assert extents after each build (z-min near 0) |
| Faces lose their material after re-assigning slots | `materials.clear()` resets material_index | Set the index after filling the slots (done in `shade.assign`) |
| Conformed cuff became one huge disc | Rays hit the other leg | Conform to that limb's field only, short ray range |
| Garment 36% too narrow | Rays aimed from the wrong origin | Aim each ray so the hit lands at the intended x; check widths in a front render |
| Outline spikes at thin tips | Solidify even offset | `use_even_offset = False` (done) |
| Thin dark line across a part | Cast shadow of a thin floating prop | `visible_shadow = False` on the prop |
| Decimation leaves a part at 100k+ | One-voxel-thick slabs | Thick buried solids or explicit sheets |
| Grid/loft meshes break exporters | Degenerate faces at converging points | remove doubles + dissolve degenerate (done in `to_object`) |
| `ndarray.ptp` crash | NumPy 2 | `np.ptp(x)` |
| `numpy.random` blocked by some app-control policies | Locked-down machines | Use a sine-hash noise or your own small PRNG |
| Score looked great, model looked wrong | Compared in a skewed pose or wrong mirror | Compare in rest pose, with the sheet's side orientation |
| Big single Blender call timed out (live/MCP sessions) | Too much work per call | Run build steps as separate calls, check each result |
