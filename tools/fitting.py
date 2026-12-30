"""The engine under objects.py and road.py. A scene is a list of named things whose sizes and places are numbers; in every picture the things' own visible
edges are looked for on the tape, with the light side on the right hand, and the numbers and the camera are moved together until they lie on them."""

import time, cv2, numpy as np
from tape import ROOT, FOCAL, video

t0 = time.time()
GREY = [0.3, 0.59, 0.11]


def source(scene):
    return open(f"{ROOT}/scenes/{scene}.txt").read().splitlines()


def materials(L):
    return {l.split()[1]: np.array(l.split()[2:5], float) @ GREY for l in L if l.startswith("mat ")}


def parse(L, MAT):
    part = ""
    out = []
    for l in L:
        w = l.split()
        if l.startswith("# part "):
            part = l[7:]
        elif w[0] == "poly":
            out.append((part, MAT[w[1]], int(w[2])))
    return out


def fit(
    scene,
    q0,
    build,
    start,
    span,
    SRC,
    title,
    before=(),
    after=(),
    every=3,
    far=1e9,
    base=0,
    write=False,
    loose=1,
    warp=(),
    rounds=(8, 8, 7, 6, 6, 5, 5, 4, 4, 4, 3, 3),
):
    """q0: name -> (value, how far it may be off); build: numbers -> the scene file's lines; start: the solved camera's path; every: use each n-th picture;
    warp: times at which the path may be too small or too large by exp(scale_i): a camera alone loses the scale on a long way, things of a known size keep it"""
    before, after, fn = list(before), list(after), f"{ROOT}/scenes/{scene}.txt"
    MAT = materials(SRC)
    SKY = next(np.array(l.split()[1:4], float) for l in SRC if l.startswith("sky ")) @ GREY
    N = list(q0)
    q = np.array([q0[n][0] for n in N], float)
    sig = np.array([q0[n][1] for n in N], float)
    corners = lambda q: np.concatenate(
        [np.array(l.split()[3:], float).reshape(-1, 3) for l in build(q) if l.startswith("poly")]
    )
    INFO = [("road", MAT["road"], 0)] + parse(build(q), MAT)
    sizes = [4] + [len(l.split()[3:]) // 3 for l in build(q) if l.startswith("poly")]
    at = np.cumsum([0] + sizes)
    ROAD = np.array([[-150, base, -260], [-150, base, 90], [90, base, 90], [90, base, -260.0]])
    verts = lambda q: np.vstack([ROAD, corners(q)])
    # --- the camera: the solved path, and a small correction for every picture used
    K = np.loadtxt(start)
    K = K[(K[:, 0] > span[0]) & (K[:, 0] < span[1])]
    y, pi, r = np.radians(K[:, 4:7]).T
    z0 = 0 * y
    R = np.stack([np.cos(y), z0, -np.sin(y)], 1)
    Up = np.stack([-np.sin(y) * np.sin(pi), np.cos(pi), -np.cos(y) * np.sin(pi)], 1)
    F = np.stack([np.sin(y) * np.cos(pi), np.sin(pi), np.cos(y) * np.cos(pi)], 1)
    cr, sr = np.cos(r)[:, None], np.sin(r)[:, None]
    M0 = np.stack([R * cr + Up * sr, Up * cr - R * sr, F], 1)
    TC = K[:, 1:4]

    def where(q):  # the path with its scale put right, counted back from its end, which is already in place
        if not warp:
            return TC
        s = np.exp(np.interp(K[:, 0], warp, [q[N.index(f"scale_{i}")] for i in range(len(warp))]))
        d = np.diff(TC, axis=0) * ((s[1:] + s[:-1]) / 2)[:, None]
        return np.vstack([TC[-1] - np.cumsum(d[::-1], 0)[::-1], TC[-1:]])

    use = np.arange(0, len(K), every)
    V = video(K[0, 0], K[-1, 0])
    idx = np.clip(np.round((K[:, 0] - K[0, 0]) * 25).astype(int), 0, len(V) - 1)
    PIC = [cv2.GaussianBlur(cv2.cvtColor(V[idx[i]], cv2.COLOR_BGR2GRAY), (0, 0), 0.8).astype(np.float32) for i in use]
    J = np.zeros((len(use), 6))

    def turn(j):
        a, b, c = np.moveaxis(np.radians(j[..., :3]), -1, 0)
        o = np.zeros(j.shape[:-1] + (3, 3))
        o[..., 0, 1], o[..., 0, 2], o[..., 1, 0], o[..., 1, 2], o[..., 2, 0], o[..., 2, 1] = c, -a, -c, -b, a, b
        I = np.eye(3)
        A = I + o
        u, _, v = np.linalg.svd(A)
        return u @ v

    gx, gy = np.meshgrid(np.arange(320) + 0.5 - 160, 100 - np.arange(200) - 0.5)
    ray = np.stack([gx / FOCAL, gy / FOCAL, 0 * gx + 1], -1).astype(np.float32)
    NEAR = 0.3

    def clip(c):
        o = []
        for i in range(len(c)):
            s, e = c[i - 1], c[i]
            if (s[2] > NEAR) != (e[2] > NEAR):
                o.append(s + (e - s) * (NEAR - s[2]) / (e[2] - s[2]))
            if e[2] > NEAR:
                o.append(e)
        return np.array(o)

    def measure(
        q, J, reach
    ):  # where each thing's visible edges are on the tape: rows of (picture, corner, corner, part of the way, u, v, normal, distance, thing)
        X = verts(q)
        C0 = where(q)
        T = turn(J)
        out = []
        for k, i in enumerate(use):
            M = T[k] @ M0[i]
            cam = (X - C0[i] - J[k, 3:]) @ M.T
            depth = np.full((200, 320), 1e9, np.float32)
            shade = np.full((200, 320), SKY, np.float32)
            for n, (part, m, b) in enumerate(INFO):
                c = clip(cam[at[n] : at[n + 1]])
                if len(c) < 3:
                    continue
                p = np.stack([160 + FOCAL * c[:, 0] / c[:, 2], 100 - FOCAL * c[:, 1] / c[:, 2]], 1)
                lo = np.floor(p.min(0)).astype(int).clip(0, [320, 200])
                hi = (np.ceil(p.max(0)).astype(int) + 1).clip(0, [320, 200])
                if (hi <= lo).any():
                    continue
                w = np.zeros((200, 320), np.uint8)
                cv2.fillPoly(w, [np.int32(np.clip(p, -9999, 9999) * 16)], 1, shift=4)
                s = np.s_[lo[1] : hi[1], lo[0] : hi[0]]
                e = np.linalg.svd(c - c.mean(0))[2][2].astype(np.float32)
                d = ray[s] @ e
                z = np.where(np.abs(d) > 1e-6, (c.mean(0) @ e) / np.where(np.abs(d) > 1e-6, d, 1), 1e9) * (1 - 5e-5 * b)
                w = (w[s] > 0) & (z > 0) & (z < depth[s])
                depth[s][w] = z[w]
                shade[s][w] = m
            near = cv2.dilate(depth, np.ones((3, 3)))
            soft = cv2.GaussianBlur(shade, (0, 0), 0.8)
            for n, (part, m, b) in enumerate(INFO[1:], 1):
                for j in range(at[n], at[n + 1]):
                    a, e = j, j + 1 if j + 1 < at[n + 1] else at[n]
                    s, t = cam[a], cam[e]
                    w0, w1 = 0.0, 1.0
                    if max(s[2], t[2]) < NEAR:
                        continue
                    if s[2] < NEAR:
                        w0 = (NEAR - s[2]) / (t[2] - s[2])
                    if t[2] < NEAR:
                        w1 = (NEAR - s[2]) / (t[2] - s[2])
                    ss, tt = s + (t - s) * w0, s + (t - s) * w1
                    pu, pv = (np.array([160 + FOCAL * c[0] / c[2], 100 - FOCAL * c[1] / c[2]]) for c in (ss, tt))
                    l = np.linalg.norm(pv - pu)
                    if l < 5:
                        continue
                    x = (np.arange(int(min(l, 1600) / 5)) + 0.5) / int(min(l, 1600) / 5)
                    p = pu + (pv - pu) * x[:, None]
                    f = (x / tt[2]) / ((1 - x) / ss[2] + x / tt[2])
                    z = ss[2] + (tt[2] - ss[2]) * f
                    ok = (z < far) & (p > 5).all(1) & (p[:, 0] < 315) & (p[:, 1] < 195)
                    if not ok.any():
                        continue
                    p, f, z = p[ok], f[ok], z[ok]
                    ok = z * (1 - 5e-5 * b) < near[p[:, 1].astype(int), p[:, 0].astype(int)] * 1.01
                    if not ok.any():
                        continue
                    p, f = p[ok], f[ok]
                    u = (pv - pu) / l
                    nn = np.array([-u[1], u[0]])
                    o = np.arange(-reach - 1.5, reach + 1.6, 0.5)
                    samp = lambda im, o: (
                        sum(
                            cv2.remap(
                                im,
                                np.float32(p[:, :1] + nn[0] * o + u[0] * h - 0.5),
                                np.float32(p[:, 1:] + nn[1] * o + u[1] * h - 0.5),
                                cv2.INTER_LINEAR,
                                borderMode=cv2.BORDER_REPLICATE,
                            )
                            for h in (-2, 0, 2)
                        )
                        / 3
                    )
                    want = samp(soft, np.array([-1.5, 1.5]))
                    want = want[:, 1] - want[:, 0]
                    g = samp(PIC[k], o)
                    d = (g[:, 4:] + g[:, 3:-1] - g[:, 1:-3] - g[:, :-4]) / 2
                    oo = o[2:-2]
                    val = d * np.sign(want)[:, None] * (1 - np.abs(oo) / (2.2 * reach))
                    b_ = val.argmax(1)
                    v = val[np.arange(len(p)), b_]
                    ok = (np.abs(want) > 3) & (v > np.maximum(2.2, 0.25 * np.abs(want))) & (b_ > 0) & (b_ < len(oo) - 1)
                    for r_ in np.nonzero(ok)[0]:
                        c = b_[r_]
                        y0, y1, y2 = val[r_, c - 1 : c + 2]
                        out.append(
                            (
                                k,
                                a,
                                e,
                                w0 + (w1 - w0) * f[r_],
                                *p[r_],
                                *nn,
                                oo[c] + 0.25 * (y0 - y2) / (y0 - 2 * y1 + y2 - 1e-9),
                                n,
                            )
                        )
        return np.array(out)

    def resid(X, T, J, S, C0):
        k = S[:, 0].astype(int)
        P = X[S[:, 1].astype(int)] * (1 - S[:, 3:4]) + X[S[:, 2].astype(int)] * S[:, 3:4]
        i = use[k]
        c = np.einsum("nij,nj->ni", T[k] @ M0[i], P - C0[i] - J[k, 3:])
        z = np.maximum(c[:, 2], 0.1)
        return (
            (160 + FOCAL * c[:, 0] / z - S[:, 4]) * S[:, 6] + (100 - FOCAL * c[:, 1] / z - S[:, 5]) * S[:, 7] - S[:, 8]
        )

    def report(q, J, reach=8):
        S = measure(q, J, reach)
        e = np.abs(S[:, 8])
        n = S[:, 9].astype(int)
        parts = np.array([INFO[i][0] for i in n])
        print(f"  {len(S)} places, middle {np.median(e):.2f} px, within 1 px {np.mean(e < 1) * 100:.0f}%")
        for p in dict.fromkeys(i[0] for i in INFO[1:]):
            m = parts == p
            if m.any():
                print(
                    f"    {p:<26}{m.sum():>6} places  middle {np.median(e[m]):.2f}  worst tenth {np.percentile(e[m], 90):.2f}"
                )

    print("before:")
    report(q, J)
    js = np.array([0.5, 0.5, 0.5, 0.3, 0.3, 0.3]) * loose
    nq, nj = len(q), J.size
    for rd, reach in enumerate(rounds):
        S = measure(q, J, reach)
        k = S[:, 0].astype(int)
        for _ in range(2):
            X, T = verts(q), turn(J)
            r0 = resid(X, T, J, S, where(q))
            w = 1 / (1 + (r0 / 1.2) ** 2)
            A = np.zeros((len(S), nq))
            for i in range(nq):
                d = q.copy()
                d[i] += 0.01
                A[:, i] = (resid(verts(d), T, J, S, where(d)) - r0) / 0.01
            B = np.zeros((len(S), 6))
            for i in range(6):
                d = J.copy()
                d[:, i] += 0.01
                B[:, i] = (resid(X, turn(d), d, S, where(q)) - r0) / 0.01
            H = np.zeros((nq + nj, nq + nj))
            g = np.zeros(nq + nj)
            H[:nq, :nq] = (A * w[:, None]).T @ A
            g[:nq] = (A * w[:, None]).T @ r0
            for f in range(len(use)):
                m = k == f
                s = slice(nq + 6 * f, nq + 6 * f + 6)
                Bw = B[m] * w[m, None]
                H[s, s] += Bw.T @ B[m]
                c = A[m].T @ Bw
                H[:nq, s] += c
                H[s, :nq] += c.T
                g[s] += Bw.T @ r0[m]
            pr = 30 / sig**2 / 9
            H[np.arange(nq), np.arange(nq)] += pr
            g[:nq] += pr * (q - np.array([q0[n][0] for n in N]))
            D = np.arange(nj) + nq
            pj = np.tile(4 / js**2, len(use))
            H[D, D] += pj
            g[nq:] += pj * J.ravel()
            sm = np.tile(25 / (js / loose**0.5) ** 2, len(use) - 1)
            a, b = D[:-6], D[6:]
            dj = (J[1:] - J[:-1]).ravel()
            H[a, a] += sm
            H[b, b] += sm
            H[a, b] -= sm
            H[b, a] -= sm
            g[a] -= sm * dj
            g[b] += sm * dj
            st = -np.linalg.solve(H, g)
            q = q + st[:nq]
            J = J + st[nq:].reshape(J.shape)
        print(
            f"round {rd + 1}, reach {reach}: {len(S)} places, middle miss {np.median(np.abs(resid(verts(q), turn(J), J, S, where(q)))):.2f} px, {time.time() - t0:.0f} s",
            flush=True,
        )
    print("after:")
    report(q, J)
    print("  ".join(f"{n} {v:.2f}" for n, v in zip(N, q) if "_" not in n))
    print("camera corrections, at most:", np.round(np.abs(J).max(0), 2))
    if write:
        np.savetxt(
            f"{ROOT}/scenes/{scene}.fitted", K[use, 0], fmt="%.2f"
        )  # the pictures the fit has seen: compare.py scores the others apart
        head = [l for l in SRC if l.split()[:1] and l.split()[0] in ("kind", "time", "unlit", "sky", "fog", "mat")]
        open(fn, "w").write("\n".join([title] + head + before + build(q) + after + [f"path {scene}.path"]) + "\n")
        from scipy.interpolate import interp1d

        full = interp1d(use, J, axis=0, fill_value="extrapolate")(np.arange(len(K)))
        M = turn(full) @ M0
        f, ri, C = M[:, 2], M[:, 0], where(q) + full[:, 3:]
        ya = np.unwrap(np.arctan2(f[:, 0], f[:, 2]))
        pt = np.arcsin(f[:, 1])
        fl = np.stack([np.cos(ya), 0 * ya, -np.sin(ya)], 1)
        u = np.stack([-np.sin(ya) * np.sin(pt), np.cos(pt), -np.cos(ya) * np.sin(pt)], 1)
        np.savetxt(
            f"{ROOT}/scenes/{scene}.path",
            np.c_[K[:, 0], C, np.degrees(np.stack([ya, pt, np.arctan2((ri * u).sum(1), (ri * fl).sum(1))], 1))],
            fmt="%.3f",
        )
    return dict(zip(N, q))
