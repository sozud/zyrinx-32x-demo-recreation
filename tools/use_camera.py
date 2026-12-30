#!/usr/bin/env python3
"""Turns a solved camera (solve_camera.py) into scenes/SCENE.path and its points into build/sfm/SCENE/points.txt, in the scene's own axes:
x to the right, y up, z ahead at the start. usage: use_camera.py SCENE [--model DIR] [--scale UNITS_FOR_ONE] [--height Y_AT_START] [--up X Y Z]"""

import argparse, os
import numpy as np, pycolmap
from tape import ROOT

a = argparse.ArgumentParser()
a.add_argument("scene")
a.add_argument("--model")
a.add_argument("--scale", type=float, default=0)
a.add_argument("--height", type=float, default=0)
a.add_argument("--up", type=float, nargs=3)
a.add_argument("--tilt", type=float, default=0)
a.add_argument("--range", type=float, nargs=2, default=[0, 1e9])
a.add_argument("--as", dest="name")
a = a.parse_args()
src = f"{ROOT}/build/sfm/{a.scene}"
r = pycolmap.Reconstruction(
    a.model
    or max(
        (f"{src}/{d}" for d in os.listdir(src) if d.isdigit()),
        key=lambda d: pycolmap.Reconstruction(d).num_reg_images(),
    )
)
im = sorted((x for x in r.images.values() if x.has_pose), key=lambda x: x.name)
T = np.array([int(x.name[:5]) / 25 for x in im])
C = np.array([x.projection_center() for x in im])
R = np.array([x.cam_from_world().rotation.matrix() for x in im])
right, up_, ahead = R[:, 0], -R[:, 1], R[:, 2]
# up: the camera rolls both ways, so the way its right side never points, on the whole; else the mean of its own ups
up = np.array(a.up) if a.up else np.linalg.svd(right)[2][-1]
up /= np.linalg.norm(up)
if up @ up_.mean(0) < 0:
    up = -up
k = (T >= a.range[0]) & (T <= a.range[1])
T, C, right, up_, ahead = T[k], C[k], right[k], up_[k], ahead[k]  # after finding up, which needs all of it
z = ahead[0] - up * (ahead[0] @ up)
z /= np.linalg.norm(z)
x = np.cross(z, up)
c, q = np.cos(np.radians(a.tilt)), np.sin(np.radians(a.tilt))
up, z = up * c - z * q, z * c + up * q
M = np.stack([x, up, z])  # tilt: how much the road seems to climb
step = np.linalg.norm(np.diff(C, axis=0), axis=1) / np.diff(T)
k = a.scale or 15 / np.median(step)  # a guess: 15 units a second
P = (C - C[0]) @ M.T * k + [0, a.height, 0]
ri, u, f = right @ M.T, up_ @ M.T, ahead @ M.T
yaw = np.degrees(np.unwrap(np.arctan2(f[:, 0], f[:, 2])))
pitch = np.degrees(np.arcsin(f[:, 1]))
flat = np.stack([f[:, 2], 0 * yaw, -f[:, 0]], 1)
flat /= np.linalg.norm(flat, axis=1)[:, None]
fu = np.cross(f, flat)
roll = np.degrees(np.arctan2((ri * fu).sum(1), (ri * flat).sum(1)))
with open(f"{ROOT}/scenes/{a.name or a.scene}.path", "w") as h:
    for i in range(len(T)):
        h.write(f"{T[i]:.2f} {P[i, 0]:.3f} {P[i, 1]:.3f} {P[i, 2]:.3f} {yaw[i]:.3f} {pitch[i]:.3f} {roll[i]:.3f}\n")
q = [p for p in r.points3D.values() if p.track.length() >= 5]
Q = (np.array([p.xyz for p in q]) - C[0]) @ M.T * k + [0, a.height, 0]
os.makedirs(f"{ROOT}/build/sfm/{a.name or a.scene}", exist_ok=True)
np.savetxt(
    f"{ROOT}/build/sfm/{a.name or a.scene}/points.txt",
    np.c_[Q, [p.error for p in q], [p.track.length() for p in q]],
    fmt="%.3f",
)
print(
    f"{a.scene}: {len(T)} pictures {T[0]:.1f}-{T[-1]:.1f} s, scale {k:.3f}, {len(q)} points; height {P[:, 1].min():.1f}..{P[:, 1].max():.1f}, pitch {pitch.min():.0f}..{pitch.max():.0f}, roll {roll.min():.0f}..{roll.max():.0f}; biggest step {step.max() / np.median(step):.1f} x the usual"
)
