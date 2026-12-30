#!/usr/bin/env python3
"""The release's cameras: scenes/NAME.keys, a few keys (time x y z yaw pitch roll) with a natural cubic through them, which scene.c draws. '-' on a line of its own is a cut.
Made from scenes/NAME.path, the camera fitted to the tape picture by picture, noise included, which stays as it is for the comparisons.
Starts with keys close together and takes away the one that matters least, again and again. The error stays the same for long and then climbs: the keys are those from just before it does.
The voxel flight is steered in straight lines with corners, so there every picture of the fitted path is a key. Only at its end, where the camera stands and nods, a calm curve takes over:
the tape shows a picture from 0.4 s before at 276.88 s, and two of them twice.

usage: camera_keys.py [NAME[=KEYS]...]    KEYS: this many instead (fewer: calmer)"""

import os, pickle, sys
import numpy as np
from scipy.interpolate import CubicSpline

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = ROOT + "/build/keys"
CUTS = dict(opening=(14.14,), night=(183.82, 198.6))
NAMES = "opening world island canyon night hall corridortiles voxel".split()
LEAST = dict(opening=0.2, island=0.35)  # seconds between two keys, .5 elsewhere: closer ones let the wobble back in


def fit(t, Y, T, soft):
    """the keys' values at the times T so that the curve runs along Y; pictures that are far off count little"""
    B = CubicSpline(T, np.eye(len(T)), bc_type="natural")(t)
    own = np.clip(np.gradient(t), 0, 0.2)
    w = np.ones(len(t))
    I = np.stack([np.interp(T, t, c) for c in Y.T], 1)
    for _ in range(8):
        q = np.sqrt(own * w)[:, None]
        A = B * q
        V = np.linalg.solve(A.T @ A + 1e-6 * np.eye(len(T)), A.T @ (Y * q) + 1e-6 * I)
        e = np.linalg.norm((B @ V - Y) / soft, axis=1)
        w = 1 / np.sqrt(1 + e**2)
    return V, float((own * np.minimum(e, 6) ** 2).sum() / own.sum())


def thin(t, Y, soft, least):
    T = np.linspace(t[0], t[-1], max(4, int((t[-1] - t[0]) / least) + 1))
    H = {len(T): (fit(t, Y, T, soft)[1], T)}
    while len(T) > 3:
        c, i = min((fit(t, Y, np.delete(T, i), soft)[1], i) for i in range(1, len(T) - 1))
        T = np.delete(T, i)
        if len(T) % 3 == 0 or len(T) < 12:
            for i in range(1, len(T) - 1):
                for d in (-0.12, 0.12):
                    q = T.copy()
                    q[i] += d
                    if np.diff(q).min() >= least - 1e-6 and (e := fit(t, Y, q, soft)[1]) < c:
                        T, c = q, e
        H[len(T)] = c, T
        if c > 9:
            break
    return H


def pieces(name):
    K = np.loadtxt(f"{ROOT}/scenes/{name}.path")
    K[:, 4:] = np.unwrap(K[:, 4:], axis=0, period=360)
    e = [-1e9, *CUTS.get(name, ()), 1e9]
    return [k for a, b in zip(e, e[1:]) if len(k := K[(K[:, 0] > a) & (K[:, 0] <= b)])]


def voxel():
    K = np.loadtxt(ROOT + "/scenes/voxel.path")
    t = K[:, 0]
    nod = t >= 275.96
    T = np.linspace(275.96, t[-1], 10)
    B = CubicSpline(T, np.eye(len(T)), bc_type="natural")(t[nod])
    w = np.ones(nod.sum())
    for _ in range(30):  # pictures that are far off count little
        q = np.sqrt(w)[:, None]
        new = B @ np.linalg.lstsq(B * q, K[nod, 5:6] * q, rcond=None)[0][:, 0]
        w = 1 / (1 + ((new - K[nod, 5]) / 0.4) ** 2)
    K[nod, 5] = new
    K[t >= 276.08, 1:5] = np.median(K[t >= 276.08, 1:5], 0)
    open(ROOT + "/scenes/voxel.keys", "w").write(
        "".join("%.3f  %.3f %.3f %.3f  %.3f %.3f %.3f\n" % tuple(r) for r in K)
    )
    print("voxel: %d pictures, the nod at the end from %d keys" % (len(K), len(T)))


def main():
    os.makedirs(KEEP, exist_ok=True)
    for x in sys.argv[1:] or NAMES:
        name, _, want = x.partition("=")
        if name == "voxel":
            voxel()
            continue
        out = []
        f = f"{KEEP}/{name}.pkl"
        P = pieces(name)
        new = not os.path.exists(f) or os.path.getmtime(f) < os.path.getmtime(f"{ROOT}/scenes/{name}.path")
        H = [None] * len(P) if new else pickle.load(open(f, "rb"))
        big = max(range(len(P)), key=lambda i: len(P[i]))
        for i, k in enumerate(P):
            if len(k) < 8:
                out.append(k)
                continue
            t, Y = k[:, 0], k[:, 1:]
            v = np.linalg.norm(np.diff(Y[:, :3], axis=0), axis=1) / np.diff(t)
            s = max(np.median(v) * 0.03, 0.1)
            soft = np.array([s, s, s, 1, 1, 1.5])
            if H[i] is None:
                H[i] = thin(t, Y, soft, LEAST.get(name, 0.5))
            low = min(c for c, _ in H[i].values())
            n = min(m for m, (c, _) in H[i].items() if c <= low * 1.3 + 0.02)
            if want and i == big:
                n = min(H[i], key=lambda m: abs(m - int(want)))
            T = H[i][n][1]
            out.append(np.column_stack([T, fit(t, Y, T, soft)[0]]))
            print(
                f"{name:14s} {t[0]:.1f}-{t[-1]:.1f} s: {len(t)} -> {n} keys, one in {(t[-1] - t[0]) / (n - 1):.2f} s   error by keys: "
                + " ".join(
                    f"{m}:{H[i][m][0]:.2f}"
                    for m in sorted(H[i], reverse=True)
                    if m % max(1, len(H[i]) // 10) == 0 or m == n
                ),
                flush=True,
            )
        pickle.dump(H, open(f, "wb"))
        open(f"{ROOT}/scenes/{name}.keys", "w").write(
            "-\n".join("".join("%.3f  %.3f %.3f %.3f  %.3f %.3f %.3f\n" % tuple(r) for r in k) for k in out)
        )


if __name__ == "__main__":
    main()
