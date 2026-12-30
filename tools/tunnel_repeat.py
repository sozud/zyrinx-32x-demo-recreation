#!/usr/bin/env python3
"""The corridor's cameras again, against surfaces that must repeat: fold the textures (tunnel_tiles.py's way), unfold them, line up every picture on them, throw the pictures back, and so on.
usage: tunnel_repeat.py [ROUNDS]   reads build/hall/tunnel.npz, writes build/hall/tunnel8.npz. Runs itself in JOBS (6) parts"""

import os, sys, subprocess, numpy as np

A = sys.argv[1:]
sys.argv = sys.argv[:1]
import tunnel as t
from tape import ROOT, edge, video

D = ROOT + "/build/hall/"
names = list(t.R)
JOBS = int(os.environ.get("JOBS", 6))


def pictures(T):
    V = video(T[0], T[-1])
    return V[np.clip(np.round((T - T[0]) * 25).astype(int), 0, len(V) - 1)][..., ::-1].astype(np.float32) / np.maximum(
        edge(), 0.8
    )


if A and A[0] == "part":
    k = int(A[1])
    z = np.load(D + "repeat_in.npz")
    t.PIC = pictures(z["T"])
    I = np.arange(k, len(z["T"]), JOBS)
    r = [t.move(z["cam"][i], i, z["X"], z["H"], z["dark"]) for i in I]
    np.savez(D + f"repeat_{k}.npz", I=I, cam=[x[0] for x in r], e=[x[1] for x in r])
    sys.exit()


def get(X, n, name):
    q = names.index(name)
    h, w = t.SIZE[q]
    a = X[t.OFF[q] : t.OFF[q + 1]].reshape(h, w, 3).astype(np.float64)
    s = n[t.OFF[q] : t.OFF[q + 1]].reshape(h, w)
    s = np.minimum(s, 0.5) * (s >= 0.02)
    return (a, s) if name in ("floor", "ceiling") else (a.transpose(1, 0, 2), s.T)


def put(X, name, a):
    q = names.index(name)
    X[t.OFF[q] : t.OFF[q + 1]] = (a if name in ("floor", "ceiling") else a.transpose(1, 0, 2)).reshape(-1, 3)


def fold(parts, p, W=120):
    top = np.zeros((W,) + parts[0][0].shape[1:])
    bot = np.zeros(top.shape[:2])
    for a, s, f in parts:
        x = (np.arange(len(a)) + 0.5 - f) / p * W - 0.5
        i = np.floor(x).astype(int)
        k = x - i
        for d, g in ((i, 1 - k), (i + 1, k)):
            np.add.at(top, d % W, a * (s * g[:, None])[..., None])
            np.add.at(bot, d % W, s * g[:, None])
    m = top / np.maximum(bot, 1e-9)[..., None]
    e = v = 0
    out = []
    for a, s, f in parts:
        x = (np.arange(len(a)) + 0.5 - f) / p * W - 0.5
        i = np.floor(x).astype(int)
        k = (x - i)[:, None, None]
        b = m[i % W] * (1 - k) + m[(i + 1) % W] * k
        mu = (a * s[..., None]).sum((0, 1)) / s.sum()
        e += ((b - a) ** 2 * s[..., None]).sum()
        v += ((a - mu) ** 2 * s[..., None]).sum()
        out.append(b)
    return e / v, out


if __name__ == "__main__":
    z = np.load(D + "tunnel.npz")
    T, X, n, H, dark, cam, use = (z[k] for k in ("T", "X", "n", "H", "dark", "cam", "use"))
    t.PIC = pictures(T)
    print(len(T), "pictures", flush=True)
    p, fr = 117.0, 0.0
    for rd in range(int(A[0]) if A else 4):
        L, R, F, C, E = (get(X, n, k) for k in ("left", "right", "floor", "ceiling", "end"))
        c = []
        for q in np.arange(p - 3, p + 3.1, 0.5):
            for f in np.arange(fr - 4, fr + 4.1, 1):
                c.append((fold([(*L, 0), (*R, f)], q, 60)[0] + fold([(*F, 0)], q, 60)[0], q, f))
        _, p, fr = min(c)
        ew, (l, r) = fold([(*L, 0), (*R, fr)], p)
        ef, (fl,) = fold([(*F, 0)], p)
        ec, (ce,) = fold([(*C, 0)], p)
        pe = min((fold([(*E, 0)], q, 60)[0], q) for q in np.arange(165, 178, 0.5))[1]
        ee, (en,) = fold([(*E, 0)], pe)
        print(
            "round %d: period %.1f, right wall %+.0f; left over: walls %.2f floor %.2f ceiling %.2f end %.2f (%.1f)"
            % (rd + 1, p, fr, ew, ef, ec, ee, pe),
            flush=True,
        )
        X = X.copy()
        for name, a in zip(("left", "right", "floor", "ceiling", "end"), (l, r, fl, ce, en)):
            put(X, name, a)
        np.savez(D + "repeat_in.npz", T=T, X=X, H=H, dark=dark, cam=cam)
        J = [
            subprocess.Popen(
                [sys.executable, __file__, "part", str(k)],
                env=dict(os.environ, OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1"),
            )
            for k in range(JOBS)
        ]
        assert not any([j.wait() for j in J])
        new = cam.copy()
        e = np.zeros(len(T))
        for k in range(JOBS):
            y = np.load(D + f"repeat_{k}.npz")
            new[y["I"]] = y["cam"]
            e[y["I"]] = y["e"]
            os.remove(D + f"repeat_{k}.npz")
        print(
            "   miss %.2f, moved %.3f, %.2f at most"
            % (e.mean(), np.abs(new - cam)[:, :3].mean(), np.abs(new - cam)[:, :3].max()),
            flush=True,
        )
        cam = new
        X, n = t.textures(cam, use, H, dark)
        X = X.astype(np.float32)
        np.savez_compressed(D + "tunnel8.npz", T=T, X=X, n=n, H=H, dark=dark, cam=cam, use=use)
    os.remove(D + "repeat_in.npz")
