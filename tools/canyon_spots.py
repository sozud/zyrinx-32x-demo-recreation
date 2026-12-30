#!/usr/bin/env python3
"""The canyon's nine tiles of 64 x 64 in 16 shades. Each is one square of ground that the tape shows large, sharp and evenly lit: a time and the square's four corners on the
picture (scenes/canyonsix4.spots, found once by hand and eye). It is laid flat, its light taken out, and its edges are cut so that it goes on into itself.
What the shades are coloured with is in scenes/canyonsix4.colours.   usage: canyon_spots.py   writes build/sheets/canyonsix4_*.t8 and canyonsix4.pal"""

import os, sys, numpy as np, cv2
from tape import ROOT, video, edge

cv2.setNumThreads(1)
M = 72
NAME = "canyonsix4"
LW = np.array([0.3, 0.59, 0.11])
HARD, TOP = 1.7, 92.0
CONTRAST = {"g": 1.1, "p": 1.25, "r": 1.15, "v": 1.5}  # each material's
HUE = {
    "g": [1.0852, 0.9898, 0.8221],
    "p": [1.0642, 0.9823, 0.9195],
    "r": [1.2118, 0.9181, 0.8614],
    "v": [1.0063, 1.0577, 0.6732],
}  # grass and rock, for the grass's edge
C = np.loadtxt(f"{ROOT}/scenes/{NAME}.colours", dtype=int).reshape(128, 3)


def spot(t, corners):  # the square laid flat, M x M
    H = cv2.getPerspectiveTransform(
        np.float32([[0, 0], [M - 1, 0], [M - 1, M - 1], [0, M - 1]]), np.float32(corners).reshape(4, 2)
    )
    u, v = np.meshgrid(np.arange(M), np.arange(M))
    w = H[2, 0] * u + H[2, 1] * v + H[2, 2]
    x, y = [((H[i, 0] * u + H[i, 1] * v + H[i, 2]) / w).astype(np.float32) for i in (0, 1)]
    return cv2.remap(np.asarray(video(t, t + 0.02)[0])[..., ::-1].astype(np.float32) / edge(), x, y, cv2.INTER_CUBIC)


def cut(A, B):  # A over B, 8 wide: where to change over, along the first axis
    e = ((A - B) ** 2).sum(-1)
    c = e.copy()
    for y in range(1, len(c)):
        c[y] += np.minimum(np.minimum(c[y - 1], np.r_[1e9, c[y - 1, :-1]]), np.r_[c[y - 1, 1:], 1e9])
    x = int(c[-1].argmin())
    m = np.zeros(e.shape, np.float32)
    for y in range(len(c) - 1, -1, -1):
        m[y, : x + 1] = 1
        x = min(
            max(x + int(np.argmin([c[y - 1, k] if 0 <= k < c.shape[1] else 1e9 for k in (x - 1, x, x + 1)])) - 1, 0),
            c.shape[1] - 1,
        )
    return cv2.GaussianBlur(m, (3, 3), 0.6)[..., None]


def wrap(a):
    for _ in range(2):
        m = cut(a[:, 64:], a[:, :8])
        a = np.concatenate([a[:, 64:] * m + a[:, :8] * (1 - m), a[:, 8:64]], 1).transpose(1, 0, 2)
    return a


def tiles(patches):  # name: 64 x 64 places in the palette
    grey, flat = {}, {}
    for k in "gprv":
        first = None
        for n, a in enumerate(patches[k]):
            l = a @ LW
            a = a / cv2.GaussianBlur(l, (0, 0), 16, borderType=cv2.BORDER_REFLECT)[..., None]
            a = wrap(a.astype(np.float32))
            a = a / a.mean((0, 1))
            y = (a @ LW)[..., None]
            a = 1 + (y - 1) * CONTRAST[k] * HARD / max(y.std() / 0.16, 0.6) + (a - y) * 0.8
            if first is None:
                first = a
            else:
                y, x = np.mgrid[:64, :64] - 31.5
                r = np.maximum(abs(x), abs(y)) + 2 * np.sin(np.arctan2(y, x) * 5 + n)
                m = np.clip((29 - r) / 2, 0, 1)[..., None]
                a = a * m + first * (1 - m)  # the same border
            flat[k + str(n)] = np.clip(a, 0.5 if k != "r" else 0.3, 2.6)
            q = (flat[k + str(n)] * HUE[k]) @ LW
            grey[k + str(n)] = q / q.mean()
    out = {}
    for k in "gpr":
        a = np.concatenate([grey[n].reshape(-1) for n in grey if n[0] == k]).astype(np.float32)
        cv2.setRNGSeed(1)
        c = np.sort(cv2.kmeans(a[:, None], 16, None, (3, 80, 1e-4), 4, cv2.KMEANS_PP_CENTERS)[2][:, 0])
        for n in grey:
            if n[0] == k:
                out[n] = np.abs(grey[n][..., None] - c).argmin(-1) + {"g": 1, "p": 5, "r": 6}[k] * 16
    rng = np.random.default_rng(5)
    x = np.arange(64)
    base = (
        34
        + 5 * np.sin(x * 2 * np.pi / 64)
        + np.repeat(np.concatenate([rng.permutation([-4, 4, -2, 5, -5, 2, 4, -4]) for _ in (0, 1)]), 4) * 1.1
    )
    y = np.arange(64)[:, None]
    m = np.clip((base - y) / 1.5 + 0.5, 0, 1)[..., None]
    rim = np.exp(-(((y - base - 2) / 2.0) ** 2))[..., None]
    sh = np.exp(-(((y - base - 6) / 2.0) ** 2))[..., None]
    t = (flat["v0"] * HUE["v"] * m + flat["p0"] * HUE["p"] * (1 - m)) * (
        1 + 0.45 * rim * (np.repeat(np.arange(16) % 2, 4)[None, :, None]) - 0.35 * sh
    )  # grass above, its ragged edge, rock below
    out["t0"] = ((np.clip(t, 0, 3)[:, :, None] * TOP / 8.226 - C[112:]) ** 2).sum(-1).argmin(-1) + 112
    return out


if __name__ == "__main__":
    patches = {k: [] for k in "gprv"}
    for l in open(f"{ROOT}/scenes/{NAME}.spots"):
        if l.strip() and l[0] != "#":
            k, t, *c = l.split()
            patches[k].append(spot(float(t), list(map(float, c))))
    os.makedirs(ROOT + "/build/sheets", exist_ok=True)
    (C[:, 0] | C[:, 1] << 5 | C[:, 2] << 10).astype("<u2").tofile(f"{ROOT}/build/sheets/{NAME}.pal")
    for n, i in tiles(patches).items():
        if n != "v0":
            (i * 2 - 128).astype(np.int8).tofile(f"{ROOT}/build/sheets/{NAME}_{n}.t8")
