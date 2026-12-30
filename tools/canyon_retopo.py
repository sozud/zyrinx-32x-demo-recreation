"""The canyon's first stretch again with few, even faces: rows of corners across the valley, laid on the surface of scenes/canyon.txt. Part 1: the grid, and the tape unrolled onto it"""

import sys, numpy as np, open3d as o3d, cv2
from tape import ROOT, video, edge
from pick import camera, faces

ROWS = np.array([-218, -213, -208, -203, *np.arange(-198, -87, 10.0)])
SIDE = [22, 45, 62, 78, 92]
AXIS = (
    48.5,
    6.0,
)  # degrees from straight down, seen from a line above the middle of the ground; then one between, and the crest


def surface():
    L = open(ROOT + "/scenes/canyon.txt").read().splitlines()[:1588]
    V, T = [], []
    for n, w, v in faces(L):
        b = len(V)
        V += list(v)
        T += [(b, b + j, b + j + 1) for j in range(1, len(v) - 1)]
    s = o3d.t.geometry.RaycastingScene()
    s.add_triangles(np.array(V, np.float32), np.array(T, np.uint32))
    return s


def rays(s, o, d):
    r = s.cast_rays(o3d.core.Tensor(np.concatenate([np.broadcast_to(o, d.shape), d], 1).astype(np.float32)))[
        "t_hit"
    ].numpy()
    return r


def grid(s):
    def at(z, a):
        a = np.radians(np.atleast_1d(np.asarray(a, float)))
        d = np.stack([np.sin(a), -np.cos(a), 0 * a], 1)
        r = rays(s, np.array([*AXIS, z]), d)
        r[r > 90] = np.nan
        return np.array([*AXIS, z]) + d * r[:, None]

    G = []
    for z in ROWS:
        row = {}
        for sg in (-1, 1):
            A = np.arange(92, 150, 0.5)
            P = at(z, sg * A)
            ok = np.isfinite(P[:, 0])
            k = np.argmin(ok) if not ok.all() else len(A)
            top = A[max(k - 1, 0)] if k else np.nan
            row[sg] = [
                *[at(z, sg * a)[0] for a in SIDE],
                at(z, sg * (92 + top) / 2)[0] if k else np.full(3, np.nan),
                at(z, sg * top)[0] if k else np.full(3, np.nan),
            ]
        G.append([*row[-1][::-1], at(z, 0)[0], *row[1]])
    G = np.array(G)
    for i in range(len(ROWS) - 2, -1, -1):
        m = np.isnan(G[i, :, 0])
        G[i, m] = G[i + 1, m]
        G[i, m, 2] = ROWS[i]  # where the old surface doesn't begin yet: as in the next row
    S = G.copy()
    S[1:-1] = (G[:-2] + 2 * G[1:-1] + G[2:]) / 4
    S[..., 2] = ROWS[:, None]
    return S


K = np.loadtxt(ROOT + "/scenes/canyon.path")
K = K[(K[:, 0] >= 125.1) & (K[:, 0] <= 127.6)]


def see(P, t):
    e, M = camera(K, t)
    c = (P - e) @ M.T
    z = c[..., 2]
    zz = np.where(z > 0.5, z, np.nan)
    return 160 + 160 * c[..., 0] / zz, 100 - 160 * c[..., 1] / zz, z


if __name__ == "__main__":
    s = surface()
    G = grid(s)
    np.save(ROOT + "/build/retopo_grid.npy", G)
    print(G.shape)
    np.set_printoptions(linewidth=220, precision=0, suppress=True)
    print(G[3, :, :2].T)
    print(G[9, :, :2].T)
    times = K[:, 0]
    V = {t: np.asarray(video(t, t + 0.02)[0]).reshape(200, 320, 3).astype(np.float32) / edge() for t in times}
    R, C = G.shape[0] - 1, G.shape[1] - 1
    sheet = np.zeros((R * 66, C * 66, 3), np.uint8)
    best = np.zeros((R, C, 2))
    for i in range(R):
        for j in range(C):
            q = np.array([G[i + 1, j], G[i + 1, j + 1], G[i, j + 1], G[i, j]])
            b = (0, None)
            for t in times:
                x, y, z = see(q, t)
                if np.isnan(x).any() or x.min() < 3 or x.max() > 316 or y.min() < 3 or y.max() > 196 or z.max() > 70:
                    continue
                a = abs(sum(x[k] * y[(k + 1) % 4] - x[(k + 1) % 4] * y[k] for k in range(4))) / 2
                a *= 1 - max(0, z.mean() - 40) / 60
                if a > b[0]:
                    b = (a, t)
            best[i, j] = b[0], b[1] or 0
            if b[1] is None:
                continue
            u, v = np.meshgrid((np.arange(64) + 0.5) / 64, (np.arange(64) + 0.5) / 64)
            P = (
                q[0] * ((1 - u) * (1 - v))[..., None]
                + q[1] * (u * (1 - v))[..., None]
                + q[2] * (u * v)[..., None]
                + q[3] * ((1 - u) * v)[..., None]
            )
            x, y, z = see(P, b[1])
            sheet[(R - 1 - i) * 66 : (R - 1 - i) * 66 + 64, j * 66 : j * 66 + 64] = np.clip(
                cv2.remap(V[b[1]], x.astype(np.float32), y.astype(np.float32), cv2.INTER_LINEAR), 0, 255
            )
    cv2.imwrite(
        ROOT + "/build/retopo_unrolled.png", cv2.resize(np.clip(sheet * 1.3, 0, 255).astype(np.uint8), None, fx=2, fy=2)
    )
    print(best[..., 0][::-1].astype(int))
