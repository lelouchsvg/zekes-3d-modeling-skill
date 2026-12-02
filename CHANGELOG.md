# v0.1.2-beta — packaging and reliability patch

- Separate standalone skill ZIP and manifest-based plugin ZIP; preserve the original skill name.
- Added preflight, installation instructions for Windows/macOS/Linux, and explicit cloud/local limitations.
- Corrected scalar-to-RGBA material assignment and Workbench diffuse previews.
- Fixed ellipsoid center, zero-vector and degenerate cone validation; reject invalid or oversized SDF grids.
- Validate sheet registration and add optional explicit masks; avoid mask operations wrapping across image borders.
- Parameter fitting requires bounds, validates initial parameters and rejects full-resolution mean regressions; saved parameters are opt-in.
- Group fitting includes ungrouped silhouettes, uses the registered x-axis, rejects duplicate/unknown parts and rolls back failed measured candidates.
- Buried-face removal is opt-in, checks closed outward occluders and preserves separate parts. Optimization restores prior meshes if silhouette quality or actual budgets fail; blocks automatic export of a rejected candidate.
- Export selection is object-based, paths are created and GLB format explicit. Simplified palette materials are used for interchange while the saved Blender scene retains its procedural materials.
- Added core regression tests. Original sample images and measurements are historical and unchanged; no new benchmark claim.

## Remaining limitations
Blender integration, Claude upload, render backends, and game-engine imports require live verification. Reference interpretation, actual anatomy/detail accuracy, manual texture baking, UVs, rigging and animation are outside this patch. No automatic image-to-3D generator is included. The SDF and mask techniques are heuristics, not guarantees of a production-quality model.
