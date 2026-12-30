#!/usr/bin/env python3
"""Moves the night road's shapes, and the camera of each picture, until our picture is most like the tape's. The colours always follow from one set of equations.
usage: night_fit.py [shapes] [camera] ...   the steps in that order; reads and writes build/night/model.json and build/night/path.npy (picture number, x y z yaw pitch roll)"""

import csv, json, sys, time, numpy as np, cv2
from tape import ROOT, edge, video
from night_draw import Canvas, SKY, turn
import night_scene as S

KEEP = ROOT + "/build/night/"
T0 = time.time()
FIRST = 4575
PULL = dict(h=(3, 200), off=(1500, 0), dz=(1500, 0))
EDGE0 = {
    k: np.array([x] + [1.0] * 6) for k, x in (("h", 1000), ("off", 20), ("dz", 20))
}  # the inner edge, along the kerb, stays put
BLACK = np.array([4, 1, 6.0])  # the poles near the eye


def lens(l):  # places of a lamp's reflections, and how far each reaches
    x, y = l[0] - 160, l[1] - 100
    return [
        (160 + k * x, 100 + k * y, r)
        for k, r in ((1, 16), (-0.906, 12), (-0.38, 11), (-0.207, 4), (0.055, 4), (0.42, 11), (1.28, 11))
    ]


class Fit:
    def __init__(s, every=3, half=True, first=0):
        s.m = json.load(open(KEEP + "model.json"))
        s.path = np.load(KEEP + "path.npy")
        s.half = half
        s.use = np.arange(first, len(s.path), every)
        s.c = Canvas(half)
        V = video(183, 203.2)
        lift = edge()
        s.I, s.K = [], []
        W, H = s.c.W, s.c.H
        for k in s.use:
            a = V[int(s.path[k, 0]) - FIRST][..., ::-1] / lift
            a = (
                cv2.resize(a.astype(np.float32), (W, H), interpolation=cv2.INTER_AREA)
                if half
                else cv2.GaussianBlur(a.astype(np.float32), (0, 0), 0.7)
            )
            s.I.append(np.ascontiguousarray(a.reshape(-1, 3)))
        s.masks()

    def masks(s):
        W, H = s.c.W, s.c.H
        s.K = []
        sc = s.c.sc
        lit = S.lamps(s.m)
        yy, xx = np.mgrid[:H, :W]
        for k in s.use:
            j = s.path[k, 1:]
            M = turn(j)
            w = np.ones((H, W), np.float32)
            w[: max(1, int(3 / sc))] = 0
            w[:, :1] = 0
            for l in lit:
                c = M @ (l - j[:3])
                if 0.5 < c[2] < 50:
                    for x, y, r in lens((160 + 160 * c[0] / c[2], 100 - 160 * c[1] / c[2])):
                        w[(xx * sc - x) ** 2 + (yy * sc - y) ** 2 < r * r] = 0
            s.K.append(np.ascontiguousarray(w.ravel()))

    def colours(s, m=None, which=None, soft=4.0):
        F = S.faces(m or s.m)
        V, T, B, G, names = S.mesh(F)
        n = len(names)
        A = np.zeros((n, n))
        b = np.zeros((n, 3))
        for i in which if which is not None else range(len(s.use)):
            j = s.path[s.use[i], 1:]
            s.c.draw(V, T, B, turn(j), j[:3]).gather(G, s.I[i], s.K[i], A, b)
        s.seen = dict(zip(names, np.diag(A).copy()))
        at = {x: i for i, x in enumerate(names)}
        b0 = np.array([60, 52, 46.0])
        for x, i in at.items():
            if x == "black":
                A[i, i] += 1e6
                b[i] += 1e6 * BLACK
            A[i, i] += 0.5
            b[i] += 0.5 * b0
            if x[0] == "g" and x[2] == ".":
                p, q, r = x[1:].split(".")
                for y in (f"g{p}.{int(q) + 1}.{r}", f"g{p}.{q}.{int(r) + 1}"):
                    if y in at:
                        k = at[y]
                        A[i, i] += soft
                        A[k, k] += soft
                        A[i, k] -= soft
                        A[k, i] -= soft
        col = np.linalg.solve(A, b)
        for x, i in at.items():  # lit ground is never bluer than it is bright: only the haze is blue
            if x[0] == "g" and x[2] == ".":
                col[i, 2] = min(col[i, 2], max(30, 0.93 * max(col[i, 0], col[i, 1])))
            if x[0] == "p" and x[1] != "a":
                col[i] = np.minimum(col[i], 42)  # the hills are dark all over
        s.col = np.ascontiguousarray(np.clip(col, 0, 255), np.float32)
        s.names = names
        return s.col

    def cost(s, m, which=None, each=False):
        V, T, B, G, _ = S.mesh(S.faces(m))
        o = []
        for i in which if which is not None else range(len(s.use)):
            j = s.path[s.use[i], 1:]
            c = s.c.draw(V, T, B, turn(j), j[:3])
            c.paint(G, s.col)
            o.append(c.miss(s.I[i], s.K[i]))
        return np.array(o) if each else sum(o)

    def camera(
        s, rounds=6, sm=1.0, cap=30.0, soft=1.6
    ):  # full size pictures are best here: Gauss-Newton, each picture by itself, held to its start
        V, T, B, G, _ = S.mesh(S.faces(s.m))
        W, H = s.c.W, s.c.H
        bl = lambda a: cv2.GaussianBlur(a.reshape(H, W, 3), (0, 0), soft / s.c.sc + 0.3)
        step = np.array([0.03, 0.03, 0.05, 0.002, 0.002, 0.002])
        out = []
        lit = S.lamps(s.m)
        spots = json.load(open(KEEP + "lamps.json"))
        names = [a + b for a in "ABCD" for b in "LR"] + list("1234")
        for i, k in enumerate(s.use):
            j0 = s.path[k, 1:].copy()
            j = j0.copy()
            I = bl(s.I[i])
            w = s.K[i].reshape(H, W, 1)
            shot = lambda j: bl(s.c.draw(V, T, B, turn(j), j[:3]).paint(G, s.col).copy())
            near = [
                (l, spots[n][str(int(s.path[k, 0]))])
                for l, n in zip(lit, names)
                if str(int(s.path[k, 0])) in spots.get(n, {}) and spots[n][str(int(s.path[k, 0]))][4] > 5
            ]

            def spot(j):
                M = turn(j)
                return np.array(
                    [
                        v
                        for l, t in near
                        for c in [M @ (l - j[:3])]
                        for v in (160 + 160 * c[0] / max(c[2], 0.3) - t[0], 100 - 160 * c[1] / max(c[2], 0.3) - t[1])
                    ]
                )

            best = None
            e0 = None
            lam = 1.0
            for r in range(rounds):
                a = shot(j)
                d = a - I
                u = w / (1 + (d**2).sum(-1, keepdims=True) / cap**2)
                e = (u * d * d).sum() * s.c.sc**2
                sp = spot(j)
                e += 150 * (sp**2 / (1 + sp**2 / 9)).sum()
                if best is None or e < best[0]:
                    best = (e, j.copy())
                    lam = max(lam / 3, 0.1)
                else:
                    j = best[1].copy()
                    lam *= 6
                    a = shot(j)
                    d = a - I
                    u = w / (1 + (d**2).sum(-1, keepdims=True) / cap**2)
                    sp = spot(j)
                if e0 is None:
                    e0 = e
                D = [
                    (shot(j + step * (n == q)) - shot(j - step * (n == q))) / 2 / step[q]
                    for q in range(6)
                    for n in [np.arange(6)]
                ]
                Hs = np.array([[(u * x * y).sum() for y in D] for x in D]) * s.c.sc**2
                g = np.array([(u * x * d).sum() for x in D]) * s.c.sc**2
                if len(sp):
                    Q = np.array([(spot(j + step * (np.arange(6) == q)) - sp) / step[q] for q in range(6)])
                    v = 150 / (1 + sp**2 / 9) ** 2
                    Hs += (Q * v) @ Q.T
                    g += (Q * v) @ sp
                pr = sm * 40 / np.array([0.3, 0.3, 0.3, 0.02, 0.02, 0.02]) ** 2
                Hs += np.diag(pr + lam * 0.02 * np.diag(Hs))
                g += pr * (j - j0)
                j = j - np.linalg.solve(Hs, g)
            s.path[k, 1:] = best[1]
            out.append((e0, best[0]))
        return np.array(out)

    def shapes(
        s, spec, cap=30.0, damp=0.02
    ):  # one step for the numbers named in spec: (key, step, how far from now); terrain numbers only where pictures see them
        kinds = [k for k, _, _ in spec if k in ("h", "off", "dz")]
        near0 = {"h": 0, "off": S.OFF, "dz": 0}

        def bent(
            m, grad=False
        ):  # the ground's corners stay near their places in the grid, heights change gently along the road
            o = 0
            g = {}
            for k in kinds:
                a = np.array(m[k], float) - near0[k]
                d = np.diff(a, axis=1)
                q = PULL[k][0] * EDGE0[k], PULL[k][1]
                o += (q[0] * a**2).sum() + q[1] * (d**2).sum()
                z = q[0] * a
                z[:, 1:] += q[1] * d
                z[:, :-1] -= q[1] * d
                g[k] = z
            return g if grad else o

        F0 = S.faces(s.m)
        V0, T, B, G, _ = S.mesh(F0)
        W, H = s.c.W, s.c.H
        q = 2 if s.half else 4
        at = []
        for key, step, far in spec:
            a = np.array(s.m[key], float)
            at += [(key, i, step, far) for i in np.ndindex(a.shape)]

        def moved(d):
            m = dict(s.m)
            for key, _, _ in spec:
                m[key] = np.array(s.m[key], float)
            for (key, i, _, _), x in zip(at, d):
                m[key][i] += x
            return m

        Vs = []
        hit = []
        for n, (key, i, step, far) in enumerate(at):
            d = np.zeros(len(at))
            d[n] = step
            V = S.mesh(S.faces(moved(d)))[0]
            Vs.append(V)
            hit.append(np.unique(np.where(np.abs(V - V0).max(1) > 1e-6)[0]))
        N = len(at)
        A = np.zeros((N, N))
        g = np.zeros(N)
        e = 0.0
        small = lambda a: cv2.resize(
            cv2.GaussianBlur(a.reshape(H, W, 3), (0, 0), 1.2 * q / 2), (W // q, H // q), interpolation=cv2.INTER_AREA
        )
        near = T.reshape(-1, 3)
        for i, k in enumerate(s.use):
            j = s.path[k, 1:]
            M = turn(j)
            C = (V0 - j[:3]) @ M.T
            shot = lambda V: small(s.c.draw(V, T, B, M, j[:3]).paint(G, s.col).copy())
            a = shot(V0)
            d = a - small(s.I[i])
            w = cv2.resize(s.K[i].reshape(H, W), (W // q, H // q), interpolation=cv2.INTER_AREA)[..., None]
            u = w / (1 + (d**2).sum(-1, keepdims=True) / cap**2)
            e += (u * d * d).sum()
            J = []
            id_ = []
            for n in range(N):
                h = hit[n]
                if not len(h):
                    continue
                z = C[h, 2]
                if z.max() < -14 or z.min() > 62:
                    continue
                D = shot(Vs[n]) - a
                if np.abs(D).max() > 0.3:
                    J.append((D * np.sqrt(u) / at[n][2]).ravel())
                    id_.append(n)
            if J:
                J = np.array(J, np.float32)
                A[np.ix_(id_, id_)] += J @ J.T
                g[id_] += J @ (d * np.sqrt(u)).ravel()
        A += np.diag(damp * np.diag(A) + np.array([200 / x[3] ** 2 for x in at]))
        ix = {(k, i): n for n, (k, i, _, _) in enumerate(at)}
        slope = bent(s.m, True)
        for (k, i), n in ix.items():
            if k not in kinds:
                continue
            g[n] += slope[k][i]
            A[n, n] += PULL[k][0] * EDGE0[k][i[2]]
            o = ix.get((k, (i[0], i[1] + 1, i[2])))
            if o is not None:
                b = PULL[k][1]
                A[n, n] += b
                A[o, o] += b
                A[n, o] -= b
                A[o, n] -= b
        x = -np.linalg.solve(A, g)
        unit = s.c.sc**2 / (q * s.c.sc) ** 2
        c0 = s.cost(s.m) * unit + bent(s.m)
        lim = np.array([y[3] for y in at])
        x = np.clip(x, -2 * lim, 2 * lim)
        done = (c0, 0, s.m)
        for f in (1.5, 1.0, 0.5, 0.25, 0.1):
            m = moved(x * f)
            c = s.cost(m) * unit + bent(m)
            done = min(done, (c, f, m), key=lambda t: t[0])
        s.m = {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in done[2].items()}
        print(
            f"  {time.time() - T0:5.0f} s  {N} numbers, {c0 / len(s.use) / 4000:.2f} -> {done[0] / len(s.use) / 4000:.2f} with {done[1]} of the step",
            flush=True,
        )

    def again(s, soft=(6, 2), only=None):  # start each camera from its neighbours instead; what fits better stays
        n = 0
        I, K, use = s.I, s.K, s.use
        before = s.cost(s.m, each=True)
        for i, k in enumerate(use):
            if not 0 < k < len(s.path) - 1 or only is not None and not only(s.path[k, 0] / 25):
                continue
            old = s.path[k].copy()
            a, b = s.path[k - 1], s.path[k + 1]
            t = (old[0] - a[0]) / (b[0] - a[0])
            s.path[k, 1:] = (a + (b - a) * t)[1:]
            s.use = np.array([k])
            s.I, s.K = [I[i]], [K[i]]
            for q in soft:
                s.camera(6, sm=0.1, soft=q)
            if s.cost(s.m) < before[i] * 0.97:
                n += 1
            else:
                s.path[k] = old
        s.I, s.K, s.use = I, K, use
        s.masks()
        return n


def save(f):
    json.dump(f.m, open(KEEP + "model.json", "w"))
    np.save(KEEP + "path.npy", f.path)
    json.dump({n: [float(x) for x in c] for n, c in zip(f.names, f.col)}, open(KEEP + "colours.json", "w"))


def picture(f, name, n=12, times=None):
    at = (
        [int(np.argmin(np.abs(f.path[f.use, 0] / 25 - t))) for t in times]
        if times
        else np.linspace(0, len(f.use) - 1, n).astype(int)
    )
    V, T, B, G, _ = S.mesh(S.faces(f.m))
    ims = []
    W, H = f.c.W, f.c.H
    for i in at:
        j = f.path[f.use[i], 1:]
        o = f.c.draw(V, T, B, turn(j), j[:3]).paint(G, f.col).reshape(H, W, 3)
        a = np.hstack([f.I[i].reshape(H, W, 3), o])
        a = cv2.resize(
            np.clip(a * 2, 0, 255).astype(np.uint8)[..., ::-1], (640, 200), interpolation=cv2.INTER_NEAREST
        ).copy()
        cv2.putText(a, f"{f.path[f.use[i], 0] / 25:.2f}", (3, 12), 0, 0.4, (0, 255, 0), 1)
        ims.append(a)
    while len(ims) % 3:
        ims.append(ims[0] * 0)
    cv2.imwrite(ROOT + "/build/look/" + name, np.vstack([np.hstack(ims[i : i + 3]) for i in range(0, len(ims), 3)]))
