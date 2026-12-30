#!/usr/bin/env python3
"""The road up to the crossing, in the crossing's own world: a line that bends and rises, one width for all of it, dashes and street lights at a regular
distance. The crossing stays as objects.py made it. usage: road.py [--write]   starts from build/road1/ (road_start.py)"""

import json, os, sys, numpy as np
from scipy.interpolate import CubicSpline
from tape import ROOT
from fitting import fit, source
from world import cut

Z = np.array([-35, -50, -73, -92, -111, -146, -181, -215, -250, -290.0])
X0 = np.interp(Z, [-250, -181, -146, -111, -73, -35], [11, 2.4, -1.4, -5.5, -10.4, -15.1])
Y0 = np.interp(Z, [-250, -181, -146, -111, -73, -50, -35], [-6, -2.5, 0, 1.2, 1.8, 0.8, 0])
WARP = (47.9, 49.5, 51, 52.5, 54, 55.6)
q0 = {}
NL = 4  # the tape has no fifth pair: it would stand beside the camera at the start
for i in range(len(Z)):
    q0[f"x_{i}"] = (X0[i], 2 if i else 0.4)
    q0[f"y_{i}"] = (Y0[i], 1.5 if i else 0.15)
q0["x_0"], q0["x_1"], q0["y_1"] = (-15.78, 0.15), (-13.15, 0.4), (0, 0.4)  # where the crossing's own kerb goes
q0.update(
    width=(18.8, 0.5),
    kerb=(0.48, 0.1),
    band=(2.6, 0.25),
    path=(7.5, 0.8),
    leftband=(8, 3),
    dash0=(-53.2, 0.5),
    dash=(17.4, 0.3),
    dashlen=(8.5, 1),
    dashw=(0.45, 0.1),
    light0=(-73, 1),
    light=(35.5, 1),
    off=(1.4, 0.5),
    offl=(1.2, 0.5),
    lighth=(11.5, 0.3),
    lightw=(0.75, 0.05),
    arm=(2.47, 0.2),
    rise=(0.65, 0.15),
)
q0.update(rightrise=(20, 3))
q0.update(
    {f"{k}_{s}{i + 1}": (0, w) for s in "RL" for i in range(NL) for k, w in (("lz", 2), ("lo", 0.7))}
)  # each light's own place
q0.update({f"scale_{i}": (v, 0.15 if i < 5 else 0.01) for i, v in enumerate(np.log([1.5, 1.5, 1.45, 1.3, 1.1, 1]))})
N = list(q0)
SRC = source("junction")
_c = [cut(l) if l.startswith("poly") else l for l in SRC if l.startswith(("poly", "# part", "flat"))]
_i = _c.index("flat")  # the crossing, already in place: marks for the last seconds
FIX = [[l.replace("# part ", "# part crossing: ") for l in h if l] for h in (_c[:_i], _c[_i + 1 :])]


def build(q):
    p = dict(zip(N, q))
    cx, cy = (
        CubicSpline(Z[::-1], [p[f"x_{i}"] for i in range(len(Z))][::-1]),
        CubicSpline(Z[::-1], [p[f"y_{i}"] for i in range(len(Z))][::-1]),
    )
    W = p["width"]
    at = lambda z, o, up=0: np.array([cx(z) + o, cy(z) + up, z])
    f = lambda *c: " ".join("%.5f %.5f %.5f" % tuple(x) for x in c)
    S = np.r_[-35.2, np.arange(-45, -291, -10)]
    L = list(FIX[0])

    def band(mat, bias, a, b, z0=1e9):
        return [f"poly {mat} {bias} " + f(at(u, a), at(v, a), at(v, b), at(u, b)) for u, v in zip(S, S[1:]) if u <= z0]

    L += (
        ["# part road"]
        + band("road", 4, -W, 0)
        + ["# part verge on the right"]
        + band("verge", 24, 0, p["band"])
        + ["# part strip on the right"]
        + band("strip", 22, p["band"], p["band"] + p["path"])
        + ["# part verge on the left"]
        + band("leftverge", 24, -W - p["leftband"], -W, -44)
    )
    L += (
        ["# part kerb on the right"]
        + band("line", 32, -p["kerb"], 0)
        + ["# part kerb on the left"]
        + band("line", 32, -W, -W + p["kerb"], -44)
        + ["# part dashes"]
    )
    k = p["dashw"] / 2
    for i in range(14):
        a, b = p["dash0"] - i * p["dash"], p["dash0"] - i * p["dash"] - p["dashlen"]
        L += ["poly line 32 " + f(at(a, -W / 2 - k), at(b, -W / 2 - k), at(b, -W / 2 + k), at(a, -W / 2 + k))]
    L += ["flat", "# part hills"]
    r0, l0 = p["band"] + p["path"], -W - p["leftband"]
    for u, v in zip(S[4:], S[5:]):
        L += [
            "poly bank 0 " + f(at(u, r0), at(v, r0), at(v, r0 + 45, p["rightrise"]), at(u, r0 + 45, p["rightrise"])),
            "poly dark 0 " + f(at(u, l0), at(v, l0), at(v, l0 - 30, 22), at(u, l0 - 30, 22)),
        ]
    for side, o, s in (("right", p["off"], -1), ("left", -W - p["offl"], 1)):
        for i in range(NL):
            z = p["light0"] - i * p["light"] + p[f"lz_{side[0].upper()}{i + 1}"]
            o3 = at(z, o + s * p[f"lo_{side[0].upper()}{i + 1}"])
            h = p["lighth"]
            k = p["lightw"] / 2
            up = np.array([0, 1.0, 0])
            a = -np.arctan(cx(z, 1))
            u = np.array([np.cos(a), 0, np.sin(a)])
            v = np.array([-u[2], 0, u[0]])
            e = u * s * p["arm"] + up * p["rise"]
            L += [f"# part street light {side} {i + 1}"]
            c = [o3 + u * x * k + v * y * k for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            L += [
                ("poly lampside 60 " if side == "right" and j == 0 else "poly lamp 60 ")
                + f(c[j], c[j] + up * h, c[j - 1] + up * h, c[j - 1])
                for j in range(4)
            ]  # brown on the side that faces the road
            for y in (-k, k):
                b = o3 + v * y
                L += ["poly lamp 60 " + f(b + up * h, b + up * (h - 0.8), b + up * (h - 0.55) + e, b + up * h + e)]
            L += [
                "poly lamp 60 "
                + f(
                    *(
                        o3 + v * y + up * (h - 0.8) + x
                        for y, x in ((-k, 0), (k, 0), (k, e + up * 0.25), (-k, e + up * 0.25))
                    )
                )
            ]
    return L + FIX[1]


if __name__ == "__main__":
    st = json.load(open(ROOT + "/build/road1/start.json"))
    tight = {
        "width": 0.4,
        "light0": 0.8,
        "light": 0.5,
        "dash0": 0.4,
        "dash": 0.15,
        "dashlen": 0.4,
        "off": 0.4,
        "offl": 0.5,
        "lighth": 0.3,
    }
    q0 = {
        n: (st.get(n, v), tight.get(n, min(s, 0.8) if n[:3] not in ("lz_", "lo_") else 0.7))
        for n, (v, s) in q0.items()
        if not n.startswith("scale_")
    }
    N[:] = list(q0)
    src = ["time 47.9 56.0" if l.startswith("time") else l for l in SRC if not l.startswith("poly")]
    src = [l for l in src if l.split()[1:2] not in (["strip"], ["leftverge"], ["bank"], ["dark"])] + [
        "mat strip 62 54 54",
        "mat leftverge 47 33 42",
        "mat bank 82 77 62",
        "mat dark 14 6 14",
        "mat lampside 77 55 52",
    ]
    fit(
        "road1",
        q0,
        build,
        ROOT + "/build/road1/start.path",
        (47.85, 55.6),
        src,
        "# the road up to the crossing. Made by tools/road.py from the tape: change the things there",
        write="--write" in sys.argv,
        every=5,
        loose=2,
        rounds=(10, 10, 10, 8, 8, 8, 7, 6, 6, 5, 5, 4, 4, 3, 3),
        far=62,
        base=-14,
    )
