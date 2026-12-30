#!/usr/bin/env python3
"""The still logos, drawn from named shapes written by hand (scenes/logos/NAME.shapes) instead of copied from the tape.
usage: drawlogo.py NAME [--fit ROUNDS] [--solve] [--look]   writes build/stills/NAME.raw
--fit moves the shapes' points, never more than 3 pixels, to where the tape shows the edges: NAME.fitted. The colours and the strength of each glow are solved so that the sum of all shapes lies nearest
the tape's picture: NAME.colours. --fit and --solve read build/stills_tape/NAME.raw (the average of its pictures, tools/stillmean.py)"""

import os, sys, numpy as np, cv2
from tape import ROOT

Z = 4


def way(p, smooth, shut, n=8):  # through the points: round at the smooth ones, straight into the others
    k = len(p)
    out = []
    d = np.zeros_like(p)
    for i in range(k):
        if smooth[i] and (shut or 0 < i < k - 1):
            d[i] = (p[(i + 1) % k] - p[i - 1]) / 2
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    for i in range(k if shut else k - 1):
        a, b = p[i], p[(i + 1) % k]
        u = d[i] if d[i].any() else b - a
        v = d[(i + 1) % k] if d[(i + 1) % k].any() else b - a
        if not smooth[i] and not smooth[(i + 1) % k]:
            out.append(a[None])
            continue
        s = np.linalg.norm(b - a)
        u, v = (w * min(1, s / (np.linalg.norm(w) + 1e-9)) for w in (u, v))
        out.append(
            (2 * t**3 - 3 * t**2 + 1) * a + (t**3 - 2 * t**2 + t) * u + (3 * t**2 - 2 * t**3) * b + (t**3 - t**2) * v
        )
    return np.vstack(out + ([] if shut else [p[-1:]]))


def small(m, blur):
    return cv2.resize(cv2.GaussianBlur(m, (0, 0), blur * Z), (320, 200), interpolation=cv2.INTER_AREA)


LETTER = dict(
    S=[[(1, 0.12), (0.7, 0), (0.2, 0), (0, 0.15), (0, 0.35), (1, 0.6), (1, 0.85), (0.8, 1), (0, 1)]],
    C=[[(0.55 + 0.55 * np.cos(t), 0.5 + 0.5 * np.sin(t)) for t in np.linspace(0.65, 2 * np.pi - 0.65, 15)]],
    m=[[(0, 1), (0.22, 0), (0.5, 0.9), (0.78, 0), (1, 1)]],
    A=[[(0, 1), (0.5, 0), (1, 1)], [(0.2, 0.65), (0.8, 0.65)]],
    V=[[(0, 0), (0.5, 1), (1, 0)]],
    E=[[(1, 0), (0, 0), (0, 1), (1, 1)], [(0, 0.5), (0.8, 0.5)]],
    N=[[(0, 1), (0, 0), (1, 1), (1, 0)]],
    G=[[(1, 0), (0.2, 0), (0, 0.15), (0, 0.85), (0.2, 1), (1, 1), (1, 0.55), (0.5, 0.55)]],
    R=[[(0, 1), (0, 0), (0.8, 0), (1, 0.12), (1, 0.4), (0.8, 0.52), (0, 0.52)], [(0.4, 0.52), (1, 1)]],
    W=[[(0, 0), (0.27, 1), (0.5, 0), (0.73, 1), (1, 0)]],
    L=[[(0, 0), (0, 1), (1, 1)]],
    H=[[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, 0.48), (1, 0.48)]],
    X=[[(0, 0), (1, 1)], [(1, 0), (0, 1)]],
    O=[[(0.5 + 0.5 * np.cos(t), 0.5 + 0.5 * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 17)]],
    **{".": [[(0, 0.97), (0, 1)]]},
    T=[[(0, 0), (1, 0)], [(0.5, 0), (0.5, 1)]],
    M=[[(0, 1), (0, 0), (0.5, 0.6), (1, 0), (1, 1)]],
)


class Shape:
    strokes = 4  # how thick small writing is, in quarters of a pixel

    def __init__(s, w):
        s.kind, s.name = w[0], w[1]
        w = w[2:]
        s.text = ""
        if s.kind in ("ribbon", "cloud"):
            s.width = float(w.pop(0))
        if s.kind == "text":
            s.text = " ".join(w[2:])
            w = w[:2]
        if s.kind == "letters":
            s.width = float(w[0])
            s.each = [(c[0], float(c.split(":")[1]), float(c.split(":")[2])) for c in w[3:] if c != "_"]
            s.ends = []
            w = [f"0,{w[1]}", f"0,{w[2]}"] + w[3:]
            for c in w[2:]:
                s.ends.append(s.ends[-1] + 1 if c == "_" else round(float(c.split(":")[2]) / Z) + 2)
            w = w[:2]
        s.p = np.array([list(map(float, q.strip("~").split(","))) for q in w])
        s.smooth = [q[0] == "~" or s.kind in ("ribbon", "cloud") for q in w]
        s.first = s.p.copy()

    def mask(s):
        m = np.zeros((200 * Z, 320 * Z), np.float32)
        if s.kind == "text":
            a, b = s.p
            k = len(s.text)
            w = (b[0] - a[0]) / (k - 0.22)  # thin tall letters, each a few strokes in a box of 0..1
            for i, c in enumerate(s.text):
                for l in LETTER.get(c, ()):
                    cv2.polylines(
                        m,
                        [
                            ((np.array(l, float) * [w * 0.78, b[1] - a[1] - 4] + [a[0] + i * w, a[1] + 2]) * 16)
                            .round()
                            .astype(np.int32)
                        ],
                        False,
                        1.0,
                        Shape.strokes,
                        cv2.LINE_AA,
                        4,
                    )
            return m
        if s.kind == "letters":
            for c, a, b in s.each:
                for l in LETTER[c]:
                    cv2.polylines(
                        m,
                        [
                            ((np.array(l, float) * [b - a, s.p[1][1] - s.p[0][1]] + [a, s.p[0][1]]) * 16)
                            .round()
                            .astype(np.int32)
                        ],
                        False,
                        1.0,
                        round(s.width),
                        cv2.LINE_AA,
                        4,
                    )
            return m
        q = [(way(s.p, s.smooth, s.kind != "ribbon") * 16).round().astype(np.int32)]
        if s.kind == "ribbon":
            cv2.polylines(m, q, False, 1.0, max(1, round(s.width)), cv2.LINE_AA, 4)
        else:
            cv2.fillPoly(m, q, 1.0, cv2.LINE_AA, 4)
        return m


def twirl(
    m, v
):  # a paint program's twirl: turned about (cx, cy) by angle * (1 - r) ^ power inside an ellipse, on a copy that was first moved and scaled a little
    cx, cy, R, e, turn, power, dx, dy, sx, sy = v
    y, x = np.mgrid[0 : m.shape[0], 0 : m.shape[1]].astype(np.float32) / Z
    X, Y = x - cx, (y - cy) / e
    a = np.radians(turn) * np.clip(1 - np.hypot(X, Y) / R, 0, None) ** power
    c, q = np.cos(a), np.sin(a)
    return cv2.remap(
        m,
        ((cx + dx + (X * c - Y * q) * sx) * Z).astype(np.float32),
        ((cy + dy + (X * q + Y * c) * e * sy) * Z).astype(np.float32),
        cv2.INTER_LINEAR,
    )


class Logo:
    def __init__(s, name):
        s.name, s.shapes, s.glows, s.soft, s.haze, s.shades, s.twirl, s.whirls = name, [], [], 0.55, 1.0, [], None, []
        s.dark = 0
        Shape.strokes = 4
        for l in open(f"{ROOT}/scenes/logos/{name}.shapes"):
            w = l.split("#")[0].split()
            if not w:
                continue
            if w[0] == "glow":
                s.glows.append(float(w[1]))
            elif w[0] == "twirl":
                s.twirl = [float(v) for v in w[1:]]
            elif w[0] == "whirl":
                s.whirls = [float(v) for v in w[1:]]
            elif w[0] == "shade":
                s.shades += [(q, w[1]) for q in w[2:]]
            elif w[0] == "strokes":
                Shape.strokes = int(w[1])
            elif w[0] == "dark":
                s.dark = float(
                    w[1]
                )  # the colours are solved with an error in dark places counting more, as the eye does: 1 / (this + brightness)
            elif w[0] == "soft":
                s.soft, s.haze = float(w[1]), float(w[2])
            else:
                s.shapes.append(Shape(w))
        f = f"{ROOT}/scenes/logos/{name}.fitted"
        if os.path.exists(f):
            old = {l.split()[0]: np.array(l.split()[1:], float).reshape(-1, 2) for l in open(f)}
            for q in s.shapes:
                if q.name in old and old[q.name].shape == q.p.shape and np.abs(old[q.name] - q.first).max() < 12.6:
                    q.p = old[q.name]
        s.masks = [q.mask() for q in s.shapes]
        s.build()

    def layer(s, i):
        q = s.shapes[i]
        m = s.masks[i]
        if q.kind == "fill":
            for j in range(i + 1, len(s.shapes)):
                if s.shapes[j].kind != "hole":
                    break
                m = m * (1 - s.masks[j])
            return small(m, s.soft)
        return (
            small(m, q.width / Z if q.kind == "cloud" else s.soft if q.kind in ("text", "letters") else s.haze)
            * s.clear
        )

    def build(s):
        w = np.zeros((200 * Z, 320 * Z), np.float32)
        full = []
        for i, q in enumerate(s.shapes):
            if q.kind == "fill":
                full.append(s.masks[i].copy())
            if q.kind == "hole":
                full[-1] *= 1 - s.masks[i]
        for m in full:
            w = np.maximum(w, m)
        s.words = {
            q.name: np.s_[int(q.p[0][1] / Z) : int(q.p[1][1] / Z) + 1, int(q.p[0][0] / Z) : int(q.p[1][0] / Z) + 1]
            for q in s.shapes
            if q.kind == "text"
        }
        s.clear = 1 - small(w, s.soft)
        t = twirl(w, s.twirl) if s.twirl else None
        w = cv2.resize(w, (320, 200), interpolation=cv2.INTER_AREA)
        s.index = [i for i, q in enumerate(s.shapes) if q.kind != "hole"]
        s.names = (
            [s.shapes[i].name for i in s.index] + [f"glow{g:g}" for g in s.glows] + [f"whirl{g:g}" for g in s.whirls]
        )
        s.L = np.stack(
            [s.layer(i) for i in s.index]
            + [cv2.GaussianBlur(w, (0, 0), g) * s.clear for g in s.glows]
            + [small(t, g) * s.clear for g in s.whirls]
        )

    def shade(s):  # colours that change along a shape: the same shape again, stronger towards one side (after the fit)
        for n, way in s.shades:
            m = s.L[s.names.index(n)]
            y, x = np.where(m > 0.05)
            g = np.arange(320)[None] if way == "x" else np.arange(200)[:, None]
            a, b = (x.min(), x.max()) if way == "x" else (y.min(), y.max())
            t = ((g - a) / max(b - a, 1)).clip(0, 1)
            for k, f in (("0", (1 - 2 * t).clip(0)), ("1", 1 - abs(2 * t - 1)), ("2", (2 * t - 1).clip(0))):
                s.L = np.concatenate([s.L, (m * f)[None]])
                s.names.append(f"{n}.{way}{k}")

    def solve(s, T):
        from scipy.optimize import lsq_linear

        T0 = T
        wt = (
            (1 / (s.dark + cv2.GaussianBlur(np.maximum(T, 0).mean(2), (0, 0), 1.5))).ravel()
            if s.dark
            else np.ones(64000)
        )
        wt = np.sqrt(wt / wt.mean())
        A = s.L.reshape(len(s.L), -1).T * wt[:, None]
        T = T * wt.reshape(200, 320, 1)
        low = np.array([-330.0 if n.startswith("dark") else 0.0 for n in s.names])
        G = np.linalg.cholesky(A.T @ A + np.eye(A.shape[1]) * 0.5).T
        s.C = np.stack(
            [lsq_linear(G, np.linalg.solve(G.T, A.T @ T[..., k].ravel()), (low, 330)).x for k in range(3)], 1
        )
        for i, q in enumerate(
            s.names
        ):  # small writing that isn't letter for letter the tape's is solved too dim: as bright as the brightest of its columns there
            if s.dark and q in s.words:
                b = s.words[q]
                m = s.L[i][b]
                s.C[i] = T0[b].max(0).mean(0) / m.max(0).mean()

    def draw(s):
        return np.tensordot(s.L, s.C, (0, 0))

    def fit(s, T, rounds):
        s.solve(T)
        print("off by %.2f" % np.sqrt(((s.draw() - T) ** 2).mean()))
        for r in range(rounds):
            step = (6, 4, 2, 1)[min(r, 3)]
            moved = 0
            R = s.draw() - T
            for i, q in enumerate(s.shapes):
                if q.kind in ("text", "letters"):
                    continue  # its box is measured, and its letters aren't the tape's
                k = i
                while s.shapes[k].kind == "hole":
                    k -= 1
                n = s.index.index(k)
                c = s.C[n]

                def bent():
                    v = q.p - q.first
                    return 25 * float(
                        ((v[1:] - v[:-1]) ** 2).sum()
                    )  # neighbours move together, so that lines get no kinks

                def cost():
                    N = s.layer(k)
                    d = R + (N - s.L[n])[..., None] * c
                    return float((d * d).sum()) + bent(), N, d

                best = float((R * R).sum()) + bent()
                for j in range(len(q.p)):
                    for v in ((step, 0), (-step, 0), (0, step), (0, -step)):
                        old, om = q.p[j].copy(), s.masks[i]
                        q.p[j] = old + v
                        if np.abs(q.p[j] - q.first[j]).max() <= 12:
                            s.masks[i] = q.mask()
                            e, N, d = cost()
                        else:
                            e = 1e30
                        if e < best - 40:
                            best, R, moved = e, d, moved + 1
                            s.L[n] = N
                        else:
                            q.p[j], s.masks[i] = old, om
            s.build()
            s.solve(T)
            print(
                "round %d: %d moves of %g, off by %.2f"
                % (r + 1, moved, step / Z, np.sqrt(((s.draw() - T) ** 2).mean())),
                flush=True,
            )
        open(f"{ROOT}/scenes/logos/{s.name}.fitted", "w").write(
            "".join(q.name + " " + " ".join("%g" % v for v in q.p.ravel()) + "\n" for q in s.shapes)
        )


def tape(name):
    a = np.fromfile(f"{ROOT}/build/stills_tape/{name}.raw", "<u2").reshape(200, 320)
    return np.stack([a & 31, a >> 5 & 31, a >> 10 & 31], -1).astype(np.float32) * 255 / 31


if __name__ == "__main__":
    name = sys.argv[1]
    s = Logo(name)
    f = f"{ROOT}/scenes/logos/{name}.colours"
    back = np.array([0, 0, 8.0])
    if "--fit" in sys.argv:
        s.fit(tape(name) - back, int(sys.argv[sys.argv.index("--fit") + 1]))
    s.shade()
    if "--fit" in sys.argv or "--solve" in sys.argv:
        s.solve(tape(name) - back)
        open(f, "w").write("".join(f"{n} {c[0]:.0f} {c[1]:.0f} {c[2]:.0f}\n" for n, c in zip(s.names, s.C)))
    c = {l.split()[0]: np.array(l.split()[1:], float) for l in open(f)}
    s.C = np.stack([c[n] for n in s.names])
    im = (s.draw() + back).clip(0, 255)
    q = (im * 31 / 255 + 0.5).astype(np.uint16)
    os.makedirs(f"{ROOT}/build/stills", exist_ok=True)
    (q[..., 0] | q[..., 1] << 5 | q[..., 2] << 10).astype("<u2").tofile(f"{ROOT}/build/stills/{name}.raw")
    [print("right edges of the letters, for `typed`:", *q.ends) for q in s.shapes if q.kind == "letters"]
    if "--look" in sys.argv:
        cv2.imwrite(
            f"{ROOT}/build/look/draw_{name}.png",
            cv2.resize(
                np.vstack([im, tape(name)])[..., ::-1].astype(np.uint8), None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC
            ),
        )
