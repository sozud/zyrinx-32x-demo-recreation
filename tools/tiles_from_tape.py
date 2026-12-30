#!/usr/bin/env python3
"""A scene's texture tiles, from nothing but the scene's files and the tape. The same input always gives the same tiles.
usage: tiles_from_tape.py SCENE [PICTURES [CLOSE]]    writes build/sheets/*.t8 and the scene's .pal (canyonsix4's palette is read from scenes/canyonsix4.colours: 8 rows of 16)
The renderer itself says which texel each point of the screen shows: the scene is drawn with tiles that hold one binary digit of the texel's number, black or white. Then each texel is what suits all tape
pictures best that show it; in a few rounds the drawn picture is blurred as the tape is and the difference given back.
CLOSE, for a scene with close-ups: pictures count by how large they show a tile, to that power (with 5 a close-up outweighs all distant views), each is moved by a point or so to lie exactly on the drawn one,
and the sharpening is held back. Without it all pictures count the same."""

import os, re, subprocess, sys, tempfile, numpy as np, cv2
from concurrent.futures import ThreadPoolExecutor
from tape import ROOT, video, edge

cv2.setNumThreads(1)
NAME = sys.argv[1]
N = int(sys.argv[2]) if len(sys.argv) > 2 else 90
CLOSE = float(sys.argv[3]) if len(sys.argv) > 3 else 0
ROUNDS = 8
EDGE = 2
BEYOND = 0.3
BLUR = (1.1, 0.5)
text = open(f"{ROOT}/scenes/{NAME}.txt").read()
t0, t1 = map(float, re.search(r"^time (\S+) (\S+)", text, re.M).groups())
PAL = re.search(r"^palette (\S+)", text, re.M)[1]
TILES = [(a, int(w), int(h)) for a, w, h in re.findall(r"^tile (\S+) (\d+) (\d+)", text, re.M)]
SHADES = os.path.exists(f"{ROOT}/scenes/{PAL}.colours")  # tiles of 16 shades, coloured by the corners
at = np.cumsum([0] + [w * h for _, w, h in TILES])
TOTAL = at[-1]
group = np.zeros(TOTAL, int)
if SHADES:
    colours = np.loadtxt(f"{ROOT}/scenes/{PAL}.colours", dtype=int).reshape(128, 3)
    GROUP = {l.split()[2]: int(l.split()[3]) for l in open(f"{ROOT}/scenes/{PAL}.colours") if l.startswith("# tile")}
    for (a, _, _), i, j in zip(TILES, at, at[1:]):
        group[i:j] = GROUP[a]
frames = np.unique(np.linspace(2, (t1 - t0) * 25 - 3, N).astype(int))
T = [f"{t0 + (f + 0.5) / 25:.3f}" for f in frames]
tape = video(t0, t1)[..., ::-1]
frames = frames[frames < len(tape)]
T = T[: len(frames)]
tape = tape[frames].astype(np.float32) / edge(NAME)


def pack(c):
    return (c[:, 0] | c[:, 1] << 5 | c[:, 2] << 10).astype("<u2")


def draw(index, palette):  # the scene with these tiles: PICTURES x 200 x 320 x 3
    with tempfile.TemporaryDirectory() as d:
        os.symlink(ROOT + "/scenes", d + "/scenes")
        os.makedirs(d + "/build/sheets")
        pack(palette).tofile(f"{d}/build/sheets/{PAL}.pal")
        for (a, _, _), i, j in zip(TILES, at, at[1:]):
            (index[i:j] * 2 - 128).astype(np.int8).tofile(f"{d}/build/sheets/{a}.t8")
        subprocess.run(
            [ROOT + "/build/demo", "--dump", f"scenes/{NAME}.txt", d + "/o.raw", *T],
            cwd=d,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        return np.fromfile(d + "/o.raw", np.uint8).reshape(-1, 200, 320, 3)


two = np.zeros((128, 3), int)
two[np.arange(128) % 16 >= 8] = 31
BITS = int(np.ceil(np.log2(TOTAL)))
number = np.arange(TOTAL)
base = group * 16
with ThreadPoolExecutor(3) as pool:
    black, white, *bits = pool.map(
        lambda k: draw(base + (0 if k == -2 else 15 if k == -1 else (number >> k & 1) * 15), two), range(-2, BITS)
    )
black = black.astype(np.float32)
gain = white - black
seen = gain.min(3) > 40
half = (black + white.astype(np.float32)).sum(3) / 2
which = np.zeros(seen.shape, np.int64)
for k, b in enumerate(bits):
    which |= (b.astype(np.float32).sum(3) > half).astype(np.int64) << k
seen &= which < TOTAL
seen[:, :2] = seen[:, -2:] = seen[:, :, :2] = seen[:, :, -2:] = False
I = which[seen]
count = np.bincount(I, minlength=TOTAL)
print(
    f"{NAME}: {TOTAL} texels, {100 * (count > 0).mean():.1f}% seen in {len(T)} pictures, {100 * seen.mean():.0f}% of the screen",
    flush=True,
)
OWNER = np.repeat(np.arange(len(TILES)), [w * h for _, w, h in TILES])


def weights():  # a picture counts by how large it shows a tile: a few close-ups are worth more than many small views
    if not CLOSE:
        return np.ones(I.shape, np.float32)
    out = np.zeros(I.shape, np.float32)
    pic = np.nonzero(seen)[0]
    key = pic * TOTAL + I
    u, back, n = np.unique(key, return_inverse=True, return_counts=True)
    size = np.zeros((len(tape), len(TILES)))  # points of the screen for each texel seen
    np.add.at(size, (u // TOTAL, OWNER[u % TOTAL]), n)
    have = np.zeros_like(size)
    np.add.at(have, (u // TOTAL, OWNER[u % TOTAL]), 1)
    size /= np.maximum(have, 1)
    side = np.where(seen, OWNER[np.where(seen, which, 0)], -1)
    edge_ = np.zeros(seen.shape, bool)  # points whose neighbour shows another tile: the tape's blur mixes the two
    for k in range(1, EDGE + 1):
        other = side[:, :, k:] != side[:, :, :-k]
        edge_[:, :, k:] |= other
        edge_[:, :, :-k] |= other
    return (size[pic, OWNER[I]] ** CLOSE * np.where(edge_[seen], 0.03, 1)).astype(np.float32)


# Tiles that repeat many times in a picture: a small error of the camera moves them against themselves. So each picture gives its own tile first, and those are
# turned round their edges until they lie on each other. What that says is `known`; the tile itself is found by drawing it and looking at the drawing in the same way.
near = np.broadcast_to(
    ((np.abs(np.arange(200) - 100) / 100.0) ** 3)[:, None], (200, 320)
).copy()  # up close they are large
last = np.nonzero(seen.any((0, 2)))[0].max()
near[last - 4 :] = 0  # the blur takes the black under the picture in


def own_tiles(v, on, i, w, h):  # PICTURES x h x w x 3, and which texels each picture shows
    X, have = [], []
    for f in range(len(v)):
        k, q = which[f][on[f]] - i, near[on[f]]
        n = np.bincount(k, q, w * h)
        x = np.stack([np.bincount(k, q * v[f][on[f]][:, c], w * h) / np.maximum(n, 1e-6) for c in range(3)], 1)
        x[n < 0.3] = x[n >= 0.3].mean(0) if (n >= 0.3).any() else 0
        X.append(x.reshape(h, w, 3))
        have.append((n >= 0.3).reshape(h, w))
    return np.stack(X), np.stack(have).astype(np.float32)


def middle(X, have):  # of all pictures, each texel from those that show it
    return (X * have[..., None]).sum(0) / np.maximum(have.sum(0), 1)[..., None]


def repeated():
    out = []
    for (a, w, h), i, j in zip(TILES, at, at[1:]):
        on = seen & (which >= i) & (which < j)
        if w * h > 1024 or on.sum() < 40 * w * h * len(tape):
            continue
        X, have = own_tiles(tape, on, i, w, h)
        L = X @ y
        L = L - L.mean((1, 2), keepdims=True)
        F = np.fft.fft2(L)
        ref = F[(L**2).mean((1, 2)).argmax()]
        for _ in range(20):
            c = np.fft.ifft2(ref[None] * F.conj()).real.reshape(len(L), -1)
            s = np.stack(np.unravel_index(c.argmax(1), (h, w)), 1)
            ref = np.fft.fft2(np.stack([np.roll(l, tuple(z), (0, 1)) for l, z in zip(L, s)]).mean(0))
        turn = [np.angle(np.exp(2j * np.pi * s[:, k] / n).mean()) * n / 2 / np.pi for k, n in ((0, h), (1, w))]
        s = s - np.round(turn).astype(int)  # in the middle of them all is where the scene has it
        roll = lambda v: np.stack([np.roll(l, tuple(z), (0, 1)) for l, z in zip(v, s)])
        known = middle(roll(X), roll(have))
        light = (
            middle(*own_tiles(gain, on, i, w, h)).mean((0, 1)) / 255
        )  # what the scene leaves of the tile's light, and what it adds
        dark = middle(*own_tiles(black, on, i, w, h)).mean((0, 1))
        out.append([i, j, w, h, on, known, (known - dark) / light, light])
        print(
            "%s: contrast %.1f, that of single pictures %.1f" % (a, (known @ y).std(), np.median(L.std((1, 2)))),
            flush=True,
        )
    return out


def limited(v):  # sharpening may not go far beyond the colours that the tape has around a point
    if not CLOSE:
        return v
    k = np.ones((3, 3), np.uint8)
    for i, p in enumerate(tape):
        low, high = cv2.erode(p, k), cv2.dilate(p, k)
        more = BEYOND * (high - low) + 2
        v[i] = np.clip(v[i], low - more, high + more)
    return v


def shifts(b):  # where each picture really lies against ours: a few tenths of a point, or more
    global tape
    moved = 0
    for i in range(len(tape)):
        m = seen[i].astype(np.float32)
        a, c = (b[i] @ y), (raw[i] @ y)
        d = here[i].copy()
        for _ in range(6):
            w = cv2.warpAffine(
                c,
                np.float32([[1, 0, d[0]], [0, 1, d[1]]]),
                (320, 200),
                flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                borderMode=cv2.BORDER_REPLICATE,
            )
            gx, gy = cv2.Sobel(w, cv2.CV_32F, 1, 0, scale=0.125), cv2.Sobel(w, cv2.CV_32F, 0, 1, scale=0.125)
            e = a - w
            q = m / (1 + (e / 12) ** 2)
            A = np.array([[(q * gx * gx).sum(), (q * gx * gy).sum()], [(q * gx * gy).sum(), (q * gy * gy).sum()]])
            s = np.linalg.solve(A + np.eye(2), [(q * gx * e).sum(), (q * gy * e).sum()])
            d = np.clip(d + s, -3, 3)
            if abs(s).max() < 0.01:
                break
        moved += abs(d - here[i]).max()
        here[i] = d
        tape[i] = cv2.warpAffine(
            raw[i],
            np.float32([[1, 0, d[0]], [0, 1, d[1]]]),
            (320, 200),
            flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
            borderMode=cv2.BORDER_REPLICATE,
        )
    print(
        "pictures moved by %.2f points on average, %.2f at most" % (np.abs(here).max(1).mean(), np.abs(here).max()),
        flush=True,
    )


soft = lambda v: np.stack([cv2.GaussianBlur(p, (0, 0), sigmaX=BLUR[0], sigmaY=BLUR[1]) for p in v])


def fill(v, have):  # what the tape never shows clearly takes its neighbours' colour, round the tile's edge
    for (a, w, h), i, j in zip(TILES, at, at[1:]):
        x, m = v[i:j].reshape(h, w, -1).copy(), have[i:j].reshape(h, w).astype(np.float32)
        if not m.any():
            continue
        while (m == 0).any():
            s = sum(np.roll(x * m[..., None], q, (0, 1)) for q in ((0, 1), (0, -1), (1, 0), (-1, 0)))
            n = sum(np.roll(m, q, (0, 1)) for q in ((0, 1), (0, -1), (1, 0), (-1, 0)))
            new = (m == 0) & (n > 0)
            x[new] = s[new] / n[new][:, None]
            m[new] = 1
        v[i:j] = x.reshape(j - i, -1)
    return v


def palette_of(c, much):  # up to 128 colours for the scene, k-means from fixed starts
    c5 = np.clip(np.round(c * 31), 0, 31).astype(int)
    u, back = np.unique(c5, axis=0, return_inverse=True)
    n = np.bincount(back.reshape(-1), much + 1)
    X = u * [1.0, 1.3, 0.8]
    w = n**0.35
    m = X[[int(w.argmax())]]
    while len(m) < min(128, len(u)):
        m = np.vstack([m, X[(((X[:, None] - m[None]) ** 2).sum(2).min(1) * w).argmax()]])
    for _ in range(30):
        k = ((X[:, None] - m[None]) ** 2).sum(2).argmin(1)
        m = np.stack([np.average(X[k == i], 0, w[k == i]) if (k == i).any() else m[i] for i in range(len(m))])
    q = np.zeros((128, 3), int)
    q[: len(m)] = np.clip((m / [1.0, 1.3, 0.8]).round(), 0, 31)
    return q, ((X[:, None] - (q[: len(m)] * [1.0, 1.3, 0.8])[None]) ** 2).sum(2).argmin(1)[back.reshape(-1)]


y = np.float32([0.299, 0.587, 0.114])
floors = []
target = tape.copy()
weight = weights()
if SHADES:
    with ThreadPoolExecutor(3) as pool:
        flat = [(f[seen] @ y) for f in pool.map(lambda s: draw(base + s, colours), range(16))]
    span = flat[15] - flat[0]
    offset = np.zeros(TOTAL)
for r in range(ROUNDS + 1):  # the first round only finds the torn pictures
    p = target[seen]
    if SHADES:  # light only: the colour is the corners'
        E = (
            np.stack([np.bincount(I, weight * (p @ y - f) ** 2, TOTAL) for f in flat], 1)
            / np.maximum(np.bincount(I, weight, TOTAL), 1e-6)[:, None]
        )
        s = E.argmin(1).astype(np.float32)
        index = base + np.round(fill(s[:, None], count > 2)[:, 0]).astype(int)
        pal = colours
    else:
        g, o = gain[seen] / 255.0, black[seen]
        num = np.stack([np.bincount(I, weight * g[:, k] * (p[:, k] - o[:, k]) / 255.0, TOTAL) for k in range(3)], 1)
        den = np.stack([np.bincount(I, weight * g[:, k] ** 2, TOTAL) for k in range(3)], 1)
        c = np.clip(fill((num / np.maximum(den, 1e-6)).astype(np.float32), count > 2), 0, 1)
        for i, j, w, h, on, known, tile, light in floors:
            if r > 3:
                now_ = middle(*own_tiles(b, on, i, w, h))
                tile += (known - now_) / light
            c[i:j] = np.clip(tile.reshape(-1, 3) / 255, 0, 1)
        pal, index = palette_of(c, count)
    now = draw(index, pal).astype(np.float32)
    b = soft(now)
    print("round %d: %.2f from the tape" % (r, np.abs(b - tape)[seen].mean()), flush=True)
    if r == 0:
        off = np.array([np.abs(x - z)[m].mean() if m.any() else 0 for x, z, m in zip(b, tape, seen)])
        bad = off > 1.5 * np.median(off)
        print(f"left out: {bad.sum()} torn pictures", " ".join(np.array(T)[bad]))
        keep = ~bad
        tape, target, black, gain, seen, which = [v[keep] for v in (tape, target, black, gain, seen, which)]
        T = [q for q, k in zip(T, keep) if k]
        raw = tape.copy()
        here = np.zeros((len(raw), 2))
        I = which[seen]
        count = np.bincount(I, minlength=TOTAL)
        weight = weights()
        if SHADES:
            with ThreadPoolExecutor(3) as pool:
                flat = [(f[seen] @ y) for f in pool.map(lambda s: draw(base + s, colours), range(16))]
    else:
        if CLOSE and r in (1, 2):  # the texture is good enough by now to line the pictures up with it
            shifts(b)
            target = tape.copy()
            if r == 2:
                floors = repeated()
        else:
            target = limited(target + 0.7 * (tape - b))
OUT = ROOT + "/build/sheets"
os.makedirs(OUT, exist_ok=True)
pack(pal).tofile(f"{OUT}/{PAL}.pal")
for (a, _, _), i, j in zip(TILES, at, at[1:]):
    (index[i:j] * 2 - 128).astype(np.int8).tofile(f"{OUT}/{a}.t8")
