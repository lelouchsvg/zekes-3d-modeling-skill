"""Draw the neutral sample turnaround sheet (front / side / back) procedurally, so the example ships with no
third-party art. Flat-coloured shapes with ink outlines on a paper background, 1 px = 0.004 m.
blender -b --factory-startup --python-exit-code 1 -P make_sheet.py -- sheet.png"""
import math, os, sys
import numpy as np
import bpy

PX = 0.004; W, H = 760, 350; FLOOR = 315
PANELS = {"front": 130, "side": 380, "back": 630}           # body-axis column of each view
HEX = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)
CREAM, ORANGE, GREEN, BROWN, TEAL, INK = map(HEX, ("f2dcb8", "e0823a", "6aa84f", "6b4a33", "3e9c9a", "2b2024"))

# (h, z, rh, rz, rot, colour) in metres; h = image-right. Draw order back to front. rot tilts the ellipse's z axis toward +h.
FRONT = [(-0.10, 0.09, 0.065, 0.10, 0, BROWN), (0.10, 0.09, 0.065, 0.10, 0, BROWN),
         (-0.235, 0.36, 0.055, 0.13, 0.35, CREAM), (0.235, 0.36, 0.055, 0.13, -0.35, CREAM),
         (0, 0.34, 0.19, 0.21, 0, ORANGE), (0, 0.95, 0.018, 0.06, 0, GREEN),
         (-0.085, 1.0, 0.085, 0.035, 0.35, GREEN), (0.085, 1.0, 0.085, 0.035, -0.35, GREEN),
         (0, 0.70, 0.25, 0.21, 0, CREAM), (-0.085, 0.70, 0.03, 0.045, 0, INK), (0.085, 0.70, 0.03, 0.045, 0, INK)]
SIDE = [(0.17, 0.38, 0.085, 0.14, 0, TEAL), (0, 0.09, 0.075, 0.10, 0, BROWN), (0, 0.34, 0.17, 0.21, 0, ORANGE),
        (-0.01, 0.36, 0.05, 0.13, 0.15, CREAM), (0, 0.95, 0.018, 0.06, 0, GREEN), (0, 1.0, 0.035, 0.035, 0, GREEN),
        (0, 0.70, 0.23, 0.21, 0, CREAM), (-0.225, 0.68, 0.035, 0.035, 0, CREAM), (-0.17, 0.71, 0.018, 0.04, 0, INK)]
BACK = [s for s in FRONT if s[5] is not INK] + [(0, 0.38, 0.12, 0.14, 0, TEAL)]

img = np.ones((H, W, 3), np.float32) * HEX("ede3cc")
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
img *= (1.0 - 0.04 * yy / H)[..., None]                       # faint paper gradient (the mask step must handle it)
for view, shapes in (("front", FRONT), ("side", SIDE), ("back", BACK)):
    hh = (xx - PANELS[view]) * PX; zz = (FLOOR - yy) * PX
    for h, z, rh, rz, a, colour in shapes:
        dh, dz = hh - h, zz - z
        qh = dh * math.cos(a) - dz * math.sin(a); qz = dh * math.sin(a) + dz * math.cos(a)
        f = np.sqrt((qh / rh) ** 2 + (qz / rz) ** 2); d = (f - 1) * min(rh, rz) / PX      # approx distance in pixels
        inside = d < 0
        light = np.clip(1.02 + 0.10 * qz / rz - 0.05 * qh / rh, 0.85, 1.12)[..., None]     # painted top-left light
        img[inside] = np.clip(colour * light, 0, 1)[inside]
        img[inside & (d > -1.6)] = INK                                                    # ink line

out = os.path.abspath(sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "sheet.png")
im = bpy.data.images.new("sheet", W, H, alpha=False); px = np.ones((H, W, 4), np.float32); px[..., :3] = img[::-1]
im.pixels.foreach_set(px.ravel()); im.filepath_raw = out; im.file_format = "PNG"; im.save()
print("SHEET", out, W, H)
