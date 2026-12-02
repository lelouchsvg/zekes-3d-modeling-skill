# Sample: Sprout Scout

A neutral chibi sprite drawn procedurally by `make_sheet.py` (front / side / back, 1 px = 4 mm), built by
`character.py` from SDF parts, fitted, shaded, optimized and exported.

```
blender -b --factory-startup --python-exit-code 1 -P make_sheet.py -- sheet.png
blender -b --factory-startup --python-exit-code 1 -P ../../scripts/pipeline.py -- --sheet sheet.png --views views.json --character character.py --out out --tag p1 --param-fit 2 --budget 4000 --part-max 1200 --export out/model_p1.glb
```

## Historical output of the original beta (not retested in v0.1.2) (Blender 5.2.3, Windows, 37 s)
Key lines, verbatim (render progress lines removed):
```
MASK side height 1.048 m  width 0.516 m
MASK back height 1.056 m  width 0.608 m
CONSISTENCY {'front_vs_own_mirror': 0.997, 'front_vs_mirrored_back': 0.997}
START 0.7613 {'front': 0.7509, 'side': 0.7822, 'back': 0.7509}
ROUND 0 step x1.00 best 0.8141 improved 9
ROUND 1 step x1.00 best 0.8782 improved 8
GEOM 10.5 s
FIT front {'head': [1.055, 1.045, 0.0, 1.0], 'body': [1.06, 1.06, 0.0, -2.0], 'arms': [1.0, 0.905, 0.0, -5.0], 'legs': [1.0, 1.07, 0.0, 1.0]}
FIT side {'head': [1.06, 1.0, 1.0, 0.0], 'body': [1.02, 1.0, 1.0, 0.0], 'legs': [1.0, 1.0, 1.0, 0.0]}
SCORES {"sheet_consistency_cap": {"front_vs_own_mirror": 0.997, "front_vs_mirrored_back": 0.997}, "build": {"front": 0.869, "front_aligned": 0.893, "side": 0.913, "side_aligned": 0.928, "back": 0.869, "back_aligned": 0.893}, "fit": {"front": 0.94, "front_aligned": 0.943, "side": 0.967, "side_aligned": 0.966, "back": 0.94, "back_aligned": 0.942}}
OPTIMIZE buried faces removed {'Head': 136, 'Sprout': 122, 'Body': 689, 'Backpack': 367, 'Arm_L': 47, 'Arm_R': 47, 'Leg_L': 100, 'Leg_R': 102}
EXPORTED .../out/model_p1.glb
DONE 37.3 s
```
From `expected/scores_p1.json`: optimized IoU front 0.940 / side 0.966 / back 0.940, max IoU drop 0.001,
triangles 18,600 -> 3,605 (largest part Head 1,199).

Reading it: the start parameters are deliberately rough (front 0.751). Parameter descent took the mean
registered IoU from 0.761 to 0.878 (lite build), the group fit then lifted front to 0.940 and side to 0.967.
The sheet's own cap is 0.997 (it is drawn symmetric), so the remaining gap is the model: arms are capsules
where the sheet draws tilted ovals, and the leaves are slightly wide (see `out/study/bands_p1.txt`). That is
what a next pass would fix.

`expected/` holds the board, silhouette overlay, optimized turn, mask check and front grid of that run.
