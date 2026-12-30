"""The sharpest views of each material on the tape, as squares of SIZE metres on the new quads. Writes build/canyon_samples.npz and a sheet to look at"""

import numpy as np, cv2
from canyon_quads import *

SIZE = 6.2 * 1.25
M = 40
D = np.load(ROOT + "/build/canyon_quads.npz")
V, Q, keep, tone = D["V"], D["Q"], D["keep"], D["tone"]
lum = tone @ [0.3, 0.59, 0.11]
h = tone / lum[:, None]
X, Z = V[Q].mean(1)[:, 0], V[Q].mean(1)[:, 2]


def kind(q):
    a, b, c = h[q]
    if X[q] > 331:
        return "c"
    if np.isnan(lum[q]):
        return "?"
    if -36 < X[q] < -8 and -25 < Z[q] < 32:
        return "w"
    l_ = D["patch"][q] @ [0.3, 0.59, 0.11]
    red = (D["patch"][q][..., 0] - D["patch"][q][..., 1] > 0.14 * l_) & (l_ > 25)
    if red.mean() > 0.45 and 225 < X[q] < 312 and lum[q] > 35:
        return "r"
    if lum[q] < 26:
        return "?"  # too dark to tell
    if lum[q] > 70 and c > a - 0.05 and X[q] < 331:
        return "?"  # the sky beside a crest
    if b - a > 0.012 and c < 0.78:
        return "v"
    if a - b < 0.045 and c < 0.84:
        return "o"
    if c > 0.845 and a < 1.09:
        return "p"
    return "g"


def view(t, x, y):
    return cv2.remap(
        np.asarray(video(t, t + 0.02)[0]).reshape(200, 320, 3)[..., ::-1].astype(np.float32) / edge(),
        x.astype(np.float32),
        y.astype(np.float32),
        cv2.INTER_CUBIC,
    )


if __name__ == "__main__":
    s = scene(V, Q)
    for n, w, v in faces(open(ROOT + "/scenes/canyon.txt").read().splitlines()):
        if 1589 <= n < 1758:
            s.add_triangles(np.array(v, np.float32), np.array([[0, j, j + 1] for j in range(1, len(v) - 1)], np.uint32))
    KIND = np.array([kind(q) for q in range(len(Q))])
    print({k: int((KIND == k).sum()) for k in "gvprwco?"})
    cand = {k: [] for k in "gvprwco?"}
    g = (np.arange(M) + 0.5) / M - 0.5
    u, v = np.meshgrid(g, g)
    for t in K[:, 0][::2]:
        e, R = camera(K, t)
        near = [
            q for q in range(len(Q)) if keep[q] and np.linalg.norm(V[Q[q]].mean(0) - e) < (55 if KIND[q] == "v" else 34)
        ]
        for q in near:
            C = V[Q[q]]
            a = (C[1] + C[2] - C[0] - C[3]) / 2
            b = (C[3] + C[2] - C[0] - C[1]) / 2
            a = a / np.linalg.norm(a)
            b = b - a * (a @ b)
            b /= np.linalg.norm(b)
            for off in ((-0.23, -0.23), (0.23, -0.23), (0.23, 0.23), (-0.23, 0.23), (0, 0)):
                P = (
                    C.mean(0)
                    + (C[1] + C[2] - C[0] - C[3]) / 2 * off[0]
                    + (C[3] + C[2] - C[0] - C[1]) / 2 * off[1]
                    + (a * u[..., None] + b * v[..., None]) * SIZE
                )
                x, y, z, _ = project(P, t)
                if np.isnan(z).any() or x.min() < 3 or x.max() > 316 or y.min() < 4 or y.max() > 195:
                    continue
                J = np.array(
                    [[x[20, -1] - x[20, 0], x[-1, 20] - x[0, 20]], [y[20, -1] - y[20, 0], y[-1, 20] - y[0, 20]]]
                )
                sv = np.linalg.svd(J, compute_uv=0)
                if sv[1] < (5 if KIND[q] == "v" else 14):
                    continue
                d = P[::10, ::10].reshape(-1, 3) - e
                r = s.cast_rays(T(np.concatenate([np.broadcast_to(e, d.shape), d], -1).astype(np.float32)))[
                    "t_hit"
                ].numpy()
                if (r < 0.94).any():
                    continue
                cand[KIND[q]].append((min(sv[1], 48) / (sv[0] / sv[1]) ** 0.3, q, t, x, y))
    out, rows = {}, []
    rng = np.random.default_rng(1)
    for k in "gvprwc":
        L = sorted(cand[k], key=lambda c: -c[0])
        pick = []
        used = {}
        for c in L:
            if used.get(c[1], 0) >= 1 or len(pick) >= 16:
                continue
            i = view(*c[2:])
            l = i @ [0.3, 0.59, 0.11]
            low = cv2.GaussianBlur(l, (0, 0), 8)
            if (
                low.min() < (38 if k != "v" else 28)
                or low.max() > (1.45 if k != "v" else 2) * low.min()
                or (k != "c" and ((i[..., 0] - i[..., 1]).max() > 60 or 143 < c[2] < 149))
            ):
                continue  # in the light, evenly; not the gate, not the lens flare
            pick.append(c)
            used[c[1]] = 1
        im = []
        for sc, q, t, x, y in pick:
            im.append(view(t, x, y))
        print(k, len(L), [(round(float(c[0])), int(c[1]), round(float(c[2]), 1)) for c in pick][:8])
        out[k] = np.array(im, np.float32)
        m = 45 / max(np.mean(im), 5) if im else 1
        rows.append(
            np.concatenate(
                [np.pad(np.clip(i * m * 1.5, 0, 255), ((1, 1), (1, 1), (0, 0))) for i in im]
                + [np.zeros((M + 2, M + 2, 3))] * (16 - len(im)),
                1,
            )
        )
    np.savez(ROOT + "/build/canyon_samples.npz", kind=KIND, **out)
    cv2.imwrite(
        ROOT + "/build/canyon_samples.png",
        cv2.resize(np.concatenate(rows)[..., ::-1].astype(np.uint8), None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST),
    )
