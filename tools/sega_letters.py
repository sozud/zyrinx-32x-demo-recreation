"""The SEGA letters, constructed: six rows high, every bar two rows thick with a groove along its middle, corners round, left ends in line. Units: one row.
Upright and flat; whoever shows them puts the whole word through one perspective."""

import numpy as np


def arc(cx, cy, r, a, b, n=14):
    t = np.radians(np.linspace(a, b, n))
    return [(cx + r * np.cos(v), cy + r * np.sin(v)) for v in t]  # y goes down: 270 is up


def s(w, cut):  # cut: how far the open ends lean
    top = lambda y: w - 0.1 + cut * (1 - y) / 2
    low = lambda y: cut * (5 - y) / 2 + cut / 2
    return dict(
        out=[(top(0), 0)]
        + arc(2, 2, 2, 270, 90)
        + [(2, 4), (low(4), 4), (low(6), 6)]
        + arc(w - 2, 4, 2, 90, -90)
        + [(top(2), 2)],
        slit=[[(2, 2), (w - 2, 2)], [(2, 4), (w - 2, 4)]],
        cut=[[(top(1), 1)] + arc(2, 2, 1, 270, 90) + arc(w - 2, 4, 1, -90, 90) + [(low(5), 5)]],
    )


def e(w):
    return dict(
        out=[(w, 0)]
        + arc(2, 2, 2, 270, 180)
        + arc(2, 4, 2, 180, 90)
        + [(w, 6), (w, 4), (w - 0.65, 4), (w - 0.65, 2), (w, 2)],  # the middle arm is shorter
        slit=[[(w, 2), (1.75, 2)], [(w, 4), (1.75, 4)]],
        cut=[[(w, 1)] + arc(2, 2, 1, 270, 180) + arc(2, 4, 1, 180, 90) + [(w, 5)], [(1, 3), (w - 0.65, 3)]],
    )


def g(w):
    return dict(
        out=[(w, 0)] + arc(2, 2, 2, 270, 180) + arc(2, 4, 2, 180, 90) + [(w, 6)],
        slit=[[(w, 2)] + arc(2.2, 2.2, 0.2, 270, 180, 4) + arc(2.2, 3.8, 0.2, 180, 90, 4) + [(2.6, 4)]],
        cut=[[(w, 1)] + arc(2, 2, 1, 270, 180) + arc(2, 4, 1, 180, 90) + [(w - 1, 5), (w - 1, 3), (2, 3)]],
    )


def a(
    w, m
):  # all from one rule: two legs that lean alike (m per row), two thick, a groove along their middle; even about its centre line; row 5 is the bar's groove
    c, t = w / 2, np.hypot(1, m)
    lean = np.degrees(np.arctan(m))
    left = lambda y, d: (6 - y) * m + d * t
    right = lambda y, d: w - left(y, d)  # d: how far inside the outer edge

    def top(d):
        R = (c - left(d, d)) / (t - m)  # circle with its centre on the centre line, R below row d
        return arc(c, d + R, R, 180 + lean, 360 - lean, 11)

    foot = 2 * t
    k = 4.5
    return dict(
        out=[(0, 6)] + top(0) + [(w, 6), (left(k, 2) + 0.04, 6), (left(k, 2), k), (foot, 6)],
        slit=[[(c, 3), (c + m, 4), (c - m, 4), (c, 3)]],
        cut=[[(t, 6)] + top(1) + [(right(5, 1), 5), (left(k, 2) + 0.04, 5)]],
    )


def word(q):  # q: left end and width of each letter, the lean of the S's ends, how much the A's legs lean
    o = {}
    for n, x, d in (("S", q[0], s(q[1], q[8])), ("E", q[2], e(q[3])), ("G", q[4], g(q[5])), ("A", q[6], a(q[7], q[9]))):
        o[n] = {k: np.array(v) + [x, 0] if k == "out" else [np.array(p) + [x, 0] for p in v] for k, v in d.items()}
    return o
