# Fitting the model to the sheet

## Why automatic
Hand-tuned proportions drift and stall around IoU 0.65-0.7. A fitter that rebuilds, renders flat registered
shots and keeps only improvements reached 0.87 front / 0.81 side on a complex mech, and the sample here goes
0.869 -> 0.940 front, 0.913 -> 0.967 side.

## Parameter descent (`fit.descend`, `--param-fit N`)
- Tries +step and -step on each parameter in turn, keeps a change only if the mean registered IoU rises,
  halves the steps when fewer than a quarter of the parameters improved in a round.
- Each step rebuilds with `build(P, lite=True)`, so keep the lite build fast (coarse voxels, low targets).
- `valid(P)` must forbid cheats: minimum thickness and limb length, parts that stay attached, nothing hidden
  inside another part. An unbounded fitter will shrink a part to zero if that wins pixels.
- Writes `study/params.json` and `study/fit_log.txt`; use `--resume-params` to start the next run from saved params.

## Group fit (`fit.group_fit`, on by default)
- Per group: x-scale (symmetric about x = 0), z-scale and z-shift from the front view (also scored on the back
  view), then y-scale and y-shift from the side view. Bounded by `LIMITS`.
- Masks of each group are rendered once and moved in 2D, so it costs seconds.
- The result is applied to vertex positions; `rest` keeps the sculpted positions. `study/fit_<tag>.json` can be
  re-applied with `fit.reapply`.
- After fitting, re-run any drape or conform step (a scarf fitted in another group can end up behind a cape).

## Reading the diagnostics
- `sil_<tag>.png`: red = the sheet has it and the model misses it, blue = model extra.
- `bands_<tag>.txt`: per 5 cm of height, sheet vs model extents and miss/over counts. Biggest band first.
- Registered IoU is the score. Aligned IoU (best similarity transform) is only a hint that the overall size is
  off; never report it as the match.

## When not to fit
- Regions where the concept art leads (not the orthos): compare same-framing crops of concept vs render.
- If views disagree, prioritize the selected reference and switch to detail review instead of chasing a single number.
