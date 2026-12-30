#!/usr/bin/env python3
"""Joins pairs of the land's triangles to faces of four corners where that changes next to nothing: the two are nearly in one plane, and the light in the middle is the same whichever
way the four corners are cut. No corner moves.   usage: join_land.py IN OUT [HEIGHT [LIGHT]]     HEIGHT: units that the surface may move, LIGHT: of 255"""

import sys, numpy as np
from tape import ROOT

H = float(sys.argv[3]) if len(sys.argv) > 3 else 0.4
G = float(sys.argv[4]) if len(sys.argv) > 4 else 8
L = open(ROOT + f"/scenes/{sys.argv[1]}.txt").read().split("\n")
spot = np.array([list(map(float, l.split()[1:5])) for l in L if l.startswith("spot ")])
tri = []
part = 0
for i, l in enumerate(L):
    w = l.split()
    if w and w[0] in ("until", "later", "flat"):
        part += 1
    if w and w[0] == "land" and len(w) == 8:
        tri.append((i, (part, *w[1:5]), tuple(map(int, w[5:8]))))
edge = {}
for k, (i, c, t) in enumerate(tri):
    for j in range(3):
        edge.setdefault((t[j], t[(j + 1) % 3]), []).append((k, j))
near = {k: {} for k in range(len(tri))}
for (a, b), x in edge.items():
    if a > b or len(x) != 1 or len(edge.get((b, a), ())) != 1:
        continue
    (k, j), (m, n) = x[0], edge[b, a][0]
    if tri[k][1] != tri[m][1]:
        continue
    c, d = tri[k][2][(j + 2) % 3], tri[m][2][(n + 2) % 3]
    q = [a, d, b, c]
    P = spot[q, :3]
    g = spot[q, 3]
    if len(set(q)) < 4:
        continue
    N = np.cross(P[2] - P[0], P[3] - P[1])
    l_ = np.linalg.norm(N)
    if l_ < 1e-6:
        continue
    N /= l_
    off = abs((P[1] - P[0]) @ N)
    turn = [np.cross(P[(i + 1) % 4] - P[i], P[(i + 2) % 4] - P[(i + 1) % 4]) @ N for i in range(4)]
    light = abs(g[0] + g[2] - g[1] - g[3]) / 2
    if (
        np.ptp(P, 0).max() > 48
        or off > H
        or light > G
        or min(turn) * max(turn) <= 0
        or min(map(abs, turn)) < 0.03 * max(map(abs, turn))
    ):
        continue
    near[k][m] = near[m][k] = (off / H + light / G, q)
done = set()
new = {}
gone = set()
while True:  # those with the fewest partners left choose first
    best = None
    for k, x in near.items():
        if k in done:
            continue
        y = [m for m in x if m not in done]
        if y and (best is None or len(y) < best[0]):
            best = (len(y), k, y)
        if best and best[0] == 1:
            break
    if not best:
        break
    k = best[1]
    m = min(best[2], key=lambda m: near[k][m][0])
    q = near[k][m][1]
    t = tri[k][2]
    i = max(tri[k][0], tri[m][0])
    new[i] = "land " + " ".join(tri[k][1][1:]) + " " + " ".join(map(str, q))
    gone |= {tri[k][0], tri[m][0]}
    done |= {k, m}
open(ROOT + f"/scenes/{sys.argv[2]}.txt", "w").write(
    "\n".join(new.get(i, l) for i, l in enumerate(L) if i in new or i not in gone)
)
print("%d triangles of land: %d pairs, %d stay alone" % (len(tri), len(new), len(tri) - 2 * len(new)))
