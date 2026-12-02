# Sheet registration and masks

## views.json

```json
{
  "px_m": 0.004,            // metres per SHEET pixel: known height / figure height in px
  "mask_k": 2,              // masks are upscaled k x for sub-pixel edges (2 is plenty; 4 for small figures)
  "elev_deg": 0.0,          // sheet "orthos" drawn from slightly above: try 0-6 and keep the best-scoring
  "threshold": 0.06,        // colour distance from the panel that counts as figure (loose); strict = 1.6x
  "hero": [x0, y0, x1, y1], // optional crop of the hero drawing, shown on the board
  "views": {
    "front": {"box": [x0, y0, x1, y1], "floor": 315, "centre": 130, "camera": "front"},
    "side":  {"box": [...], "floor": 315, "centre": 380, "camera": "side"},
    "back":  {"box": [...], "floor": 315, "centre": 630, "camera": "back"}
  }
}
```
- `box`: crop in sheet pixels with a clean margin of panel colour on every side (the background model is fitted
  to the crop frame).
- `floor`: sheet row where the feet touch the ground. `centre`: sheet column of the body axis (x = 0 or y = 0).
- `camera`: `front` (camera at -Y), `back` (+Y), `side` (camera at +X: the face, which points -Y, is on the
  image LEFT), `side_r` (camera at -X: face on the RIGHT). Check which way the sheet's side view faces before
  scoring; never let a scorer pick a mirror for you.
- Model convention: character faces -Y, Z up, floor z = 0, its left side is +X.

## Finding px_m and elevation
- Height known (spec text, game scale): `px_m = height_m / (floor_row - top_row)`.
- Unknown: pick the in-game height you want; everything is relative anyway.
- Elevation: if back feet/tips sit higher on the sheet than front ones, the artist's camera looked down.
  Score at a few `elev_deg` values with the same model and keep the best (4-5 degrees is typical).

## Masks
`Sheet.prep()` per view: upscale the crop, fit a smooth quadratic background to the crop frame (handles paper
gradients), threshold, close pinholes, remove a thin ground line with a vertical opening, flood-fill the
background from the border (pale interiors stay solid), optionally keep components above a size floor (`min_component_px`, default 0). It unions a strict
mask with a loose mask eroded ~1.5 sheet px, so dark parts on dark backgrounds and soft glows both behave.

Always open `study/mask_check.png`. Problems and fixes:
- Glow halo or drop shadow included: raise `threshold`.
- Dark figure on dark sheet loses limbs: lower `threshold` (the eroded loose mask keeps the interior).
- Labels or arrows touching the figure: tighten the box or blank them in a copy of the sheet.
- Separate floating parts below the size floor vanish: give them their own view box, or adjust `min_component_px` or provide a manual mask.

For difficult images, add `"mask": "front-mask.png"` to a view, relative to views.json. Use a white foreground on black background at crop size or registered size; inspect the resulting mask.

## Consistency diagnostic
`front_vs_own_mirror` and `front_vs_mirrored_back` (best similarity alignment) say how much the sheet agrees
with itself. These are diagnostics, not strict upper bounds. Report them with every score and propose which view should lead if the views disagree.

## Measuring
`study/grid_<view>.png` has 0.1 m lines registered to floor and axis. Read every landmark (joint heights,
widths, tip positions) off the grids in metres and put them in PARAMS. Also sample colours from the sheet
(median of a region's pixels) instead of guessing hex values.
