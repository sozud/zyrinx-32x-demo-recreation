#!/usr/bin/env python3
"""The road after the crossing (62 to 78 s) as named things: the road along its own curve, its kerbs and dashes, two chevron boards, the bridge, the slab.
usage: turn.py [--road] [--write]   --road: only the road, from turn_start.py; it writes build/turn/road.path, which turn_place.py and turn_bundle.py start from"""

import json, os, shutil, sys, numpy as np
from tape import ROOT
from fitting import fit, source
from turn_start_road import NODE, road_line

ONLY = "--road" in sys.argv
first = "start" if ONLY else "bundle"
st = json.load(open(f"{ROOT}/build/turn/{first}.json"))
things = {} if ONLY else json.load(open(ROOT + "/build/turn/things.json"))
q0 = {}
near = 1 if ONLY else 0.5
for i in range(len(NODE)):
    q0[f"turn_{i}"] = (st["turn"][i], 0.06 * near if i > 2 else 0.02)
    q0[f"slope_{i}"] = (st["slope"][i], 0.04 * near if i > 1 else 0.01)
if "bank" in st:
    q0.update({f"bank_{i}": (st["bank"][i], 0.015 if i > 2 else 0.004) for i in range(len(NODE))})
q0.update(
    a0=(st["a0"], 0.6),
    width=(st["width"], 0.05),
    dash=(17.35, 0.02),
    dashlen=(9.1, 0.2),
    kerb=(0.45, 0.08),
    dashw=(0.46, 0.08),
    bandl=(1.2, 0.5),
)
BOARD = dict(x=1.5, z=1.5, foot=0.4, yaw=0.1, wide=0.4, high=0.2, up=0.2)
BRIDGE = None if ONLY else json.load(open(ROOT + "/build/turn/bridge.json"))  # stays as turn_bundle.py placed it
for n, names in (
    ("board1", BOARD),
    ("board2", BOARD),
    ("slab", dict(x=1.5, z=1.5, foot=0.4, yaw=0.1, wide=0.3, high=0.5)),
):
    if n in things:
        q0.update({f"{n}.{k}": (v, s) for (k, s), v in zip(names.items(), things[n])})
N = list(q0)
S = np.r_[np.arange(0, 40, 5), np.arange(40, 306, 4.0)]
DARK = "roof"


def build(q):
    p = dict(zip(N, q))
    at = road_line(
        dict(
            turn=[p[f"turn_{i}"] for i in range(len(NODE))],
            slope=[p[f"slope_{i}"] for i in range(len(NODE))],
            **({"bank": [p[f"bank_{i}"] for i in range(len(NODE))]} if "bank_0" in p else {}),
        )
    )
    W = p["width"] / 2
    f = lambda *c: " ".join("%.5f %.5f %.5f" % tuple(x) for x in c)
    L = []

    def band(mat, bias, a, b):
        A, B = at(S, np.full(len(S), a)), at(S, np.full(len(S), b))
        return [f"poly {mat} {bias} " + f(A[i], A[i + 1], B[i + 1], B[i]) for i in range(len(S) - 1)]

    L += (
        ["# part road"]
        + band("road", 4, -W, W)
        + ["# part verge on the left"]
        + band("verge", 24, -W - p["bandl"], -W)
        + ["# part kerb on the right"]
        + band("line", 32, W - p["kerb"], W)
        + ["# part kerb on the left"]
        + band("line", 32, -W, -W + p["kerb"])
        + ["# part dashes"]
    )
    k = p["dashw"] / 2
    for i in [1, 2, *range(4, 17)]:
        s = np.linspace(p["a0"] + p["dash"] * i - p["dashlen"], p["a0"] + p["dash"] * i, 3)
        A, B = at(s, np.full(3, -k)), at(s, np.full(3, k))
        L += [f"poly line 32 " + f(A[j], A[j + 1], B[j + 1], B[j]) for j in range(2)]
    L += ["flat"]
    quad = lambda mat, bias, *c: f"poly {mat} {bias} " + f(*c)
    for n in ("board1", "board2"):
        if n + ".x" not in p:
            continue
        g = {k: p[f"{n}.{k}"] for k in BOARD}
        r = np.array([np.cos(g["yaw"]), 0, -np.sin(g["yaw"])])
        c = np.array([g["x"], g["foot"] + g["up"], g["z"]])
        v = np.array([0, 1.0, 0])
        P = lambda a, b: c + r * (a - 0.5) * g["wide"] + v * b * g["high"]
        L += [f"# part chevron {n}", quad("white", 40, P(0, 0), P(0, 1), P(1, 1), P(1, 0))]
        for i in range(4):
            a = i / 4
            e = lambda x: min(x, 1.0)
            L += [
                quad("chevron", 48, P(a, 0.5), P(e(a + 0.17), 1), P(e(a + 0.29), 1), P(a + 0.12, 0.5)),
                quad("chevron", 48, P(a, 0.5), P(a + 0.12, 0.5), P(e(a + 0.29), 0), P(e(a + 0.17), 0)),
            ]
        for a in (0.12, 0.74):
            L += [quad("lamp", 36, P(a, 0), P(a + 0.12, 0), P(a + 0.12, 0) - v * g["up"], P(a, 0) - v * g["up"])]
    if "slab.x" in p:
        g = {k: p["slab." + k] for k in ("x", "z", "foot", "yaw", "wide", "high")}
        r = np.array([np.cos(g["yaw"]), 0, -np.sin(g["yaw"])])
        c = np.array([g["x"], g["foot"], g["z"]])
        v = np.array([0, g["high"], 0])
        L += [
            "# part slab",
            quad(
                "slab",
                40,
                c - r * g["wide"] / 2,
                c - r * g["wide"] / 2 + v,
                c + r * g["wide"] / 2 + v,
                c + r * g["wide"] / 2,
            ),
        ]
    if BRIDGE:
        from turn_bridge import faces

        L += faces(BRIDGE)
    return L


if __name__ == "__main__":
    src = ["time 62.0 78.2" if l.startswith("time") else l for l in source("junction") if not l.startswith("poly")] + [
        "mat chevron 32 30 26",
        "mat slab 20 13 18",
        "mat pier 100 88 82",
    ]
    name = "turnroad" if ONLY else "turn"
    q = fit(
        name,
        q0,
        build,
        f"{ROOT}/build/turn/{first}.path",
        (63.2, 77.95),
        src,
        "# the road after the crossing. Made by tools/turn.py from the tape: change the things there",
        write="--write" in sys.argv or ONLY,
        every=6 if ONLY else 5,
        loose=3 if ONLY else 1.5,
        rounds=(14, 14, 12, 12, 10, 10, 8, 8, 6, 6, 5, 4, 3) if ONLY else (12, 10, 10, 8, 8, 6, 6, 5, 4, 4, 3, 3),
        far=60,
        base=-30,
    )
    json.dump(
        dict(
            turn=[q[f"turn_{i}"] for i in range(len(NODE))],
            slope=[q[f"slope_{i}"] for i in range(len(NODE))],
            **({"bank": [q[f"bank_{i}"] for i in range(len(NODE))]} if "bank_0" in q else {}),
            a0=q["a0"],
            width=q["width"],
        ),
        open(f"{ROOT}/build/turn/{'road' if ONLY else 'last'}.json", "w"),
    )
    if ONLY:
        shutil.move(ROOT + "/scenes/turnroad.path", ROOT + "/build/turn/road.path")
        [os.remove(f"{ROOT}/scenes/turnroad.{e}") for e in ("txt", "fitted")]
