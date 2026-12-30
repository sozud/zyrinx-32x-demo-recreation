#!/usr/bin/env python3
"""Puts the pieces of the road scene, which share one world, into one: scenes/road1 (up to z = -35.2), scenes/junction and scenes/turn. usage: world.py [--path]
Writes scenes/world.txt and .path. The pieces stay the source: change those, then run this again"""

import sys
import numpy as np
from scipy.spatial.transform import Rotation as Ro
from tape import ROOT, snap

CUT = -35.2


def cut(l):  # the crossing's ground only on its own side of the join
    w = l.split()
    p = np.array(w[3:], float).reshape(-1, 3)
    o = []
    for a, b in zip(p, np.roll(p, -1, 0)):
        if a[2] >= CUT:
            o.append(a)
        if (a[2] >= CUT) != (b[2] >= CUT):
            o.append(a + (b - a) * (CUT - a[2]) / (b[2] - a[2]))
    return " ".join(w[:3] + ["%.5f %.5f %.5f" % tuple(x) for x in o]) if len(o) > 2 else None


def turn(Q, W):  # from the crossing to the second road: the same solve while it lasts, then a smooth curve
    from scipy.interpolate import PchipInterpolator

    R = np.loadtxt(ROOT + "/scenes/turn.path")
    R = R[np.r_[True, np.diff(R[:, 0]) > 0]]
    g = W[(W[:, 0] > Q[-1, 0] + 0.01) & (W[:, 0] < R[0, 0] - 0.01)].copy()
    d = Q[-1, 1:] - np.array([np.interp(Q[-1, 0], W[:, 0], W[:, i]) for i in range(1, 7)])
    g[:, 1:] += d * np.linspace(1, 0, len(g))[:, None]
    K = np.vstack([g[-6:], R[:6]])
    t = np.arange(g[-1, 0] + 0.04, R[0, 0] - 0.02, 0.04)
    return g, np.c_[t, np.stack([PchipInterpolator(K[:, 0], K[:, i])(t) for i in range(1, 7)], 1)], R


if __name__ == "__main__":
    read = lambda n: open(f"{ROOT}/scenes/{n}.txt").read().splitlines()
    A, B = read("road1"), read("junction")
    C = read("turn")
    NEW = {l.split()[1]: l.split()[1] for l in C if l.startswith("mat ")}
    NEW = {
        n: "t" + n
        if n[0] == "h" and n[1:].isdigit() or n not in {l.split()[1] for l in B if l.startswith("mat ")}
        else n
        for n in NEW
    }

    def rename(l):
        w = l.split()
        return " ".join(w[:1] + [NEW[w[1]]] + w[2:]) if l.startswith(("poly", "mat ")) else l

    C = [rename(l) for l in C]
    mats = {}
    keep = True
    own = []
    for l in A:  # without the crossing that road.py puts in as marks
        if l.startswith("# part "):
            keep = not l.startswith("# part crossing: ")
        if keep or not l.startswith(("poly", "# part")):
            own.append(l)
    A = own
    for l in A + B + C:
        if l.startswith("mat "):
            mats.setdefault(l.split()[1], l.split()[2:])

    def halves(L):
        body = [l for l in L if l.startswith(("poly", "# part", "tiles", "text", "flat"))]
        i = body.index("flat")
        return body[:i], body[i + 1 :]

    (fa, sa), (fb, sb), (fc, sc) = halves(A), halves(B), halves(C)
    fb = [
        cut(l) if l.startswith("poly") else "tiles road 0 -90 -45 50 90 0 5" if l.startswith("tiles") else l for l in fb
    ]
    head = [
        "# the road and the crossing in one world. Made by tools/world.py from road1 and junction: change those",
        "kind world",
        "time 47.9 78.4",
        "unlit 1",
    ] + [l for l in B if l.startswith("fog ")]
    sky = next(l for l in B if l.startswith("sky ")).split()[1:]
    head += ["sky %d %d %d" % tuple(snap(sky))] + ["mat %s %d %d %d" % (n, *snap(v[:3])) for n, v in mats.items()]
    used = {l.split()[1] for l in fa + sa + fb + sb + fc + sc if l and l.startswith("poly")} | {"road"}
    head = [l for l in head if not l.startswith("mat ") or l.split()[1] in used]
    assert sum(l.startswith("mat ") for l in head) <= 128, "too many materials"
    open(ROOT + "/scenes/world.txt", "w").write(
        "\n".join(head + [l for l in fb if l] + fa + fc + ["flat"] + sa + sb + sc + ["path world.path"]) + "\n"
    )
    P, Q, W = (
        np.loadtxt(ROOT + p) for p in ("/scenes/road1.path", "/scenes/junction.path", "/build/sfm/worlda/worlda.path")
    )  # between the two: the solve, moved so that it meets both
    gap = W[(W[:, 0] > P[-1, 0] + 0.01) & (W[:, 0] < Q[0, 0] - 0.01)]
    at = lambda T: np.array([np.interp(T, W[:, 0], W[:, i]) for i in range(1, 7)])
    a, b = P[-1, 1:] - at(P[-1, 0]), Q[0, 1:] - at(Q[0, 0])
    u = ((gap[:, 0] - P[-1, 0]) / (Q[0, 0] - P[-1, 0]))[:, None]
    gap = np.c_[gap[:, 0], gap[:, 1:] + a * (1 - u) + b * u]
    np.savetxt(
        ROOT + "/scenes/world.path", np.vstack([P, gap, Q, *turn(Q, W)]), fmt="%.3f"
    ) if "--path" in sys.argv else None  # only on request: the path in use has had a camera for every picture since
