"""Sample character module for pipeline.py: "Sprout Scout", a neutral chibi sprite (head with a leaf sprout,
tunic body, backpack, stubby arms and boots). One sdf.Field per game part, one material id per face.

PARAMS start as a deliberately rough first estimate so the example shows the fitter doing real work.
On your own character, start from values MEASURED on the grid overlays (study/grid_<view>.png)."""
import math
import numpy as np
import sdf
from mesh import Mesh

NAME = "SproutScout"
PALETTE = {0: ("Skin", "f2dcb8", 0.75, 0.0), 1: ("Tunic", "e0823a", 0.8, 0.0), 2: ("Leaf", "6aa84f", 0.7, 0.0),
           3: ("Boot", "6b4a33", 0.7, 0.0), 4: ("Pack", "3e9c9a", 0.6, 0.0), 5: ("Eye", "2b2024", 0.3, 0.0)}
PARAMS = {"head_rx": 0.22, "head_ry": 0.20, "head_rz": 0.18, "head_z": 0.73,
          "body_rx": 0.16, "body_ry": 0.15, "body_rz": 0.18, "body_z": 0.32, "leg_x": 0.08, "arm_x": 0.21}
STEPS = {k: 0.01 for k in PARAMS}
GROUPS = {"head": ("Head", "Sprout"), "body": ("Body", "Backpack"), "arms": ("Arm_L", "Arm_R"), "legs": ("Leg_L", "Leg_R")}
LIMITS = {"head": (0.06, 0.03), "body": (0.06, 0.03), "arms": (0.10, 0.03), "legs": (0.10, 0.03)}   # (max scale change, max shift m)


def valid(P):
    """physical bounds: the fitter may not shrink parts away or detach them"""
    radii_ok = all(0.06 <= P[k] <= 0.40 for k in P if "_r" in k)
    return radii_ok and P["head_z"] - P["head_rz"] > P["body_z"] and 0.05 <= P["leg_x"] <= P["body_rx"] and P["arm_x"] >= P["body_rx"]


def rot_y(a):
    """local axes as columns: leaf long axis tilted by a in the front (x, z) plane"""
    u = np.array([math.cos(a), 0, -math.sin(a)]); w = np.array([math.sin(a), 0, math.cos(a)])
    return np.stack([u, [0, 1, 0], w], 1).astype(np.float32)


def build(P, lite=False):
    vox = 0.016 if lite else 0.008; T = 0.3 if lite else 1.0; t = lambda n: int(n * T)
    hx, hy, hz, z = P["head_rx"], P["head_ry"], P["head_rz"], P["head_z"]
    parts = {n: Mesh(n) for n in ("Head", "Sprout", "Body", "Backpack", "Arm_L", "Arm_R", "Leg_L", "Leg_R")}

    head = sdf.Field().add(sdf.ell((0, 0, z), (hx, hy, hz))).add(sdf.ell((0, -hy * 0.97, z - 0.02), (0.035, 0.035, 0.035)), k=0.02)
    parts["Head"].solid(head, vox, 0, t(6000))
    for s in (-1, 1):                                               # eyes sit just proud of the face
        ex = 0.085; ey = -hy * math.sqrt(max(0.0, 1 - (ex / hx) ** 2)) + 0.008
        parts["Head"].solid(sdf.Field().add(sdf.ell((s * ex, ey, z), (0.03, 0.016, 0.045))), vox * 0.6, 5, t(400))

    top = z + hz
    sprout = sdf.Field().add(sdf.cone((0, 0, top - 0.04), (0, 0, top + 0.08), 0.02, 0.016))
    for s in (-1, 1): sprout.add(sdf.ell((s * 0.085, 0, top + 0.09), (0.085, 0.02, 0.035), rot_y(0.35 if s < 0 else -0.35)), k=0.015)
    parts["Sprout"].solid(sprout, vox * 0.6, 2, t(1500))

    bz = P["body_z"]
    parts["Body"].solid(sdf.Field().add(sdf.ell((0, 0, bz), (P["body_rx"], P["body_ry"], P["body_rz"]))), vox, 1, t(4000))
    parts["Backpack"].solid(sdf.Field().add(sdf.ell((0, P["body_ry"] * 0.95, bz + 0.04), (0.12, 0.085, 0.14))), vox, 4, t(1500))
    for s, n in ((1, "Arm_L"), (-1, "Arm_R")):                     # the character's left is +X (it faces -Y)
        ax = P["arm_x"]
        parts[n].solid(sdf.Field().add(sdf.cone((s * (ax - 0.04), 0, 0.48), (s * (ax + 0.045), 0, 0.25), 0.045, 0.055)), vox, 0, t(1200))
    for s, n in ((1, "Leg_L"), (-1, "Leg_R")):
        parts[n].solid(sdf.Field().add(sdf.ell((s * P["leg_x"], 0, 0.09), (0.065, 0.075, 0.10))).cut_below(0.0), vox, 3, t(1200))
    return parts
