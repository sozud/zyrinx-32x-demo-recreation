#!/usr/bin/env python3
"""Straight edges of the scene as 3D lines, with the camera already solved. An edge in one picture gives a plane through the camera; the planes of many
pictures meet in the real edge. usage: lines.py SOLVE   writes build/lines/SOLVE.npz (A, B: the ends; col, seen, err) and SOLVE.png (over the tape)"""

import os, sys, time
import cv2, numpy as np, pycolmap
from tape import ROOT

name = sys.argv[1]
d = f"{ROOT}/build/sfm/{name}"
t0 = time.time()
os.makedirs(ROOT + "/build/lines", exist_ok=True)
cv2.setNumThreads(3)
U = 2
r = max((pycolmap.Reconstruction(f"{d}/{m}") for m in os.listdir(d) if m.isdigit()), key=lambda m: m.num_reg_images())
im = sorted((x for x in r.images.values() if x.has_pose), key=lambda x: x.name)
fx, fy, cx, cy = next(iter(r.cameras.values())).params
K = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]])
E = np.array([x.cam_from_world().matrix() for x in im])
C = np.array([x.projection_center() for x in im])
PM = K @ E
rgb = [cv2.imread(f"{d}/images/{x.name}") for x in im]
big = [
    cv2.cvtColor(
        cv2.resize(
            cv2.bilateralFilter(cv2.GaussianBlur(g, (0, 0), 0.7), 7, 22, 3),
            None,
            fx=U,
            fy=U,
            interpolation=cv2.INTER_CUBIC,
        ),
        cv2.COLOR_BGR2GRAY,
    )
    for g in rgb
]
lsd = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD)


def find(g):  # segments in tape pixels, light side always on the same hand, the picture's own frame left out
    q = lsd.detect(g)[0]
    if q is None:
        return np.zeros((0, 4))
    q = (q.reshape(-1, 4) + 0.5) / U
    m = (q[:, 0::2] + q[:, 2::2]).min(1)
    long = np.hypot(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]) > 14
    b = 4
    side = lambda v, hi: ((v[:, 0] < b) & (v[:, 1] < b)) | ((v[:, 0] > hi - b) & (v[:, 1] > hi - b))
    return q[long & ~side(q[:, [0, 2]], 292) & ~side(q[:, [1, 3]], 198)]


F = [find(g) for g in big]
print(f"{name}: {np.mean([len(q) for q in F]):.0f} edges in a picture, {time.time() - t0:.0f} s", flush=True)


def line(s):
    s = np.atleast_2d(s)
    n = np.stack([s[:, 3] - s[:, 1], s[:, 0] - s[:, 2]], 1)
    n /= np.linalg.norm(n, axis=1)[:, None]
    return np.c_[n, -(n * s[:, :2]).sum(1)]


tracks = []
live = [[(0, *s)] for s in F[0]]
f = np.linspace(0.1, 0.9, 7)[:, None]
for k in range(1, len(big)):
    nxt = []
    taken = np.zeros(len(F[k]), bool)
    if live and len(F[k]):
        s = np.array([t[-1][1:] for t in live])
        a = (s[:, None, :2] * (1 - f) + s[:, None, 2:] * f).reshape(-1, 1, 2)
        b, ok, _ = cv2.calcOpticalFlowPyrLK(
            big[k - 1], big[k], np.float32(a * U - 0.5), None, winSize=(21, 21), maxLevel=3
        )
        b = ((b + 0.5) / U).reshape(len(live), -1, 2)
        L = line(F[k])
        G = F[k]
        dG = G[:, 2:] - G[:, :2]
        lG = np.linalg.norm(dG, axis=1)
        uG = dG / lG[:, None]
        for i in np.argsort([-len(t) for t in live]):
            t = live[i]
            p = b[i]
            e = np.median(np.abs(p @ L[:, :2].T + L[:, 2]), 0)
            u = p[-1] - p[0]
            u /= np.linalg.norm(u) + 1e-9
            c = uG @ u
            w = np.einsum("nk,mnk->mn", uG, p[:, None] - G[:, :2])
            over = ((w > -3) & (w < lG + 3)).mean(0)
            cost = e + (1 - c) * 200 + (over < 0.4) * 99 + taken * 99
            j = cost.argmin()
            if cost[j] < 2.5:
                taken[j] = True
                t.append((k, *G[j]))
                nxt.append(t)
            else:
                tracks.append(t)
    else:
        tracks += live
    live = nxt + [[(k, *s)] for s, u in zip(F[k], taken) if not u]
tracks = [t for t in tracks + live if len(t) >= 6]
print(f"{len(tracks)} followed for 6 pictures or more, {time.time() - t0:.0f} s", flush=True)
mid = C.mean(0)


def solve(o):
    o = o if len(o) < 90 else [o[i] for i in np.linspace(0, len(o) - 1, 90).astype(int)]
    k = np.array([q[0] for q in o])
    s = np.array([q[1:] for q in o])
    pl = np.einsum("ni,nij->nj", line(s), PM[k])
    pl /= np.linalg.norm(pl[:, :3], axis=1)[:, None]
    use = np.ones(len(k), bool)
    W = np.linalg.norm(s[:, 2:] - s[:, :2], axis=1)
    for _ in range(5):
        w = W[use, None]
        q = pl[use]
        V = np.linalg.svd(q[:, :3] * w)[2]
        u = V[2]  # the direction lies in every plane
        x0 = np.linalg.lstsq(q[:, :3] * w, -(q[:, 3:] + q[:, :3] @ mid[:, None]) * w, rcond=1e-6)[0][:, 0] + mid
        l = []
        a = PM[k] @ np.r_[x0, 1]
        b = PM[k] @ np.r_[u, 0]
        l = np.cross(a, b)
        l /= np.linalg.norm(l[:, :2], axis=1)[:, None] + 1e-12
        e = np.maximum(np.abs((l[:, :2] * s[:, :2]).sum(1) + l[:, 2]), np.abs((l[:, :2] * s[:, 2:]).sum(1) + l[:, 2]))
        new = e < max(1.2, 2 * np.median(e))
        if new.sum() < 5:
            return None
        if (new == use).all():
            break
        use = new
    n = pl[use, :3]
    ang = np.degrees(np.arccos(np.clip(np.abs(n @ n.T).min(), 0, 1)))
    I = np.nonzero(use)[0]
    ends = []
    z = []
    for i in I:  # how far along the edge each picture sees; ends cut by the picture's border don't count as ends, but still lie on it
        for v in (s[i, :2], s[i, 2:]):
            y = E[k[i]][:, :3].T @ np.array([(v[0] - cx) / fx, (v[1] - cy) / fy, 1])
            m = np.array([[y @ y, -y @ u], [y @ u, -1]])
            g = C[k[i]] - x0
            q = np.linalg.lstsq(m, -np.array([y @ g, u @ g]), rcond=None)[0]
            ends.append(q[1])
            z.append(q[0])
    ends = np.array(ends).reshape(-1, 2)
    z = np.array(z)
    if (z > 0).mean() < 0.95:
        return None
    lo, hi = np.percentile(ends.min(1), 15), np.percentile(ends.max(1), 85)
    return dict(
        A=x0 + u * lo,
        B=x0 + u * hi,
        u=u,
        x=x0,
        e=np.median(e[use]),
        ang=ang,
        frac=use.mean(),
        o=[o[i] for i in I],
        z=np.median(z),
    )


S = [
    s
    for s in map(solve, tracks)
    if s and s["e"] < 0.8 and s["ang"] > 3 and s["frac"] > 0.7 and np.linalg.norm(s["A"] - s["B"]) < 6 * s["z"]
]
S.sort(key=lambda s: -len(s["o"]))
out = []
for s in S:  # the same edge found again
    for i, o in enumerate(out):
        if abs(o["u"] @ s["u"]) < 0.985:
            continue
        g = np.array([s["A"], s["B"]]) - o["x"]
        off = np.linalg.norm(g - np.outer(g @ o["u"], o["u"]), axis=1).max()
        if off < 0.05 * min(s["z"], o["z"]):
            j = solve(o["o"] + s["o"])
            if j and j["e"] < 0.9 and j["frac"] > 0.75:
                out[i] = j
                break
    else:
        out.append(s)
out = [o for o in out if len(o["o"]) >= 8]
# the real test: thrown into every picture, does the line lie on an edge there? One that is wrong slides off as the camera moves
soft = [cv2.GaussianBlur(cv2.cvtColor(g, cv2.COLOR_BGR2GRAY), (0, 0), 1).astype(np.float32) for g in rgb]
gx = [cv2.Sobel(g, cv2.CV_32F, 1, 0, scale=0.125) for g in soft]
gy = [cv2.Sobel(g, cv2.CV_32F, 0, 1, scale=0.125) for g in soft]


def on_tape(
    o,
):  # for each picture: -1 out of view, else the part of the line with an edge of its direction within 1.5 pixels
    out = np.full(len(im), -1.0)
    w = np.linspace(0, 1, 60)[:, None]
    X = o["A"] * (1 - w) + o["B"] * w
    for i in range(len(im)):
        c = X @ E[i][:, :3].T + E[i][:, 3]
        m = c[:, 2] > 0.03 * o["z"]
        if m.sum() < 8:
            continue
        c = c[m]
        p = np.stack([c[:, 0] / c[:, 2] * fx + cx, c[:, 1] / c[:, 2] * fy + cy], 1)
        p = p[(p > 5).all(1) & (p[:, 0] < 287) & (p[:, 1] < 193)]
        if len(p) < 6 or np.linalg.norm(p[-1] - p[0]) < 12:
            continue
        u = (p[-1] - p[0]) / np.linalg.norm(p[-1] - p[0])
        n = np.array([-u[1], u[0]])
        q = np.round(p[:, None] + n * np.arange(-1.5, 1.6, 0.5)[None, :, None]).astype(int)
        a, b = gx[i][q[..., 1], q[..., 0]], gy[i][q[..., 1], q[..., 0]]
        out[i] = (
            ((np.abs(a * n[0] + b * n[1]) > 1.6) & (np.abs(a * n[0] + b * n[1]) > 2 * np.abs(a * u[0] + b * u[1])))
            .any(1)
            .mean()
        )
    return out


T = [on_tape(o) for o in out]
share = np.array([(t[t >= 0] > 0.6).mean() if (t >= 0).sum() >= 8 else 0 for t in T])
good = share >= 0.6
print(f"{good.sum()} of {len(out)} edges lie on the tape in most pictures where they are in view", flush=True)
out = [o for o, g in zip(out, good) if g]
T = np.array([t for t, g in zip(T, good) if g]).reshape(-1, len(im))
share = share[good]
col = [
    np.median(
        [
            rgb[q[0]][int(np.clip((q[2] + q[4]) / 2, 0, 197)), int(np.clip((q[1] + q[3]) / 2, 0, 291))][::-1]
            for q in o["o"]
        ],
        0,
    )
    for o in out
]
np.savez(
    f"{ROOT}/build/lines/{name}.npz",
    A=[o["A"] for o in out],
    B=[o["B"] for o in out],
    col=col,
    seen=[len(o["o"]) for o in out],
    err=[o["e"] for o in out],
    on=T,
    share=share,
)
print(
    f"{len(S)} placed, joined into {len(out)} edges; middle miss {np.median([o['e'] for o in out]):.2f} px, seen in {np.median([len(o['o']) for o in out]):.0f} pictures, {time.time() - t0:.0f} s"
)
show = []
for fr in (0.2, 0.45, 0.6, 0.85):
    i = int(fr * (len(im) - 1))
    g = cv2.convertScaleAbs(cv2.resize(rgb[i], None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC), alpha=1.6)
    for n, o in enumerate(out):
        if T[n][i] < 0:
            continue
        a, b = (E[i] @ np.r_[o[x], 1] for x in "AB")
        nr = 0.02 * o["z"]
        if max(a[2], b[2]) < nr:
            continue
        if a[2] < nr:
            a = b + (a - b) * (b[2] - nr) / (b[2] - a[2])
        if b[2] < nr:
            b = a + (b - a) * (a[2] - nr) / (a[2] - b[2])
        p, q = (
            (np.clip([v[0] / v[2] * fx + cx, v[1] / v[2] * fy + cy], -3000, 3000) * 3).astype(int).tolist()
            for v in (a, b)
        )
        cv2.line(g, p, q, [(0, 255, 255), (80, 255, 80), (255, 255, 0), (255, 120, 255)][n % 4], 2, cv2.LINE_AA)
    show.append(g)
cv2.imwrite(f"{ROOT}/build/lines/{name}.png", np.vstack([np.hstack(show[:2]), np.hstack(show[2:])]))
