---
name: 3d-character-modeling
description: Build, fit, shade and optimize stylized game-ready 3D models in Blender from reference art or character sheets. Validate reference fidelity with measured silhouette overlap. Modeling only.
---

# 3D character modeling from a sheet

## When to use this skill

Build a stylized, game-ready 3D character in Blender from a character sheet, turnaround or concept art, and prove the match with measured silhouette IoU against the sheet's orthographic views. Use this whenever someone asks to "model this character from a sheet/reference", make a "Blender character from concept art", turn a turnaround or model sheet into 3D, build a "game-ready stylized model" or low-poly mascot/creature/prop for Roblox, Unity, Godot or Unreal, check how closely a 3D model matches its reference, or optimize a character mesh to a triangle budget without changing its shape. Covers the interview, sheet registration and masks, SDF part building, automatic silhouette fitting, a model-critic review loop, hand-painted/smart-material shading, renders, and the triangle optimization pass. Modeling only: not rigging or animation.

Turn a character sheet into a stylized game-ready model in Blender, headless, with numbers that prove it matches.
The bar is a polished model that reads like the art, close to a good image-to-3D result after cleanup, not a
"blob" blockout of stretched primitives. Three ideas carry the whole workflow:

1. **The sheet's orthographic views lead the shape.** Your memory of the hero drawing does not.
2. **Measure, don't guess.** Read sizes off registered grid overlays; score with registered silhouette IoU.
3. **Never claim a number you did not measure.** Report the IoU the scripts printed, plus the sheet's own
   consistency cap, and say what you did not check.

Everything runs in stock Blender 4.2+ / 5.x with its bundled numpy:
`blender -b --factory-startup --python-exit-code 1 -P scripts/<script>.py -- <args>`

## Runtime preflight (mandatory)
- Locate this SKILL.md's folder and run its bundled scripts by absolute path; do not assume the user's current directory is the skill folder.
- Confirm local Blender 4.2+ is available (`blender --version`, or the full executable path). Run `scripts/preflight.py` using Blender, not ordinary Python. If unavailable, explain the blocker and offer a character module / setup instructions instead of pretending a model was rendered. Cloud Claude does not automatically have access to desktop Blender.
- Run with `--factory-startup` in a fresh process, in a writable output directory; never overwrite the user's open scene. Review any external character Python module before running it. Do not install software or bypass permissions without approval.
- Workbench is a simplified preview fallback; procedural textures require EEVEE/Cycles preview or baking. Do not claim texture fidelity from silhouette scores.

## Step 0: interview before touching geometry

Ask (one round, short) before modeling, because each answer changes the build:
- **Use and scale**: player character, NPC, companion, prop? Height in metres or engine units.
- **Which reference leads which region.** Sheets often disagree with the concept art (clothes, hips, legs).
  Ask per region up front; a mid-project switch costs whole passes.
- **Budget**: whole-character triangles and per-part cap (Roblox: verify current importer limits; a companion
  around 8-10k total, 2k per part is a good target). Texture size per part.
- **Parts**: which pieces must be separate objects (for later rigging, swapping, glow/Neon parts, props).
- **Look**: hand-painted, Substance-like PBR, toon with ink lines, glow.
- **Fast path check**: if a strong image-to-3D generator is available to the user, test it on the sheet first
  and compare against a scripted build. Take the faster path that reaches the bar; the scripted SDF route is
  best for stylized, clean, symmetric characters and hard-surface parts.

Confirm the user holds the rights to use the reference art (see README).

## Step 1: register the sheet and cut masks

Write a `views.json` (format and camera types: `references/sheet-registration.md`): for each orthographic view
its crop box, floor row, body-axis column, and camera type; `px_m` = metres per sheet pixel from the known
height; `elev_deg` if the "orthos" were drawn from slightly above (common: 3-5 degrees).

`pipeline.py` runs `Sheet.prep()` first. It writes, into `<out>/study/`:
- `mask_<view>.npy` + `mask_check.png`: silhouettes (cyan edge). Look at it. A fat or holed mask poisons every score.
- `grid_<view>.png`: 0.1 m grid registered to floor and axis (red lines). **Measure every landmark here**
  (head width, shoulder height, leg spacing, tips) before writing build parameters.
- the **consistency cap**: front vs its own mirror, front vs mirrored back. These are consistency diagnostics, not mathematical upper bounds on achievable IoU.
  Report it next to your scores. Hand-drawn sheets may disagree; inspect the views before deciding which should lead.

## Step 2: build parts as code

Write a character module (contract: `references/character-module.md`, worked example:
`examples/sample-sprout/character.py`). One `Mesh` per game part, built from smooth-blended SDF volumes
(`scripts/sdf.py`) meshed with surface nets, then relaxed and decimated. Pick the construction per part type
(`references/building-parts.md`): organic bodies = SDF ellipsoids/round cones with smooth-min; clothing = the
body field inflated by an offset; folded/hard pieces = convex hulls, lathes, bevelled extrusions; straps and
cloth = conformed sheets; glow = separate parts.

Rules that save passes:
- Study every view and callout of a part (zoom 3-7x) before building it. Count and colour every appendage.
- Attachments start buried inside the part they grow from. Never leave floating trims.
- Keep every parameter in `PARAMS` so a revision is a number change and a re-run, not hand editing.
- Don't add layers or details the reference does not show.

## Step 3: fit to the sheet automatically

Hand-tuning stalls around IoU 0.7. Two fitters in `scripts/fit.py` (details: `references/fitting.md`):
- `--param-fit N`: coordinate descent over `PARAMS`, rebuilding and rendering each step. Needs `valid(P)`
  bounds, because an unbounded fitter cheats (shrinks a claw to nothing to win pixels).
- group fit (on by default): bounded scale + shift per part group (`GROUPS`, `LIMITS`), fast.
  Attachments share the group of what they hang on.

Only fit regions the sheet leads. Where the concept art leads, compare same-framing crops instead.

## Step 4: score, diagnose, review

Every run prints and saves (in `<out>/`): registered IoU per view (the score) and aligned IoU (diagnostic only:
it hides size errors), `renders/sil_<tag>.png` (grey match, **red = sheet has it, model misses it**, blue = extra),
`study/bands_<tag>.txt` (per 5 cm height band: sheet vs model extents and miss/over pixels). Fix the biggest
red/blue band first, then shape details, then texture.

After **every** pass, run a critic review before showing anyone: compare `board_<tag>.png` (sheet views over
registered shaded renders) and close-ups of each region against the sheet, harshly, and write a ranked,
measurable fix list (`references/review-loop.md`). Whole-body boards hide problems; crop the region in question
at the same framing on both sides.

**Show the user after two passes** at most, with the board, turn strip, silhouette overlay, the scores and the
cap. No long hidden loops.

## Step 5: shade

`shade.assign` gives each material id a stylized node material (`--style painted` hand-painted look or
`--style smart` Substance-like stack) plus an inverted-hull ink outline. See `references/shading.md`, including
how to bake to per-part textures for an engine.

## Step 6: optimize for the game

`optimize.run` decimates each part to the budget and the pipeline re-scores. Buried-face removal is opt-in (`--remove-buried`). A candidate is automatically rejected if the maximum IoU drop exceeds 0.01, any part vanishes, or actual budgets are exceeded. The original meshes are restored and automatic export is blocked. Inspect `optimization_accepted`, `budget_met` and `final` in scores JSON. Exported palette materials are simplified; bake textures separately before claiming engine-ready visual fidelity.

## Run it

```
blender -b --factory-startup --python-exit-code 1 -P scripts/pipeline.py -- \
  --sheet sheet.png --views views.json --character character.py --out out --tag p1 \
  --param-fit 2 --budget 8000 --part-max 2000 --export out/model_p1.glb
```
Outputs: `model_<tag>.blend`, `scores_<tag>.json`, `renders/` (board, turn, turn_opt, sil overlays),
`study/` (masks, grids, bands, fit logs, params). Bump `--tag` per pass and keep old passes for comparison.

## Reporting template

```
Pass <tag>: registered IoU front X / side Y / back Z (sheet cap: front-vs-mirror A, front-vs-back B)
Triangles: total T (largest part P, budget B); optimization IoU drop D
Changed: <what moved and why, tied to the band/overlay that showed it>
Not checked: <regions compared by eye only, engine import, textures not baked...>
```

## Reference files

- `references/sheet-registration.md`: views.json, camera types, elevation, masks for hard sheets
- `references/character-module.md`: the build-module contract
- `references/building-parts.md`: part-type recipes and anatomy/shape lessons
- `references/fitting.md`: both fitters, bounds, diagnostics, when not to fit
- `references/review-loop.md`: critic checklist and what to show
- `references/shading.md`: painted and smart styles, outline, baking
- `references/optimization.md`: budgets, buried faces, decimation, export
- `references/pitfalls.md`: bugs that cost real passes
