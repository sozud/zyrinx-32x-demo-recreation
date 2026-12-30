#!/usr/bin/env python3
"""Measures the title cards' lettering on the tape: how far each letter moves the next one, the same on all cards, and where each line begins.
The last lines are what tools/titlefont.py (TAPE, SHIFT) and the scenes (where a line begins) need. The original's letters have whole widths and its lines
begin at whole points; how far a letter lies from the place it has in our font now, w and s below, is measured too, so s counts from titlefont.h as it is. usage: titlespace.py"""

import re, numpy as np, cv2
from scipy.optimize import least_squares
from tape import ROOT, edge, video

h = open(ROOT + "/src/titlefont.h").read()
FUT = np.array(re.search(r"titlewide\[95\] = \{([^}]*)", h).group(1).split(","), float)
g = np.array(re.findall(r"\d+", h[h.index("title[95]") :])[2:], int).reshape(95, 24, 9)
GL = np.stack([g >> 4, g & 15], -1).reshape(95, 24, 18) / 15.0
BASE = 18
CARDS = dict(intro=(30, 31.5), card1=(44.8, 46), card2=(82, 82.9), card3=(123.8, 124.7))
LINES = []
for c, (a, b) in CARDS.items():
    V = video(a, b)[:, :, :, ::-1].astype(np.float32).mean(0) / np.maximum(edge(), 0.8)
    y = V @ np.float32([0.299, 0.587, 0.114])
    for l in open(f"{ROOT}/scenes/{c}.txt"):
        if l.startswith("line"):
            w = l.split(None, 5)
            r = int(w[3])
            LINES.append((c, w[5].rstrip("\n"), r, y[r - 24 : r + 12]))
used = sorted({ord(k) - 32 for l in LINES for k in l[1]})
at = {k: i for i, k in enumerate(used)}
n = len(used)


def draw(s, adv, x0, y0):
    im = np.zeros((36, 340), np.float32)
    x = x0
    for k in s:
        i = ord(k) - 32
        M = np.float32([[1, 0, x - 1 + 10], [0, 1, y0 + 24 - BASE]])
        im = np.maximum(im, cv2.warpAffine(GL[i].astype(np.float32), M, (340, 36), flags=cv2.INTER_LINEAR))
        x += adv[at[i]]
    return cv2.GaussianBlur(im, (0, 0), 0.9)[:, 10:330]


def places(
    s, t, dy
):  # the best place for every letter at once (steps of a quarter point); the next letter lies near its Futura distance
    lo, hi = np.median(t), np.percentile(t, 99.3)
    T = np.clip((t - lo) / (hi - lo), -0.2, 1.2)
    up = cv2.resize(T.astype(np.float32), (1280, 36), interpolation=cv2.INTER_LINEAR)
    best = None
    back = []
    X = np.arange(-4, 1240)
    for j, k in enumerate(s):
        i = ord(k) - 32
        m = cv2.warpAffine(GL[i].astype(np.float32), np.float32([[1, 0, 1], [0, 1, dy + 24 - BASE]]), (22, 36))
        m = cv2.GaussianBlur(m, (0, 0), 0.8)
        m = cv2.resize(m, (88, 36), interpolation=cv2.INTER_LINEAR)
        pad = np.pad(up, ((0, 0), (16, 100)))
        c = (
            cv2.matchTemplate(pad.astype(np.float32), m, cv2.TM_SQDIFF)[0]
            - cv2.matchTemplate((pad**2).astype(np.float32), np.ones_like(m), cv2.TM_CCORR)[0]
        )
        c = c[X + 16 - 8] / 4  # what the letter explains; X: where the letter's own origin lies
        if j == 0:
            tot = c
            back.append(None)
        else:
            want = 4 * p0[at[ord(s[j - 1]) - 32]]
            prev = np.full((len(X), 25), 1e9)
            for q, d in enumerate(range(-12, 13)):
                st = int(round(want)) + d
                prev[st:, q] = tot[: len(X) - st] + (d / 4) ** 2 * 0.35
            b = prev.argmin(1)
            back.append(X * 0 + np.round(want).astype(int) + b - 12)
            tot = prev.min(1) + c
    e = int(tot.argmin())
    score = tot[e]
    xs = [e]
    for j in range(len(s) - 1, 0, -1):
        e = e - back[j][e]
        xs.append(e)
    return score, X[np.array(xs[::-1])] / 4


p0 = np.r_[FUT[used] / 16]
p0[at[0]] = 4
seen = {k: [] for k in used}
res = []
for c, s, r, t in LINES:
    score, dy, xs = min(
        ((*(q := places(s, t, dy))[:1], dy, q[1]) for dy in np.arange(-3, 3.1, 0.5)), key=lambda q: q[0]
    )
    res.append((c, s, r, dy, xs))
    for a, b, u in zip(s, xs, xs[1:]):
        seen[ord(a) - 32].append(u - b)
    print(c, repr(s), f"score {score:.0f} dy {dy:+.1f} from {xs[0]:.2f}")
for k in used:
    print(f"{chr(k + 32)!r} Futura {FUT[k] / 16:.2f} tape", np.round(sorted(seen[k]), 2))
n = len(used)
rows = [
    (li, [at[ord(k) - 32] for k in s[:j]], xs[j]) for li, (c, s, r, dy, xs) in enumerate(res) for j in range(len(s))
]
A = np.zeros((len(rows), n + len(res)))
y = np.array([q[2] for q in rows])
for i, (li, ks, _x) in enumerate(rows):
    A[i, n + li] = 1
    np.add.at(A[i], ks, 1)
mid = np.r_[[np.median(seen[k]) if seen[k] else FUT[k] / 16 for k in used], np.zeros(len(res))]
hold = np.diag(np.r_[np.full(n, 0.5), np.zeros(len(res))])
z = mid.copy()
for _i in range(20):
    w = 1 / np.maximum(1, abs(y - A @ z) / 0.5)
    z = np.linalg.solve((A * w[:, None]).T @ A + hold, A.T @ (w * y) + hold @ mid)
print("WIDTH =", {chr(k + 32): round(z[at[k]], 2) for k in used if seen[k]})
off = y - A @ z
for li, (c, s, r, dy, xs) in enumerate(res):
    d = off[[q[0] == li for q in rows]]
    print(c, repr(s), "x %.1f y %d" % (z[n + li], r + round(dy)), "off %.2f %.2f" % (np.median(abs(d)), abs(d).max()))
    print("   ", " ".join("%s%+.1f" % (k, v) for k, v in zip(s, d)))
from collections import defaultdict

P = defaultdict(list)
for c, s, r, dy, xs in res:
    for a, b, u, v in zip(s, s[1:], xs, xs[1:]):
        P[a + b].append(round(float(v - u - FUT[ord(a) - 32] / 16), 2))
import json

print({k: v for k, v in P.items() if len(v) > 1})
print("=====")
L = len(res)
A = np.zeros((len(rows), 2 * n + L))
for i, (li, ks, _x) in enumerate(rows):
    A[i, 2 * n + li] = 1
    np.add.at(A[i], ks, 1)
i = 0
for li, (c, s, r, dy, xs) in enumerate(res):
    for k in s:
        A[i, n + at[ord(k) - 32]] = 1
        i += 1
keep = np.array([k != " " for (c, s, r, dy, xs) in res for k in s])  # a space has no place of its own
hold = np.diag(np.r_[np.full(n, 0.05), np.full(n, 0.1), np.zeros(L)])
mid = np.r_[z[:n], np.zeros(n), z[n:]]
q = mid.copy()
for _i in range(40):
    w = keep / np.maximum(1, abs(y - A @ q) / 0.4)
    q = np.linalg.solve((A * w[:, None]).T @ A + hold, A.T @ (w * y) + hold @ mid)
off = (y - A @ q)[keep]
print(
    "left over: median %.2f, 90%% %.2f, most %.2f; before %.2f %.2f"
    % (
        np.median(abs(off)),
        np.percentile(abs(off), 90),
        abs(off).max(),
        np.median(abs((y - A[:, np.r_[0:n, 2 * n : 2 * n + L]] @ z)[keep])),
        np.percentile(abs((y - A[:, np.r_[0:n, 2 * n : 2 * n + L]] @ z)[keep]), 90),
    )
)
print("widths", {chr(k + 32): float(q[at[k]].round(2)) for k in used})
print("shifts", {chr(k + 32): float(q[n + at[k]].round(2)) for k in used})
print("lines", [(c, s[:12], float(q[2 * n + li].round(2)), r + float(dy)) for li, (c, s, r, dy, xs) in enumerate(res)])
pass
# whole widths; the line's start whole as well, one common offset for all
W_ = np.round(q[:n])
y2 = y - A[:, :n] @ W_
best = None
A2 = A[:, n:]
hold2 = np.diag(np.r_[np.full(n, 0.02), np.zeros(L)])
q2 = q[n:].copy()
for _i in range(60):
    w = keep / np.maximum(1, abs(y2 - A2 @ q2) / 0.3)
    q2 = np.linalg.solve((A2 * w[:, None]).T @ A2 + hold2, A2.T @ (w * y2))
o = (y2 - A2 @ q2)[keep]
print("whole widths: left over median %.2f, 90%% %.2f" % (np.median(abs(o)), np.percentile(abs(o), 90)))
st = q2[n:]
g = min(np.arange(0, 1, 0.02), key=lambda g: np.abs((st - g + 0.5) % 1 - 0.5).sum())
print("starts", (st - g).round(2), "common", g)
# with whole starts, the shifts once more
X0 = np.round(st - g)
y3 = y2 - A2[:, n:] @ X0
sh = np.array([np.median([v for v, a, k in zip(y3, A2[:, i], keep) if a and k] or [0]) for i in range(n)])
o = (y3 - A2[:, :n] @ sh)[keep]
print(
    "all whole: left over median %.2f, 90%% %.2f, most %.2f"
    % (np.median(abs(o)), np.percentile(abs(o), 90), abs(o).max())
)
print(
    dict(
        w={chr(k + 32): int(W_[at[k]]) for k in used},
        s={chr(k + 32): round(float(sh[at[k]]), 2) for k in used},
        x=[[c, s, int(X0[li]), r + float(dy)] for li, (c, s, r, dy, xs) in enumerate(res)],
    )
)
print("#####")


def cost(W):
    y2 = y - A[:, :n] @ W
    X = np.round(st0 := np.array([np.median((y2 - 0)[(A[:, 2 * n + li] == 1) & keep]) for li in range(L)]))
    best = None
    for _ in range(3):
        r_ = y2 - A[:, 2 * n :] @ X
        sh = np.array(
            [np.median(r_[(A[:, n + i] == 1) & keep]) if ((A[:, n + i] == 1) & keep).any() else 0 for i in range(n)]
        )
        X = np.round([np.median((y2 - A[:, n : 2 * n] @ sh)[(A[:, 2 * n + li] == 1) & keep]) for li in range(L)])
    r_ = (y2 - A[:, n : 2 * n] @ sh - A[:, 2 * n :] @ X)[keep]
    return np.minimum(abs(r_), 1).sum() + 0.02 * abs(sh - np.median(sh)).sum(), sh, X, r_


W = W_.copy()
c0 = cost(W)
for _ in range(4):
    for i in range(n):
        for d in (-1, 1):
            V = W.copy()
            V[i] += d
            c1 = cost(V)
            if c1[0] < c0[0] - 0.02:
                print("width", chr(used[i] + 32), W[i], "->", V[i], "%.2f %.2f" % (c0[0], c1[0]))
                W, c0 = V, c1
_c, sh, X, o = c0
print("left over mean %.2f 90%% %.2f most %.2f" % (abs(o).mean(), np.percentile(abs(o), 90), abs(o).max()))
print("starts", X)
print(
    dict(
        w={chr(k + 32): int(W[at[k]]) for k in used},
        s={chr(k + 32): round(float(sh[at[k]]), 2) for k in used},
        x=[int(v) for v in X],
    )
)
