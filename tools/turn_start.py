#!/usr/bin/env python3
"""A start for turn.py (62 to 78 s, the road after the crossing) from places read off the tape by eye: kerbs and the ends of numbered dashes. The solve drifts
here, but the road's width and the distance between dashes are known from the first road, so they give the scale. Writes build/turn/start.path, start.json"""

import json, os, numpy as np, cv2
from scipy.interpolate import PchipInterpolator
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Ro
from tape import ROOT, FOCAL
from trace import picture
from turn_start_road import FINE, NODE, line

DASH, LONG = 17.35, 9.1
HEAD = np.radians(-99.4)
# time: [right kerb], [left kerb], [dash number, far end u v, near end u v]; None: out of the picture
_ = None  # dash 3 is never seen (65.7 to 66.5 s shows none): the boards come out of the haze, 60 units away, at 64.6 s, so there is room for it
SEEN = {
    63.3: ([(170, 120), (190, 141)], [(30, 93), (70, 89)], []),
    64.2: ([(165, 113), (190, 145), (215, 178)], [(20, 106), (50, 102)], [(1, 97, 108, 68, 118)]),
    65.0: ([(170, 115), (195, 145), (220, 180)], [], [(2, _, _, 37, 111)]),
    65.8: ([(180, 113), (220, 140), (270, 178)], [], []),
    66.6: ([(150, 145), (157, 170), (165, 192)], [], [(4, 92, 144, 57, 152)]),
    67.4: (
        [(185, 148), (198, 170), (210, 192)],
        [(30, 156), (70, 149), (100, 142)],
        [(4, 110, 179, _, _), (5, 145, 149, 137, 161)],
    ),
    68.2: (
        [(220, 141), (255, 158), (295, 183)],
        [(130, 152), (115, 175), (100, 187)],
        [(5, 193, 194, _, _), (6, 178, 145, 187, 158)],
    ),
    69.0: (
        [(240, 147), (270, 157), (305, 173)],
        [(127, 160), (128, 175), (123, 193)],
        [(6, 212, 195, _, _), (7, 172, 153, 189, 164), (8, 150, 146, 162, 148)],
    ),
    69.8: (
        [(200, 144), (245, 157), (290, 173)],
        [(96, 155), (97, 170), (98, 190)],
        [(7, 189, 197, _, _), (8, 145, 158, 165, 169)],
    ),
    70.8: (
        [(185, 94), (230, 114), (290, 144)],
        [(100, 103), (85, 138), (60, 171)],
        [(8, 174, 170, _, _), (9, 148, 107, 159, 123), (10, 138, 90, 142, 97)],
    ),
    71.8: (
        [(170, 93), (210, 110), (280, 131)],
        [(80, 95), (60, 110), (20, 135)],
        [(9, 118, 197, _, _), (10, 121, 111, 120, 130), (11, 120, 92, 120, 100)],
    ),
    73.0: (
        [(170, 103), (200, 128), (260, 165)],
        [(90, 93), (50, 106), (15, 115)],
        [(11, 93, 128, _, _), (12, 124, 103, 115, 111)],
    ),
    74.2: ([(180, 95), (220, 118), (290, 157)], [(100, 90), (50, 100), (10, 109)], [(13, 128, 102, 103, 114)]),
    75.6: ([(215, 100), (260, 115), (300, 129)], [(50, 93), (10, 95)], [(14, 127, 100, 35, 123)]),
    77.0: ([(230, 110), (270, 118), (300, 124)], [(100, 113), (50, 119), (15, 125)], [(15, 136, 122, _, _)]),
}
ALONG = dict(
    zip(SEEN, (-13, 0, 14, 30, 47, 71, 90, 108, 125, 145, 164, 194, 215, 238, 260))
)  # about how far along the road the camera is, by the dashes
HIGH = dict(
    zip(SEEN, (3, 3, 3, 3, 3, 3, 3, 3, 3, 2.5, 2.5, 2, 2, 1.3, 0.9))
)  # and how high above it: from how much shorter a dash looks than it is
T = np.array(list(SEEN))
K = np.loadtxt(ROOT + "/build/sfm/worldb/worldb.path")
I = [max(0, np.searchsorted(K[:, 0], t + 0.01) - 1) for t in T]
IM = [cv2.GaussianBlur(cv2.cvtColor(picture(K[i, 0]), cv2.COLOR_BGR2GRAY), (0, 0), 0.8).astype(np.float32) for i in I]


def ridge(
    im, p, q
):  # the middle of the light line near p, across the way it runs (from q, the next reading of the same kerb)
    p, q = np.array(p, float), np.array(q, float)
    d = (q - p) / np.hypot(*(q - p))
    n = np.array([-d[1], d[0]])
    o = np.arange(-5, 5.01, 0.25)
    x = np.float32(p + n * o[:, None])
    g = cv2.remap(im, x[None, :, 0] - 0.5, x[None, :, 1] - 0.5, cv2.INTER_LINEAR)[0]
    w = np.clip(g - np.percentile(g, 65), 0, None) * np.exp(-((o / 3) ** 2))
    return p + n * (w @ o) / max(w.sum(), 1e-6)


KERB = [
    (f, side, ridge(IM[f], l[i], l[i + 1] if i + 1 < len(l) else l[i - 1]))
    for f, t in enumerate(T)
    for side, l in ((1, SEEN[t][0]), (-1, SEEN[t][1]))
    for i in range(len(l))
]


def axes(a):
    y, p, r = a
    X = np.array([np.cos(y), 0, -np.sin(y)])
    U = np.array([-np.sin(y) * np.sin(p), np.cos(p), -np.cos(y) * np.sin(p)])
    F = np.array([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)])
    return np.stack([X * np.cos(r) + U * np.sin(r), U * np.cos(r) - X * np.sin(r), F])


n = len(NODE)
road = line
at = lambda A, s: np.stack([np.interp(s, FINE, A[:, i]) for i in range(3)], -1)
yaw = np.unwrap(np.radians(K[:, 4]))
H0 = np.interp(NODE, [0] + [v for v in list(ALONG.values())[3:]], [HEAD] + [yaw[i] for i in I[3:]])
H0[NODE <= 15] = HEAD
P0, R0, _h = road(H0, 0 * NODE)
C0 = np.array(
    [K[i, 1:4] if t < 64 else at(P0, s) + at(R0, s) * 3 + [0, HIGH[t], 0] for i, t, s in zip(I, T, ALONG.values())]
)
A0 = np.array(
    [
        [yaw[i] if t < 65 else np.interp(s, FINE, _h), 0 if t > 65 else np.radians(K[i, 5]), np.radians(K[i, 6])]
        for i, t, s in zip(I, T, ALONG.values())
    ]
)
JS = np.array([[4, 1.5, 8, 0.25, 0.25, 0.2]] * len(T))
JS[0] = [0.6, 0.4, 0.6, 0.03, 0.03, 0.03]
JS[1] = [2, 1, 2, 0.08, 0.08, 0.08]
AK = np.stack(
    [yaw[I], np.radians(K[I, 5]), np.radians(K[I, 6])], 1
)  # how the solve turns from one picture to the next is good


def unpack(x):
    return x[:n], x[n : 2 * n], x[2 * n], x[2 * n + 1], x[2 * n + 2 :].reshape(-1, 6)


def resid(x, tell=False):
    turn, slope, a0, W, J = unpack(x)
    P, R, h = road(turn, slope)
    out, tag = [], []
    for f, t in enumerate(T):
        A = axes(A0[f] + J[f, 3:])
        c = C0[f] + J[f, :3]

        def see(p):
            v = (p - c) @ A.T
            w = np.maximum(v[..., 2], 0.5)
            return np.stack([160 + FOCAL * v[..., 0] / w, 100 - FOCAL * v[..., 1] / w], -1)

        dist = (P - c) @ A[2]
        ok = (dist > 2) & (dist < 75) & (FINE > -2)
        for g, side, uv in KERB:
            if g != f:
                continue
            Q = see(P[ok] + R[ok] * side * (W / 2 - 0.22))
            if len(Q) < 2:
                out.append(99.0)
                tag.append((t, "kerb"))
                continue
            a, b = Q[:-1], Q[1:]
            e = b - a
            k = np.clip(((uv - a) * e).sum(1) / np.maximum((e * e).sum(1), 1e-9), 0, 1)
            w = uv - a - e * k[:, None]
            j = (w**2).sum(1).argmin()
            r = np.array([-e[j, 1], e[j, 0]]) / max(np.hypot(*e[j]), 1e-6) @ w[j]
            out.append(np.copysign(np.hypot(*w[j]), r))
            tag.append((t, "kerb " + "LR"[side > 0]))
        for k, u, v, u1, v1 in SEEN[t][2]:
            far = a0 + DASH * k
            if u is not None:
                out += list(see(at(P, far)) - (u, v))
                tag += [(t, f"dash {k} far")] * 2
            if u1 is not None:
                out += list(see(at(P, far - LONG)) - (u1, v1))
                tag += [(t, f"dash {k} near")] * 2
    if tell:
        return np.array(out), tag
    return np.r_[
        out,
        (turn[1:] - turn[:-1] - np.diff(H0)) / 0.25,
        np.diff(turn, 2) / 0.12,
        (turn[:3] - HEAD) / 0.02,
        slope / 0.12,
        np.diff(slope) / 0.07,
        (slope[:2]) / 0.02,
        (a0 - 6) / 5,
        (W - 18.0) / 0.3,
        (J / JS).ravel() * 0.7,
        (np.diff((C0 + J[:, :3])[1:] - 0, 2, axis=0) / [6, 1.5, 6]).ravel() * 0.7,
        (np.diff(A0 + J[:, 3:] - AK, axis=0) / 0.12).ravel() * 0.7,
    ]


if __name__ == "__main__":
    x = np.r_[H0, 0 * NODE, 12, 18.0, np.zeros(6 * len(T))]
    for loss in (20, 6, 2, 1):
        x = least_squares(resid, x, loss="soft_l1", f_scale=loss, x_scale="jac", max_nfev=40).x
        print(f"loss {loss}: middle miss {np.median(np.abs(resid(x, True)[0])):.2f}", flush=True)
    turn, slope, a0, W, J = unpack(x)
    r, tag = resid(x, True)
    C = C0 + J[:, :3]
    A = A0 + J[:, 3:]
    print(
        f"middle miss {np.median(abs(r)):.2f} px, worst {abs(r).max():.1f}; first dash ends at {a0:.2f}, width {W:.2f}"
    )
    print("more than 3 px off:", [(*t, round(v, 1)) for t, v in zip(tag, r) if abs(v) > 3])
    print("turn ", np.degrees(turn).round(0))
    print("slope", np.degrees(slope).round(1))
    print("speed", (np.linalg.norm(np.diff(C, axis=0), axis=1) / np.diff(T)).round(1))
    print("camera\n", np.c_[T, C, np.degrees(A)].round(1))
    os.makedirs(ROOT + "/build/turn", exist_ok=True)
    # every picture between: the solve's own small movements, bent so that they pass through these
    k = K[(K[:, 0] >= T[0] - 0.01)]
    way = np.r_[0, np.cumsum(np.linalg.norm(np.diff(k[:, 1:4], axis=0), axis=1))]
    i = np.array([np.abs(k[:, 0] - K[j, 0]).argmin() for j in I])
    own = np.interp(k[:, 0], T, np.arange(len(T)))
    m = np.clip(own.astype(int), 0, len(T) - 2)
    u = np.clip((way - way[i[m]]) / (way[i[m + 1]] - way[i[m]]), 0, 1.6)
    pos = PchipInterpolator(np.arange(len(T)), C, extrapolate=True)(m + u)
    a = np.stack([np.unwrap(np.radians(k[:, q])) for q in (4, 5, 6)], 1)
    d = A - a[i]
    a = a + np.stack([np.interp(k[:, 0], T, np.unwrap(d[:, q])) for q in range(3)], 1)
    np.savetxt(ROOT + "/build/turn/start.path", np.c_[k[:, 0], pos, np.degrees(a)], fmt="%.4f")
    json.dump(
        dict(node=NODE.tolist(), turn=turn.tolist(), slope=slope.tolist(), a0=a0, width=W),
        open(ROOT + "/build/turn/start.json", "w"),
    )
