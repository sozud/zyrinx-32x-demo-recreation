#!/usr/bin/env python3
"""Takes corners out of the land whose going nobody sees: a corner moves onto a neighbour if every corner taken out so far stays within PIXELS of the surface, as seen from the place
on the camera's path that is nearest to it, and its light within LIGHT. Corners at the rim, or between colours or parts, stay. No face gets longer than 40 units: the ROM's
products must fit in 32 bits, and the clouds' shadows are only seen at the corners. Afterwards: join_land.py
usage: thin_land.py IN OUT [PIXELS [LIGHT]]"""

import sys, re, numpy as np
from tape import ROOT
from scipy.spatial import cKDTree

PX = float(sys.argv[3]) if len(sys.argv) > 3 else 0.5
G = float(sys.argv[4]) if len(sys.argv) > 4 else 6
L = open(ROOT + f"/scenes/{sys.argv[1]}.txt").read().split("\n")
spot = [list(map(float, l.split()[1:5])) for l in L if l.startswith("spot ")]
cam = []
for nm in ("path", "keys"):
    for l in open(ROOT + f"/scenes/island.{nm}"):
        w = l.split("#")[0].split()
        if len(w) >= 7:
            cam.append(list(map(float, w[1:4])))
cam = np.array(cam)
cam = np.concatenate([cam[:-1] + (cam[1:] - cam[:-1]) * t for t in np.arange(0, 1, 0.125)])
first = {}
same = [first.setdefault(tuple(q), i) for i, q in enumerate(spot)]
S = np.array(spot)
far = cKDTree(cam).query(S[:, :3])[0]
focal = 160 * 90 / float(next((l.split()[1] for l in L if l.startswith("lens ")), 90))
T = {}
key = {}
line = {}
part = 0
for i, l in enumerate(L):
    w = l.split()
    if w and w[0] in ("until", "later", "flat"):
        part += 1
    if w and w[0] == "land" and len(w) == 8:
        t = tuple(same[int(q)] for q in w[5:])
        T[i] = t
        key[i] = (part, *w[1:5])
at = {}
pos = {}
for i, t in T.items():
    for v in t:
        at.setdefault(v, set()).add(i)
for v in at:
    pos.setdefault(tuple(S[v, :3].round(3)), set()).add(v)
lock = {v for x in pos.values() if len(x) > 1 for v in x}
ec = {}
for i, t in T.items():
    for j in range(3):
        ec.setdefault(frozenset((t[j], t[(j + 1) % 3])), []).append(i)
for e, x in ec.items():
    if len(x) != 2 or key[x[0]] != key[x[1]]:
        lock |= e
hold = {i: set() for i in T}
norm = lambda t: np.cross(S[t[1], :3] - S[t[0], :3], S[t[2], :3] - S[t[0], :3])
n0 = {v: sum(norm(T[i]) for i in at[v]) for v in at}


def inside(p, t):  # where p's nearest point of the triangle's plane is, in its corners' shares; how far off
    a, b, c = S[list(t), :3]
    n = np.cross(b - a, c - a)
    d = n @ n
    if d < 1e-9:
        return None
    w = np.array([np.cross(b - p, c - p) @ n, np.cross(c - p, a - p) @ n, np.cross(a - p, b - p) @ n]) / d
    return w, abs((p - a) @ n) / d**0.5


def fit(v, tris):  # the triangle that v lies over, if it is near enough
    best = None
    for k, t in tris:
        r = inside(S[v, :3], t)
        if r and r[0].min() > -0.02:
            e = r[1] * focal / max(far[v], 1.0) / PX
            l = abs(r[0] @ S[list(t), 3] - S[v, 3]) / G
            if e <= 1 and l <= 1 and (best is None or e + l < best[0]):
                best = (e + l, k)
    return best


def tryone(v):
    ring = at[v]
    near = {q for i in ring for q in T[i]} - {v}
    best = None
    if len({key[i] for i in ring}) > 1:
        return None
    for u in near:
        both = [i for i in ring if u in T[i]]
        keep = [i for i in ring if u not in T[i]]
        share = {q for i in ring for q in T[i]} & {q for i in at[u] for q in T[i]} - {u, v}
        if len(both) != 2 or len(share) != 2:
            continue
        new = [(i, tuple(u if q == v else q for q in T[i])) for i in keep]
        ok = True
        for i, t in new:
            a, b = norm(T[i]), norm(t)
            la, lb = a @ a, b @ b
            s = [np.linalg.norm(S[t[j], :3] - S[t[(j + 1) % 3], :3]) for j in range(3)]
            if (
                np.ptp(S[list(t), :3], 0).max() > 40
                or lb < 1e-6
                or a @ b < 0.8 * (la * lb) ** 0.5
                or lb**0.5 / max(s) ** 2 < 0.08
            ):
                ok = False
                break
        if not ok:
            continue
        cost = 0
        put = []
        for q in {v}.union(*(hold[i] for i in ring)):
            r = fit(q, new)
            if not r:
                ok = False
                break
            cost += r[0]
            put.append((q, r[1]))
        if ok and (best is None or cost < best[0]):
            best = (cost, u, both, new, put)
    return best


gone = set()
total = len(T)
open_ = set(at) - lock
rounds = 0
while open_ and rounds < 40:
    todo = []
    rounds += 1
    for v in open_:
        r = tryone(v)
        if r:
            todo.append((r[0], v))
    if not todo:
        break
    touched = set()
    n = 0
    for _, v in sorted(todo):
        if v in touched:
            continue
        r = tryone(v)
        if not r:
            continue
        _, u, both, new, put = r
        ring = set(at[v])
        touched |= {q for i in ring for q in T[i]}
        for i in ring:
            for q in T[i]:
                at[q].discard(i)
            hold[i] = set()
        for i in both:
            del T[i]
            gone.add(i)
        for i, t in new:
            T[i] = t
            for q in t:
                at[q].add(i)
        for q, i in put:
            hold[i].add(q)
        del at[v]
        open_.discard(v)
        n += 1
    open_ = {v for v in open_ if v in touched or v in at}
    if not n:
        break
where = {}
k = 0
out = []
used = {q for t in T.values() for q in t}
num = {}
spots = []
first_land = min(line_ for line_ in (i for i, l in enumerate(L) if l.startswith(("land ", "spot "))))
for v in sorted(
    used | {same[int(q)] for l in L if l.startswith("land ") and len(l.split()) > 8 for q in l.split()[5:]}
):
    num[v] = len(spots)
    spots.append("spot %g %g %g %d" % tuple(S[v]))
for i, l in enumerate(L):
    if i == first_land:
        out += spots
    if l.startswith("spot ") or i in gone:
        continue
    out.append("land " + " ".join(key[i][1:]) + " " + " ".join(str(num[q]) for q in T[i]) if i in T else l)
open(ROOT + f"/scenes/{sys.argv[2]}.txt", "w").write("\n".join(out))
print("%d triangles of land -> %d, %d corners stay (%d may not go)" % (total, len(T), len(used), len(lock)))
