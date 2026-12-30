#!/usr/bin/env python3
"""The dark corridor from shared tiles: each surface of tools/tunnel.py is folded at the distance at which it repeats, so that one tile does for all of it.
usage: tunnel_tiles.py [OUT]   reads build/hall/tunnel.npz, (from tunnel_repeat.py), writes scenes/OUT.txt (corridortiles) and build/sheets/tun8_*.raw. Then tiles8.py OUT corridor.
env ENDOWN=1: the end wall gets a tile of its own"""

import os, sys, numpy as np, cv2

OUT = sys.argv[1] if len(sys.argv) > 1 else "corridortiles"
sys.argv = sys.argv[:1]
import tunnel as t
from tape import ROOT

z = np.load(ROOT + os.environ.get("SOLVED", "/build/hall/tunnel8.npz"))
X, n, H, dark = z["X"], z["n"], z["H"], z["dark"]
D = ROOT + "/build/sheets/"
S = 4.0
WA, WH, FA, FH = map(int, os.environ.get("SIZES", "128,128,64,128").split(","))
ENDOWN = int(os.environ.get("ENDOWN", 1))
EW = EH = 128
HARD = float(os.environ.get("HARD", 1))
names = list(t.R)


def surf(name):  # along the way first, then across; colour, weight, texels to a unit
    q = names.index(name)
    h, w = t.SIZE[q]
    a = X[t.OFF[q] : t.OFF[q + 1]].reshape(h, w, 3).astype(np.float64)
    s = np.minimum(n[t.OFF[q] : t.OFF[q + 1]].reshape(h, w), 0.5) * (n[t.OFF[q] : t.OFF[q + 1]].reshape(h, w) >= 0.02)
    return (a.transpose(1, 0, 2), s.T) if t.R[name][0] != 1 or name.endswith("2") else (a, s)


def fold(parts, p, W):  # parts: (colour, weight, phase in texels); one tile of W columns for a period of p
    top = 0
    bot = 0
    for a, s, f in parts:
        x = (np.arange(len(a)) + 0.5 - f) / p * W - 0.5
        i = np.floor(x).astype(int)
        k = x - i
        for d, g in ((i, 1 - k), (i + 1, k)):
            T = np.zeros((W,) + a.shape[1:])
            B = np.zeros((W, a.shape[1]))
            np.add.at(T, d % W, a * (s * g[:, None])[..., None])
            np.add.at(B, d % W, s * g[:, None])
            top = top + T
            bot = bot + B
    return top / np.maximum(bot, 1e-9)[..., None], bot


def unfold(tile, L, p, f):
    W = len(tile)
    x = (np.arange(L) + 0.5 - f) / p * W - 0.5
    i = np.floor(x).astype(int)
    k = (x - i)[:, None, None]
    return tile[i % W] * (1 - k) + tile[(i + 1) % W] * k


def err(parts, p, W):
    m, _ = fold(parts, p, W)
    e = v = 0
    for a, s, f in parts:
        r = unfold(m, len(a), p, f) - a
        mu = (a * s[..., None]).sum((0, 1)) / s.sum()
        e += (r * r * s[..., None]).sum()
        v += ((a - mu) ** 2 * s[..., None]).sum()
    return e / v


def best(parts, ps, W):  # period, and the phases of all but the first
    r = (9, 0, 0)
    for p in ps:
        for f in np.arange(-3, 4) if len(parts) > 1 else [0]:
            e = err([(a, s, f * (i > 0)) for i, (a, s) in enumerate(parts)], p, 64)
            if e < r[0]:
                r = (e, p, f)
    return r


L, Rr, F, C, E = surf("left"), surf("right"), surf("floor"), surf("ceiling"), surf("end")
ew, pw, fr = best([L, Rr], np.arange(115, 119, 0.5), 64)
print("side walls: left over %.2f, period %.1f, right wall shifted %.0f" % (ew, pw, fr))
ef, pf, _ = best([F], np.arange(115, 119, 0.5), 64)
ec, pc, _ = best([C], [pf], 64)
ee, pe, _ = best([E], np.arange(168, 174, 0.5), 64)
print("floor %.2f at %.1f, ceiling %.2f at %.1f, end %.2f at %.1f" % (ef, pf, ec, pc, ee, pe))
F2, C2 = surf("floor2"), surf("ceiling2")
e2, p2, _ = best([F2], np.arange(18, 90, 0.5), 32)
c2, q2, _ = best([C2], np.arange(18, 90, 0.5), 32)
print("floor2 %.2f at %.1f, ceiling2 %.2f at %.1f" % (e2, p2, c2, q2))


def fill(m, b):  # places never seen: the nearest seen
    from scipy.ndimage import distance_transform_edt

    j = distance_transform_edt(b < 1e-3, return_distances=False, return_indices=True)
    return m[j[0], j[1]]


bay = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.47
heads = []


def save(nm, m):  # m: rows, columns, colour
    h, w = m.shape[:2]
    g = np.clip(np.floor(m / 8.226 + 0.5 + bay[np.arange(h) % 4][:, np.arange(w) % 4][..., None] * 0.6), 0, 31).astype(
        np.uint16
    )
    (g[..., 0] | g[..., 1] << 5 | g[..., 2] << 10).astype("<u2").tofile(D + nm + ".raw")
    heads.append(f"sheet {nm} {w} {h}")


crisp = lambda m: (m + HARD * (m - cv2.GaussianBlur(m, (0, 0), 1.2))).clip(
    0, 250
)  # averaging many pictures takes the edge off the small lights; this puts it back
rs = lambda m, w, h: cv2.resize(m.astype(np.float32), (w, h), interpolation=cv2.INTER_AREA)
wall = fill(*fold([(*L, 0), (*Rr, fr)], pw, WA))
save("tun8_wall", crisp(rs(wall.transpose(1, 0, 2), WA, WH)))
floor = fill(*fold([(*F, 0)], pf, FA))
save("tun8_floor", rs(floor, FH, FA))
ceil = fill(*fold([(*C, 0)], pc, 64))
save("tun8_ceiling", rs(ceil, 128, 64))
if ENDOWN:
    save("tun8_end", crisp(rs(fill(*fold([(*E, 0)], pe, EW)).transpose(1, 0, 2), EW, EH)))
save("tun8_floor2", rs(fill(*fold([(*F2, 0)], p2, 64)).transpose(1, 0, 2), 64, 64))
save("tun8_ceiling2", rs(fill(*fold([(*C2, 0)], q2, 64)).transpose(1, 0, 2), 64, 64))
flat, up = [], []


def lay(
    name, sheet, along, per, W, V, step, cross=1
):  # along: which corner number runs along the way ('u' columns or 'v' rows of the tile); slices of `step` texels
    ax, at, (a0, a1), (b0, b1), res = t.R[name]
    h, w = t.SIZE[names.index(name)]
    N = w if ax != 1 or name.endswith("2") else h
    M = h if N is w else w
    ph = {"right": fr}.get(name, 0)
    cut = np.linspace(0, N, int(np.ceil(N / step)) + 1)
    if cut.max() / per * W > 0 and step > per:
        cut = np.unique(np.r_[[0, N], np.arange(ph % per, N, per)])
    for c0, c1 in zip(cut, cut[1:]):
        k = np.floor(((c0 + c1) / 2 - ph) / per)
        s0, s1 = [((c - ph) / per - k) * W for c in (c0, c1)]
        o = 0 if min(s0, s1) >= 0 else W
        s0, s1 = round(s0 + o), round(s1 + o)
        for c in range(cross):
            r0, r1 = c / cross, (c + 1) / cross
            pts = []
            for cc, s, r in ((c0, s0, r0), (c1, s1, r0), (c1, s1, r1), (c0, s0, r1)):
                p = np.zeros(3)
                p[ax] = at
                al, ac = (0, 1) if N is w else (1, 0)
                rng = [(a0, a1), (b0, b1)]
                e_ = 0.012 * np.sign(rng[ac][1] - rng[ac][0]) * name.endswith("2")
                rng[ac] = (rng[ac][0] - e_, rng[ac][1] + e_)
                p[t.AX[ax][al]] = rng[al][0] + (rng[al][1] - rng[al][0]) * cc / N
                p[t.AX[ax][ac]] = rng[ac][0] + (rng[ac][1] - rng[ac][0]) * r
                v = round(1 + r * (V - 2))
                u, vv = (s, v) if along == "u" else (v, s)
                pts.append("%.3f %.3f %.3f %d %d" % (*(p * S), u, vv))
            (flat if ax == 1 else up).append(f"pane {sheet} 0 " + "  ".join(pts))


lay("floor", "tun8_floor", "v", pf, FA, FH, 14)
lay("ceiling", "tun8_ceiling", "v", pc, 64, 128, 14)
lay("floor2", "tun8_floor2", "u", p2, 64, 64, 900)
lay("ceiling2", "tun8_ceiling2", "u", q2, 64, 64, 900)
lay("left", "tun8_wall", "u", pw, WA, WH, 14)
lay("right", "tun8_wall", "u", pw, WA, WH, 14)
lay("end", "tun8_end" if ENDOWN else "tun8_wall", "u", pe, EW, EH, 900)
old = open(ROOT + "/scenes/corridor_full.txt").read().splitlines()
head = [q for q in old if not q.startswith(("sheet", "pane", "flat", "path", "#"))]
open(ROOT + f"/scenes/{OUT}.txt", "w").write(
    "\n".join(
        ["# the dark corridor from shared tiles, made by tools/tunnel_tiles.py: change it there"]
        + head
        + heads
        + flat
        + ["flat"]
        + up
        + [f"path {OUT}.path"]
    )
    + "\n"
)
print(len(flat) + len(up), "panes")
c = z["cam"].copy()
c[:, :3] *= S
c[:, 3] += np.degrees(0.35 / 160)
c[:, 4] -= np.degrees(0.35 / 160)
np.savetxt(ROOT + f"/scenes/{OUT}.path", np.c_[z["T"], c], fmt="%.4f")
