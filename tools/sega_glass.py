#!/usr/bin/env python3
"""The last SEGA picture the way it was probably made: solid glass letters with grooves, the same letters twirled behind them, also seen through the glass,
and a lens flare in front. One table of colours serves all letters: by how far a point is from the nearest edge or groove and which way that lies, once more for the
light near the flare. The bars' open ends don't count as edges, the shine runs straight out of them. The title line is drawlogo.py's.
usage: sega_glass.py   needs build/stills_tape/sega.raw and build/stills/sega.raw; writes build/stills/sega_glass.raw"""

import numpy as np, cv2
import drawlogo as D, sega_letters
from scipy.optimize import nnls
from scipy.ndimage import distance_transform_edt as dt

Z = 4
H, W = 800, 1280
# the letters are constructed upright (sega_letters.py) and put on the tape's picture by one perspective: its four corners, in pixels
LETTERS = [0.103, 5.241, 5.684, 4.35, 10.17, 5.031, 14.803, 5.924, 0.338, 0.318]
PLACE = [[10.86, 59.141], [307.485, 59.147], [304.574, 145.913], [11.035, 145.301]]
FOOT, TOP = (0.216, 0.106)  # how much further the S's lower bars reach to the left, its upper ones to the right
M = cv2.getPerspectiveTransform(np.float32([(0, 0), (20.7, 0), (20.7, 6), (0, 6)]), np.float32(PLACE) * Z)
put = lambda p: (cv2.perspectiveTransform(np.float64(p)[None], M)[0] * 16).round().astype(np.int32)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
FX, FY = 608, 408
TWIRL = [
    164.3,
    101.2,
    169.7,
    0.691,
    381.4,
    2.476,
    -4.65,
    2.23,
    0.996,
    0.91,
]  # the same filter as behind ZYRINX (scenes/logos/zyrinx.shapes), stronger and the other way round, on letters a little flatter than the final ones
LINES = dict(
    streak=(52, 42, 50), ray0=(52, 46, 50), ray1=(28, 20, 26)
)  # the flare's thin lines: colours read off beside the letters


def word():
    w = sega_letters.word(LETTERS)
    s = w["S"]
    x = LETTERS[0]
    for p in [s["out"]] + s["cut"]:
        for q in p:
            if q[1] >= 3.99 and q[0] < x + 1.2:
                q[0] -= FOOT
            if q[1] <= 2.01 and q[0] > x + 3.6:
                q[0] += TOP
    s["slit"][1][0][0] -= FOOT
    s["slit"][0][1][0] += TOP
    return w


def outline(n, o):  # its pieces: (two points, is it the open end of a bar)
    r = []
    for p, q in zip(o, np.roll(o, -1, 0)):
        dx, dy = q - p
        e = n != "A" and abs(dy) > 1.8 and abs(dx) < 0.3 * abs(dy)
        if e and n == "G":
            u, d = (p, q) if p[1] < q[1] else (q, p)
            m = u + (d - u) / 3
            r += [((u, m), True), ((m, d), False)]  # only its upper bar is open
        else:
            r.append(((p, q), e))
    return r


def build():  # solid, (distance, direction) to edges and to grooves, the open ends as three thin lines
    so, rim, cut, end = (np.zeros((H, W), np.uint8) for _ in range(4))
    line = lambda m, p: cv2.polylines(m, [put(p)], False, 255, 1, cv2.LINE_8, 4)
    for n, l in word().items():
        cv2.fillPoly(so, [put(l["out"])], 255, cv2.LINE_8, 4)
        [line(end if e else rim, p) for p, e in outline(n, l["out"])]
        [line(rim, p) for p in l["slit"]]
        [line(cut, p) for p in l["cut"]]
    o = []
    for m in (rim, cut):
        d = dt(m == 0) / Z
        gy, gx = np.gradient(cv2.GaussianBlur(d.astype(np.float32), (0, 0), 1.5))
        o.append((d, np.arctan2(gy, gx)))
    e = dt(end == 0) / Z
    so = (so > 127).astype(np.float32)
    return so, o, [so * np.exp(-(((e - c) / 0.6) ** 2)) for c in (0.3, 1.5, 2.7)]


def table(so, o, far=(0, 1, 2, 3, 4, 5.5, 7.5), turn=8):  # soft bins, distance x direction: one shader for all letters
    r = []
    w = 1 / (1 + np.exp((o[0][0] - o[1][0]) * 3))
    last = len(far) - 1
    for (d, a), pick in zip(o, (w, 1 - w)):
        for i, c in enumerate(far):
            up = np.clip((d - far[i - 1]) / (c - far[i - 1]), 0, 1) if i else 1
            down = np.clip((far[i + 1] - d) / (far[i + 1] - c), 0, 1) if i < last else 1
            b = np.where(d < c, up, down)
            for k in range(turn):
                t = (a / (2 * np.pi) * turn - k) % turn
                r.append(so * pick * b * np.clip(1 - np.minimum(t, turn - t), 0, 1))
    return r


def melt(
    x, y
):  # where the letters dissolve into the swirl: the round left side of the S, the top and the right leg of the A
    b = lambda cx, cy, rx, ry: 1 / (1 + np.exp(np.minimum((np.hypot((x - cx) / rx, (y - cy) / ry) - 1) * 6, 50)))
    return np.maximum(b(20, 79, 20, 27), np.maximum(b(287, 92, 24, 34), b(238, 92, 10, 24) * 0.6))


def flare():
    r = np.hypot(xx - FX, yy - FY)
    o = [(f"halo{s}", np.exp(-((r / s) ** 2) / 2)) for s in (14, 32, 70, 140)] + [
        ("streak", np.exp(-(((yy - 411) / 3.0) ** 2)) * np.exp(-((abs(xx - FX) / 620) ** 3)))
    ]
    for i, (x0, y0, x1, y1) in enumerate(((336, 132, 850, 660), (420, 152, 928, 660))):
        l = np.hypot(x1 - x0, y1 - y0)
        d = abs((xx - x0) * (y1 - y0) - (yy - y0) * (x1 - x0)) / l
        t = ((xx - x0) * (x1 - x0) + (yy - y0) * (y1 - y0)) / l / l
        o.append((f"ray{i}", np.exp(-((d / 3) ** 2)) * ((t > 0) & (t < 1))))
    return o


small = lambda m, b: cv2.resize(
    cv2.GaussianBlur(m.astype(np.float32), (0, 0), b * Z), (320, 200), interpolation=cv2.INTER_AREA
)


def fit(T):
    so, o, ends = build()
    F = flare()
    own = sum(small(m, 0.4)[..., None] * np.float32(LINES[n]) for n, m in F if n in LINES)
    x = xx / Z
    near = np.exp(-(((x - 152) / 70) ** 2) - ((yy / Z - 102) / 50) ** 2)
    left = np.clip((150 - x) / 110, 0, 1)
    right = np.clip((x - 160) / 110, 0, 1)
    L = table(so, o) + ends
    fade = melt(x, yy / Z)
    L = [m * (1 - fade) for m in L] + [m * near for m in L] + [m * fade for m in table(so, o, (0, 2, 5), 4) + [so]]
    for m in table(so, o, (0, 2, 4.5), 4):  # what turns behind the letters is the letters themselves
        t = D.twirl(m.astype(np.float32), TWIRL)
        for s in (0, 1.6, 5):
            q = cv2.GaussianBlur(t, (0, 0), s * Z) if s else t
            L += [q * (1 - so), q * so]
    e = cv2.GaussianBlur(so, (0, 0), 1.2 * Z) * (1 - so)
    L += [e * w for w in (near, left, right)] + [m for n, m in F if n not in LINES]
    for i in range(6):  # the sides of the block, seen outside its face
        q = 1 + 0.17 * (i + 1) / 6
        m = cv2.GaussianBlur(
            cv2.warpAffine(so, np.float32([[q, 0, 640 * (1 - q)], [0, q, 400 * (1 - q)]]), (W, H)),
            (0, 0),
            (1 + i / 2) * Z,
        ) * (1 - so)
        L += [m * left, m * right, m * (1 - left - right)]
    F = np.stack([m for m in (small(m, 0.45) for m in L) if m.max() > 0.02])
    keep = np.zeros((200, 320), bool)
    keep[14:167] = 1
    A = (F * keep).reshape(len(F), -1).T
    G = np.linalg.cholesky(A.T @ A + np.eye(len(F)) * 2.0).T
    C = np.stack(
        [nnls(G, np.linalg.solve(G.T, A.T @ ((T - own)[..., j] * keep).ravel()), maxiter=50000)[0] for j in range(3)], 1
    )
    im = np.tensordot(F, C, (0, 0)) + own
    return im, np.sqrt((((im - T) * keep[..., None]) ** 2).mean()), len(F)


if __name__ == "__main__":
    cv2.setNumThreads(2)
    im, e, n = fit(D.tape("sega") - np.array([0, 0, 8.0]))
    print("off by %.2f with" % e, n, "parts")
    v = ((im + np.array([0, 0, 8.0])).clip(0, 255) * 31 / 255 + 0.5).astype(np.uint16)
    d = np.fromfile(D.ROOT + "/build/stills/sega.raw", "<u2").reshape(200, 320)
    t = np.stack([d >> k & 31 for k in (0, 5, 10)], -1)
    u = v[167:176].copy()
    v[167:] = np.maximum(v, t)[167:]
    v[176:] = t[176:]
    v = np.concatenate(
        [v, u]
    )  # the title line lies over the swirl's lower edge; what is beneath it, seen until it is typed, goes below the picture
    (v[..., 0] | v[..., 1] << 5 | v[..., 2] << 10).astype("<u2").tofile(D.ROOT + "/build/stills/sega_glass.raw")
