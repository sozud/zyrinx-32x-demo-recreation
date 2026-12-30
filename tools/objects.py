#!/usr/bin/env python3
"""The junction as named things (shack, SH-2 sign, STOP sign, street lights, kerbs, ...), fitted to the tape as things: in every picture each thing's own
visible edges are looked for on the tape, light side on the right hand, and shapes and camera are moved together until they lie on them. All street lights
are one model. usage: objects.py [--write] [--rounds N]   starts from build/sfm/junction/start.path; writes scenes/junction.txt and .path"""

import sys, numpy as np
from tape import ROOT
from fitting import fit, source
from garage import names as SHACK, start as _, model, faces

# --- what there is, and roughly where: (value, how far it may be off)
q0 = {}
add = lambda **k: q0.update(k)
for n, v in zip(
    SHACK,
    [
        -8.6,
        -2.4,
        9,
        31,
        35,
        9.9,
        9.9,
        2.9,
        1.6,
        4.1,
        2,
        8.5,
        6.7,
        4.2,
        0.9,
        5.4,
        2.2,
        7.4,
        -13.9,
        5.2,
        -34.9,
        1.06,
        -1,
        -3,
        -0.4,
        3.65,
        5.4,
        1.5,
        3.2,
        3,
        -2,
    ],
):
    q0[n] = (v, dict(turn=5, stopyaw=8, stoproll=4, deep=3, back=0.7, overb=2, foot=1, wide=3).get(n, 0.7))
add(
    leanx=(0.28, 0.3),
    leanz=(0.19, 0.4),
    lighth=(11, 1),
    lightw=(0.8, 0.2),
    arm=(2.4, 0.6),
    rise=(0.9, 0.4),
    kerb=(0.45, 0.15),
    polew=(0.17, 0.05),
)
LIGHTS = {
    "street light 1": (-18.8, -2.4, -1),
    "street light 2": (-24.7, 27.8, -1),
    "street light 3": (-42.8, -3.6, 1),
    "street light 4": (-46.2, 21.5, 1),
}
for i, (x, z, _) in enumerate(LIGHTS.values()):
    q0[f"lx{i}"], q0[f"lz{i}"], q0[f"la{i}"] = (x, 1), (z, 1), (0, 8)
G = dict(
    s0=(-15.1, -35.4),
    s1=(3, -31.8),
    s2=(-6.5, -88),
    b0=(-17.9, -17.4),
    b1=(-6.2, -16),
    b2=(-21.5, 0),
    b3=(-27, 40),
    p0=(-13.3, -8.4),
    p1=(-7.2, -7.6),
    t0=(-18.6, -5.3),
    t1=(-11.8, -14.7),
    d1=(-20.5, 40),
    l0=(-6.3, -14.1),
    l1=(2.2, -12.7),
    l2=(2.2, -14.2),
    f0=(2.2, -6.5),
    f1=(34, -2),
    f2=(34, -9),
    c0=(-31.5, -17.5),
    c1=(-60, -30),
    c4=(-41, 40),
    m0=(-16.7, -25.6),
    m1=(-1.5, -23.8),
    e0=(-28.2, -9.5),
    e1=(-26.4, -17),
    h0=(-23.6, -35.5),
    h1=(-22, -44),
)
for k, (x, z) in G.items():
    q0["x_" + k], q0["z_" + k] = (
        (x, 6 if abs(x) > 33 or abs(z) > 33 else 1),
        (z, 6 if abs(x) > 33 or abs(z) > 33 else 1),
    )
N = list(q0)


def build(q):  # the scene file's lines, in order, with the part each belongs to
    p = dict(zip(N, q))
    g = {k: np.array([p["x_" + k], 0, p["z_" + k]]) for k in G}
    w = p["kerb"]
    f = lambda *c: " ".join("%.5f %.5f %.5f" % tuple(x) for x in c)
    side = lambda a, b: np.cross((b - a) / np.linalg.norm(b - a), [0, 1, 0]) * w
    strip = lambda a, b, s=1: f(a, b, b + side(a, b) * s, a + side(a, b) * s)
    far = lambda a, b, d: b + (b - a) / np.linalg.norm(b - a) * d
    L = [
        "# part drive",
        "poly drive 22 " + f(g["b1"], g["p1"], g["p0"], g["d1"], [40, 0, 40], g["f1"], g["f0"], g["l1"], g["l0"]),
    ]
    L += [
        "# part verge by the STOP sign",
        "poly verge 24 " + f(g["s0"], g["s1"], g["s1"] + [40, 0, 8], [40, 0, -88], g["s2"]),
        "# part verge by the shack",
        "poly verge 24 " + f(g["b0"], g["b1"], g["p1"], g["p0"], g["t1"]),
        "poly verge 24 " + f(g["b0"], g["b2"], g["t0"], g["t1"]),
        "poly tri 25 " + f(g["t0"], g["p0"], g["t1"]),
        "poly tri 24 " + f(g["b2"], g["b3"], g["d1"], g["p0"], g["t0"]),
    ]
    L += [
        "# part drive",
        "poly farverge 24 " + f(g["f0"], g["f1"], g["f2"], g["l2"]),
        "poly lip 28 " + f(g["b1"], g["l0"], g["l1"], g["l2"]),
    ]
    L += ["# part verge across the road", "poly verge 24 " + f(g["c0"], g["c1"], [-90, 0, -20], [-90, 0, 40], g["c4"])]
    L += [
        "# part kerbs",
        "poly line 32 " + strip(g["s0"], g["s1"]),
        "poly line 32 " + strip(g["s0"], g["s2"]),
        "poly line 32 " + strip(g["b0"], g["b1"]),
        "poly line 32 " + strip(g["b0"], g["b2"], -1),
        "poly line 32 " + strip(g["b2"], g["b3"], -1),
        "poly line 32 " + strip(g["c0"], g["c1"], -1),
        "poly line 32 " + strip(g["c0"], g["c4"]),
    ]
    L += [
        "# part road lines",
        *(
            "poly line 32 " + strip(g["b0"] + (g["m0"] - g["b0"]) * a, g["b0"] + (g["m0"] - g["b0"]) * b)
            for a, b in ((0.08, 0.36), (0.5, 0.83))
        ),
        "poly line 32 " + strip(g["m0"], g["m1"]),
        "poly line 32 " + strip(g["e0"], g["e1"]),
        "poly line 32 " + strip(g["h0"], g["h1"]),
    ]
    L += ["flat"]
    for i, (n, (_, _, s)) in enumerate(LIGHTS.items()):  # a square post and an arm over the road
        a = np.radians(p["turn"] + p[f"la{i}"])
        u = np.array([np.cos(a), 0, np.sin(a)])
        v = np.array([-u[2], 0, u[0]])
        o = np.array([p[f"lx{i}"], 0, p[f"lz{i}"]])
        h = p["lighth"]
        k = p["lightw"] / 2
        up = np.array([0, 1.0, 0])
        L += ["# part " + n]
        c = [o + u * x * k + v * y * k for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        L += ["poly lamp 60 " + f(c[j], c[j] + up * h, c[j - 1] + up * h, c[j - 1]) for j in range(4)]
        e = u * s * p["arm"] + up * p["rise"]
        for y in (-k, k):
            b = o + v * y
            L += ["poly lamp 60 " + f(b + up * h, b + up * (h - 0.8), b + up * (h - 0.55) + e, b + up * h + e)]
        L += [
            "poly lamp 60 " + f(*(o + v * y + up * h + x for y, x in ((-k, 0), (k, 0), (k, e), (-k, e)))),
            "poly lamp 60 "
            + f(
                *(o + v * y + up * (h - 0.8) + x for y, x in ((-k, 0), (k, 0), (k, e + up * 0.25), (-k, e + up * 0.25)))
            ),
        ]
    P, H, roof, O, gp = model(q[: len(SHACK)])
    return L + faces(P, H, roof, O, gp, np.array([p["stopx"] - p["leanx"], 0, p["stopz"] - p["leanz"]]))[1:]


# read off the tape at 61.36 s; its outline is lost in the haze, so it is not fitted
HILL = [
    "# part hill",
    "poly hill 0 -47 0 -14.7 -75 3.2 -2 -75 14.3 5.3 -47 0 -3",
    "poly hill 0 -47 0 -3 -75 14.3 5.3 -75 8.9 14.5 -47 0 8",
    "poly hill 0 -47 0 8 -75 8.9 14.5 -75 3.9 24.4 -47 0 16.6",
    "poly hill 0 -47 0 16.6 -75 3.9 24.4 -80 0 42 -47 0 30",
    "poly hillfoot 4 -47 0 -20 -65 3.3 -19.5 -60 3.1 -5.8 -47 0.3 -14.7",
]
if __name__ == "__main__":
    fit(
        "junction",
        q0,
        build,
        ROOT + "/build/sfm/junction/start.path",
        (55.95, 61.95),
        source("junction"),
        "# the crossing and the shack. Made by tools/objects.py from the tape: change the things there",
        ["tiles road 0 -90 -90 50 90 0 10"],
        HILL,
        write="--write" in sys.argv,
    )
