#!/usr/bin/env python3
"""The junction's garage and signs as things somebody would model: a rectangular house turned about the upright, a roof that falls a little to the back, a board standing
square out of its side wall, an upright regular octagon. Used by objects.py, which finds the sizes."""

import sys, numpy as np
from scipy.optimize import least_squares
from tape import ROOT
from trace import Solve

M = [l.split("#")[0].split() for l in open(ROOT + "/scenes/marks/junction.txt")]
M = [(m[0], *map(float, m[1:4])) for m in M if m]
names = "ax az turn wide deep front back overl overr overf overb postx posth signz signgap signw signh signy stopx stopy stopz stopr stopyaw boxl boxr boxh boxz dent dentl stoproll foot".split()
start = [
    -8,
    0,
    0,
    21,
    7.5,
    7.6,
    4.7,
    2,
    2.5,
    4,
    1.5,
    5.6,
    5,
    3,
    0.5,
    5,
    2,
    6,
    -13.3,
    4.2,
    -35.9,
    0.8,
    0,
    -2.5,
    -0.3,
    2.9,
    5,
    1.5,
    3.2,
    3,
    -2,
]
prior = {
    "turn": 0.02,
    "dent": 0.5,
    "dentl": 0.5,
    "stoproll": 4,
    "overl": 1.5,
    "overr": 1.5,
    "overf": 2,
    "overb": 2,
    "signgap": 0.5,
    "stopyaw": 15,
    "signz": 3,
    "boxz": 2,
}
# the words, measured on the tape with the signs straightened and many pictures averaged: strokes (left, top, right, bottom)
# SH-2: blocks of a board of 17.4 x 7.15, letters 3 x 5
SH2 = [
    (x + 2 + a, y + 1.05, x + 2 + b, y + 1.05 + h)
    for x, k in ((0, "S"), (4.05, "H"), (8.1, "."), (10.2, "2"))
    for a, y, b, h in dict(
        S=((0, 0, 3, 1), (0, 1, 1, 1), (0, 2, 3, 1), (2, 3, 1 + 2, 1), (0, 4, 3, 1)),
        H=((0, 0, 1, 5), (2, 0, 3, 5), (1, 2, 2, 1)),
        **{".": ((0, 2, 1, 1),), "2": ((0, 0, 3, 1), (2, 1, 3, 1), (0, 2, 3, 1), (0, 3, 1, 1), (0, 4, 3, 1))},
    )[k]
]
# STOP: in radii of the sign, letters 7 strokes tall
_w, _t, _b = 0.0975, 0.384, -0.327
_m = (_t + _b + _w) / 2


def _letter(k, a, b):
    bar = lambda y: (a, y, b, y - _w)
    l, r = (lambda t, u: (a, t, a + _w, u)), (lambda t, u: (b - _w, t, b, u))
    m = (a + b) / 2
    return dict(
        S=[bar(_t), bar(_m), bar(_b + _w), l(_t - _w, _m), r(_m - _w, _b + _w)],
        T=[bar(_t), (m - _w / 2, _t - _w, m + _w / 2, _b)],
        O=[bar(_t), bar(_b + _w), l(_t - _w, _b + _w), r(_t - _w, _b + _w)],
        P=[l(_t, _b), (a + _w, _t, b, _t - _w), (a + _w, _m, b, _m - _w), r(_t - _w, _m)],
    )[k]


STOP = [
    q
    for k, a, b in (("S", -0.80, -0.455), ("T", -0.38, 0.02), ("O", 0.047, 0.393), ("P", 0.443, 0.805))
    for q in _letter(k, a, b)
]


def model(q):
    p = dict(zip(names, q))
    c, n = np.cos(np.radians(p["turn"])), np.sin(np.radians(p["turn"]))
    H = lambda a, y, b: np.array(
        [p["ax"] + a * c - b * n, y, p["az"] + a * n + b * c]
    )  # a along the front, b into the house
    slope = (p["back"] - p["front"]) / p["deep"]
    roof = lambda a, b: H(a, p["front"] + slope * b + 0.15, b)
    e = p["overl"]
    d = p["deep"]
    sx, sy = -p["signgap"], p["signy"]
    Y = np.radians(p["stopyaw"])
    Z = np.radians(p["stoproll"])
    cz, sz = np.cos(Z), np.sin(Z)
    O = lambda u, v: np.array(
        [
            p["stopx"] + (u * cz + v * sz) * np.cos(Y),
            p["stopy"] + v * cz - u * sz,
            p["stopz"] - (u * cz + v * sz) * np.sin(Y),
        ]
    )
    r = p["stopr"]
    return (
        dict(
            g_corner=H(0, 0, 0),
            wallpeak=H(0, p["front"], 0),
            g_far=H(p["wide"], 0, 0),
            fartop=H(p["wide"], p["front"], 0),
            g_side=H(0, 0, d),
            roofleft=roof(-e, -p["overf"]),
            rooflow=roof(-e, d + p["overb"]),
            rooffar=roof(p["wide"] + p["overr"], -p["overf"]),
            g_post=H(p["postx"], 0, 0),
            posttop=H(p["postx"], p["posth"], 0),
            sign_tl=H(sx - p["signw"], sy, p["signz"]),
            sign_bl=H(sx - p["signw"], sy - p["signh"], p["signz"]),
            sign_tr=H(sx, sy, p["signz"]),
            sign_br=H(sx, sy - p["signh"], p["signz"]),
            hatch_a=H(p["boxl"], 0, p["boxz"]),
            hatch_b=H(p["boxr"], p["boxh"], p["boxz"]),
            stop_l=O(-r, 0),
            stop_r=O(r, 0),
            stop_t=O(0, r),
            stop_b=O(0, -r),
        ),
        H,
        roof,
        O,
        p,
    )


def faces(
    P, H, roof, O, p, foot
):  # the scene file's lines for the house and the signs; foot: where the STOP sign's pole stands
    f = lambda *c: " ".join("%.5f %.5f %.5f" % tuple(x) for x in c)
    W, D, A, B, t = p["wide"], p["deep"], p["front"], p["back"], p["turn"]
    x, h, e, l = p["postx"], p["posth"], p["dent"], p["dentl"]
    L = ["# made by tools/objects.py: change it there"]
    L += [
        "# part garage walls",
        "poly pale 140 " + f(H(0, 0, 0), H(0, A, 0), H(0, B, D), H(0, p["foot"], D)),
        *(
            "poly wall 140 " + f(H(a, y, 0), H(a, z, 0), H(b, z, 0), H(b, y, 0))
            for a, b, y, z in ((0, l, 0, A), (l, x, h, A), (x, W, 0, A))
        ),
        "poly wall 136 " + f(H(l, 0, e), H(l, h, e), H(x, h, e), H(x, 0, e)),
        "poly wall 130 " + f(H(W, 0, 0), H(W, A, 0), H(W, B, D), H(W, 0, D)),
    ]
    L += [
        "# part garage roof",
        "poly roof 130 " + f(P["roofleft"], P["rooffar"], roof(W + p["overr"], D + p["overb"]), P["rooflow"]),
    ]
    L += [
        "# part doorway",
        "poly pale 145 " + f(H(x, 0, 0), H(x, h, 0), H(x, h, e), H(x, 0, e)),
        "poly hatch 145 " + f(H(l, h, 0), H(x, h, 0), H(x, h, e), H(l, h, e)),
    ]  # the doorway: its lit side and its ceiling
    z = p["signz"]
    L += [
        "# part box",
        "poly hatch 170 "
        + f(
            H(p["boxl"], 0, p["boxz"]),
            H(p["boxl"], p["boxh"], p["boxz"]),
            H(p["boxr"], p["boxh"], p["boxz"]),
            H(p["boxr"], 0, p["boxz"]),
        ),
        "# part SH-2 sign",
        "poly sign 175 " + f(P["sign_tl"], P["sign_tr"], P["sign_br"], P["sign_bl"]),
    ]
    for y in (0.07, 0.93):
        L += [
            "poly hatch 176 "
            + f(
                *(
                    H(p["signgap"] * b, p["signy"] - p["signh"] * y + a, z)
                    for a, b in ((0.16, -1), (0.16, 0), (-0.16, 0), (-0.16, -1))
                )
            )
        ]
    L += [
        "poly rust 185 "
        + f(
            *(
                H(-p["signgap"] - p["signw"] + x * p["signw"] / 17.4, p["signy"] - y * p["signh"] / 7.15, z - 0.05)
                for x, y in ((a, b), (c, b), (c, d), (a, d))
            )
        )
        for a, b, c, d in SH2
    ]
    q = p["stopr"]
    Y = np.radians(p["stopyaw"])
    n = np.array([-np.sin(Y), 0, -np.cos(Y)])
    b = 0.045
    e = np.array([np.cos(Y), 0, -np.sin(Y)]) * q * 0.13
    top = foot + (O(0, 0) - foot) * (1 - q * 0.9 / p["stopy"])
    L += ["# part STOP pole", "poly pole 200 " + f(foot - e, top - e, top + e, foot + e)]
    L += ["# part STOP sign"]
    for k, m, bias, d in ((1.06, "white", 204, 0), (0.94, "red", 208, 0.02)):
        c8 = [
            O(q * k * np.cos(np.pi / 8 + i * np.pi / 4), q * k * np.sin(np.pi / 8 + i * np.pi / 4)) + n * d
            for i in range(8)
        ]
        L += [f"poly {m} {bias} " + f(*(c8[i] for i in i4)) for i4 in ((0, 1, 2, 3), (0, 3, 4, 7), (4, 5, 6, 7))]
    L += [
        "poly white 215 " + f(*(O(x * q, y * q) + n * 0.04 for x, y in ((a, b), (c, b), (c, d), (a, d))))
        for a, b, c, d in STOP
    ]
    L += ["# end"]
    return L
