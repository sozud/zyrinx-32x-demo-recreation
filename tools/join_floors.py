#!/usr/bin/env python3
"""Turns the pieces of level panes of a scene for a straight camera into `level` lines, one large rectangle for each regular pattern: src/wall.h draws rows with
true perspective, and the texture repeats by itself. The light becomes one for the whole floor.
usage: join_floors.py IN OUT"""

import sys, collections

lines = open(sys.argv[1]).read().split("\n")
size = {}
groups = collections.defaultdict(list)
for i, l in enumerate(lines):
    w = l.split()
    if w and w[0] == "tile":
        size[w[1]] = (int(w[2]), int(w[3]))
    if not w or w[0] not in ("pane", "lit"):
        continue
    m = 6 if w[0] == "lit" else 5
    v = list(map(float, w[3:]))
    if len(v) != 4 * m:
        continue
    p = [v[k * m : k * m + m] for k in range(4)]
    if len({c[1] for c in p}) != 1:
        continue
    x0, x1 = min(c[0] for c in p), max(c[0] for c in p)
    z0, z1 = min(c[2] for c in p), max(c[2] for c in p)
    at = {(c[0], c[2]): c for c in p}
    a, b, c, d = (at[k] for k in ((x0, z0), (x1, z0), (x1, z1), (x0, z1)))
    assert a[3] == d[3] and b[3] == c[3] and a[4] == b[4] and c[4] == d[4] and b[3] > a[3] and d[4] > a[4], l
    groups[w[1], a[1]].append((x0, x1, z0, z1, a[3], b[3], a[4], d[4], sum(q[5] for q in p) / 4 if m > 5 else 255, i))
out = {}
gone = set()
for (name, y), g in groups.items():
    W, H = size[name]
    gone |= {q[9] for q in g}
    first = min(q[9] for q in g)
    cols = sorted({(q[0], q[1], q[4], q[5]) for q in g})
    rows = sorted({(q[2], q[3]) for q in g})
    # one step along u and v for all: from the widest piece, then every piece must fall in with it, but for whole repeats
    wide = max(cols, key=lambda c: c[1] - c[0])
    su = (wide[3] - wide[2]) / (wide[1] - wide[0])
    worst = 0
    u0 = min(cols)[2]
    for c in cols:
        r = (u0 + (c[0] - min(cols)[0]) * su - c[2]) % W
        worst = max(worst, min(r, W - r))
    rz = sorted({(q[2], q[3], q[6], q[7]) for q in g})
    at = rz[0][2]
    run = at  # v goes on from row to row, whole repeats apart
    pts = []
    for z0, z1, v0, v1 in rz:
        k = round((run - v0) / H)
        pts += [(z0, v0 + k * H), (z1, v1 + k * H)]
        run = v1 + k * H
    n = len(pts)
    mz = sum(p[0] for p in pts) / n
    mv = sum(p[1] for p in pts) / n
    sv = sum((p[0] - mz) * (p[1] - mv) for p in pts) / sum((p[0] - mz) ** 2 for p in pts)
    bend = max(abs(mv + (p[0] - mz) * sv - p[1]) for p in pts)
    X0, X1, Z0, Z1 = min(cols)[0], max(c[1] for c in cols), rows[0][0], rows[-1][1]
    full = abs(sum((q[1] - q[0]) * (q[3] - q[2]) for q in g) - (X1 - X0) * (Z1 - Z0)) < 0.02 * (X1 - X0) * (Z1 - Z0)
    light = round(sum(q[8] for q in g) / len(g))
    V0 = mv + (Z0 - mz) * sv
    lift = -H * (V0 // H) if V0 < 0 else 0
    print(
        f"{name} y {y}: {len(g)} pieces, off by at most {worst:.1f} along x and {bend:.1f} along z, {'whole' if full else 'WITH HOLES'}, light {light}"
    )
    parts = max(1, int(-(-(X1 - X0) // 230)))
    at = lambda q: X0 + (X1 - X0) * q / parts
    out[first] = "\n".join(
        "level %s %.4f %.4f %.4f %.4f %.4f %d %d %d %d %d"
        % (
            name,
            y,
            at(q),
            at(q + 1),
            Z0,
            Z1,
            round(u0 + (at(q) - X0) * su),
            round(u0 + (at(q + 1) - X0) * su),
            round(V0 + lift),
            round(V0 + lift + (Z1 - Z0) * sv),
            light,
        )
        for q in range(parts)
    )
open(sys.argv[2], "w").write("\n".join(out.get(i, l) for i, l in enumerate(lines) if i in out or i not in gone))
