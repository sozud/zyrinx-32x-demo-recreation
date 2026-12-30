#!/usr/bin/env python3
"""Is the ground of a scene one clean skin? Looks only at one part of a scene file (default: land), never changes it. Finds:
  crossed   a quad whose sides cross each other          thin     a face with next to no area
  double    the same corners twice                       fold     two neighbours folded back on each other (more than 130 degrees)
  crowded   an edge with three or more faces             flipped  neighbours that go round the opposite way (mirrored; harmless to the picture)
  pierce    two faces that cut through each other        layer    a face lies less than NEAR metres over one that it isn't joined to
  tee       a corner that lies on another face's open edge without being one of its corners        gap   open edges whose ends nearly meet but don't
  hole      a ring of up to 12 open edges: something is missing inside
usage: topology.py SCENE.txt [--part land] [--near 3] [--list KIND] [--map OUT.png]; writes build/topology.txt: line kind other-lines, worst first"""

import sys, itertools, collections, numpy as np

arg = lambda n, d: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


def faces(path, part):  # (line number, corners)
    on = False
    o = []
    for i, l in enumerate(open(path), 1):
        w = l.split()
        if l.startswith("# part"):
            on = l[7:].strip().startswith(part)
        if not on or not w or w[0] not in ("pane", "lit", "shaded", "poly"):
            continue
        h, k = dict(pane=(3, 5), lit=(3, 6), shaded=(2, 6), poly=(3, 3))[w[0]]
        o.append((i, np.array([[float(v) for v in w[h + j * k : h + j * k + 3]] for j in range((len(w) - h) // k)])))
    return o


def tris(V):
    return [V[[0, i, i + 1]] for i in range(1, len(V) - 1)]


def cut2(p, q, r, s):  # do the open segments pq and rs cross, in the plane
    c = lambda a, b, d: (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0])
    return c(p, q, r) * c(p, q, s) < -1e-6 and c(r, s, p) * c(r, s, q) < -1e-6


def clip(A, B):  # the common part of two triangles in the plane
    c = lambda a, b, d: (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0])
    P = list(A)
    s = np.sign(c(*B)) or 1
    for i in range(3):
        a, b = B[i], B[(i + 1) % 3]
        O = []
        for j in range(len(P)):
            p, q = P[j], P[(j + 1) % len(P)]
            x, y = s * c(a, b, p), s * c(a, b, q)
            if x >= 0:
                O.append(p)
            if x * y < 0:
                O.append(p + (q - p) * x / (x - y))
        P = O
        if len(P) < 3:
            return None, 0
    P = np.array(P)
    q = np.roll(P, -1, 0)
    return P, abs((P[:, 0] * q[:, 1] - q[:, 0] * P[:, 1]).sum()) / 2


def pierce(A, B):  # length of the line along which two triangles go through each other, away from their rims
    n, m = np.cross(A[1] - A[0], A[2] - A[0]), np.cross(B[1] - B[0], B[2] - B[0])
    ln, lm = np.linalg.norm(n), np.linalg.norm(m)
    if ln < 1e-6 or lm < 1e-6:
        return 0
    n, m = n / ln, m / lm
    a, b = (A - B[0]) @ m, (B - A[0]) @ n
    e = 0.1  # must reach 10 cm to both sides
    if a.max() < e or a.min() > -e or b.max() < e or b.min() > -e:
        return 0
    d = np.cross(n, m)
    if np.linalg.norm(d) < 1e-4:
        return 0
    d /= np.linalg.norm(d)

    def span(T, h):
        t = [
            ((T[i] + (T[j] - T[i]) * h[i] / (h[i] - h[j])) @ d) for i, j in ((0, 1), (1, 2), (2, 0)) if h[i] * h[j] < 0
        ]
        return (min(t), max(t)) if len(t) == 2 else (0, 0)

    p, q = span(A, a), span(B, b)
    return max(0, min(p[1], q[1]) - max(p[0], q[0]))


def check(F, NEAR):
    R = []
    add = lambda k, size, line, *o: R.append((k, float(size), line, o))
    ids = {}
    C = [[ids.setdefault(tuple(np.round(p, 2)), len(ids)) for p in V] for _, V in F]
    pos = np.array(list(ids))
    E = collections.defaultdict(list)
    seen = {}
    N = []
    area = []
    for f, (l, V) in enumerate(F):
        c = C[f]
        n = sum(np.cross(V[i] - V[0], V[i + 1] - V[0]) for i in range(1, len(V) - 1))
        area.append(sum(np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0])) / 2 for t in tris(V)))
        N.append(n / (np.linalg.norm(n) + 1e-9))
        k = tuple(sorted(set(c)))
        if k in seen:
            add("double", area[-1], l, seen[k])
        seen[k] = l
        longest = max(np.linalg.norm(a - b) for a, b in itertools.combinations(V, 2))
        if area[-1] < 0.02 * longest**2:
            add("thin", longest, l)
        if len(V) == 4:  # crossed when it is so seen from the side it faces most, taken from each half in turn
            u = V[2] - V[0]
            w = V[3] - V[1]
            m = np.cross(u, w)
            m = m / (np.linalg.norm(m) + 1e-9)
            x = u / (np.linalg.norm(u) + 1e-9)
            y = np.cross(m, x)
            p = np.stack([V @ x, V @ y], -1)
            if cut2(p[0], p[1], p[2], p[3]) or cut2(p[1], p[2], p[3], p[0]):
                add("crossed", area[-1], l)
        for a, b in zip(c, c[1:] + c[:1]):
            if a != b:
                E[min(a, b), max(a, b)].append((f, a < b))
    rim = []
    for (a, b), s in E.items():
        ln = np.linalg.norm(pos[a] - pos[b])
        if len(s) > 2:
            add("crowded", ln, F[s[0][0]][0], *[F[f][0] for f, _ in s[1:]])
        elif len(s) == 1:
            rim.append((a, b, s[0][0]))
        else:
            (f, d), (g, e) = s
            q = N[f] @ N[g] * (1 if d != e else -1)
            if d == e:
                add("flipped", ln, F[f][0], F[g][0])
            if q < np.cos(np.radians(130)) and min(area[f], area[g]) > 0.5:
                add("fold", min(area[f], area[g]), F[f][0], F[g][0])
    ends = sorted({v for a, b, _ in rim for v in (a, b)})
    owner = {v: f for a, b, f in rim for v in (a, b)}
    for a, b, f in rim:
        d = pos[b] - pos[a]
        L = np.linalg.norm(d)
        w = pos[ends] - pos[a]
        t = w @ d / L / L
        o = np.linalg.norm(w - np.outer(t, d), axis=1)
        k = np.where((o < 0.15) & (t * L > 0.2) & ((1 - t) * L > 0.2))[0]
        if len(k):
            add("tee", L, F[f][0], *sorted({F[owner[ends[i]]][0] for i in k}))
    Pn = pos[ends]
    D = np.linalg.norm(Pn[:, None] - Pn[None], axis=-1)
    [
        add("gap", 1 / D[i, j], F[owner[ends[i]]][0], F[owner[ends[j]]][0])
        for i, j in zip(*np.where((D > 0) & (D < 0.8)))
        if i < j
    ]
    go = collections.defaultdict(list)
    [go[a].append((b, f)) or go[b].append((a, f)) for a, b, f in rim]
    done = set()
    for a in go:  # rings of open edges
        if a in done or len(go[a]) != 2:
            continue
        ring, fs, p = [a], [go[a][0][1]], go[a][0][0]
        while p != a and len(go[p]) == 2 and len(ring) < 13:
            q = [x for x in go[p] if x[0] != ring[-1]]
            ring.append(p)
            fs.append(q[0][1]) if q else 0
            p = q[0][0] if q else a
        done |= set(ring)
        if p == a and 2 < len(ring) < 13:
            add("hole", len(ring), F[fs[0]][0], *[F[x][0] for x in fs[1:]])
    lo, hi = np.array([V.min(0) for _, V in F]), np.array([V.max(0) for _, V in F])
    for f in range(len(F)):
        near = (
            np.where(
                (lo[f + 1 :, 0] < hi[f, 0])
                & (hi[f + 1 :, 0] > lo[f, 0])
                & (lo[f + 1 :, 2] < hi[f, 2])
                & (hi[f + 1 :, 2] > lo[f, 2])
                & (lo[f + 1 :, 1] < hi[f, 1] + NEAR)
                & (hi[f + 1 :, 1] > lo[f, 1] - NEAR)
            )[0]
            + f
            + 1
        )
        for g in near:
            both = 0
            pr = 0
            gap = []
            for A in tris(F[f][1]):
                for B in tris(F[g][1]):
                    pr = max(pr, pierce(A, B))
                    P, a = clip(A[:, ::2], B[:, ::2])
                    if a > 0.05:
                        c = P.mean(0)
                        h = [
                            np.linalg.lstsq(np.c_[T[:, ::2], np.ones(3)], T[:, 1], rcond=None)[0] @ [*c, 1]
                            for T in (A, B)
                        ]
                        if abs(h[0] - h[1]) < NEAR:
                            both += a
                            gap.append(abs(h[0] - h[1]))
            if pr > 0.5:
                add("pierce", pr, F[f][0], F[g][0])
            if both > 0.5 and not set(C[f]) & set(C[g]):
                add("layer", both, F[f][0], F[g][0])
    return R, len(ids), len(rim)


if __name__ == "__main__":
    path = sys.argv[1]
    F = faces(path, arg("--part", "land"))
    R, corners, rim = check(F, float(arg("--near", 3)))
    K = collections.Counter(r[0] for r in R)
    R.sort(key=lambda r: (r[0], -r[1]))
    hit = collections.defaultdict(set)
    for k, s, l, o in R:
        hit[l].add(k)
        [hit[x].add(k) for x in o]
    hard = {l for l, k in hit.items() if k - {"flipped"}}
    print(f"{path}: {len(F)} faces, {corners} corners, {rim} open edges; {len(hard)} faces are part of a fault")
    print("  " + ", ".join(f"{k} {n}" for k, n in K.most_common()))
    open("build/topology.txt", "w").write("".join(f"{l} {k} {s:.2f} {' '.join(map(str, o))}\n" for k, s, l, o in R))
    if "--list" in sys.argv:
        [print(f"  line {l}: {s:.2f} with {' '.join(map(str, o))}") for k, s, l, o in R if k == arg("--list", "")]
    if "--map" in sys.argv:
        import cv2

        V = np.vstack([v for _, v in F])
        a, b = V.min(0), V.max(0)
        z = min(1800 / (b[0] - a[0]), 1300 / (b[2] - a[2]))
        im = np.full((int((b[2] - a[2]) * z) + 20, int((b[0] - a[0]) * z) + 20, 3), 40, np.uint8)
        col = dict(
            crossed=(60, 60, 255),
            pierce=(40, 140, 255),
            layer=(40, 220, 255),
            fold=(255, 80, 220),
            crowded=(255, 200, 60),
            double=(255, 255, 255),
            thin=(160, 255, 160),
            tee=(200, 160, 90),
            gap=(120, 200, 40),
            hole=(230, 230, 60),
        )
        for l, v in sorted(F, key=lambda q: q[1][:, 1].mean()):
            p = ((np.c_[v[:, 0] - a[0], b[2] - v[:, 2]]) * z + 10).round().astype(np.int32)
            k = [q for q in col if q in hit[l]]
            cv2.fillPoly(im, [p], col[k[0]] if k else (75, 75, 75))
            cv2.polylines(im, [p], True, (20, 20, 20), 1)
        for i, (k, c) in enumerate(col.items()):
            cv2.putText(im, f"{k} {K[k]}", (20, 30 + 26 * i), 0, 0.7, c, 2)
        cv2.imwrite(arg("--map", ""), im)
