"""The new canyon's quads (from Blender's QuadriFlow over the old ground, build/canyon_quads.obj): laid on the old surface, those never seen taken out, the tape unrolled onto each. Writes build/canyon_quads.npz"""

import numpy as np, open3d as o3d, cv2
from tape import ROOT, video, edge
from pick import camera, faces
from canyon_retopo import surface

SKY = np.array([101, 95, 108.0])
N = 32


def load(f):
    V, Q = [], []
    for l in open(f):
        w = l.split()
        if w and w[0] == "v":
            V.append(list(map(float, w[1:4])))
        if w and w[0] == "f":
            Q.append([int(x.split("/")[0]) - 1 for x in w[1:]])
    return np.array(V), np.array(Q)


def scene(V, Q):
    s = o3d.t.geometry.RaycastingScene()
    s.add_triangles(V.astype(np.float32), np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]]).astype(np.uint32))
    return s


T = o3d.core.Tensor
K = np.loadtxt(ROOT + "/scenes/canyon.path")
K = K[K[:, 0] >= 125.16]


def project(P, t):
    e, M = camera(K, t)
    c = (P - e) @ M.T
    z = np.where(c[..., 2] > 0.3, c[..., 2], np.nan)
    return 160 + 160 * c[..., 0] / z, 100 - 160 * c[..., 1] / z, z, e


if __name__ == "__main__":
    V, Q = load(ROOT + "/build/canyon_quads.obj")
    V_, Q_ = [], []
    for l in open(ROOT + "/../oldskirt.obj"):  # the old ground, welded, its start drawn out backwards
        w = l.split()
        if w[0] == "v":
            V_.append(list(map(float, w[1:])))
        else:
            q = [int(x) - 1 for x in w[1:]]
            Q_ += [(q[0], q[i], q[i + 1]) for i in range(1, len(q) - 1)]
    old = o3d.t.geometry.RaycastingScene()
    old.add_triangles(np.array(V_, np.float32), np.array(Q_, np.uint32))
    V = old.compute_closest_points(T(V.astype(np.float32)))["points"].numpy().astype(float)
    import collections

    E = collections.Counter(frozenset((c[i], c[i - 1])) for c in Q for i in range(4))
    adj = collections.defaultdict(list)
    new = []  # small holes closed
    for e, n in E.items():
        if n == 1:
            a, b = tuple(e)
            adj[a].append(b)
            adj[b].append(a)
    left = set(adj)
    while left:
        p = [left.pop()]
        while True:
            c = [x for x in adj[p[-1]] if x in left]
            if not c:
                break
            p.append(c[0])
            left.discard(c[0])
        n = len(p)
        if 4 <= n <= 14 and p[0] in adj[p[-1]]:
            new += [
                (p[i], p[i + 1], p[n - 2 - i], p[n - 1 - i])
                for i in range((n - 1) // 2)
                if len({p[i], p[i + 1], p[n - 2 - i], p[n - 1 - i]}) == 4
            ]
            print("hole of", n, V[p].mean(0).round())
    if new:
        Q = np.concatenate([Q, np.array(new)])
    times = [float(x) for x in K[:, 0][::3]]
    s = scene(V, Q)
    cen = V[Q].mean(1)
    for n, w, v in faces(
        open(ROOT + "/scenes/canyon.txt").read().splitlines()
    ):  # the gate and the well stand in front of the ground
        if 1589 <= n < 1758 and len(v) >= 3:
            s.add_triangles(
                np.array(v, np.float32), np.array([[0, j, j + 1] for j in range(1, len(v) - 1)], np.uint32)
            )  # seen: any of 9 points of a quad with a free line to a camera, inside the picture, nearer than the haze's end
    g = np.array([[a, b] for a in (0.1, 0.5, 0.9) for b in (0.1, 0.5, 0.9)])
    C = V[Q]
    W = np.stack(
        [(1 - g[:, 0]) * (1 - g[:, 1]), g[:, 0] * (1 - g[:, 1]), g[:, 0] * g[:, 1], (1 - g[:, 0]) * g[:, 1]], 1
    )
    P = np.einsum("pk,qkc->qpc", W, C)
    vis = np.zeros((len(times), len(Q), 9), bool)
    for i, t in enumerate(times):
        x, y, z, e = project(P, t)
        ok = (x > -2) & (x < 322) & (y > -2) & (y < 202) & (z < 92)
        d = P - e
        r = (
            s.cast_rays(T(np.concatenate([np.broadcast_to(e, d.shape), d], -1).reshape(-1, 6).astype(np.float32)))[
                "t_hit"
            ]
            .numpy()
            .reshape(ok.shape)
        )
        vis[i] = ok & (r > 0.97)
    o_ = surface()
    far = o_.compute_distance(T(np.concatenate([V[Q].mean(1)]).astype(np.float32))).numpy()
    keep = vis.any((0, 2)) & ((far < 6) | (V[Q].mean(1)[:, 2] < -200))
    print("quads", len(Q), "seen", keep.sum())
    up = C[..., 1]
    nq = Q.copy()
    for q in range(len(Q)):  # corners 0, 1 the upper edge
        k = np.argmax([up[q, i] + up[q, (i + 1) % 4] for i in range(4)])
        nq[q] = np.roll(Q[q], -k)
    Q = nq
    C = V[Q]
    u, v = np.meshgrid((np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N)
    w = np.stack([(1 - u) * (1 - v), u * (1 - v), u * v, (1 - u) * v], -1)
    pic = {}
    patch = np.zeros((len(Q), N, N, 3), np.float32)
    best = np.zeros((len(Q), 2))
    tone = np.full((len(Q), 3), np.nan)
    acc = np.zeros((len(Q), 4))
    for i, t in enumerate(times):
        a = np.asarray(video(t, t + 0.02)[0]).reshape(200, 320, 3)[..., ::-1].astype(np.float32) / edge()
        for q in np.nonzero(vis[i].mean(1) > 0.6)[0]:
            x, y, z, e = project(np.einsum("ijk,kc->ijc", w, C[q]), t)
            if np.isnan(z).any():
                continue
            ins = (x > 2) & (x < 317) & (y > 3) & (y < 196)
            if ins.mean() < 0.5:
                continue
            f = np.clip((z - 63.2) / 28.8, 0, 1)
            if f.mean() > 0.5:
                continue
            m = (cv2.remap(a, x.astype(np.float32), y.astype(np.float32), cv2.INTER_LINEAR) - SKY * f[..., None]) / (
                1 - np.minimum(f, 0.6)
            )[..., None]
            wt = ins.mean() * vis[i, q].mean() / max(z.mean(), 6)
            acc[q] += [*(m[ins].mean(0) * wt), wt]
            A = np.stack([[x[-1, -1] - x[0, 0], y[-1, -1] - y[0, 0]], [x[-1, 0] - x[0, -1], y[-1, 0] - y[0, -1]]])
            sc = abs(np.linalg.det(A)) / 2 * ins.mean() ** 3 * vis[i, q].mean() ** 2 * (1 - f.mean())
            if sc > best[q, 0]:
                best[q] = sc, t
                patch[q] = m
    ok = acc[:, 3] > 0
    tone[ok] = acc[ok, :3] / acc[ok, 3:]
    print("with a picture", (ok & keep).sum())
    np.savez(ROOT + "/build/canyon_quads.npz", V=V, Q=Q, keep=keep, patch=patch, best=best, tone=tone)
