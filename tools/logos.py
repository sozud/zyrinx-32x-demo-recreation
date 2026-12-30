#!/usr/bin/env python3
"""The opening: SEGA and 32X, flat shapes that the camera flies past.
usage: logos.py [--tilt] [--keep] [--write]   --tilt looks for the planes' tilts again (long), --keep takes the last solution; writes scenes/opening.txt and .path
The corners were traced from the biggest whole picture of each and put on a plane, whose tilt is the one that suits all pictures. In every other new picture the camera is moved until the drawn shape lies on the
tape; it goes straight from one to the next, so the others are a fair check (opening.fitted). Then the corners are moved to where the close pictures show the edges, and the camera is solved again.
Both stand in one world (32X shows under SEGA from 13.7 s on): 32X is scaled so that the haze dims both alike, and placed so that the camera goes on without a jump at 14.14 s.
The original leaves out whole triangles that reach behind the camera ("drop"), so the last pictures of each are not fitted: the camera goes straight on."""

import csv, sys, numpy as np, cv2
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation as Ro
from tape import ROOT, FOCAL, edge, snap, video

# corners in fifths of a pixel. fill: outlines; line: dark lines cut into them, with a width in the same measure
SEGA = dict(
    tilt=(0.39, -0.88),
    time=13.36,
    first=8.4,
    last=14.05,
    fill=[
        [
            (445, 453),
            (310, 468),
            (240, 495),
            (175, 565),
            (158, 600),
            (170, 640),
            (195, 655),
            (245, 662),
            (215, 675),
            (98, 680),
            (25, 795),
            (195, 788),
            (270, 755),
            (340, 690),
            (375, 625),
            (380, 585),
            (345, 565),
            (275, 553),
            (300, 540),
            (410, 533),
        ],
        [
            (708, 408),
            (540, 435),
            (470, 480),
            (425, 540),
            (370, 675),
            (390, 740),
            (445, 765),
            (652, 750),
            (675, 624),
            (638, 628),
            (650, 505),
            (692, 497),
        ],
        [
            (1030, 358),
            (850, 385),
            (760, 440),
            (715, 510),
            (697, 600),
            (705, 680),
            (735, 715),
            (795, 740),
            (910, 740),
            (1100, 722),
            (1090, 660),
        ],
        [
            (1090, 660),
            (1165, 420),
            (1195, 350),
            (1230, 333),
            (1300, 338),
            (1370, 370),
            (1728, 686),
            (1360, 703),
            (1330, 632),
            (1310, 585),
            (1300, 710),
            (1100, 722),
        ],
    ],
    line=[
        [
            (70, 737),
            (170, 730),
            (230, 715),
            (285, 680),
            (312, 632),
            (290, 605),
            (235, 600),
            (215, 585),
            (235, 545),
            (290, 505),
            (430, 488),
        ],
        [(700, 450), (590, 462), (540, 472), (500, 500), (478, 535), (430, 668), (455, 700), (540, 703), (665, 687)],
        [(540, 520), (692, 498)],
        [(465, 580), (640, 567)],
        [(500, 633), (672, 623)],
        [
            (1030, 400),
            (900, 410),
            (830, 428),
            (780, 470),
            (770, 520),
            (757, 630),
            (790, 668),
            (900, 668),
            (1010, 660),
            (985, 515),
            (835, 533),
        ],
        [(1045, 450), (835, 485), (830, 595), (865, 600)],
        [(1187, 713), (1240, 370), (1270, 362), (1545, 620), (1330, 630)],
        [(1310, 495), (1295, 553), (1375, 550), (1310, 495)],
    ],
    width=11,
)
X32 = dict(
    tilt=(0.14, 0.17),
    time=20.0,
    first=14.19,
    last=20.81,
    fill=[
        [
            (115, 492),
            (215, 460),
            (310, 453),
            (400, 468),
            (470, 510),
            (497, 555),
            (485, 595),
            (425, 625),
            (490, 660),
            (525, 715),
            (500, 760),
            (430, 797),
            (290, 797),
            (205, 770),
            (140, 748),
            (192, 688),
            (215, 718),
            (290, 745),
            (350, 750),
            (410, 728),
            (422, 695),
            (390, 658),
            (330, 643),
            (272, 660),
            (262, 572),
            (300, 595),
            (350, 595),
            (390, 570),
            (397, 545),
            (370, 515),
            (310, 503),
            (240, 515),
            (210, 553),
        ],
        [
            (532, 537),
            (640, 487),
            (740, 472),
            (850, 490),
            (925, 530),
            (945, 580),
            (880, 660),
            (800, 700),
            (650, 768),
            (915, 785),
            (945, 768),
            (940, 855),
            (700, 828),
            (535, 825),
            (575, 745),
            (795, 640),
            (830, 580),
            (800, 545),
            (740, 533),
            (660, 555),
            (620, 595),
        ],
        [
            (1000, 493),
            (1195, 500),
            (1195, 515),
            (1170, 520),
            (1250, 620),
            (1375, 520),
            (1330, 508),
            (1520, 515),
            (1500, 530),
            (1300, 690),
            (1435, 860),
            (1465, 885),
            (1285, 870),
            (1310, 855),
            (1222, 748),
            (1115, 840),
            (1140, 853),
            (970, 840),
            (1010, 830),
            (1175, 685),
            (1045, 512),
        ],
    ],
    line=[],
    width=0,
)


def strips(line, w):  # a dark line as quads, mitred at its corners
    p = np.array(line, float)
    shut = (p[0] == p[-1]).all()
    d = np.diff(p, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    n = np.stack([-d[:, 1], d[:, 0]], 1)
    a = np.vstack([n[-1:] if shut else n[:1], n])
    b = np.vstack([n, n[:1] if shut else n[-1:]])
    m = a + b
    m *= (2 / np.maximum((m * m).sum(1), 0.8))[:, None]
    l, r = p + m * w / 2, p - m * w / 2
    return [np.array([l[i], l[i + 1], r[i + 1], r[i]]) for i in range(len(p) - 1)]


LIFT = edge()[..., 0]
LIFT[:2] = 1


def _job(a):
    return job(a)


def solve(L, tilt=None):
    new = [
        float(r["time"])
        for r in csv.DictReader(open(ROOT + "/video/unique_frames.tsv"), delimiter="\t")
        if r["kind"] != "repeat"
    ]
    T = np.array([t for t in new if L["first"] <= t <= L["last"]])
    T = T[np.abs(T - L["time"]).argmin() % 2 :: 2]
    V = video(T[0], T[-1])
    mask = np.zeros((200, 320), np.uint8)
    for p in L["fill"]:
        cv2.fillPoly(mask, [np.int32(np.array(p) / 5)], 1)
    ref = np.abs(T - L["time"]).argmin()
    LIFT3 = LIFT[..., None]
    hue = np.median((video(L["time"], L["time"])[0] / LIFT3)[cv2.erode(mask, np.ones((5, 5))) > 0], 0)
    w = hue / (hue @ hue)
    black = np.array([9.0, 0, 3])
    PIC = [
        cv2.GaussianBlur(
            ((V[min(len(V) - 1, int(round((t - T[0]) * 25)))] - black) @ w / LIFT).astype(np.float32), (0, 0), 0.7
        )
        for t in T
    ]
    polys = [(1, np.array(p) / 5.0) for p in L["fill"]] + [
        (0, q / 5.0) for l in L["line"] for q in strips(l, L["width"])
    ]
    at = np.cumsum([0] + [len(p) for _, p in polys])
    pix = np.concatenate([p for _, p in polys])
    rays = np.c_[(pix[:, 0] - 160) / FOCAL, (100 - pix[:, 1]) / FOCAL, np.ones(len(pix))]

    def plane(tilt):
        n = np.array([tilt[0], tilt[1], 1.0])
        return rays * (30 / (rays @ n))[:, None]  # in the camera of the traced picture

    def draw(
        X, pose, blur=1.0
    ):  # pose: the logo turned about its own middle, then put at a place in front of the camera
        m = X.mean(0)
        c = (X - m) @ Ro.from_rotvec(pose[:3]).as_matrix().T + pose[3:]
        im = np.zeros((400, 640), np.uint8)
        if (c[:, 2] < 1).all():
            return None
        for (on, _), a, b in zip(polys, at, at[1:]):
            q = c[a:b]
            if (q[:, 2] < 1).any():  # cut at the camera
                o = []
                for u, v in zip(np.roll(q, 1, 0), q):
                    if (u[2] < 1) != (v[2] < 1):
                        o.append(u + (v - u) * (1 - u[2]) / (v[2] - u[2]))
                    if v[2] >= 1:
                        o.append(v)
                if len(o) < 3:
                    continue
                q = np.array(o)
            p = np.stack([160 + FOCAL * q[:, 0] / q[:, 2], 100 - FOCAL * q[:, 1] / q[:, 2]], 1)
            cv2.fillPoly(im, [np.int32(np.clip(p * 2 - 0.5, -20000, 20000) * 16)], 255 * on, cv2.LINE_AA, 4)
        return cv2.GaussianBlur(
            cv2.resize(im, (320, 200), interpolation=cv2.INTER_AREA).astype(np.float32) / 255, (0, 0), blur
        )

    SOFT = {b: [cv2.GaussianBlur(p, (0, 0), (b * b - 1) ** 0.5) if b > 1 else p for p in PIC] for b in (4.0, 2.0, 1.0)}

    def middle(f):  # where the bright part is and how big; None if it touches the border or is too faint
        top = np.percentile(f, 99.7)
        m = (f > 0.5 * top).astype(float) if top > 0.1 else None
        if m is None or m[:, :3].any() or m[:, -3:].any() or m[-3:].any() or m.sum() < 60:
            return None
        y, x = np.nonzero(m)
        return x.mean(), y.mean(), np.hypot(x.std(), y.std())

    def fit(
        X, i, guess, hold, blurs=(4.0, 2.0, 1.0), rounds=7
    ):  # Gauss-Newton on the picture itself; the brightness (the haze) is free
        pose = guess.copy()
        sd = np.array([0.03, 0.03, 0.03, 0.01 * guess[5], 0.01 * guess[5], 0.04 * guess[5]])
        best = None
        for blur in blurs:
            best = None
            for r in range(rounds):
                f = draw(X, pose, blur)
                step = np.array([0.004, 0.004, 0.004, 0.003 * pose[5], 0.003 * pose[5], 0.006 * pose[5]])
                if f is None:
                    break
                g = np.clip((f * SOFT[blur][i]).sum() / max((f * f).sum(), 1e-6), 0.01, 1.2)
                e = SOFT[blur][i] - g * f
                c = (e**2).sum()
                if best is None or c < best[0]:
                    best = (c, pose.copy(), g)
                J = []
                for k in range(6):
                    q = pose.copy()
                    q[k] += step[k]
                    h = draw(X, q, blur)
                    J.append((g * (h - f) / step[k]).ravel() if h is not None else 0 * f.ravel())
                J = np.array(J)
                s = hold * 0.02 / sd**2
                H = J @ J.T
                d = np.linalg.solve(H + np.diag(s + np.diag(H) * 0.003 + 1e-9), J @ e.ravel() + s * (guess - pose))
                d = np.clip(d, -4 * sd, 4 * sd)
                pose = pose + d
                if (np.abs(d) < step * 0.05).all():
                    break
            if best is None:
                return None
            pose = best[1].copy()
        return best

    def place(X, i, turn):  # the pose with this turn whose drawing has the picture's middle and size
        want = middle(PIC[i])
        if want is None:
            return None
        q = np.r_[turn, 0, 0, 40.0]
        for _ in range(4):
            f = draw(X, q)
            got = middle(f) if f is not None else None
            if got is None:
                q[5] *= 1.5
                continue
            q[5] *= got[2] / want[2]
            q[3] += (want[0] - got[0]) * q[5] / FOCAL
            q[4] -= (want[1] - got[1]) * q[5] / FOCAL
        return q

    def run(tilt, frames, blurs, tell=False):
        X = plane(tilt)
        P = {ref: fit(X, ref, np.r_[0, 0, 0, X.mean(0)], 0.01, (1.0,))}
        for way in ([i for i in frames if i > ref], [i for i in frames if i < ref][::-1]):
            last = [ref]
            for i in way:
                b = P[last[-1]][1]
                g = b.copy()
                if len(last) > 1:
                    a = P[last[-2]][1]
                    k = (T[i] - T[last[-1]]) / (T[last[-1]] - T[last[-2]])
                    z = 1 / np.clip(1 / b[5] + (1 / b[5] - 1 / a[5]) * k, 0.3 / b[5], 3 / b[5])
                    g[3:5] = (b[3:5] / b[5] + (b[3:5] / b[5] - a[3:5] / a[5]) * k) * z
                    g[5] = z
                P[i] = fit(X, i, g, 1, blurs) or (1e9, g, 0)
                if P[i][0] > 0.08 * (PIC[i] ** 2).sum() + 5 and (q := place(X, i, b[:3])) is not None:
                    P[i] = min(
                        P[i], fit(X, i, q, 1, blurs) or P[i], key=lambda r: r[0]
                    )  # lost: start from where the bright part is
                last.append(i)
        return sum(P[i][0] for i in P), P

    best = tilt
    if tilt is None:
        near = [
            i for i in (ref - 16, ref - 8, ref - 4, *range(ref - 2, min(ref + 8, len(T)))) if i >= 0
        ]  # close by, where a tilt shows most

        def search(start):
            cv2.setNumThreads(1)
            a = np.array(start, float)
            r = minimize(
                lambda t: run(t, near, (2.0, 1.0))[0],
                a,
                method="Nelder-Mead",
                options=dict(initial_simplex=[a, a + [0.2, 0], a + [0, 0.2]], maxfev=30, xatol=0.01, fatol=5),
            )
            return r.fun, r.x

        from multiprocessing import get_context

        global job
        job = search  # several starts, or it stops in the nearest dip
        with get_context("fork").Pool(4) as pool:
            found = sorted(
                pool.map(
                    _job, [(0, 0), (0, -0.8), (0, 0.8), (0.5, -0.4), (-0.5, -0.4), (0.5, 0.4), (-0.5, 0.4)], chunksize=1
                ),
                key=lambda f: f[0],
            )
        best = found[0][1]
        print(
            "tilts",
            [(round(f), x.round(2).tolist()) for f, x in found],
            "bright",
            round(sum((PIC[i] ** 2).sum() for i in near)),
            flush=True,
        )
    total, P = run(best, list(range(len(T))), (4.0, 2.0, 1.0))
    return T, plane(best), polys, at, [P[i] for i in range(len(T))], hue[::-1], PIC, best


def reshape(L, got):  # moves the traced corners to where the close pictures show the edges
    T, X, polys, at, P, hue, PIC, tilt = got
    n = np.array([tilt[0], tilt[1], 1.0])
    mid = X.mean(0)
    key = {}
    own = lambda q: key.setdefault(tuple(q), len(key))
    rows = []
    F = [([own(q) for q in p], True) for p in L["fill"]] + [([own(q) for q in l], False) for l in L["line"]]
    pts = np.array(list(key), float)

    def to(p, pose):
        q = np.c_[(p[:, 0] / 5 - 160) / FOCAL, (100 - p[:, 1] / 5) / FOCAL, np.ones(len(p))]
        c = (q * (30 / (q @ n))[:, None] - mid) @ Ro.from_rotvec(pose[:3]).as_matrix().T + pose[3:]
        return np.stack([160 + FOCAL * c[:, 0] / c[:, 2], 100 - FOCAL * c[:, 1] / c[:, 2]], 1), c[:, 2]

    for i, (_, pose, g) in enumerate(P):
        if pose[5] > 45 or g < 0.5:
            continue
        for ids, shut in F:
            sgn = (
                np.sign(
                    sum(
                        pts[ids[k - 1]][0] * pts[ids[k]][1] - pts[ids[k]][0] * pts[ids[k - 1]][1]
                        for k in range(len(ids))
                    )
                )
                if shut
                else 1
            )
            for a, b in zip(ids, ids[1:] + ids[:1] if shut else ids[1:]):
                w = np.linspace(0.08, 0.92, max(3, int(np.hypot(*(pts[b] - pts[a])) / 12)))[:, None]
                q = pts[a] * (1 - w) + pts[b] * w
                uv, z = to(q, pose)
                if (z < 1.5).any():
                    continue
                jx, jy = (to(q + [1, 0], pose)[0] - uv), (to(q + [0, 1], pose)[0] - uv)
                e = to(pts[[a, b]], pose)[0]
                e = e[1] - e[0]
                nn = np.array([-e[1], e[0]]) / max(np.hypot(*e), 1e-6) * sgn  # points inwards
                if not shut and np.hypot(*(L["width"] * np.array([np.hypot(*jx[0]), np.hypot(*jy[0])]) / 1.4)) < 2:
                    continue
                d = np.arange(-4, 4.01, 0.25)
                m = uv[:, None] + nn * d[:, None]
                ok = (m > 6).all((1, 2)) & (m[..., 0] < 313).all(1) & (m[..., 1] < 193).all(1)
                if not ok.any():
                    continue
                f = cv2.remap(PIC[i], m[..., 0].astype(np.float32), m[..., 1].astype(np.float32), cv2.INTER_LINEAR) / g
                for k in np.nonzero(ok)[0]:
                    if shut:
                        c = [
                            d[u] + 0.25 * (0.5 - f[k, u]) / (f[k, u + 1] - f[k, u])
                            for u in range(6, len(d) - 7)
                            if f[k, u] < 0.5 <= f[k, u + 1] and f[k, u - 6] < 0.3 and f[k, u + 6] > 0.7
                        ]
                    else:
                        h = np.clip(0.75 - f[k], 0, None) * (abs(d) < 3)
                        c = [(h * d).sum() / h.sum()] if h.sum() > 0.6 and f[k, 0] > 0.6 and f[k, -1] > 0.6 else []
                    if c:
                        rows.append((a, b, float(w[k, 0]), nn @ jx[k], nn @ jy[k], min(c, key=abs)))
    A = np.zeros((len(rows), 2 * len(pts)))
    y = np.array([q[5] for q in rows])
    r = np.arange(len(rows))
    a, b = np.array([q[:2] for q in rows]).T
    w, u, v = np.array([q[2:5] for q in rows]).T
    A[r, 2 * a] += (1 - w) * u
    A[r, 2 * a + 1] += (1 - w) * v
    A[r, 2 * b] += w * u
    A[r, 2 * b + 1] += w * v
    x = np.zeros(A.shape[1])
    for _ in range(8):
        k = 1 / np.maximum(1, abs(y - A @ x) / 0.5)
        x = np.linalg.solve((A * k[:, None]).T @ A + np.eye(len(x)) * 0.05, A.T @ (k * y))
    print(
        "corners: %d edge places, off by %.2f px in the middle, now %.2f; moved at most %.1f px"
        % (len(y), np.median(abs(y)), np.median(abs(y - A @ x)), abs(x).max() / 5),
        flush=True,
    )
    new = pts + x.reshape(-1, 2)
    return {
        **L,
        "fill": [[tuple(new[k]) for k in ids] for ids, shut in F if shut],
        "line": [[tuple(new[k]) for k in ids] for ids, shut in F if not shut],
    }


def triangles(
    p, inner
):  # short triangles: the outline cut until all its pieces are sides of a Delaunay net, with the dark lines' corners inside
    from scipy.spatial import Delaunay

    p = [np.array(q, float) for q in p]
    path = cv2.pointPolygonTest
    shape = np.array(p, np.float32)
    inner = [q for q in inner if path(shape, (float(q[0]), float(q[1])), True) > 1]
    ring = p
    for _ in range(8):
        pts = np.array(ring + inner)
        net = Delaunay(pts).simplices
        sides = {frozenset((t[a], t[b])) for t in net for a, b in ((0, 1), (1, 2), (2, 0))}
        more = []
        for i in range(len(ring)):
            more.append(ring[i])
            frozenset((i, (i + 1) % len(ring))) in sides or more.append((ring[i] + ring[(i + 1) % len(ring)]) / 2)
        if len(more) == len(ring):
            break
        ring = more
    big = lambda t: (
        abs(
            (pts[t[1]] - pts[t[0]])[0] * (pts[t[2]] - pts[t[0]])[1]
            - (pts[t[1]] - pts[t[0]])[1] * (pts[t[2]] - pts[t[0]])[0]
        )
        > 0.5
    )
    return [pts[t] for t in net if big(t) and path(shape, tuple(float(c) for c in pts[t].mean(0)), False) > 0]


def _both(k):
    L = (SEGA, X32)[k]
    tilt = None if "--tilt" in sys.argv else L["tilt"]
    got = solve(L, tilt)
    for _ in range(2):
        L = reshape(L, got)
        got = solve(L, got[-1])
    return L, got


if __name__ == "__main__":
    import pickle

    KEEP = ROOT + "/build/logos.pkl"
    if "--keep" in sys.argv:
        got = pickle.load(open(KEEP, "rb"))
    elif "--tilt" in sys.argv:
        got = [_both(0), _both(1)]
    else:
        from multiprocessing import get_context

        with get_context("fork").Pool(2) as pool:
            got = pool.map(_both, [0, 1])
    pickle.dump(got, open(KEEP, "wb"))
    shape = [g[0] for g in got]
    got = [g[1][:6] for g in got]
    seen = []
    cams = []  # each logo's own: distance and brightness, camera
    for T, X, polys, at, P, hue in got:
        seen.append(np.array([(p[1][5], p[2]) for p in P]))
        cams.append(
            [
                (Ro.from_rotvec(p[1][:3]).as_matrix(), X.mean(0) - Ro.from_rotvec(p[1][:3]).as_matrix().T @ p[1][3:])
                for p in P
            ]
        )

    def on(cam, T, i, t):  # where a camera is at t, going on straight through the pictures i
        i = range(len(T))[i]
        v = np.array([np.r_[Ro.from_matrix(cam[j][0] @ cam[i[0]][0].T).as_rotvec(), cam[j][1]] for j in i])
        f = [np.polyval(np.polyfit(T[list(i)] - t, v[:, q], 1), 0) for q in range(6)]
        return Ro.from_rotvec(f[:3]).as_matrix() @ cam[i[0]][0], np.array(f[3:])

    full = [np.median(h[(h[:, 0] > 25) & (h[:, 0] < 60), 1]) for h in seen]
    from scipy.optimize import least_squares  # one haze for both, and how much larger 32X is

    miss = lambda q: np.concatenate(
        [
            np.clip((q[1] - h[:, 0] * z) / (q[1] - q[0]), 0, 1) - np.clip(h[:, 1] / f, 0, 1)
            for h, f, z in zip(seen, full, (1, q[2]))
        ]
    )
    fits = [
        least_squares(miss, (a, b, z), loss="soft_l1", f_scale=0.05)
        for a, b in ((100, 200), (120, 230), (80, 240))
        for z in (0.9, 1.1, 1.3)
    ]
    best = min(fits, key=lambda q: q.cost)
    near, away, size = best.x
    print(
        "haze from %.0f to %.0f, 32X %.2f times larger; brightness off by %.3f in the middle"
        % (near, away, size, np.median(abs(miss(best.x))))
    )
    (Ra, Ca), (Rb, Cb) = on(cams[0], got[0][0], slice(-3, None), 14.14), on(cams[1], got[1][0], slice(0, 4), 14.14)
    A = Ra.T @ Rb  # 32X's world into SEGA's
    put = [lambda v: v, lambda v: Ca + (v - Cb) * size @ A.T]
    out, mats, path = [], [], []
    for k, (name, mat) in enumerate((("SEGA", "blue"), ("32X", "orange"))):
        T, X, polys, at, P, hue = got[k]
        X = put[k](X)
        mats.append(f"mat {mat} %d %d %d" % tuple(snap(hue)))
        out.append(f"# part {name}")
        L = shape[k]
        one = got[k][1]
        nv = np.cross(one[1] - one[0], one[2] - one[0])
        nv /= nv[2]
        ray = lambda q: np.c_[(q[:, 0] / 5 - 160) / FOCAL, (100 - q[:, 1] / 5) / FOCAL, np.ones(len(q))]
        lift = lambda q: put[k](ray(q) * ((nv @ one[0]) / (ray(q) @ nv))[:, None])
        inner = [np.array(q, float) for l in L["line"] for q in l]
        faces = [(mat, t) for p in L["fill"] for t in triangles(p, inner)] + [
            ("cut", q) for l in L["line"] for q in strips(l, L["width"])
        ]
        out += [f"poly {m} 0 " + " ".join("%.4f %.4f %.4f" % tuple(v) for v in lift(np.array(q))) for m, q in faces]
        more = [T[-1] + 0.04 * j for j in ((1, 2) if k == 0 else (1, 2, 3))]
        for t, (R, C) in list(zip(T, cams[k])) + [(t, on(cams[k], T, slice(-3, None), t)) for t in more]:
            R = R @ A.T if k else R
            C = put[k](C)
            F, Xa = R[2], R[0]
            ya = np.arctan2(F[0], F[2])
            pi = np.arcsin(F[1])
            fl = np.array([np.cos(ya), 0, -np.sin(ya)])
            up = np.array([-np.sin(ya) * np.sin(pi), np.cos(pi), -np.cos(ya) * np.sin(pi)])
            path.append([t, *C, *np.degrees([ya, pi, np.arctan2(Xa @ up, Xa @ fl)])])
        for t, p in list(zip(T, P))[::6]:
            print("%s %.2f  %.1f away, brightness %.2f, miss %.1f" % (name, t, p[1][5], p[2], p[0]))
    if "--write" in sys.argv:
        first = next(q for q in path if q[0] == got[1][0][0])
        path.append([14.2, *first[1:]])
        path.sort(key=lambda q: q[0])  # SEGA is gone at 14.2 and the picture stands still for a moment
        k = out.index("# part 32X")
        out = out[k:] + out[:k]  # SEGA stands before 32X
        path = np.array(path)
        path[:, 4:] = np.degrees(np.unwrap(np.radians(path[:, 4:]), axis=0))
        sky = "%d %d %d" % tuple(snap([3, 0, 9]))
        open(ROOT + "/scenes/opening.txt", "w").write(
            "\n".join(
                [
                    "# SEGA and 32X, flat, and the camera flies past. Made by tools/logos.py from the tape: change them there",
                    "kind world",
                    "time 6 21",
                    "sky " + sky,
                    "fog %.1f %.1f" % (near, away),
                    "unlit 1",
                    "drop 1",
                    "mat cut " + sky,
                ]
                + mats
                + out
                + ["flat", "path opening.path"]
            )
            + "\n"
        )
        np.savetxt(ROOT + "/scenes/opening.path", path, fmt="%.4f")
        np.savetxt(ROOT + "/scenes/opening.fitted", np.concatenate([g[0] for g in got]), fmt="%.2f")
