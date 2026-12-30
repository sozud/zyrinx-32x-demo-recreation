#!/usr/bin/env python3
"""The bridge over the second road, from edges read off the tape with the camera of scenes/turn.path held: a deck and two pillars that widen under it.
Each reading is where the outline of one solid (deck, a pillar's shaft, its head) crosses a row or a column. Writes build/turn/bridge.json. usage: turn_bridge.py [--put]   --put: only puts the bridge into scenes/turn.txt"""

import json, sys, numpy as np
from scipy.optimize import least_squares
from tape import ROOT, FOCAL
import turn_start as ts

_ = None
# deck: column, upper and lower edge
DECK = {
    67.28: [(0, 34, 47), (50, 55, 64)],
    67.6: [(0, 27, 40), (50, 43, 53), (100, 60, 67)],
    67.92: [(0, 32, 47), (50, 44, 58), (100, 57, 67)],
    68.2: [(0, 37, 56), (50, 46, 61), (150, 64, 72)],
    68.48: [(0, 34, 59), (50, 43, 63), (150, 60, 73)],
    68.76: [(0, 29, 59), (50, 37, 63), (150, 56, 71)],
    69.0: [(0, 12, 53), (50, 20, 57), (150, 40, 66)],
    69.24: [(0, _, 41), (50, _, 45), (150, 14, 54), (250, 36, _)],
    69.48: [(0, _, 30), (50, _, 35), (150, _, 45), (250, 12, _)],
    69.72: [(60, _, 21), (150, _, 35)],
    69.96: [(100, _, 11), (150, _, 21)],
}
# pillars: part, row, left and right edge; "foot": row of the lowest point
PIER = {
    67.6: [(0, "shaft", 115, 107, 116), (0, "head", 76, _, 133)],
    67.92: [(0, "shaft", 120, 107, 120), (0, "head", 72, _, 136), (0, "foot", 138)],
    68.2: [(0, "shaft", 100, 106, 122), (0, "shaft", 138, 103, 119), (0, "head", 72, 104, 133), (0, "foot", 145)],
    68.48: [
        (0, "head", 73, 98, 128),
        (0, "shaft", 110, 100, 118),
        (0, "shaft", 148, 99, 116),
        (0, "foot", 153),
        (1, "head", 76, _, 221),
        (1, "shaft", 105, _, 205),
    ],
    68.76: [
        (0, "head", 71, 89, 121),
        (0, "shaft", 110, 93, 112),
        (0, "shaft", 153, 94, 112),
        (0, "foot", 162),
        (1, "head", 75, _, 229),
        (1, "shaft", 105, _, 211),
        (1, "foot", 132),
    ],
    69.0: [
        (0, "head", 66, 80, 113),
        (0, "shaft", 110, 85, 105),
        (0, "shaft", 158, 87, 106),
        (0, "foot", 171),
        (1, "head", 70, 176, 237),
        (1, "shaft", 105, 185, 218),
        (1, "foot", 132),
    ],
    69.24: [
        (0, "head", 52, 68, 98),
        (0, "shaft", 100, 74, 94),
        (0, "shaft", 158, 79, 97),
        (0, "foot", 179),
        (1, "head", 60, 176, 250),
        (1, "shaft", 95, 189, 227),
        (1, "foot", 129),
    ],
    69.48: [
        (0, "head", 38, 36, 74),
        (0, "shaft", 100, 52, 73),
        (0, "shaft", 150, 58, 80),
        (0, "foot", 194),
        (1, "head", 50, 178, _),
        (1, "shaft", 100, 192, _),
        (1, "foot", 128),
    ],
    69.72: [(1, "head", 43, 181, _), (1, "shaft", 85, 197, _), (1, "foot", 131)],
    69.96: [(1, "head", 33, 190, _), (1, "shaft", 85, 207, _)],
    70.2: [(1, "head", 20, 221, _), (1, "shaft", 60, 239, _)],
}
NAMES = "x z yaw half low top gap thick wide headthick headwide headlow neck foot foot2 lean shift skew".split()


def solids(p):  # corners of each convex solid
    d = np.array([np.sin(p["yaw"]), 0, np.cos(p["yaw"])])
    n = np.array([d[2], 0, -d[0]])
    o = np.array([p["x"], 0, p["z"]])
    v = np.array([0, 1.0, 0])
    out = {}
    e = np.array([np.sin(p["yaw"] + p["skew"]), 0, np.cos(p["yaw"] + p["skew"])])
    k = np.array([e[2], 0, -e[0]])  # the pillars need not stand square to the deck
    box = lambda m, rings: np.array(
        [m + e * a * s + k * b * w + v * y for s, w, y in rings for a, b in ((-1, -1), (-1, 1), (1, 1), (1, -1))]
    )
    out["deck"] = np.array(
        [
            o + d * s + n * b * p["half"] + v * (y + p["lean"] * s)
            for s in (-90, 130)
            for b in (-1, 1)
            for y in (p["low"], p["top"])
        ]
    )
    for i in range(2):
        s = p["gap"] * i
        m = o + d * s + n * p["shift"]
        roof = p["low"] + p["lean"] * s
        out[i, "shaft"] = box(
            m, [(p["thick"], p["wide"], p["foot2" if i else "foot"]), (p["thick"], p["wide"], roof - p["neck"])]
        )
        out[i, "head"] = box(
            m,
            [
                (p["thick"], p["wide"], roof - p["neck"]),
                (p["headthick"], p["headwide"], roof - p["headlow"]),
                (p["headthick"], p["headwide"], roof),
            ],
        )
    return out


def see(cam, X):
    M, c = cam
    q = (X - c) @ M.T
    if (q[:, 2] < 0.5).any():  # cut at the camera, edge by edge (all pairs: the solids are convex)
        a, b = q[q[:, 2] >= 0.5], q[q[:, 2] < 0.5]
        if not len(a):
            return None
        q = np.vstack([a] + [u + (w - u) * (0.5 - u[2]) / (w[2] - u[2]) for u in a for w in b])
    return np.stack([160 + FOCAL * q[:, 0] / q[:, 2], 100 - FOCAL * q[:, 1] / q[:, 2]], 1)


def hull(p):  # in full precision: the solver's test steps are tiny
    q = sorted(map(tuple, p))
    turn = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    out = []
    for way in (q, q[::-1]):
        o = []
        for c in way:
            while len(o) > 1 and turn(o[-2], o[-1], c) <= 0:
                o.pop()
            o.append(c)
        out += o[:-1]
    return np.array(out)


def cross(
    uv, k, at
):  # where the outline crosses column (k = 0) or row (k = 1) `at`: lowest and highest of the other coordinate
    h = hull(uv)
    o = []
    for a, b in zip(h, np.roll(h, -1, 0)):
        if (a[k] - at) * (b[k] - at) <= 0 and a[k] != b[k]:
            o.append(a[1 - k] + (b[1 - k] - a[1 - k]) * (at - a[k]) / (b[k] - a[k]))
    return (min(o), max(o)) if o else None


K = np.loadtxt(ROOT + "/scenes/turn.path")
T = sorted(set(DECK) | set(PIER))
CAM = {}
for t in T:
    k = K[max(0, np.searchsorted(K[:, 0], t + 0.01) - 1)]
    CAM[t] = (ts.axes(np.radians(k[4:7])), k[1:4])


def turned(cam, r):
    from scipy.spatial.transform import Rotation as Ro

    return Ro.from_rotvec(r).as_matrix() @ cam[0], cam[1]


def readings(p, cams):  # misses in pixels, and what each belongs to
    B = solids(p)
    out, tag = [], []

    def put(t, name, got, want):
        for g, w in zip(got if got else (None, None), want):
            if w is not None:
                out.append(np.clip(g - w, -60, 60) if g is not None else 60.0)
                tag.append((t, name))

    for t in T:
        cam = cams[t]
        for u, a, b in DECK.get(t, ()):
            uv = see(cam, B["deck"])
            put(t, "deck", uv is not None and cross(uv, 0, u), (a, b))
        for i, part, row, *lr in PIER.get(t, ()):
            uv = see(cam, B[i, "shaft" if part == "foot" else part])
            if part == "foot":
                put(t, f"pillar {i + 1} foot", uv is not None and (uv[:, 1].max(),), (row,))
            else:
                put(t, f"pillar {i + 1} {part}", uv is not None and cross(uv, 1, row), lr)
    return out, tag


def resid(x, tell=False):
    p = dict(zip(NAMES, x))
    aim = x[len(NAMES) :].reshape(-1, 3) if len(x) > len(NAMES) else np.zeros((len(T), 3))
    out, tag = readings(p, {t: turned(CAM[t], r) for t, r in zip(T, aim)})
    if tell:
        return np.array(out), tag
    return np.r_[out, likely(p), aim.ravel() / 0.006]


def likely(p):  # sizes a bridge would have
    prior = [
        (p["half"] - 4) / 4,
        (p["lean"]) / 0.03,
        p["shift"] / 1.5,
        (p["wide"] - 3) / 3,
        (p["thick"] - 0.8) / 0.6,
        (p["headthick"] - 1.2) / 0.6,
        (p["headwide"] - 4) / 3,
        (p["headlow"] - 1) / 1,
        (p["neck"] - 3) / 1.5,
    ]
    prior += [min(0, p[k] - m) * 20 for k, m in (("thick", 0.2), ("wide", 0.2), ("half", 0.3), ("headlow", 0.1))]
    prior += [
        max(0, p["headwide"] + abs(p["shift"]) - 0.97 * p["half"]) * 20,
        max(0, p["wide"] - p["headwide"]) * 20,
        max(0, p["neck"] - 7) * 5,
    ]  # a head is no wider than the deck it carries
    return prior


def faces(p):  # as lines of a scene
    d = np.array([np.sin(p["yaw"]), 0, np.cos(p["yaw"])])
    n = np.array([d[2], 0, -d[0]])
    o = np.array([p["x"], 0, p["z"]])
    v = np.array([0, 1.0, 0])
    quad = lambda mat, bias, *c: f"poly {mat} {bias} " + " ".join("%.5f %.5f %.5f" % tuple(x) for x in c)
    L = ["# part bridge deck"]
    for a in np.arange(-90, 130, 10.0):
        P = lambda s, b, y: o + d * s + n * b * p["half"] + v * (y + p["lean"] * s)
        L.append(
            quad("roof", 4, P(a, -1, p["low"]), P(a + 10, -1, p["low"]), P(a + 10, 1, p["low"]), P(a, 1, p["low"]))
        )
        if p["top"] - p["low"] > 0.05:
            L += [
                quad("roof", 8, P(a, k, p["low"]), P(a, k, p["top"]), P(a + 10, k, p["top"]), P(a + 10, k, p["low"]))
                for k in (-1, 1)
            ]
    B = solids(p)
    for i in range(2):
        L.append(f"# part bridge pier {i + 1}")
        for part in ("shaft", "head"):
            r = B[i, part].reshape(-1, 4, 3)
            for u, w in zip(r, r[1:]):
                L += [
                    quad("pier" if k == 2 else "roof", 16, u[k], w[k], w[(k + 1) % 4], u[(k + 1) % 4]) for k in range(4)
                ]
    return L


def put(p):
    out = []
    skip = False
    for l in open(ROOT + "/scenes/turn.txt").read().splitlines():
        if l.startswith("# part "):
            was = skip
            skip = l.startswith("# part bridge")
            if skip and not was and not any(q.startswith("# part bridge") for q in out):
                out += faces(p)
        elif not l.startswith("poly"):
            skip = False
        if not skip:
            out.append(l)
    open(ROOT + "/scenes/turn.txt", "w").write("\n".join(out) + "\n")


if __name__ == "__main__" and "--put" in sys.argv:
    put(json.load(open(ROOT + "/build/turn/bridge.json")))
    sys.exit()
if __name__ == "__main__":
    b = json.load(open(ROOT + "/build/turn/things.json"))["bridge"]
    best = None
    for skew in (-0.5, 0, 0.5):
        for gap in (38,):
            x = np.r_[b[0], b[1], b[2], 4, b[4], b[5], gap, 0.8, 3, 1.2, 4, 1, 3, b[12], b[12], 0, 0, skew]
            for loss in (15, 4):
                x = least_squares(
                    resid,
                    x,
                    loss="soft_l1",
                    f_scale=loss,
                    x_scale=np.r_[3, 3, 0.1, 1, 1, 1, 5, 0.3, 1, 0.3, 1, 0.5, 1, 1, 1, 0.02, 0.5, 0.2],
                    max_nfev=60,
                ).x
            c = np.abs(resid(x, True)[0])
            print(
                f"start {skew:+.1f}: middle {np.median(c):.2f} mean {c.mean():.2f} gap {x[6]:.1f} yaw {x[2]:.2f} skew {x[17]:.2f}",
                flush=True,
            )
            if best is None or c.mean() < best[0]:
                best = (c.mean(), x)
    n = len(NAMES)
    x = least_squares(
        resid,
        np.r_[best[1], np.zeros(3 * len(T))],
        loss="soft_l1",
        f_scale=2,
        x_scale=np.r_[3, 3, 0.1, 1, 1, 1, 5, 0.3, 1, 0.3, 1, 0.5, 1, 1, 1, 0.02, 0.5, 0.2, np.full(3 * len(T), 0.01)],
        max_nfev=80,
    ).x
    r, tag = resid(x, True)
    print(
        "with the camera free to turn a little: middle %.2f worst %.1f; turned at most %.2f degrees"
        % (np.median(abs(r)), abs(r).max(), np.degrees(abs(x[n:]).max()))
    )
    for q, e in sorted(zip(tag, r), key=lambda k: -abs(k[1]))[:10]:
        print("   ", q, round(e, 1))
    for name in sorted({q[1] for q in tag}):
        m = [q[1] == name for q in tag]
        print(f"  {name:<16}{sum(m):>3}  middle {np.median(abs(r[m])):.2f}  worst {abs(r[m]).max():.1f}")
    p = dict(zip(NAMES, map(float, x[:n])))
    print({k: round(v, 2) for k, v in p.items()})
    json.dump(p, open(ROOT + "/build/turn/bridge.json", "w"))
