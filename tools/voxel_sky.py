#!/usr/bin/env python3
"""Lowers the points of Lemon's map that stand in front of the tape's clear sky, in place: the towers and pale walls the fitting left where it saw only haze.
The scene fades in from white: its first pictures only take away what stands out clearly.
usage: voxel_sky.py [ROUNDS]   changes build/voxel/map.bin and the feet in scenes/voxel.txt"""

import os, re, sys, cv2, numpy as np
import tape

os.chdir(tape.ROOT)
F = "build/voxel/map.bin"
raw = np.fromfile(F, np.uint8)
m = raw[4 + 524 :].view("<u2").reshape(1024, 1024)
H = (m >> 8).astype(np.float32) / 4
pal = raw[4:388].reshape(128, 3).astype(np.float32)
C = pal[m & 127]
fog = raw[388:528] / 255.0
SKY = np.float32([149, 142, 166])
p = np.loadtxt("scenes/voxel.path")
T = p[:, 0] + 0.04
vid = tape.video(259.1, 277.5)
first = 6478
D = 17 + 1.0625 * np.arange(140)
side = np.median(vid[25:400:3, 8:40, :, ::-1].astype(np.float32) / tape.edge("voxel")[8:40], 1)
side = np.median(
    side / np.median(side, 1, keepdims=True), 0
)  # what is left of the tape's uneven brightness at its sides, without the fades
land = []
dark = []
for t in T:
    v = vid[min(int(round(t * 25)) - first, len(vid) - 1)][..., ::-1].astype(np.float32) / tape.edge("voxel") / side
    s = np.median(v[8:40].reshape(-1, 3), 0)
    g = np.abs(cv2.GaussianBlur(v, (0, 0), 1.2) - s).sum(-1) > 15
    g[:3] = 0
    g = cv2.morphologyEx(g.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2)))
    g[-1] = 1
    r = g.argmax(0)
    r = np.minimum(r[0::2], r[1::2])
    land.append(cv2.erode(r.astype(np.float32)[None], np.ones((1, 3)))[0])
    d = (s - cv2.GaussianBlur(v, (0, 0), 1.2)).sum(-1) > (9 if t > 259.5 else -999)
    d[:3] = 0
    d = cv2.morphologyEx(d.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 3)))
    d[-1] = 1
    r = d.argmax(0)
    dark.append(np.minimum(r[0::2], r[1::2]))  # the row where each column's land begins
off = (np.arange(160) * 2 + 1 - 160) / 212.0
for turn in range(int(sys.argv[1]) if len(sys.argv) > 1 else 4):
    seen = np.zeros(H.size, np.int32)
    bad = np.zeros(H.size, np.int32)
    most = np.zeros(H.size)
    n_ = 0
    for q, top, top2 in zip(p, land, dark):
        k = 12 if q[0] < 259.5 else 1  # the few pictures of the fade show land that no other does
        a = np.radians(q[4])
        s, c = np.sin(a), np.cos(a)
        row = 100 + 212 * np.radians(q[5])
        x = np.floor(q[1] + np.outer(D, s + off * c)).astype(int) % 1024
        z = np.floor(q[3] + np.outer(D, c - off * s)).astype(int) % 1024
        i = z * 1024 + x
        h = H.ravel()[i]
        y = row - 212 * (h - q[2]) / D[:, None]
        before = np.minimum.accumulate(np.vstack([np.full((1, 160), 200.0), y]), 0)[:-1]
        shown = (y < before - 0.5) & (y < 199)
        col = C.reshape(-1, 3)[i] * (1 - fog[:, None, None]) + SKY * fog[:, None, None]
        plain = np.abs(col - SKY).sum(-1) > 14
        pale = col.sum(-1) > SKY.sum() + 4
        over = shown & ((y < top - 2.5) & plain | (y < top2 - 1.5) & pale)
        top = np.where(
            pale & ~((y < top - 2.5) & plain), top2, top
        )  # haze makes land darker than this sky, never lighter
        np.add.at(seen, i[shown], k)
        np.add.at(bad, i[over], k)
        np.add.at(most, i[over], k * (q[2] + (row - top + 1) * D[:, None] / 212)[over])
    go = (bad >= 1) & (bad >= 0.3 * seen)
    new = np.minimum(H.ravel(), most / np.maximum(bad, 1)).clip(1)
    print(
        "round %d: %d points lowered, by %.1f on average"
        % (turn + 1, go.sum(), (H.ravel() - new)[go].sum() / max(go.sum(), 1))
    )
    H = np.where(go, new, H.ravel()).reshape(H.shape).astype(np.float32)
# A tree against the sky is easily taken for a hill: the ground around its foot is no higher than that, or little
Z, X = np.mgrid[:1024, :1024] + 0.5
for x, z, foot in re.findall(r"^thing tree (\S+) (\S+) \S+ *# (\S+)", open("scenes/voxel.txt").read(), re.M):
    r = np.hypot((X - float(x) + 512) % 1024 - 512, (Z - float(z) + 512) % 1024 - 512)
    top = np.where(r < 65, float(foot) + 0.5 + 0.06 * r, 99)
    print("tree at %s %s: %d points of the ground were too high" % (x, z, (H > top).sum()))
    H = np.minimum(H, top).astype(np.float32)
# Points higher than the highest mast, and bright ones in the colour of the sky, are not land: the fit put the sky between a plant's branches there. They become
# like the nearest land
no = (np.abs(pal - SKY).max(1) < 26) & (pal[:, 2] >= pal[:, 0] - 2)
no = no[m & 127] | (H > 54)
_, near = cv2.distanceTransformWithLabels(no.astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
at = np.zeros(near.max() + 1, int)
at[near[~no]] = np.nonzero(~no.ravel())[0]
H = H.ravel()[at[near]]
H = np.where(no, cv2.GaussianBlur(H, (0, 0), 2), H)
m[:] = m.ravel()[at[near]]
print("%d points of sky made land" % no.sum())
m[:] = (np.round(H * 4).clip(0, 255).astype(np.uint16) << 8) | (m & 255)
raw.tofile(F)
h = m >> 8
f = "scenes/voxel.txt"
t = open(f).read()
open(f, "w").write(
    re.sub(
        r"^thing (\S+) (\S+) (\S+) \S+ *# (\S+)",
        lambda k: (
            "thing %s %s %s %.2f   # %s"
            % (k[1], k[2], k[3], float(k[4]) - h[int(float(k[3])) % 1024, int(float(k[2])) % 1024] / 4, k[4])
        ),
        t,
        flags=re.M,
    )
)
