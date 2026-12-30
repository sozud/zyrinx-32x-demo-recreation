#!/usr/bin/env python3
"""Lemon's landscape cut into blocks of 32 x 32 points, as Amok's maps are: what the flight never shows becomes one empty block, and blocks that look alike share one.
What a change costs is how much of the pictures it touches, and a point that would come up from behind a hill or wall costs most; the block that is missed least goes until 160 are left. The grid lies so that the long road runs through whole blocks.
usage: voxel_tiles.py [BLOCKS]    changes build/voxel/map.bin from the flat "VOXL" to "VOXT" (src/voxel.c) and how far the things stand above it in scenes/voxel.txt"""

import os, re, sys
import numpy as np

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
F = "build/voxel/map.bin"
WANT = int(sys.argv[1]) if len(sys.argv) > 1 else 160
SX, SZ = 0, 0  # the grid: point (x, z) is in block (x + SX) / 32, (z + SZ) / 32
raw = np.fromfile(F, np.uint8)
if bytes(raw[:4]) == b"VOXT":
    sys.exit("voxel_tiles.py: the map is in blocks already")
m = raw[528:].view("<u2").reshape(1024, 1024)
pal = raw[4:388].reshape(128, 3).astype(float)
clear = 1 - raw[388:528, None] / 255.0
LOOK = pal @ np.array([[0.299, -0.17, 0.5], [0.587, -0.33, -0.42], [0.114, 0.5, -0.08]]) * [1, 0.6, 0.6]
H = (m >> 8).astype(float)
D = (17 + 1.0625 * np.arange(140))[:, None]
OFF = (np.arange(160) * 2 + 1 - 160) / 212

# how much of the pictures each point fills with its colour, how much its height moves, and where it must not come up
colour, height, hidden, unseen = np.zeros((4, 1024, 1024))
cap = np.full((1024, 1024), 255.0)  # how high a point may be before it comes up behind what hides it
p = np.loadtxt("scenes/voxel.path")
for _, px, py, pz, yaw, pitch in np.concatenate([p, (p[:-1] + p[1:]) / 2])[:, :6]:
    s, c = np.sin(np.radians(yaw)), np.cos(np.radians(yaw))
    at = np.floor(pz + D * (c - OFF * s)).astype(int) % 1024, np.floor(px + D * (s + OFF * c)).astype(int) % 1024
    y = np.floor(100.5 + 212 * np.radians(pitch) - 212 * (H[at] / 4 - py) / D).clip(0, 200)
    before = np.vstack([np.full(160, 200.0), np.minimum.accumulate(y, 0)[:-1]])
    n = np.maximum(before - y, 0) * 2
    moves = clear * 2 * 53 / D * 25
    np.add.at(colour, at, n * clear)
    np.add.at(height, at, (n > 0) * moves)
    np.add.at(hidden, at, (n == 0) * moves * np.clip(1 - (y - before) / 6, 0, 1))
    np.add.at(unseen, at, (n == 0) * moves)
    top = 4 * (py + (100.5 + 212 * np.radians(pitch) - before) * D / 212)
    np.minimum.at(cap, at, np.where(n == 0, np.maximum(top, H[at]), 255))
cut = lambda a: np.roll(a, (SZ, SX), (0, 1)).reshape(32, 32, 32, 32).swapaxes(1, 2).reshape(1024, 1024)
T, wc, wh, wr, wu, top = map(cut, (m, colour, height, hidden, unseen, cap))
use = np.nonzero(wh.sum(1) > 0)[0]  # the blocks that show
h, look = (T >> 8).astype(float), LOOK[T & 127]


def cost(i):  # of drawing each used block in place of block i
    d = h[use] - h[i]
    c = np.sqrt(((look[use] - look[i]) ** 2).sum(-1) + 1e-9)
    return (wc[i] * c + wh[i] * abs(d) + wr[i] * np.maximum(d, 0) + 3 * wu[i] * np.maximum(h[use] - top[i], 0)).sum(-1)


K = np.stack([cost(i) for i in use])
# a block with something tall in it can't be shared with a place where that would stand up from behind a hill
shows = np.where(wh[use] > 0, h[use], 0)
K += np.median(K) * np.stack([(shows - top[i] > 4).sum(-1) for i in use])
np.fill_diagonal(K, 0)
keep = list(range(len(use)))
while len(keep) > WANT:
    S = K[:, keep]
    o = np.argsort(S, 1, kind="stable")[:, :2]
    r = np.arange(len(use))
    keep.pop(int(np.bincount(o[:, 0], S[r, o[:, 1]] - S[r, o[:, 0]], len(keep)).argmin()))
to = np.array(keep)[K[:, keep].argmin(1)]
index = np.zeros(1024, "<u2")
blocks = [np.zeros(1024, "<u2")]
for k in keep:
    i = use[to == k]
    t = T[use[k]]
    if len(i) > 1:  # each point as its places want it, the most seen counting most
        w = wh[i] + 0.3 * wr[i]
        a = np.round(((w * h[i]).sum(0) + h[use[k]] * 1e-3) / (w.sum(0) + 1e-3))
        a = np.minimum(a, np.floor(top[i].min(0)).clip(0, 255)).astype(int)  # but nowhere above what hides it
        q = (wc[i][..., None] * pal[T[i] & 127]).sum(0) + pal[t & 127] * 1e-3
        q /= (wc[i].sum(0) + 1e-3)[:, None]
        t = (a << 8 | ((q[:, None] - pal) ** 2).sum(-1).argmin(-1)).astype("<u2")
    index[i] = len(blocks)
    blocks.append(t)
blocks = np.array(blocks)
head = np.array([SX, SZ, len(blocks)], "<u2")
open(F, "wb").write(b"VOXT" + raw[4:528].tobytes() + head.tobytes() + index.tobytes() + blocks.tobytes())
print("%d blocks show, %d kept, %d KB" % (len(use), len(keep), os.path.getsize(F) / 1024))
new = np.roll(blocks[index].reshape(32, 32, 32, 32).swapaxes(1, 2).reshape(1024, 1024), (-SZ, -SX), (0, 1)) >> 8
scene = open("scenes/voxel.txt").read()
foot = lambda k: (
    "thing %s %s %s %.2f   # %s"
    % (k[1], k[2], k[3], float(k[4]) - new[int(float(k[3])) % 1024, int(float(k[2])) % 1024] / 4, k[4])
)
open("scenes/voxel.txt", "w").write(re.sub(r"^thing (\S+) (\S+) (\S+) \S+ *# (\S+)", foot, scene, flags=re.M))
