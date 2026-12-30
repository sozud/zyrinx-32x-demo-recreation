#!/usr/bin/env python3
"""Reads the swirl's numbers off the tape and writes them as a scene file (what the effect does is told in src/swirl.c).

  tools/swirl_measure.py OUT      about five minutes; steps already done are kept in build/swirl/ (delete it to start again)

1. one picture for each step of the effect (a step is three pictures of a television, 0.05005 s)
2. zoom and turn of every step: twice the new picture less the one two steps ago is the last one, turned and made larger
3. straight lines through these, between knots placed by hand (KNOTS)
4. the new points of light: what a picture has more than the two before it explain, and the next one agrees with. Four in each step
5. the row of points: its two ends every third step, started from places read off the pictures (ROW)
All pictures of the effect are used, so there are none held back; scenes/swirl.fitted lists those that points of light were read from."""

import os, sys, numpy as np, cv2
from scipy.optimize import least_squares, minimize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tape

cv2.setNumThreads(1)
START, STEP, STEPS = 201.4375, 0.05005, 508
KNOTS = dict(
    zoom=(
        (0, -0.027),
        (43, -0.0272),
        (85, -0.0277),
        (86, -0.0475),
        (107, -0.0472),
        (112, -0.067),
        (156, -0.067),
        (173, -0.0772),
        (178, -0.0605),
        (187, -0.0605),
        (193, -0.0362),
        (207, -0.0372),
        (216, -0.0283),
        (232, -0.0285),
        (252, -0.0237),
        (281, -0.0237),
        (295, -0.078),
        (323, -0.079),
        (342, -0.0935),
        (375, -0.0925),
        (391, -0.0815),
        (412, -0.081),
        (414, -0.08),
        (478, -0.08),
        (489, -0.12),
        (497, -0.1205),
        (506, -0.092),
    ),
    turn=(
        (0, 0),
        (43, 0),
        (46, 0.0175),
        (55, 0.0175),
        (57, 0.0297),
        (83, 0.0297),
        (88, 0.029),
        (115, 0.0286),
        (117, 0.0398),
        (141, 0.04),
        (175, -0.155),
        (192, -0.158),
        (194, -0.161),
        (206, -0.159),
        (217, -0.0955),
        (232, -0.0957),
        (252, 0.0239),
        (281, 0.0239),
        (295, 0.0224),
        (317, 0.022),
        (342, 0.167),
        (375, 0.168),
        (391, 0.079),
        (412, 0.0787),
        (415, 0.0617),
        (494, 0.06),
        (506, 0.042),
    ),
)
ROW = np.array(
    [
        [215, 229, 122, 238, 166],
        [219, 232, 128, 229, 169],
        [225, 223, 133, 228, 157],
        [231, 214, 138, 224, 148],
        [237, 220, 133, 201, 148],
        [243, 218, 123, 189, 155],
        [251, 214.7, 111, 174.2, 163.4],
        [260, 207.8, 97, 157.5, 173.2],
        [269, 205, 79, 140, 168],
        [275, 201.7, 66.8, 129, 159],
        [284, 197, 49.8, 114, 153],
        [290, 195.5, 44, 104, 147],
        [296, 195, 56, 104, 138],
        [302, 197.6, 61, 112.4, 133.7],
        [308, 184, 80.8, 125.9, 126.6],
        [314, 182, 91.3, 136.8, 120.8],
        [320, 177.8, 98, 149, 118],
        [329, 171, 101, 163, 118],
        [335, 173.9, 101.2, 166.5, 132.2],
        [341, 185.6, 97.8, 159, 144.8],
        [347, 197.9, 94.5, 153, 156.2],
        [353, 210.7, 89.7, 147.3, 167],
        [358, 220, 87, 143, 175],
    ]
)
DARK, FULL = 0.035, 1.25  # the lit parts lie this much below the tape's own dark; the brightest there is. White is 1
yy, xx = np.mgrid[0:200, 0:320].astype(np.float32)
yi, xi = np.mgrid[0:200, 0:320]


def saved(name, make):
    f = f"build/swirl/{name}.npy"
    os.makedirs("build/swirl", exist_ok=True)
    if not os.path.exists(f):
        np.save(f, make())
    return np.load(f)


def source(x, y, z, r):
    return x + z * (x - 160) + r * (y - 103) + 0.5, y - r * (x - 160) + z * (y - 103) - 0.5


def turned(a, z, r):
    return a[
        np.floor(yi - r * (xi - 160.0) + z * (yi - 103.0)).astype(int).clip(0, 199),
        np.floor(xi + z * (xi - 160.0) + r * (yi - 103.0) + 1).astype(int).clip(0, 319),
    ]


def pictures():
    a = 201.32
    v = tape.video(a, 227.0).astype(np.float32) / tape.edge()
    out = []
    for n in range(-2, STEPS):
        q = START + STEP * n
        k = min(
            (i for i in range(len(v)) if q <= a + i / 25 + 1e-6 < q + STEP),
            key=lambda i: abs((a + i / 25 - q) / STEP - 0.45),
        )
        out.append(np.clip((v[k] @ np.float32([0.114, 0.587, 0.299]) - 51.4) / (218 - 51.4), -0.1, 1.2))
    return np.array(out, np.float32)


def ways(L):
    B = np.array([cv2.GaussianBlur(x, (0, 0), 0.7) for x in L])
    s = (slice(8, 192, 2), slice(20, 312, 2))
    out = []
    last = np.zeros(2)
    for k in range(2, len(L)):
        T = B[k][s] * 2 - B[k - 2][s]
        on = B[k][s] > 0.03
        if on.sum() < 60:
            continue

        def f(q):
            r = (turned(B[k - 1], *q)[s] - T)[on]
            return np.minimum(np.abs(r - np.median(r)), 0.08).mean() * 50

        m = min(
            (
                minimize(
                    f,
                    a,
                    method="Nelder-Mead",
                    options=dict(initial_simplex=[a, [a[0] - 0.012, a[1]], [a[0], a[1] + 0.012]], maxiter=60),
                )
                for a in ([last, (-0.03, 0), (-0.07, 0.04)] if k % 8 == 0 else [last])
            ),
            key=lambda r: r.fun,
        )
        out.append([k - 2, *m.x, m.fun])
        last = m.x
    return np.array(out)


def lines(n, y, knots):
    "knots at whole steps, moved and set so that most steps lie on the lines"
    k = np.array(knots, float)
    step, v = k.T
    fit = lambda step, v: least_squares(lambda q: np.arctan((np.interp(n, step, q / 100) - y) / 0.001), v * 100).x / 100
    cost = lambda step, v: np.arctan(np.abs(np.interp(n, step, v) - y) / 0.001).sum()
    v = fit(step, v)
    best = cost(step, v)
    for _ in range(3):
        for i in range(1, len(step) - 1):
            for d in (-2, -1, 1, 2):
                s = step.copy()
                s[i] += d
                if not s[i - 1] < s[i] < s[i + 1]:
                    continue
                w = fit(s, v)
                c = cost(s, w)
                if c < best - 0.05:
                    step, v, best = s, w, c
    return step, v


class Sparks:
    SIZES = np.arange(4.5, 11.1, 1.0)

    def __init__(s, L, zz, rr):
        s.L, s.zz, s.rr = L + DARK, zz, rr
        q = np.arange(-12, 13)
        s.forms = [
            s.soft(np.clip(1 - (q[:, None] ** 2 + q[None] ** 2) / R**2, 0, None).astype(np.float32)) for R in s.SIZES
        ]

    soft = staticmethod(lambda m: cv2.GaussianBlur(m, (0, 0), 0.8))

    def old(s, k):
        return ((s.L[k - 2] + turned(s.L[k - 1], s.zz[k], s.rr[k])) / 2 - 0.0191).clip(0, 2)

    def draw(s, q, k=None):
        o = np.zeros((200, 320), np.float32)
        for x, y, R, a in q:
            if k is not None:
                x, y = source(x, y, s.zz[k], s.rr[k])
            i0, i1, j0, j1 = [int(v) for v in (max(x - 13, 0), min(x + 14, 320), max(y - 13, 0), min(y + 14, 200))]
            if i1 > i0 and j1 > j0:
                o[j0:j1, i0:i1] += a * np.clip(
                    1 - ((xx[j0:j1, i0:i1] - x) ** 2 + (yy[j0:j1, i0:i1] - y) ** 2) / R**2, 0, None
                )
        return o

    def refit(s, q0, k, b1, b2):
        m = np.zeros((200, 320), bool)
        m2 = m.copy()
        sc = np.array([1, 1, 5, 0.1])
        for q in q0:
            x, y = source(q[0], q[1], s.zz[k + 1], s.rr[k + 1])
            m |= (xx - q[0]) ** 2 + (yy - q[1]) ** 2 < 144
            m2 |= (xx - x) ** 2 + (yy - y) ** 2 < 144

        def f(p):
            q = p.reshape(-1, 4) * sc
            return np.r_[
                (s.soft(np.clip(b1 + s.draw(q), 0, FULL)) - s.L[k])[m],
                np.clip(s.soft(np.clip(b2 + s.draw(q, k + 1), 0, FULL)) - s.L[k + 1], -0.1, 0.1)[m2] * 0.8,
            ]

        lo = np.maximum(q0 - [5, 5, 3, 0.4], [-9, -9, 3.5, 0.05])
        hi = np.minimum(q0 + [5, 5, 3, 0.4], [330, 210, 12, 0.8])
        return (
            least_squares(
                f,
                (q0.clip(lo, hi) / sc).ravel(),
                bounds=((lo / sc).ravel() - 1e-6, (hi / sc).ravel() + 1e-6),
                diff_step=0.01,
                max_nfev=6,
                loss="soft_l1",
                f_scale=0.03,
            ).x.reshape(-1, 4)
            * sc
        )

    def pick(s, k, b1, b2, q):
        A = s.L[k] - s.soft(np.clip(b1 + s.draw(q), 0, FULL))
        B = turned(s.L[k + 1] - s.soft(np.clip(b2 + s.draw(q, k + 1), 0, FULL)), s.zz[k + 1], s.rr[k + 1])
        S = np.minimum((A + B) / 2, np.minimum(A, B) * 1.5 + 0.03)
        best = (0, 0, 0, 0, 0)
        for R, form in zip(s.SIZES, s.forms):
            n = cv2.filter2D(S, -1, form)
            G = np.where(n > 0, n * n / (form**2).sum(), 0)
            G[:3] = G[-3:] = 0
            y, x = np.unravel_index(G.argmax(), G.shape)
            if G[y, x] > best[0]:
                best = (G[y, x], x, y, R, n[y, x] / (form**2).sum())
        return best

    def all(s):
        out = []
        prev = np.zeros((0, 4))
        for n in [*range(0, 216), *range(359, 450)]:
            k = n + 2
            prev = prev if n != 359 else prev[:0]
            b1 = s.old(k) + s.draw(prev, k)
            b2 = s.old(k + 1)
            q = np.zeros((0, 4))
            for _ in range(7):
                c = s.pick(k, b1, b2, q)
                if c[0] < 0.45 or c[4] < 0.09:
                    break
                q = s.refit(np.vstack([q, [c[1], c[2], c[3], min(max(c[4], 0.15), 0.7)]]), k, b1, b2)
                q = q[q[:, 3] > 0.1]
            prev = q
            out += [(n, *v) for v in q[np.argsort(-q[:, 3] * q[:, 2] ** 2)][:4]]  # there are four; more are noise
        return np.array(out)


def rows(L, zz, rr, num=10, R=5.5, a=0.5):
    L = np.array([cv2.GaussianBlur(x, (0, 0), 0.7) for x in L])
    s = (slice(6, 194, 2), slice(20, 312, 2))
    X, Y = xx[s], yy[s]
    out = []

    def dots(q, k=None):
        o = np.zeros_like(X)
        t = np.linspace(0, 1, num)
        x, y = q[0] + (q[2] - q[0]) * t, q[1] + (q[3] - q[1]) * t
        if k is not None:
            x, y = source(x, y, zz[k], rr[k])
        for i, j in zip(x, y):
            o = o + np.clip(1 - ((X - i) ** 2 + (Y - j) ** 2) / R**2, 0, None)
        return o

    for n in range(215, 359, 3):
        k = n + 2
        at = lambda n: np.array([np.interp(n, ROW[:, 0], ROW[:, i]) for i in range(1, 5)])
        b = ((L[k - 2] + turned(L[k - 1], zz[k], rr[k])) / 2 - 0.02).clip(0, 2)[s] + (
            a * dots(at(n - 1), k) if n > 215 else 0
        )
        f = lambda q: (
            np.minimum(np.abs(cv2.GaussianBlur(np.minimum(b + a * dots(q), 1.22), (0, 0), 0.4) - L[k][s]), 0.25).mean()
            * 100
        )
        g = at(n)
        r = minimize(
            f,
            g,
            method="Nelder-Mead",
            options=dict(
                initial_simplex=np.vstack([g] + [g + d for d in np.eye(4) * 3]), maxiter=80, xatol=0.1, fatol=0.001
            ),
        )
        out.append([n, *r.x])
    return np.array(out)


if __name__ == "__main__":
    L = saved("pictures", pictures)
    w = saved("ways", lambda: ways(L))
    w = w[w[:, 0] >= 5]
    K = {}
    steps = np.arange(-2, STEPS)
    for i, name in enumerate(("zoom", "turn")):
        K[name] = saved(name, lambda: np.array(lines(w[:, 0], w[:, 1 + i], KNOTS[name])))
        print(name, "median error", np.median(np.abs(np.interp(w[:, 0], *K[name]) - w[:, 1 + i])).round(5))
    zz, rr = (np.interp(steps, *K[n]) for n in ("zoom", "turn"))
    sp = saved("sparks", lambda: Sparks(L, zz, rr).all())
    row = saved("row", lambda: rows(L, zz, rr))
    A = 255 / 1.22
    o = [
        "# Numbers read off the tape by tools/swirl_measure.py",
        "kind swirl",
        "time 201.4 229.28",
        "sky 44 42 72",
        "clock 201.4375 50.05",
        "fade 255 8",
    ] + [f"{n} {a:.0f} {b:.5f}" for n in K for a, b in zip(*K[n])]
    o += (
        [f"dots 10 5.5 {0.5 * A:.0f}"]
        + ["row %d %.1f %.1f %.1f %.1f" % tuple(r) for r in row]
        + [f"spark {n:.0f} {x:.1f} {y:.1f} {r:.1f} {min(a * A, 255):.0f}" for n, x, y, r, a in sp]
    )
    open(sys.argv[1], "w").write("\n".join(o) + "\n")
    print(len(sp), "points of light")
