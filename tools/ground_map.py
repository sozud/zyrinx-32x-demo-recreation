#!/usr/bin/env python3
"""A map of a scene's ground: every solved picture of the tape is thrown onto the ground plane and the middle value kept.
usage: ground_map.py SCENE OUT.png [--res POINTS_PER_UNIT]   also writes build/sfm/SCENE/level.txt: the turn that makes the ground level"""

import argparse, subprocess, numpy as np, cv2
from tape import ROOT, PICTURE, FOCAL

a = argparse.ArgumentParser()
a.add_argument("scene")
a.add_argument("out")
a.add_argument("--res", type=float, default=0)
a.add_argument("--keep", action="store_true", help="use level.txt as it is")
a.add_argument("--far", type=float, default=14)
a.add_argument("--margin", type=float, default=0.16, help="around the path, as a part of its length")
a.add_argument("--box", type=float, nargs=4, help="x0 z0 x1 z1")
a = a.parse_args()
d = f"{ROOT}/build/sfm/{a.scene}"
K = np.loadtxt(f"{d}/{a.scene}.path")
P = np.loadtxt(d + "/points.txt")
P = P[(P[:, 3] < 1) & (P[:, 4] >= 6), :3]
C = K[:, 1:4]
y, p, r = np.radians(K[:, 4:7]).T
z0 = 0 * y
R = np.stack([np.cos(y), z0, -np.sin(y)], 1)
U = np.stack([-np.sin(y) * np.sin(p), np.cos(p), -np.cos(y) * np.sin(p)], 1)
F = np.stack([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)], 1)
X = R * np.cos(r)[:, None] + U * np.sin(r)[:, None]
Y = U * np.cos(r)[:, None] - R * np.sin(r)[:, None]
size = np.linalg.norm(np.ptp(C, axis=0))
near = P[np.linalg.norm(P[:, None] - C[None, ::4], axis=2).min(1) < size * 0.12]
rng = np.random.default_rng(1)
best = (0,)
for _ in range(0 if a.keep else 20000):  # the plane with most points on it that lies under the whole path
    q = near[rng.integers(len(near), size=3)]
    n = np.cross(q[1] - q[0], q[2] - q[0])
    l = np.linalg.norm(n)
    if l < 1e-6:
        continue
    n /= l
    n *= np.sign(n[1]) or 1
    h = (C - q[0]) @ n
    if n[1] < 0.75 or (h > 0).mean() < 0.97:
        continue
    s = (np.abs((near - q[0]) @ n) < size * 0.0015).sum()
    if s > best[0]:
        best = (s, n, q[0])
if a.keep:
    L = np.loadtxt(d + "/level.txt")
    best = (0, L[1], L[3])
s, n, o = best
h = (C - o) @ n
print(
    f"plane: {s} of {len(near)} points, {np.degrees(np.arccos(n[1])):.1f} degrees from level; camera {h.min():.2f} to {h.max():.2f} above it, middle {np.median(h):.2f}"
)
ax = np.array([1.0, 0, 0]) - n * n[0]
ax /= np.linalg.norm(ax)
az = np.cross(ax, n)
az *= np.sign(az[2])
M = L[:3] if a.keep else np.stack([ax, n, az])
np.savetxt(d + "/level.txt", np.vstack([M, o]))
G = (C - o) @ M.T
m = size * a.margin
lo, hi = G.min(0) - m, G.max(0) + m
if a.box:
    lo[[0, 2]], hi[[0, 2]] = a.box[:2], a.box[2:]
res = a.res or 1500 / max(hi[0] - lo[0], hi[2] - lo[2])
w, hh = int((hi[0] - lo[0]) * res), int((hi[2] - lo[2]) * res)
gx, gz = np.meshgrid(lo[0] + (np.arange(w) + 0.5) / res, hi[2] - (np.arange(hh) + 0.5) / res)
W3 = np.stack([gx, 0 * gx, gz], -1) @ M + o
raw = subprocess.run(
    [
        "ffmpeg",
        "-v",
        "error",
        "-ss",
        f"{K[0, 0]:.2f}",
        "-t",
        f"{K[-1, 0] - K[0, 0] + 0.1:.2f}",
        "-i",
        ROOT + "/video/original_hirmu.wmv",
        "-an",
        "-vf",
        PICTURE,
        "-pix_fmt",
        "bgr24",
        "-f",
        "rawvideo",
        "-",
    ],
    capture_output=True,
).stdout
V = np.frombuffer(raw, np.uint8).reshape(-1, 200, 320, 3)
tot = np.zeros((hh, w, 3), np.float32)
wt = np.zeros((hh, w), np.float32)
for i in range(len(K)):
    k = round((K[i, 0] - K[0, 0]) * 25)
    if k >= len(V):
        break
    e = W3 - C[i]
    z = e @ F[i]
    ok = (z > np.median(h) * 0.5) & (z < np.median(h) * a.far)
    z = np.where(ok, z, 1)
    u = 160 + FOCAL * (e @ X[i]) / z - 0.5
    v = 100 - FOCAL * (e @ Y[i]) / z - 0.5
    ok &= (u > 4) & (u < 315) & (v > 4) & (v < 195)
    g = cv2.remap(V[k], u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR).astype(np.float32)
    b = np.where(ok, 1 / z**3, 0).astype(np.float32)
    tot += g * b[..., None]
    wt += b
im = np.clip(tot / np.maximum(wt, 1e-20)[..., None] * 1.7, 0, 255).astype(np.uint8)
for q in range(1, len(G)):
    cv2.line(im, *[(int((G[j, 0] - lo[0]) * res), int((hi[2] - G[j, 2]) * res)) for j in (q - 1, q)], (0, 0, 255), 1)
cv2.imwrite(a.out, im)
print(f"map {w}x{hh}, {res:.2f} points for a unit, left {lo[0]:.1f}, top {hi[2]:.1f}")
