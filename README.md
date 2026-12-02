# Zeke’s 3D Modeling Skill — v0.1.2-beta

Build stylized, game-ready 3D characters in Blender from a character sheet, and measure silhouette fidelity with
silhouette IoU against the sheet's orthographic views. Modeling only: no rigging or animation.

What you get:
- sheet registration, reference masks, 0.1 m measuring grids and the sheet consistency diagnostics
- SDF part building (smooth-blended volumes, surface nets) with a small mesh API
- automatic silhouette fitting (bounded parameter descent + per-group scale/shift fit)
- red/blue silhouette overlays and per-height-band diagnostics
- hand-painted and Substance-style material emulation with ink outlines
- an optimization pass (per-part decimation with rollback if quality or budget fails; optional buried-face removal)
- boards and turnaround renders for review, `.blend` + `.glb`/`.fbx` export

## Install
Copy this folder to `~/.claude/skills/3d-character-modeling/` (personal) or `<project>/.claude/skills/`
(project). Claude picks it up when you ask things like "model this character from the sheet".

Requirements: local Blender 4.2+ on PATH or called by its full executable path, Claude Code (or a compatible agent with local command execution), and Blender's bundled NumPy. Blender itself is not included. A Claude web/cloud installation does not grant access to a desktop Blender installation. Check whether Blender is actually available before promising models. Workbench is a simpler preview fallback, not a procedural material renderer.

**Choose the installation package:**
- Skills upload: use the standalone `3d-character-modeling-v0.1.2-beta.zip` (one folder containing SKILL.md).
- Plugins upload: use `zekes-3d-modeling-plugin-v0.1.2-beta.zip` (manifest at root and skill under `skills/`).
- Claude Code: copy the standalone skill folder as above, or load the extracted plugin using `claude --plugin-dir /absolute/path/to/plugin`.
- On Windows, the personal skills directory is `%USERPROFILE%\.claude\skills\3d-character-modeling`. On macOS/Linux it is `~/.claude/skills/3d-character-modeling`. If Blender is not on PATH, replace `blender` in the commands with its quoted absolute executable path (PowerShell: use `&` before the quoted path).
- Never upload a ZIP that wraps the skill in two nested folders. Use the named release assets, not a GitHub auto-generated source ZIP.

Before running the example, from the skill folder:
```
blender -b --factory-startup --python-exit-code 1 -P scripts/preflight.py
```
Only run character modules you wrote or reviewed: the pipeline executes their Python code. Run in a fresh Blender process; the pipeline clears the active scene. No network calls or automatic dependency installation are performed by the package.

## Try the example
```
cd examples/sample-sprout
blender -b --factory-startup --python-exit-code 1 -P make_sheet.py -- sheet.png
blender -b --factory-startup --python-exit-code 1 -P ../../scripts/pipeline.py -- --sheet sheet.png --views views.json --character character.py --out out --tag p1 --param-fit 2 --budget 4000 --part-max 1200 --export out/model_p1.glb
```
Runtime varies by machine. Historical benchmark only; see `examples/sample-sprout/README.md` for the original beta run (not a rerun of this release).

## Use it on your own character
1. Put your sheet next to a new `views.json` (see `references/sheet-registration.md`).
2. Copy `examples/sample-sprout/character.py` and rewrite `build()` for your character's parts.
3. Run the pipeline, read `out/study/grid_*.png` to measure, set `PARAMS`, run again with `--param-fit`.

## Output and troubleshooting
- Run from a writable project directory; use a fresh `--out` folder for each asset and tag.
- `--resume-params` explicitly loads previously saved parameters; otherwise use the module defaults.
- `--remove-buried` enables experimental hidden-face deletion. It is off by default to preserve separate shells.
- Optimization checks the actual triangle budgets and per-view IoU. Failed candidates are rolled back; automatic export is blocked. Increase the budget or revise geometry. `--no-optimize` is an explicit bypass for draft exports.
- The `.blend` retains procedural materials and outlines. GLB/FBX export uses simplified palette materials and base meshes; procedural textures and outlines are not exported or baked automatically. Bake textures separately and test the target engine.
- Silhouette IoU is not texture, topology, anatomical or full 3D accuracy. Review the mask and individual parts visually.
- Use `--engine workbench` if EEVEE fails. If even Workbench cannot render, use a Blender installation with a working graphics backend.
- If `SKILL.md` is not detected, verify the extracted folder hierarchy, restart Claude Code if needed, and enable the skill in the relevant interface.

## Tests and release status
Run `python -m unittest discover -s tests -v` with Python and NumPy installed. These are core logic tests, not Blender integration tests. This release was statically audited and core-tested without Blender; run the preflight and example on your machine before claiming end-to-end compatibility. See CHANGELOG.md.

## Reference art and rights
Only use reference images you own or have permission to use for 3D work (your own art, commissioned art with
those rights, or properly licensed material). The skill does not check this for you. The bundled sample sheet
is generated by `make_sheet.py` and is covered by this repository's license.

## License
MIT, see `LICENSE`.
