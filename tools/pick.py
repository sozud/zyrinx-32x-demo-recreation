#!/usr/bin/env python3
"""Which faces of a scene lie under a point of the picture.   usage: pick.py SCENE TIME X Y [X Y ...]   (320 x 200; TIME as on the review page). Prints line numbers of the scene's file, nearest first"""

import sys, numpy as np
from tape import ROOT, FOCAL


def faces(L):
    for n, l in enumerate(L, 1):
        w = l.split()
        if not w or w[0] not in ("pane", "lit", "shaded", "land", "poly"):
            continue
        k = {"pane": (3, 5), "lit": (3, 6), "shaded": (2, 6), "poly": (3, 3)}.get(w[0])
        if k:
            v = np.array(w[k[0] :], float).reshape(-1, k[1])[:, :3]
            yield n, w, v


def camera(P, t):
    c = [np.interp(t, P[:, 0], P[:, j]) for j in (1, 2, 3)] + [
        np.interp(t, P[:, 0], np.degrees(np.unwrap(np.radians(P[:, j])))) for j in (4, 5, 6)
    ]
    y, p, r = np.radians(c[3:])
    R = np.array([np.cos(y), 0, -np.sin(y)])
    U = np.array([-np.sin(y) * np.sin(p), np.cos(p), -np.cos(y) * np.sin(p)])
    F = np.array([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)])
    return np.array(c[:3]), np.stack([R * np.cos(r) + U * np.sin(r), U * np.cos(r) - R * np.sin(r), F])


def under(v, e, M, x, y):  # depth where the ray meets the face, or None
    d = np.array([(x - 160) / FOCAL, (100 - y) / FOCAL, 1.0]) @ M
    b = None
    for i in range(1, len(v) - 1):
        a, p, q = v[0], v[i] - v[0], v[i + 1] - v[0]
        A = np.stack([p, q, -d], 1)
        if abs(np.linalg.det(A)) < 1e-9:
            continue
        s, u, k = np.linalg.solve(A, e - a)
        if s >= -1e-6 and u >= -1e-6 and s + u <= 1 + 1e-6 and k > 0.05:
            b = k if b is None else min(b, k)
    return b


if __name__ == "__main__":
    s, t = sys.argv[1], float(sys.argv[2]) - 0.04
    L = open(f"{ROOT}/scenes/{s}.txt").read().splitlines()
    e, M = camera(np.loadtxt(f"{ROOT}/scenes/" + next(l.split()[1] for l in L if l.startswith("path"))), t)
    Q = list(faces(L))
    for x, y in zip(map(float, sys.argv[3::2]), map(float, sys.argv[4::2])):
        h = sorted((k, n, w) for n, w, v in Q for k in [under(v, e, M, x, y)] if k is not None)
        print(
            "%d,%d:" % (x, y),
            "; ".join("%.1f line %d %s" % (k, n, " ".join(w[:3])) for k, n, w in h[:6]) or "nothing: the sky",
        )
