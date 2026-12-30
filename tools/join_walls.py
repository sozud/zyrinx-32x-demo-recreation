#!/usr/bin/env python3
"""Joins the pieces of upright walls that lie side by side in a scene for a straight camera. src/wall.h draws such walls in columns with true perspective,
so they needn't be cut along their length. Joined only where texture place and light stay even (within TEXEL and LIGHT) from end to end.
usage: join_walls.py IN OUT LONGEST [LIGHT]     LONGEST: in units; the order from back to front goes by a face's middle, so not too long. LIGHT: of 255"""

import sys, collections

TEXEL = 0.8
src, dst, longest = sys.argv[1], sys.argv[2], float(sys.argv[3])
LIGHT = float(sys.argv[4]) if len(sys.argv) > 4 else 6
lines = open(src).read().split("\n")
groups = collections.defaultdict(list)
for i, l in enumerate(lines):
    w = l.split()
    if not w or w[0] not in ("pane", "lit"):
        continue
    m = 6 if w[0] == "lit" else 5
    v = list(map(float, w[3:]))
    if len(v) != 4 * m:
        continue
    p = [v[k * m : k * m + m] for k in range(4)]
    a, b, c, d = p
    if not (
        a[0] == d[0]
        and a[2] == d[2]
        and b[0] == c[0]
        and b[2] == c[2]
        and a[1] == b[1]
        and c[1] == d[1]
        and a[1] > d[1]
        and a[3] == d[3]
        and b[3] == c[3]
        and a[4] == b[4]
        and c[4] == d[4]
        and d[4] > a[4]
    ):
        continue
    ax = 0 if a[2] == b[2] else 2 if a[0] == b[0] else None
    if ax is None:
        continue
    if a[ax] > b[ax]:
        a, b, c, d = b, a, d, c
    groups[w[0], w[1], w[2], ax, a[2 - ax], a[1], d[1], a[4], d[4]].append(
        (
            a[ax],
            b[ax],
            a[3],
            b[3],
            a[5] if m > 5 else 0,
            d[5] if m > 5 else 0,
            b[5] if m > 5 else 0,
            c[5] if m > 5 else 0,
            i,
        )
    )
before = after = 0
new = {}
gone = set()
for (kind, sheet, bias, ax, plane, top, foot, v0, v1), g in groups.items():
    g.sort()
    before += len(g)
    i = 0
    while i < len(g):
        j = i
        while (
            j + 1 < len(g)
            and abs(g[j + 1][0] - g[j][1]) < 2e-3
            and g[j + 1][2] == g[j][3]
            and g[j + 1][1] - g[i][0] <= longest
        ):
            run = g[i : j + 2]
            s0, s1 = run[0][0], run[-1][1]
            ok = True
            for r in run[:-1]:
                t = (r[1] - s0) / (s1 - s0)
                at = lambda x, y: x + (y - x) * t
                ok &= (
                    abs(at(run[0][2], run[-1][3]) - r[3]) <= TEXEL
                    and abs(at(run[0][4], run[-1][6]) - r[6]) <= LIGHT
                    and abs(at(run[0][5], run[-1][7]) - r[7]) <= LIGHT
                )
            for a, b in zip(run, run[1:]):
                ok &= abs(a[6] - b[4]) <= LIGHT and abs(a[7] - b[5]) <= LIGHT
            if not ok:
                break
            j += 1
        r, q = g[i], g[j]
        after += 1
        if j > i:
            pt = lambda s, y, u, v, l: (
                "%.4f %.4f %.4f %d %d" % (*((s, y, plane) if ax == 0 else (plane, y, s)), u, v)
                + (" %d" % l if kind == "lit" else "")
            )
            new[min(x[8] for x in g[i : j + 1])] = f"{kind} {sheet} {bias} " + "  ".join(
                (
                    pt(r[0], top, r[2], v0, r[4]),
                    pt(q[1], top, q[3], v0, q[6]),
                    pt(q[1], foot, q[3], v1, q[7]),
                    pt(r[0], foot, r[2], v1, r[5]),
                )
            )
            gone |= {x[8] for x in g[i : j + 1]}
        i = j + 1
open(dst, "w").write("\n".join(new.get(i, l) for i, l in enumerate(lines) if i in new or i not in gone))
print("%s: %d pieces of wall -> %d" % (dst, before, after))
