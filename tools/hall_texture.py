#!/usr/bin/env python3
"""Textures of the hall (corridor scene): every picture is thrown back onto the walls, the floor and the ceiling of build/hall/plan.json and averaged; what
distance does to the brightness is measured along with it, and each picture's camera is moved until the textures lie on it. Uses every third picture.
usage: hall_texture.py [--again]   writes build/hall/tex.npz (textures, haze, camera) and build/look/hall_ours.png; prints SSIM for pictures used and not used"""

import json, sys, numpy as np, cv2
from tape import ROOT, FOCAL, edge, video

P = json.load(open(ROOT + "/build/hall/plan.json"))
EYE, ROW = P["eye"], P["row"]
TOP = 1.75
RES = 56
FAR = 9.0
cam = np.array(P["camera"])
W = P["walls"]
LIFT = edge()
BOTTOM = 193
# faces: name, along x (True) or along z, fixed coordinate, from, to
back = W["back"][2]
F = (
    [("back", True, back, W["block1"][1] - 0.05, 14.0)]
    + [
        (n, True, W[n][2], W[n][0], W[n][1])
        for n in ("pier", "statue", "pillar1", "pillar2", "block1", "block2", "block3", "block4")
    ]
    + [("door", True, W["door"][2], -17.0, W["block3"][0] + 0.05)]
)
for n in ("pier", "statue", "pillar1", "pillar2", "block1", "block2", "block3", "block4"):
    x0, x1, z, b = W[n]
    b = b or {"block2": W["block1"][2], "block3": W["door"][2], "block4": W["door"][2]}.get(n, back)
    F += [(n + " left", False, x0, z, b), (n + " right", False, x1, z, b)]
F.append(("far end", False, 9.6, 2.6, back))
NF = len(F)
U = (np.arange(320) + 0.5 - 160) / FOCAL
V = np.arange(200) + 0.5
SIZE = [(int((TOP + EYE) * RES) + 1, max(2, int((b - a) * RES) + 1)) for _, _, _, a, b in F]
FT = (4 * 0.2668, 0.880)
ZR = (0.4, 5.6)  # the floor and the ceiling repeat along x every FT; along z nothing repeats that could be measured
PATCH = [
    (0, max(x0 - 0.3, -17), x1 + 0.3, z - 0.45, b or z) for n, (x0, x1, z, b) in W.items() if n not in ("back", "door")
] + [
    (1, W["statue"][0] - 0.6, W["statue"][1] + 0.6, 2.1, 3.2)
]  # floor 0 or ceiling 1, x and z: light and skirting lie there
PS = [(max(2, int((z1 - z0) * RES) + 1), max(2, int((x1 - x0) * RES) + 1)) for _, x0, x1, z0, z1 in PATCH]
OFF = np.cumsum([0] + [h * w for h, w in SIZE] + [256 * 64] * 2 + [h * w for h, w in PS])


def look(cx, cz):  # for every point of the picture: number of the texture point, and the depth
    best = np.full(320, 1e9)
    who = np.zeros(320, int)
    s = np.zeros(320)
    for i, (_, along, c, a, b) in enumerate(F):
        if along:
            d = np.full(320, c - cz)
            q = cx + U * d
        else:
            with np.errstate(divide="ignore", invalid="ignore"):
                d = np.where(abs(U) > 1e-6, (c - cx) / U, 1e9)
                q = cz + d
        ok = (d > 0.05) & (d < best) & (q >= a) & (q <= b)
        best[ok] = d[ok]
        who[ok] = i
        s[ok] = q[ok] - a
    h = np.array([q[0] for q in SIZE])
    w = np.array([q[1] for q in SIZE])
    y = (V[:, None] - ROW) * best / FOCAL
    row = np.clip(((TOP + y) * RES).astype(int), 0, h[who] - 1)
    col = np.clip((s * RES).astype(int), 0, w[who] - 1)
    idx = np.array(OFF)[who] + row * w[who] + col
    dep = np.broadcast_to(best, (200, 320)).copy()
    for k, (lim, m) in enumerate(((EYE, y > EYE), (TOP, y < -TOP))):
        d = np.broadcast_to((lim * FOCAL / np.maximum(abs(V - ROW), 0.5))[:, None], (200, 320))
        X, Z = cx + U * d, cz + d
        j = (
            OFF[NF + k]
            + np.clip((Z - ZR[0]) / (ZR[1] - ZR[0]) * 256, 0, 255).astype(int) * 64
            + np.floor(X / FT[k] * 64).astype(int) % 64
        )
        for q, (kk, x0, x1, z0, z1) in enumerate(PATCH):
            if kk == k:
                h2, w2 = PS[q]
                r = (X >= x0) & (X < x1) & (Z >= z0) & (Z < z1)
                j = np.where(
                    r,
                    OFF[NF + 2 + q]
                    + np.clip((Z - z0) * RES, 0, h2 - 1).astype(int) * w2
                    + np.clip((X - x0) * RES, 0, w2 - 1).astype(int),
                    j,
                )
        idx = np.where(m, j, idx)
        dep = np.where(m, d, dep)
    return idx, dep


T0 = np.arange(229.32, cam[0, 0] - 0.03, 0.04)
cam = np.vstack([np.c_[T0, np.tile(cam[0, 1:], (len(T0), 1))], cam])
cam = cam[cam[:, 0] < 240.05]
NEW = np.r_[
    np.arange(240.08, 240.25, 0.04), 240.44, np.arange(241.48, 243.65, 0.04)
]  # to the door; in between the tape is destroyed
WALK = np.array(
    [
        [240.0, -10.1, 0.95],
        [240.2, -10.26, 1.07],
        [240.44, -10.4, 1.15],
        [241.48, -11.8, 1.34],
        [241.8, -12.39, 1.63],
        [243.0, -12.68, 2.64],
        [243.6, -12.66, 2.77],
    ]
)
cam = np.vstack(
    [cam, np.c_[NEW, np.interp(NEW, WALK[:, 0], WALK[:, 1]), np.interp(NEW, WALK[:, 0], WALK[:, 2])]]
)  # read off the door's edges
T = cam[:, 0]
keep = T > 0  # the first pictures were not solved: they start from the first that was
cam = cam[keep]
T = T[keep]
A = video(T[0], T[-1])
PIC = np.array([A[min(len(A) - 1, int(round((t - T[0]) * 25)))] for t in T])[..., ::-1].astype(np.float32) / np.maximum(
    LIFT, 0.8
)
use = np.arange(0, len(T), 3)
N = OFF[-1]
BIN = np.linspace(0, FAR, 19)


def haze(d, H):
    return np.interp(d, BIN, H)


def textures(cam, H, dark):  # seen = haze * texture + (1 - haze) * dark
    top = np.zeros((N, 3))
    bot = np.zeros(N)
    for i in use:
        j, d = look(*cam[i, 1:])
        g = haze(d, H)
        ok = np.zeros((200, 320), bool)
        ok[3 : BOTTOM - 2, 3:317] = 1
        j, g, p, w = j[ok], g[ok], PIC[i][ok] - (1 - g[ok])[:, None] * dark, np.minimum(1, 1.8 / d[ok]) ** 4
        bot += np.bincount(j, w * g * g, N)
        top += np.stack([np.bincount(j, w * g * p[:, k], N) for k in range(3)], 1)  # near views are the sharp ones
    return top / np.maximum(bot, 1e-6)[:, None], bot * 30


def draw(c, X, H, dark):
    j, d = look(*c)
    g = haze(d, H)[..., None]
    im = X[j] * g + (1 - g) * dark
    im[BOTTOM:] = dark * 0.5
    return im


def move(cam, X, H, dark, reach):  # the camera of each picture, by small tries on a softened picture
    out = cam.copy()
    for i in range(len(T)):
        t = cv2.GaussianBlur(PIC[i], (0, 0), 1.2)[4 : BOTTOM - 3, 4:316]
        cost = lambda c: np.abs(
            cv2.GaussianBlur(draw(c, X, H, dark).astype(np.float32), (0, 0), 1.2)[4 : BOTTOM - 3, 4:316] - t
        ).mean()
        c = out[i, 1:].copy()
        b = cost(c)
        st = reach
        while st > 0.004:
            for q in ((st, 0), (-st, 0), (0, st), (0, -st)):
                e = cost(c + q)
                if e < b:
                    b, c = e, c + q
                    break
            else:
                st /= 2
        out[i, 1:] = c
    return out


if __name__ == "__main__":
    H = np.interp(BIN, [0, 2, 9], [1, 1, 0.35])
    dark = np.float32([14, 5, 18])
    rounds = 3
    if "--again" in sys.argv:
        old = np.load(ROOT + "/build/hall/tex.npz")
        c0 = old["cam"]
        cam = cam.copy()
        H = old["H"]
        rounds = 1
        at = np.array([np.abs(c0[:, 0] - t).argmin() for t in T])
        known = np.abs(c0[at, 0] - T) < 0.021
        cam[known, 1:] = c0[at[known], 1:]  # from the last cameras
    cam0 = cam.copy()
    X, n = textures(cam, H, dark)
    for i in range(
        int(np.searchsorted(T, P["camera"][0][0] - 0.01)) - 1, -1, -1
    ):  # backwards from the first solved picture
        t = cv2.GaussianBlur(PIC[i], (0, 0), 1.5)[4 : BOTTOM - 3, 4:316]
        cost = lambda c: np.abs(
            cv2.GaussianBlur(draw(c, X, H, dark).astype(np.float32), (0, 0), 1.5)[4 : BOTTOM - 3, 4:316] - t
        ).mean()
        q = cam[i + 1, 1:]
        best = min((cost(q + (a, b)), a, b) for a in np.arange(-0.32, 0.33, 0.04) for b in np.arange(-0.32, 0.33, 0.08))
        cam[i, 1:] = q + best[1:]
        print("%.2f: miss %.1f, camera %.2f %.2f" % (T[i], best[0], *cam[i, 1:]))
    first = int(np.searchsorted(T, 240.06))
    if (
        "--again" not in sys.argv or not known[first:].all()
    ):  # towards the door: each picture is lined up, then added to the textures
        before = use
        use = before[before < first]
        X, n = textures(cam, H, dark)
        bot = n / 30
        top = X * bot[:, None]
        box_ = np.s_[4 : BOTTOM - 3, 4:316]
        for i in range(first, len(T)):
            t = cv2.GaussianBlur(PIC[i], (0, 0), 1.5)[box_]

            def cost(c):
                m = (bot[look(*c)[0]] > 0.02)[box_]
                return (
                    np.abs(cv2.GaussianBlur(draw(c, X, H, dark).astype(np.float32), (0, 0), 1.5)[box_] - t)[m].mean()
                    if m.mean() > 0.25
                    else 1e3
                )

            c = cam0[i, 1:] if i == first or T[i] - T[i - 1] > 0.1 else cam[i - 1, 1:] + cam0[i, 1:] - cam0[i - 1, 1:]
            wide = 5 if i == first or T[i] - T[i - 1] > 0.1 else 2
            b = cost(c)
            for st in (0.05, 0.02, 0.008):
                g = min(
                    (
                        (cost(c + (x * st, y * st)), x, y)
                        for x in range(-wide, wide + 1)
                        for y in range(-wide, wide + 1)
                    ),
                    key=lambda q: q[0],
                )
                c = c + (g[1] * st, g[2] * st)
                b = g[0]
                wide = 2
            cam[i, 1:] = c
            if i % 3 == 0:
                use = np.array([i])
                x1, n1 = textures(cam, H, dark)
                n1 = n1 / 30
                top += x1 * n1[:, None]
                bot += n1
                X = top / np.maximum(bot, 1e-6)[:, None]
            if i % 6 == 0:
                print("%.2f: miss %.1f, camera %.2f %.2f" % (T[i], b, *c), flush=True)
        use = before
    for rd in range(rounds):
        for _ in range(4):
            X, n = textures(cam, H, dark)
            a = np.zeros(len(BIN))
            b = np.zeros(len(BIN))
            for i in use[::3]:
                j, d = look(*cam[i, 1:])
                ok = (n[j] > 3) & (d < FAR)
                ok[:3] = 0
                ok[BOTTOM - 2 :] = 0
                x, p, k = X[j[ok]] - dark, PIC[i][ok] - dark, np.round(d[ok] / BIN[1]).astype(int)
                a += np.bincount(k, (x * p).sum(1), len(BIN))[: len(BIN)]
                b += np.bincount(k, (x * x).sum(1), len(BIN))[: len(BIN)]
            H = np.where(b > 1e4, a / np.maximum(b, 1), H)
            H /= np.interp(2.5, BIN, H)
        cam2 = move(cam, X, H, dark, 0.06 / (rd + 1) if rounds > 1 else 0.015)
        print(
            f"round {rd + 1}: camera moved {np.abs(cam2 - cam)[:, 1:].mean():.3f} in the mean, {np.abs(cam2 - cam)[:, 1:].max():.3f} at most",
            flush=True,
        )
        cam = cam2
    X, n = textures(cam, H, dark)
    np.savez_compressed(ROOT + "/build/hall/tex.npz", X=X, n=n, H=H, dark=dark, cam=cam)
    print("haze", dict(zip(BIN.round(1).tolist(), H.round(2).tolist())))
    from compare import ssim, ycc

    s = np.array(
        [
            ssim(
                ycc(draw(c[1:], X, H, dark).clip(0, 255).astype(np.float32), False),
                ycc((p * np.maximum(LIFT, 0.8)), True),
            ).mean()
            for c, p in zip(cam[::4], PIC[::4])
        ]
    )
    u = np.isin(np.arange(len(T))[::4], use)
    print(f"SSIM: used {s[u].mean():.3f}, not used {s[~u].mean():.3f}, worst {s.min():.3f} at {T[::4][s.argmin()]}")
    cv2.imwrite(
        ROOT + "/build/look/hall_ours.png",
        np.vstack([np.hstack([PIC[i], draw(cam[i, 1:], X, H, dark)]) for i in (8, 40, 70, 100, 130, 160)])[
            ..., ::-1
        ].clip(0, 255),
    )
