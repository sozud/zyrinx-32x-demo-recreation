#!/usr/bin/env python3
"""The island's first two seconds, 83.2 to 85.2 s: a road between hills that ends in the dunes.
usage: island_road.py [PREVIEW.png]   writes build/island/road.txt (faces) and road.path; they are in scenes/island.txt, SHIFT away from the island
The camera is solved from the road alone: its corners, dashes and edges, read off the tape by eye (units: half a point, 640 x 400). The road lies flat; the camera's height above it at 83.24 s is 1.
Then the hills: the sky seen past them limits how high the ground can be. The corners' colours are solved so that the drawn pictures come nearest the tape's."""

import os, sys
import cv2, numpy as np
import tape
from scipy.optimize import least_squares

T = [83.24, 83.48, 83.72, 83.96, 84.20, 84.40, 84.60, 84.80, 85.00, 85.20]
# corners: name: {time: (column, row)}
SPOT = {
    "dash1 far": {0: (360, 254), 1: (365, 262), 2: (380, 284), 3: (428, 360)},
    "dash1 near": {0: (337, 314), 1: (345, 362)},
    "dash2 far": {3: (380, 253), 4: (397, 300), 5: (410, 355)},
    "dash2 near": {3: (386, 275), 4: (423, 348)},
    "dash3 far": {5: (378, 305), 6: (380, 337), 7: (388, 372)},
    "dash3 near": {5: (392, 320), 6: (400, 365)},
    "end left": {3: (305, 242), 4: (305, 272), 5: (300, 303), 6: (290, 330), 7: (280, 355), 8: (265, 380)},
    "end right": {5: (490, 300), 6: (485, 320), 7: (480, 340), 8: (490, 360), 9: (495, 368)},
    "verge end": {5: (215, 300), 6: (200, 332), 7: (172, 362), 8: (142, 390)},
}
# points on the road's edges
LEFT = {
    0: [(240, 237), (0, 277)],
    1: [(260, 237), (0, 287)],
    2: [(270, 238), (0, 301)],
    3: [(300, 243), (0, 322)],
    4: [(300, 272), (0, 390)],
    5: [(290, 310), (145, 400)],
    6: [(280, 338), (205, 400)],
    7: [(275, 361), (240, 400)],
}
RIGHT = {
    0: [(490, 240), (640, 272)],
    1: [(490, 240), (640, 276)],
    2: [(490, 245), (640, 275)],
    3: [(485, 248), (640, 283)],
    4: [(525, 285), (640, 312)],
    5: [(500, 303), (640, 342)],
    6: [(495, 323), (640, 372)],
    7: [(490, 345), (610, 400)],
    8: [(500, 365), (555, 397)],
}
N = len(T)
names = list(SPOT)
F = 316.8  # the island's lens, for 640 half points


def turn(yaw, pitch, roll):
    cy, sy, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
    f = np.array([sy * cp, sp, cy * cp])
    r = np.array([cy, 0, -sy])
    u = np.cross(f, r)
    return np.array([r * cr + u * sr, u * cr - r * sr, f])


def unpack(q):
    return q[: 6 * N].reshape(N, 6), q[6 * N : 6 * N + len(names) * 2].reshape(-1, 2), q[-3:]


def see(c, p):
    v = turn(*c[3:]) @ (np.asarray(p) - c[:3])
    return np.array([320 + F * v[0] / max(v[2], 0.05), 200 - F * v[1] / max(v[2], 0.05)])


def off(q, soft=True):
    c, s, (wl, wr, _) = unpack(q)
    o = []
    for i, n in enumerate(names):
        for k, at in SPOT[n].items():
            o += list(see(c[k], (s[i, 0], 0, s[i, 1])) - at)
    for lines, x in ((LEFT, -wl), (RIGHT, wr)):  # how far the seen points are from the drawn edge
        for k, pts in lines.items():
            a, b = see(c[k], (x, 0, c[k, 2] + 3.0)), see(c[k], (x, 0, c[k, 2] + 14.0))
            d = b - a
            m = np.array([-d[1], d[0]]) / np.hypot(*d)
            o += [m @ (np.array(p) - a) for p in pts]
    if soft:
        o += list((s[names.index("end left")] - [-wl, s[names.index("end left"), 1]]) * 60)
        o += list((s[names.index("end right"), :1] - wr) * 60)
        o += [(s[2 * j, 0]) * 40 for j in range(3)] + [
            (s[2 * j + 1, 0]) * 40 for j in range(3)
        ]  # dashes on the middle line x = 0
        o += [(c[0, 1] - 1) * 500]
        w = np.array([40, 60, 40, 150, 150, 150.0])
        d2 = np.diff(c, 2, axis=0)
        dt = np.diff(T)
        o += list((d2 * w * 0.5).ravel())
    return np.array(o)


def start():
    c = np.zeros((N, 6))
    c[:, 1] = 1
    c[:, 2] = np.linspace(0, 16, N)
    c[:, 4] = np.linspace(-0.03, 0.25, N)
    s = np.array([[0, z] for z in (8, 4, 14, 10, 24, 18)] + [[-4, 30], [4, 30], [-7, 30]], float)
    return np.r_[c.ravel(), s.ravel(), 4, 4, 0]


SCALE, SHIFT = 1.5, np.array([0, 0, 900.0])  # so that all of it is nearer than the haze; and the island is out of sight
SLOPE = (
    1.31  # the road ends slantwise: so much further away for each unit to the right. The mesh's rows lie the same way
)


def mesh(c, s, w):
    """corners, faces as three corners each, and the camera of each tape picture"""
    sp = dict(zip(names, s))
    wl, wr = w[:2]
    ze, xv = sp["end left"][1], sp["verge end"][0]
    V = tape.video(83.2, 85.24)[..., ::-1].astype(np.float32)
    t = 83.2 + np.arange(len(V)) * 0.04
    on = (t > 83.21) & (t < 85.21)
    V, t = V[on] / tape.edge().clip(0.8), t[on]
    from scipy.interpolate import CubicSpline

    cam = CubicSpline(T, c)(t)
    R = np.array([turn(*k[3:]) for k in cam])
    f = F / 2
    xs = np.array(
        [-46, -34, -25, -19, -15, -12, -9.5, -7.5, -5.8, xv, -wl, 2.5, wr, 9.5, 11.5, 14, 17, 21, 27, 35, 46.0]
    )
    zs = ze + np.array(
        [-34, -28, -23, -18, -14.5, -11.5, -8.5, -6, -4, -2, 0, 2, 4, 6.5, 9.5, 13, 17, 22, 28, 36, 46, 60.0]
    )
    nx, nz = len(xs), len(zs)
    end, a, b, d = 10, 9, 10, 12
    X = np.tile(xs, (nz, 1))
    Z = zs[:, None] + SLOPE * (X.clip(-9, 11) + wl)
    sky = np.median(V[:, 5:60, 120:200].reshape(-1, 3), 0)
    low = np.stack([cv2.GaussianBlur(l, (0, 0), 1.0) for l in np.abs(V - sky).sum(-1)]) > 40
    low[:, :3] = 0
    row = np.where(low.any(1), low.argmax(1), 200).astype(float)
    H = np.full(X.shape, 30.0)
    for n in range(len(t)):
        for y in np.linspace(0, 30, 241):
            q = (np.stack([X, np.full(X.shape, y), Z], -1) - cam[n, :3]) @ R[n].T
            g = q[..., 2]
            u = 160 + f * q[..., 0] / np.maximum(g, 0.1)
            v = 100 - f * q[..., 1] / np.maximum(g, 0.1)
            ok = (g > 0.8) & (u >= 0) & (u < 319) & (v >= 2)
            H = np.where(ok & (v < row[n][u.clip(0, 319).astype(int)]) & (y < H), y, H)
    H[H >= 30] = np.nan
    H[: end + 1, a : d + 1] = 0
    while np.isnan(H).any():
        p = np.pad(H, 1, constant_values=np.nan)
        H = np.where(np.isnan(H), np.nanmean(np.stack([p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]]), 0), H)
    P, faces, no = [], [], {}

    def corner(
        j, i, kind
    ):  # what lies on the two sides of a border has corners of its own, so its colours don't run into one another
        k = (j, i, kind)
        if k not in no:
            no[k] = len(P)
            P.append((X[j, i], H[j, i], Z[j, i]))
        return no[k]

    for j in range(nz - 1):
        for i in range(nx - 1):
            kind = "dunes" if j >= end else "road" if b <= i < d else "verge" if i == a or i == d else "hill"
            q = [corner(j, i, kind), corner(j, i + 1, kind), corner(j + 1, i + 1, kind), corner(j + 1, i, kind)]
            for v in (
                ((0, 1, 2), (0, 2, 3))
                if abs(H[j, i] - H[j + 1, i + 1]) < abs(H[j, i + 1] - H[j + 1, i])
                else ((0, 1, 3), (1, 2, 3))
            ):
                faces.append(([q[k] for k in v], kind))
    return np.array(P), faces, cam, R, t, V, sky, row


def lines(s, w):  # what is painted on the road
    wl, wr = w[:2]
    ze = s[names.index("end left")][1]
    far = lambda x: ze + SLOPE * (x + wl)
    q = []
    for k in range(3):
        z1, z0 = s[2 * k][1], s[2 * k + 1][1]
        q.append((-0.13, 0.13, z0, z1))
    step = (s[0][1] - s[4][1]) / 2
    q += [(-0.13, 0.13, s[1][1] + step, s[0][1] + step)]
    long = [(-wl, -wl + 0.17), (wr - 0.2, wr)]
    o = [[(a, 0.01, z0), (b, 0.01, z0), (b, 0.01, z1), (a, 0.01, z1)] for a, b, z0, z1 in q]
    for a, b in long:  # in pieces, so that they sort well
        zz = np.linspace(-24, far(a), 9)
        o += [[(a, 0.01, u), (b, 0.01, u), (b, 0.01, v), (a, 0.01, v)] for u, v in zip(zz, zz[1:])]
    return o


def paint(
    P, faces, cam, R, t, V, sky, row, extra
):  # the corner colours, all at once; also says which faces are ever seen
    from scipy.sparse import coo_matrix, vstack, identity
    from scipy.sparse.linalg import lsqr

    I, J, W, Y, r = [], [], [], [], 0
    f = F / 2 / 2
    seen = np.zeros(len(faces))
    GX, GY = np.meshgrid(np.arange(160) + 0.5, np.arange(100) + 0.5)
    tris = [v for v, _ in faces]
    for n in range(0, len(t), 2):
        q = (P - cam[n, :3]) @ R[n].T
        deep = np.full((100, 160), 1e9)
        who = np.full((100, 160), -1)
        B = np.zeros((100, 160, 3))
        for k, v in enumerate(tris):
            p = q[v]
            if (p[:, 2] < 0.05).all():
                continue
            A = np.stack(
                [p[:, 0], p[:, 1], p[:, 2]]
            )  # the ray through a point hits the triangle where its three weights are positive: no cutting at the camera needed
            if abs(np.linalg.det(A)) < 1e-9:
                continue
            m = np.linalg.inv(A)
            if (p[:, 2] > 0.3).all():
                u, w_ = 80 + f * p[:, 0] / p[:, 2], 50 - f * p[:, 1] / p[:, 2]
                x0, x1, y0, y1 = (
                    int(max(u.min() - 1, 0)),
                    int(min(u.max() + 2, 160)),
                    int(max(w_.min() - 1, 0)),
                    int(min(w_.max() + 2, 100)),
                )
            else:
                x0, x1, y0, y1 = 0, 160, 0, 100
            if x0 >= x1 or y0 >= y1:
                continue
            ray = np.stack([(GX[y0:y1, x0:x1] - 80) / f, (50 - GY[y0:y1, x0:x1]) / f, np.ones((y1 - y0, x1 - x0))], -1)
            l = ray @ m.T
            z = 1 / np.maximum(l.sum(-1), 1e-9)
            ok = (l >= -1e-9).all(-1) & (z < deep[y0:y1, x0:x1]) & (z > 0.05)
            s_ = np.s_[y0:y1, x0:x1]
            deep[s_][ok] = z[ok]
            who[s_][ok] = k
            B[s_][ok] = (l * z[..., None])[ok]
        for a_ in extra:  # not under the painted lines
            p = (np.array(a_) - cam[n, :3]) @ R[n].T
            if (p[:, 2] > 0.3).all():
                m = np.zeros((100, 160), np.uint8)
                cv2.fillConvexPoly(
                    m, np.int32(np.c_[80 + f * p[:, 0] / p[:, 2], 50 - f * p[:, 1] / p[:, 2]].clip(-9999, 9999)), 1
                )
                who[cv2.dilate(m, np.ones((3, 3))) > 0] = -1
        pic = cv2.resize(V[n], (160, 100), interpolation=cv2.INTER_AREA)
        who[np.mgrid[:100, :160][0] * 2 < np.maximum(row[n][::2], row[n][1::2]) + 3] = -1
        y, x = np.where(who[2:-1, 1:-1] >= 0)
        y += 2
        x += 1
        k = who[y, x]
        np.add.at(seen, k, 1)
        I.append(np.repeat(r + np.arange(len(k)), 3))
        J.append(np.array(tris)[k].ravel())
        W.append(B[y, x].ravel())
        Y.append(pic[y, x])
        r += len(k)
    M = coo_matrix((np.concatenate(W), (np.concatenate(I), np.concatenate(J))), (r, len(P))).tocsr()
    Y = np.vstack(Y)
    e = np.array([(v[a], v[b]) for v in tris for a, b in ((0, 1), (1, 2), (2, 0))])
    D = coo_matrix((np.tile([1.0, -1], len(e)), (np.repeat(np.arange(len(e)), 2), e.ravel())), (len(e), len(P)))
    C = np.zeros((len(P), 3))
    mean = Y.mean(0)
    for c in range(3):
        C[:, c] = (
            mean[c]
            + lsqr(
                vstack([M, D * 1.2, identity(len(P)) * 0.02]),
                np.r_[Y[:, c] - mean[c], np.zeros(len(e) + len(P))],
                iter_lim=600,
            )[0]
        )
    print("colours: off by %.1f of 255 in the pictures" % np.abs(M @ C - Y).mean())
    return C.clip(0, 255), seen


if __name__ == "__main__":
    q = start()
    for loss in ("soft_l1", "soft_l1"):
        r = least_squares(off, q, loss=loss, f_scale=6, max_nfev=400)
        q = r.x
    c, s, w = unpack(q)
    e = off(q, False)
    print(
        "off by, half points: median %.1f, 90%% under %.1f, worst %.1f"
        % (np.median(abs(e)), np.percentile(abs(e), 90), abs(e).max())
    )
    np.set_printoptions(precision=2, suppress=True)
    print("camera x y z, degrees yaw pitch roll\n", np.c_[T, c[:, :3], np.degrees(c[:, 3:])])
    print("road from", -w[0], "to", w[1])
    [print("%-11s x %.2f z %.2f" % (n, *p)) for n, p in zip(names, s)]
    os.makedirs("build/island", exist_ok=True)
    P, faces, cam, R, t, V, sky, row = mesh(c, s, w)
    extra = lines(s, w)
    C, seen = paint(P, faces, cam, R, t, V, sky, row, extra)
    on = np.unique([v for v, k in faces if k == "road"])
    C[on] = tape.snap(np.median(V[4:20, 150:190, 200:300].reshape(-1, 3), 0))
    hazy = (C[:, 2] > C[:, 0]) & (C.sum(1) > 270)
    good = np.where(~hazy)[0]
    C[hazy] = C[good[((P[hazy, None] - P[good][None]) ** 2).sum(-1).argmin(1)]]  # no sky in the ground
    out, no = ["# part road into the dunes, 83.2 to 85.2 s, made by tools/island_road.py"], {}
    at = lambda p: "%.3f %.3f %.3f" % tuple(np.array(p) * SCALE + SHIFT)
    for (v, kind), n in zip(faces, seen):
        if n < 1:
            continue
        for k in v:
            if k not in no:
                no[k] = len(no)
                out.append("node %s %d %d %d" % (at(P[k]), *C[k].round()))
        out.append("tri 0 %d %d %d" % tuple(no[k] for k in v))
    lit = np.array([112, 86, 72])
    out += ["shaded 60 " + "  ".join("%s %d %d %d" % (at(p), *lit) for p in q) for q in extra]
    open("build/island/road.txt", "w").write("\n".join(out) + "\n")
    print(sum(l.startswith("tri") for l in out), "triangles,", len(no), "corners")
    np.savetxt(
        "build/island/road.path",
        np.c_[
            t,
            cam[:, :3] * SCALE + SHIFT,
            np.degrees(np.arctan2(R[:, 2, 0], R[:, 2, 2])),
            np.degrees(np.arcsin(R[:, 2, 1])),
            np.degrees(np.arctan2(R[:, 0, 1], R[:, 1, 1])),
        ],
        fmt="%.4f",
    )
