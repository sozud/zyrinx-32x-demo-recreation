"""The canyon with new ground: canyon_quads.py's quads, a dozen tiles of 32 x 32 (canyon_samples.py), light at the corners fitted to the tape. Writes scenes/canyonew.txt; gate, well, cave door and sun are scenes/canyon.txt's own"""

import os, collections, scipy.sparse as sp, scipy.sparse.linalg as sl
from canyon_samples import *

PICK = {"g": [8, 9, 13, 15], "v": [2, 1], "p": [0, 4], "r": [1, 2], "c": [1, 4, 11]}
CON = {"g": 1.1, "v": 1.5, "p": 1.25, "r": 1.15, "c": 1.15}
G = {k: np.ones(3) for k in "gvprwco"}
if os.path.exists(ROOT + "/build/canyon_gain.npy"):
    G, CON = np.load(ROOT + "/build/canyon_gain.npy", allow_pickle=True)
S = np.load(ROOT + "/build/canyon_samples.npz")
KIND = S["kind"].copy()
LW = np.array([0.3, 0.59, 0.11])
nb = collections.defaultdict(list)
for q, c in enumerate(Q):
    for i in range(4):
        nb[frozenset((c[i], c[(i + 1) % 4]))].append((q, i))
near = [
    [(o, i, j) for i in range(4) for o, j in nb[frozenset((c[i], c[(i + 1) % 4]))] if o != q] for q, c in enumerate(Q)
]
for _ in range(12):  # those too dark to tell: as their neighbours, but the grass doesn't spread
    for q in np.nonzero(KIND == "?")[0]:
        c = collections.Counter(k if k not in "vrw" else "g" for k in (KIND[o] for o, _, _ in near[q]) if k != "?")
        if c:
            KIND[q] = c.most_common(1)[0][0]
KIND[KIND == "?"] = "g"
for _ in range(2):  # a lone one between others gives way
    N_ = KIND.copy()
    for q in range(len(Q)):
        c = collections.Counter(KIND[o] for o, _, _ in near[q])
        k, n = c.most_common(1)[0]
        if n >= 3 and c[KIND[q]] == 0:
            N_[q] = k
    KIND = N_
# which way round: from quad to quad the same, as far as it goes
turn = -np.ones(len(Q), int)
for q0 in range(len(Q)):
    if turn[q0] >= 0:
        continue
    turn[q0] = 0
    todo = collections.deque([q0])
    while todo:
        q = todo.popleft()
        for o, i, j in near[q]:
            if turn[o] < 0:
                turn[o] = (j - (i - turn[q] + 2)) % 4
                todo.append(o)
Q = np.array([np.roll(c, -t) for c, t in zip(Q, turn)])
patch = D_PATCH = np.array([np.rot90(p, t) for p, t in zip(D["patch"], turn)])
if not os.path.exists(ROOT + "/build/canyon_picked.npz"):
    np.savez(ROOT + "/build/canyon_picked.npz", **{k: S[k][p] for k, p in PICK.items()})
SRC = np.load(ROOT + "/build/canyon_picked.npz")  # chosen by eye out of canyon_samples.png, and kept


# tiles that go on into themselves
def cut(A, B):  # A over B, 8 wide: where to change over, along the first axis
    e = ((A - B) ** 2).sum(-1)
    c = e.copy()
    for y in range(1, len(c)):
        c[y] += np.minimum(np.minimum(c[y - 1], np.r_[1e9, c[y - 1, :-1]]), np.r_[c[y - 1, 1:], 1e9])
    x = int(c[-1].argmin())
    m = np.zeros(e.shape, np.float32)
    for y in range(len(c) - 1, -1, -1):
        m[y, : x + 1] = 1
        x = min(
            max(x + int(np.argmin([c[y - 1, k] if 0 <= k < c.shape[1] else 1e9 for k in (x - 1, x, x + 1)])) - 1, 0),
            c.shape[1] - 1,
        )
    return cv2.GaussianBlur(m, (3, 3), 0.6)[..., None]


def wrap(a):
    for _ in range(2):
        m = cut(a[:, 32:], a[:, :8])
        a = np.concatenate([a[:, 32:] * m + a[:, :8] * (1 - m), a[:, 8:32]], 1).transpose(1, 0, 2)
    return a


hue = {}
tone = D["tone"]
lum = tone @ LW
for k in "gvprco":
    i = np.nonzero((S["kind"] == k) & (lum > 42))[0]
    hue[k] = np.median(tone[i] / lum[i, None], 0)
hue["w"] = np.array([1.09, 0.955, 0.96])
for k in hue:
    hue[k] = hue[k] / (hue[k] @ LW) * G[k]
tiles = {}
for k, pk in PICK.items():
    first = None
    pk = range(len(pk))
    for n, j in enumerate(pk):
        a = SRC[k][j]
        l = a @ LW
        a = a / cv2.GaussianBlur(l, (0, 0), 9, borderType=cv2.BORDER_REFLECT)[..., None]
        a = wrap(a.astype(np.float32))
        a = a / a.mean((0, 1))
        y = (a @ LW)[..., None]
        a = 1 + (y - 1) * CON[k] / max(y.std() / 0.16, 0.6) + (a - y) * 0.8
        if first is None:
            first = a
        else:
            y, x = np.mgrid[:32, :32] - 15.5
            r = np.maximum(abs(x), abs(y)) + 2 * np.sin(np.arctan2(y, x) * 5 + n)
            m = np.clip((13.5 - r) / 2, 0, 1)[..., None]
            a = a * m + first * (1 - m)  # the same border
        tiles[k + str(n)] = np.clip(a, 0.5 if k != "r" else 0.3, 2.6) * hue[k]
for n in (0, 1):
    tiles[f"o{n}"] = tiles[f"g{n + 1}"] / hue["g"] * hue["o"]
    tiles[f"w{n}"] = tiles[f"p{n}"] / hue["p"] * hue["w"]
rng = np.random.default_rng(5)
x = np.arange(32)
base = 17 + 3 * np.sin(x * 2 * np.pi / 32) + np.repeat(rng.permutation([-4, 4, -2, 5, -5, 2, 4, -4]), 4) * 0.8
y = np.arange(32)[:, None]
m = np.clip((base - y) / 1.5 + 0.5, 0, 1)[..., None]
rim = np.exp(-(((y - base - 2) / 2.0) ** 2))[..., None]
sh = np.exp(-(((y - base - 6) / 2.0) ** 2))[..., None]
tiles["t0"] = (tiles["v0"] * m + tiles["p0"] * (1 - m)) * (
    1 + 0.45 * rim * (np.repeat(np.arange(8) % 2, 4)[None, :, None]) - 0.35 * sh
)  # grass above, its ragged edge, rock below
# light: at each corner, so that the quads' own brightness comes nearest the tape's
B = 4
g = (np.arange(B) + 0.5) / B
gu, gv = np.meshgrid(g, g)
W4 = np.stack([(1 - gu) * (1 - gv), gu * (1 - gv), gu * gv, (1 - gu) * gv], -1).reshape(-1, 4)
rows, cols, val, rhs = [], [], [], []
n = 0
for q in range(len(Q)):
    if D["best"][q, 0] <= 0 and np.isnan(lum[q]):
        continue
    if D["best"][q, 0] > 25:
        b = cv2.resize(patch[q] @ LW, (B, B), interpolation=cv2.INTER_AREA).reshape(-1)
        b = b * (0.5 + 0.5 * lum[q] / max(b.mean(), 2))
        w = min(D["best"][q, 0], 900) ** 0.5 / 10
    else:
        b = np.full(B * B, lum[q])
        w = 0.5
    sky_ = cv2.resize(D_PATCH[q], (B, B), interpolation=cv2.INTER_AREA).reshape(-1, 3)
    sky_ = (
        (sky_ @ LW > 66) & (sky_[:, 2] > sky_[:, 0] - 6)
        if D["best"][q, 0] > 25
        else np.full(B * B, bool(lum[q] > 66 and tone[q, 2] > tone[q, 0] - 6))
    )
    for i in np.nonzero(~sky_)[0]:
        rows += [n] * 4
        cols += list(Q[q])
        val += list(W4[i] * w)
        rhs.append(np.clip(b[i], 0, 105) * w)
        n += 1
for e, c in nb.items():
    a, b = tuple(e)
    rows += [n, n]
    cols += [a, b]
    val += [0.7, -0.7]
    rhs.append(0)
    n += 1
L = sl.lsqr(sp.csr_matrix((val, (rows, cols)), (n, len(V))), np.array(rhs), iter_lim=600)[0]
L = np.clip(L, 0, None)
TOP = 92.0
print("light", np.percentile(L, [1, 10, 50, 90, 99]).round())
# the palette, the tiles, the scene
names = sorted(tiles)
A = np.concatenate([np.clip(tiles[k] * TOP, 0, 250).reshape(-1, 3) for k in names]).astype(np.float32)
cv2.setRNGSeed(1)
_, ix, c = cv2.kmeans(A, 128, None, (3, 60, 0.1), 3, cv2.KMEANS_PP_CENTERS)
c = np.clip((c / 8.226).round(), 0, 31).astype(int)
F = ROOT + "/build/sheets/canyonew"
(c[:, 0] | c[:, 1] << 5 | c[:, 2] << 10).astype("<u2").tofile(F + ".pal")
for k, a in zip(names, ix.reshape(-1, 32, 32)):
    (a * 2 - 128).astype(np.int8).tofile(F + f"_{k}.t8")
cv2.imwrite(
    ROOT + "/build/canyon_tiles.png",
    cv2.resize(
        np.concatenate([np.tile(np.clip(tiles[k] * TOP, 0, 255), (2, 2, 1)) for k in names], 1)[..., ::-1].astype(
            np.uint8
        ),
        None,
        fx=2,
        fy=2,
        interpolation=cv2.INTER_NEAREST,
    ),
)
O = open(ROOT + "/scenes/canyon.txt").read().splitlines()
out = [
    "# the canyon with new ground: even quads, a dozen tiles, light at the corners. Made by tools/canyon_new.py; canyon.txt is the one before",
    "kind world",
] + [l for l in O[:20] if l.split() and l.split()[0] in ("time", "sky", "rows", "fog", "split", "sheet", "sunat")]
used = " ".join(O[1588:])
out = (
    [l for l in out if not l.startswith("sheet") or l.split()[1] in used]
    + ["palette canyonew 128 haze"]
    + [f"tile canyonew_{k} 32 32" for k in names]
    + ["# part land"]
)
cnt = collections.Counter()
for q in range(len(Q)):
    if not keep[q]:
        continue
    k = KIND[q]
    uv = [(0, 0), (63, 0), (63, 63), (0, 63)]
    c = Q[q]
    if k == "v":
        low = (
            [
                (V[c[[i, (i + 1) % 4]], 1].mean(), i)
                for o, i, j in near[q]
                for i in [next(i for i in range(4) if {c[i], c[(i + 1) % 4]} == set(Q[q]) & set(Q[o]))]
                if KIND[o] in "gpo"
            ]
            if near[q]
            else []
        )
        if low:
            i = min(low)[1]
            k = "t"
            uv = [
                ((0, 0), (63, 0), (63, 31), (0, 31))[(a - i + 2) % 4] for a in range(4)
            ]  # its lower side is where the grass ends
    n = 0 if k == "t" else int(rng.integers(len(PICK[k] if k not in "wo" else (0, 1))))
    cnt[k] += 1
    out.append(
        f"lit canyonew_{k}{n} 0 "
        + "  ".join("%.3f %.3f %.3f %d %d %d" % (*V[a], *w, min(250, max(3, L[a] / TOP * 255))) for a, w in zip(c, uv))
    )


def joined(a, b, ax):  # posts and bars in one piece from end to end
    F = [np.array(l.split()[2:], float).reshape(4, 6) for l in O[a:b] if l.startswith("shaded")]
    P = np.concatenate(F)[:, ax]
    lo, hi = P.min(), P.max()
    r = []
    oth = [i for i in range(3) if i != ax]
    A = [f for f in F if abs(f[:, ax].min() - lo) < 0.01 and np.ptp(f[:, ax]) > 0.1]
    Z = [f for f in F if abs(f[:, ax].max() - hi) < 0.01 and np.ptp(f[:, ax]) > 0.1]
    for f in A:
        g = f.copy()
        up = f[:, ax] > f[:, ax].mean()
        E_ = np.concatenate(Z)
        for i in np.nonzero(up)[0]:
            c = E_[np.abs(E_[:, ax] - hi) < 0.01]
            m = Z[int(np.argmin([np.linalg.norm(z[:, oth].mean(0) - f[:, oth].mean(0)) for z in Z]))]
            m = m[np.abs(m[:, ax] - hi) < 0.01]
            g[i] = m[np.argmin(np.linalg.norm(m[:, oth] - f[i, oth], axis=1))]
        r.append("shaded 20 " + "  ".join("%.3f %.3f %.3f %d %d %d" % tuple(c) for c in g))
    return r


out += (
    [O[1588]] + joined(1588, 1613, 1) + [O[1613]] + joined(1613, 1638, 1) + [O[1638]] + joined(1638, 1667, 2) + O[1667:]
)
open(ROOT + "/scenes/canyonew.txt", "w").write("\n".join(out) + "\n")
np.save(ROOT + "/build/canyon_kind.npy", KIND)
print(dict(cnt), len(names), "tiles")
