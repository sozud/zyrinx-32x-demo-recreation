#!/usr/bin/env python3
"""The dark corridor (243.68 to 253.3 s) as a few flat rectangles: two side walls, floor and ceiling, and a passage across its end with a wall. The camera backs
away from that wall. Camera from build/sfm/tunnel90, lined up on the textures; textures thrown back from every third picture and averaged, near views most.
usage: tunnel.py [--scene]   writes build/hall/tunnel.npz, build/sheets/tunnel_*.raw and scenes/corridor_full.*; --scene: only the scene, from the last textures"""

import os, sys, numpy as np, cv2
from scipy.ndimage import distance_transform_edt
from tape import ROOT, edge, video

FO, ROW = 160.0, 100.0
FLOOR, TOP, LEFT, RIGHT, OPEN, END = -1.36, 3.46, -3.87, 3.475, 1.57, 6.95
BACK = -13.4
# name: axis that is constant (0 x, 1 y, 2 z), where, then the two others from..to (along the texture's columns, rows), texels to a unit
R = dict(
    left=(0, LEFT, (BACK, OPEN), (TOP, FLOOR), 30),
    right=(0, RIGHT, (BACK, OPEN), (TOP, FLOOR), 30),
    end=(2, END, (-10.5, 10.5), (TOP, FLOOR), 24),
    floor=(1, FLOOR, (LEFT, RIGHT), (BACK, OPEN), 30),
    ceiling=(1, TOP, (LEFT, RIGHT), (BACK, OPEN), 30),
    floor2=(1, FLOOR, (-10.5, 10.5), (OPEN, END), 20),
    ceiling2=(1, TOP, (-10.5, 10.5), (OPEN, END), 20),
)
AX = {0: (2, 1), 1: (0, 2), 2: (0, 1)}
SIZE = [(int(abs(v[3][1] - v[3][0]) * v[4]) + 1, int(abs(v[2][1] - v[2][0]) * v[4]) + 1) for v in R.values()]
OFF = np.cumsum([0] + [h * w for h, w in SIZE])
N = OFF[-1]
J, I = np.meshgrid(np.arange(320) + 0.5, np.arange(200) + 0.5)
RAY = np.stack([(J - 160) / FO, (ROW - I) / FO, np.ones_like(J)], -1).astype(np.float32)
BIN = np.linspace(0, 24, 49)
IN = np.s_[3:191, 5:315]


def turned(c):
    y, p, a = np.radians(c[3:])
    X = np.array([np.cos(y), 0, -np.sin(y)])
    U = np.array([-np.sin(y) * np.sin(p), np.cos(p), -np.cos(y) * np.sin(p)])
    F = np.array([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)])
    return np.stack([X * np.cos(a) + U * np.sin(a), U * np.cos(a) - X * np.sin(a), F]).astype(np.float32)


def look(c):  # texture point and depth for every point of the picture; -1: nothing there
    d = RAY @ turned(c)
    best = np.full((200, 320), 1e6, np.float32)
    idx = np.full((200, 320), -1)
    for k, (ax, at, (a0, a1), (b0, b1), res) in enumerate(R.values()):
        u, v = AX[ax]
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (at - c[ax]) / d[..., ax]
        t = np.where(np.isfinite(t) & (t > 0.05), t, 1e6)
        p = c[u] + t * d[..., u]
        q = c[v] + t * d[..., v]
        ok = (t < best) & (p >= a0) & (p <= a1) & (q >= min(b0, b1)) & (q <= max(b0, b1))
        i = (
            np.clip(np.abs(q - b0) * res, 0, SIZE[k][0] - 1).astype(int) * SIZE[k][1]
            + np.clip((p - a0) * res, 0, SIZE[k][1] - 1).astype(int)
            + OFF[k]
        )
        best = np.where(ok, t, best)
        idx = np.where(ok, i, idx)
    return idx, best


haze = lambda d, H: np.interp(d, BIN, H).astype(np.float32)


def textures(cam, use, H, dark):
    top = np.zeros((N, 3))
    bot = np.zeros(N)
    for i in use:
        j, d = look(cam[i])
        m = np.zeros((200, 320), bool)
        m[IN] = 1
        m &= j >= 0
        j, d, p = j[m], d[m], PIC[i][m]
        g = haze(d, H)
        w = np.minimum(1, 3 / d) ** 4 * g
        bot += np.bincount(j, w * g, N)
        top += np.stack([np.bincount(j, w * (p[:, k] - (1 - g) * dark[k]), N) for k in range(3)], 1)
    return top / np.maximum(bot, 1e-9)[:, None], bot


def draw(c, X, H, dark):
    j, d = look(c)
    g = np.where(j < 0, 0, haze(d, H))[..., None]
    return (X[j] * g + (1 - g) * dark).astype(np.float32)


soft = lambda a: cv2.GaussianBlur(a, (0, 0), 1.5)[IN]


def move(c, i, X, H, dark):  # Gauss-Newton on the softened picture, kept near where it was
    t = soft(PIC[i])
    size = np.array([0.04, 0.04, 0.08, 0.25, 0.25, 0.4])
    a = soft(draw(c, X, H, dark))
    e0 = np.abs(a - t).mean()
    for _ in range(3):
        G = np.stack(
            [(soft(draw(c + s, X, H, dark)) - soft(draw(c - s, X, H, dark))).ravel() / 2 for s in np.diag(size)], 1
        )
        r = (t - a).ravel()
        w = 1 / np.maximum(np.abs(r), 6)
        A = (G * w[:, None]).T @ G
        st = np.linalg.solve(A + np.eye(6) * np.trace(A) * 0.003, (G * w[:, None]).T @ r)
        done = False
        for f in (1, 0.4):
            b = soft(draw(c + np.clip(st, -2, 2) * f * size, X, H, dark))
            e = np.abs(b - t).mean()
            if e < e0 - 1e-3:
                c, a, e0, done = c + np.clip(st, -2, 2) * f * size, b, e, True
                break
        if not done:
            break
    return c, e0


def solved():
    import pycolmap

    r = pycolmap.Reconstruction(ROOT + "/build/sfm/tunnel90/0")
    im = sorted(r.images.values(), key=lambda x: x.name)
    Q = np.array([x.cam_from_world().rotation.matrix() for x in im])
    C = np.array([x.projection_center() for x in im])
    up = -Q[:, 1].mean(0)
    up /= np.linalg.norm(up)
    F = Q[:, 2].mean(0)
    F -= up * (F @ up)
    F /= np.linalg.norm(F)
    X = np.cross(up, F)
    X *= np.sign(X @ Q[:, 0].mean(0))
    M = np.stack([X, up, F])
    out = []
    for q, c in zip(Q, C):
        f = M @ q[2]
        x = M @ q[0]
        out.append(
            [
                *(M @ (c - C[0])),
                np.degrees(np.arctan2(f[0], f[2])),
                np.degrees(np.arcsin(f[1])),
                np.degrees(np.arcsin(x[1])),
            ]
        )
    return np.array([int(x.name[:5]) / 25 for x in im]), np.array(out)


def scene(T, X, n, H, dark, cam, used):
    S = 4.0
    D = ROOT + "/build/sheets/"
    os.makedirs(D, exist_ok=True)
    [os.remove(D + f) for f in os.listdir(D) if f.startswith("tunnel_")]
    bay = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.47
    p2 = lambda v: 1 << int(np.ceil(np.log2(max(v, 1))))
    m = (H < 0.93) & (H > 0.12) & (BIN > 2)
    k, c = np.polyfit(BIN[m], H[m], 1)
    near, far = max(0.1, (1 - c) / k), -c / k
    print("haze from %.1f to %.1f" % (near, far))
    heads, flat, up = [], [], []
    for q, (name, (ax, at, (a0, a1), (b0, b1), res)) in enumerate(R.items()):
        h, w = SIZE[q]
        a = X[OFF[q] : OFF[q + 1]].reshape(h, w, 3)
        hole = n[OFF[q] : OFF[q + 1]].reshape(h, w) < 0.02
        if hole.all():
            continue
        j = distance_transform_edt(hole, return_distances=False, return_indices=True)
        a = a[j[0], j[1]]
        cw = np.linspace(0, w - 1, int(np.ceil(w / 250)) + 1).astype(int)
        ch = np.linspace(0, h - 1, int(np.ceil(h / 250)) + 1).astype(int)
        for iw, (w0, w1) in enumerate(zip(cw, cw[1:])):
            for ih, (h0, h1) in enumerate(zip(ch, ch[1:])):
                nm = f"tunnel_{name}_{iw}{ih}"
                b = a[h0 : h1 + 1, w0 : w1 + 1]
                H2, W2 = p2(len(b)), p2(b.shape[1])
                b = np.pad(b, ((0, H2 - len(b)), (0, W2 - b.shape[1]), (0, 0)), mode="edge")
                fx, fy = (2, 1) if ax == 0 else (2, 2)
                H2 //= fy
                W2 //= fx
                b = cv2.resize(b.astype(np.float32), (W2, H2), interpolation=cv2.INTER_AREA)
                g = np.clip(
                    np.floor(b / 8.226 + 0.5 + bay[np.arange(H2) % 4][:, np.arange(W2) % 4][..., None] * 0.6), 0, 31
                ).astype(np.uint16)
                (g[..., 0] | g[..., 1] << 5 | g[..., 2] << 10).astype("<u2").tofile(D + nm + ".raw")
                heads.append(f"sheet {nm} {W2} {H2}")
                su = 14 if ax == 0 else 400
                sv = 14 if ax == 1 else 400
                uu = np.linspace(w0, w1, int(np.ceil((w1 - w0) / su)) + 1).round().astype(int)
                vv = np.linspace(h0, h1, int(np.ceil((h1 - h0) / sv)) + 1).round().astype(int)

                def pt(u, v):
                    p = np.zeros(3)
                    p[ax] = at
                    p[AX[ax][0]] = a0 + (a1 - a0) * u / (w - 1)
                    p[AX[ax][1]] = b0 + (b1 - b0) * v / (h - 1)
                    return "%.3f %.3f %.3f %d %d" % (*(p * S), (u - w0) // fx, (v - h0) // fy)

                for u0, u1 in zip(uu, uu[1:]):
                    for v0, v1 in zip(vv, vv[1:]):
                        (flat if ax == 1 else up).append(
                            f"pane {nm} 0 " + "  ".join(pt(*z) for z in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)))
                        )
    out = (
        [
            "# the dark corridor, made by tools/tunnel.py from the tape: change it there",
            "kind world",
            "time 243.68 253.32",
            "sky %d %d %d" % tuple(np.clip(np.round(dark), 0, 255)),
            f"fog {near * S:.2f} {far * S:.2f}",
            "unlit 1",
            "rows 0 193 4 317",
        ]
        + heads
        + flat
        + ["flat"]
        + up
        + ["path corridor_full.path"]
    )
    open(ROOT + "/scenes/corridor_full.txt", "w").write("\n".join(out) + "\n")
    c = cam.copy()
    c[:, :3] *= S
    c[:, 3] += np.degrees(0.35 / 160)
    c[:, 4] -= np.degrees(0.35 / 160)  # the renderer looks a third of a point beside the middle
    np.savetxt(ROOT + "/scenes/corridor_full.path", np.c_[T, c], fmt="%.4f")
    np.savetxt(ROOT + "/scenes/corridor_full.fitted", T[used], fmt="%.2f")
    print(len(flat) + len(up), "panes")


if __name__ == "__main__":
    if "--scene" in sys.argv:
        z = np.load(ROOT + "/build/hall/tunnel.npz")
        scene(*(z[k] for k in ("T", "X", "n", "H", "dark", "cam", "use")))
        sys.exit()
    T, cam = solved()
    A = video(T[0], T[-1])
    PIC = A[np.clip(np.round((T - T[0]) * 25).astype(int), 0, len(A) - 1)][..., ::-1].astype(np.float32) / np.maximum(
        edge(), 0.8
    )
    use = np.arange(0, len(T), 3)
    cam[:, 4] += np.degrees(np.arctan(-1.4 / 160)) * 0
    dark = np.median(PIC[-30:, 80:108, 135:185].reshape(-1, 3), 0)
    print("dark", dark)
    H = np.interp(BIN, [0, 3, 12], [1, 1, 0.1])
    for rd in range(3):
        X, n = textures(cam, use, H, dark)
        r = [move(cam[i], i, X, H, dark) for i in range(len(T))]
        new = np.array([x[0] for x in r])
        print(
            f"round {rd + 1}: miss {np.mean([x[1] for x in r]):.2f}, moved {np.abs(new - cam)[:, :3].mean():.3f}, {np.abs(new - cam)[:, :3].max():.2f} at most",
            flush=True,
        )
        cam = new
        for _ in range(3):
            X, n = textures(cam, use, H, dark)
            a = np.zeros(len(BIN))
            b = np.zeros(len(BIN))
            for i in use[::2]:
                j, d = look(cam[i])
                m = np.zeros((200, 320), bool)
                m[IN] = 1
                m &= (j >= 0) & (d < 23)
                m[m] = n[j[m]] > 0.05
                x, p, k = X[j[m]] - dark, PIC[i][m] - dark, np.round(d[m] / BIN[1]).astype(int)
                a += np.bincount(k, (x * p).sum(1), len(BIN))[: len(BIN)]
                b += np.bincount(k, (x * x).sum(1), len(BIN))[: len(BIN)]
            H = np.where(b > 1e4, np.clip(a / np.maximum(b, 1), 0, 1.3), H)
            H = H / np.interp(3, BIN, H)
            H[BIN < 2.5] = 1
    X, n = textures(cam, use, H, dark)
    print("haze", dict(zip(BIN[::2].tolist(), H[::2].round(2).tolist())))
    np.savez_compressed(ROOT + "/build/hall/tunnel.npz", T=T, X=X, n=n, H=H, dark=dark, cam=cam, use=use)
    scene(T, X, n, H, dark, cam, use)
