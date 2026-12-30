#!/usr/bin/env python3
"""Lemon's landscape read off the tape: build/voxel/map.bin and the pictures of the things in build/voxel.
usage: voxel_map.py [--on] [ROUNDS]   (from nothing, about 4 minutes; --on goes on from the map and the pictures there are; needs numpy, scipy, cv2, clang and the tape)
Heights that agree in many pictures (a sweep), nothing above the skyline, then many rounds of small changes to the heights wherever the drawn pictures come closer to the tape. Pictures that scenes/voxel.fitted
does not list are left out, to test with. The cameras (scenes/voxel.path) and things (scenes/voxel.txt) are not made here: they were found by going back and forth between path and map.
The map in use has had more rounds, with path and things corrected in between: 0.922 against the 0.914 this gives from nothing."""

import ctypes, os, re, subprocess, sys, time
import cv2, numpy as np
from scipy.cluster.vq import kmeans2
from scipy.ndimage import median_filter
import tape

cv2.setNumThreads(1)
os.chdir(tape.ROOT)
os.makedirs("build/voxel", exist_ok=True)
ON = "--on" in sys.argv
ROUNDS = [int(a) for a in sys.argv[1:] if a != "--on"]
ROUNDS = ROUNDS[0] if ROUNDS else 5
MW, MH = 1024, 1024
rng = np.random.default_rng(2)
fp = lambda a: a.ctypes.data_as(ctypes.c_void_p)
f32 = ctypes.c_float
LATE = 0.04  # compare.py's picture of time t is the tape's next one
subprocess.run(
    ["clang", "-O3", "-ffast-math", "-shared", "-o", "build/voxel_fit.dylib", "tools/voxel_fit.c"], check=True
)
L = ctypes.CDLL("build/voxel_fit.dylib")
L.render.restype = ctypes.c_double

# the camera of each picture, and the pictures
p = np.loadtxt("scenes/voxel.path")
cam = np.c_[p[:, 1], p[:, 3], p[:, 2], np.radians(p[:, 4]), 100 + 212 * np.radians(p[:, 5])].astype(np.float32)
T = p[:, 0] + LATE
vid = tape.video(259.1, 277.5)
full = np.stack([vid[min(i, len(vid) - 1)] for i in np.round(T * 25).astype(int) - 6478]).astype(np.float32)
N = len(full)
LIST = "scenes/voxel.fitted"
if not os.path.exists(LIST):
    np.savetxt(LIST, [t - LATE for i, t in enumerate(T) if i % 5 != 2], "%.2f")
used = np.abs((T - LATE)[:, None] - np.loadtxt(LIST)[None]).min(1) < 0.03
fit, held = np.where(used)[0].astype(np.int32), np.where(~used)[0]
# brightness and two colours, the brightness counting more: the tape smears the colours. A bit sharper, and without the tape's bright edge
A = np.float32([[0.137, 0.704, 0.359], [0.25, -0.166, -0.084], [-0.041, -0.209, 0.25]])
B = np.float32([0, 128, 128])
back = np.linalg.inv(A)
to = lambda a: (a @ A.T + B).astype(np.float32)
rgb = lambda a: ((a - B) @ back.T).clip(0, 255).astype(np.float32)
v = full / tape.edge("voxel")
img = to(v + 0.5 * (v - np.stack([cv2.GaussianBlur(x, (0, 0), 1.0) for x in v])))
img = ((img[:, :, 0::2] + img[:, :, 1::2]) / 2).clip(0, 255).round().astype(np.uint8).transpose(0, 2, 1, 3).copy()
SKY = np.median(v[:, 20:60, 20:300].reshape(-1, 3), 0)
sky = to(SKY[None])[0].copy()

# the things: name, x, z, height of the foot
scene = open("scenes/voxel.txt").read()
SIZE = {m[0]: (float(m[1]), float(m[2])) for m in re.findall(r"^picture (\S+) \S+ (\S+) (\S+)", scene, re.M)}
OB = [(m[0], *map(float, m[1:])) for m in re.findall(r"^thing (\S+) (\S+) (\S+) \S+ *# (\S+)", scene, re.M)]


def seen_at(n, x, z, h):
    s, c = np.sin(cam[n, 3]), np.cos(cam[n, 3])
    X, Z = (x - cam[n, 0] + 512) % 1024 - 512, (z - cam[n, 1] + 512) % 1024 - 512
    d = X * s + Z * c
    return 160 + 212 * (X * c - Z * s) / max(d, 1), cam[n, 4] - 212 * (h - cam[n, 2]) / max(d, 1), d


def box(n, o):
    u, w, d = seen_at(n, *o[1:])
    a, b = np.array(SIZE[o[0]]) * 212 / max(d, 1)
    return d, u - a / 2, w - b, u + a / 2, w


# each kind cut out of the tape once, where it is large and in the open
SEED = dict(
    yucca=274.36,
    tree=260.92,
    bone=265.76,
    lamp=263.52,
    rock=261.72,
    stones=266.24,
    cactus=269.88,
    skull=271.92,
    agave=273.12,
    aloe=272.64,
    tiny=272.92,
)


def cut(k):
    n = int(np.argmin(abs(T - SEED[k])))
    best = None
    for o in OB:
        d, a, e, b, f = box(n, o)
        if o[0] == k and 12 < d < 97 and a > 3 and b < 317 and e > 3 and f < 199 and (best is None or d < best[0]):
            best = d, a, e, b, f
    if best is None:
        return None
    d, a, e, b, f = best
    m = 6
    a, e, b, f = int(a) - 1, int(e) - 1, int(np.ceil(b)) + 1, int(np.ceil(f)) + 1
    pad = cv2.copyMakeBorder(full[n].astype(np.uint8), 20, 20, 20, 20, cv2.BORDER_REPLICATE)
    q = cv2.resize(
        pad[e - m + 20 : f + m + 20, a - m + 20 : b + m + 20], None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC
    )
    g = np.zeros(q.shape[:2], np.uint8)
    cv2.setRNGSeed(1)
    cv2.grabCut(
        q,
        g,
        (4 * m, 4 * m, q.shape[1] - 8 * m, q.shape[0] - 8 * m),
        np.zeros((1, 65)),
        np.zeros((1, 65)),
        8,
        cv2.GC_INIT_WITH_RECT,
    )
    al = (
        cv2.resize(((g == 1) | (g == 3)).astype(np.float32), None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)[
            m:-m, m:-m
        ]
        > 0.5
    )
    return (full[n][e:f, a:b].copy(), al) if al.any() else None


def kept(k):  # as it is, in the colours of the map there is
    b = open(f"build/voxel/{k}.bin", "rb").read()
    w, h = np.frombuffer(b[4:8], "<u2")
    a = np.frombuffer(b[8:], np.uint8).reshape(h, w)
    return np.frombuffer(open("build/voxel/map.bin", "rb").read()[4:388], np.uint8).reshape(128, 3)[a & 127][
        ..., ::-1
    ].astype(np.float32), a < 128


cuts = {k: c for k in SIZE for c in [kept(k) if ON else cut(k)] if c}
print("cut out:", *cuts, flush=True)
mask = np.zeros(img.shape[:3], np.uint8)
mask[:, :2] = mask[:, -1:] = 1
mask[:, :, :2] = mask[:, :, 198:] = 1
under = np.zeros_like(mask)
for n in range(N):
    m = np.zeros((200, 320), np.uint8)
    for o in OB:
        d, a, e, b, f = box(n, o)
        if d < 6.5 or d > 150 or b < 0 or a > 320 or b - a < 2:
            continue
        s = (
            cv2.resize(cuts[o[0]][1].astype(np.uint8), (int(b - a) + 1, int(f - e) + 1))
            if o[0] in cuts
            else np.ones((int(f - e) + 1, int(b - a) + 1), np.uint8)
        )
        x, y = int(a), int(e)
        r, c = np.where(s)
        r += y
        c += x
        ok = (r >= 0) & (r < 200) & (c >= 0) & (c < 320)
        m[r[ok], c[ok]] = 1
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    under[n] = (m[:, 0::2] | m[:, 1::2]).T
mask |= under

H = np.full((MH, MW), 20, np.float32)
C = np.empty((MH, MW, 3), np.float32)
C[:] = to(np.float32([[90, 120, 175]]))
C = C.copy()
fog = np.interp(
    17 + 1.0625 * np.arange(140), [60, 70, 80, 91, 101, 112, 122, 135], [0.06, 0.08, 0.23, 0.46, 0.65, 0.78, 0.94, 1]
).astype(np.float32)
L.setup(N, fp(img), fp(mask), fp(cam), fp(H), fp(C), fp(fog), fp(sky))


def colours(rounds):
    num, seen = np.empty((MH * MW, 3), np.float32), np.empty(MH * MW, np.float32)
    for _ in range(rounds):
        L.colours(fp(fit), len(fit), fp(num), fp(seen), f32(40), f32(0.02))
    return seen.reshape(MH, MW)


loss = lambda use: np.mean([L.render(int(n), None, None) for n in use])
t0 = time.time()


def say(s):
    print(
        "%-10s error %.2f, in the pictures left out %.2f, %.0f s"
        % (s, loss(fit[::4]), loss(held[::2]), time.time() - t0),
        flush=True,
    )


# nothing stands in front of the sky
flat = v[:, :, :].reshape(N, 200, 160, 2, 3).mean(3).transpose(0, 2, 1, 3)
ground = np.stack([np.abs(cv2.GaussianBlur(r.astype(np.float32), (3, 1), 0) - SKY).sum(-1) > 26 for r in flat])
ground[:, :, :4] = 0
ground[:, :, -1] = 1
low = (ground & (under == 0)).argmax(2).astype(np.float32)
for n in range(N):
    bad = (under[n].astype(bool) & ground[n]).any(1)
    if bad.any() and (~bad).sum() > 9:
        low[n, bad] = np.minimum(low[n, bad], np.interp(np.where(bad)[0], np.where(~bad)[0], low[n, ~bad]))
low = (low - 2).astype(np.int16)
low[:, :2] = low[:, -2:] = -1
most = np.full((MH, MW), 62, np.float32)
L.hull(fp(fit), len(fit), fp(low), fp(most), 66)
most = most.clip(3)
most = np.maximum(most, cv2.erode(most, np.ones((3, 3))))

# nor does the ground hide the foot of a thing that the tape shows whole
zz, xx = np.mgrid[:MH, :MW]
for o in OB:
    r = np.hypot(xx + 0.5 - o[1], zz + 0.5 - o[2])
    most = np.where(r < 12, np.minimum(most, o[3] + 0.5 + 0.35 * r), most).astype(np.float32)


def sweep():
    dm = np.empty((len(fit), 160, 200), np.float32)
    for i, n in enumerate(fit):
        L.depths(int(n), fp(dm[i]))
    nh = 84
    cost = np.empty((MH, MW, nh), np.float32)
    L.sweepSeen(fp(fit), len(fit), fp(dm), f32(1), f32(0.65), nh, fp(cost), f32(97))
    hs = 1 + 0.65 * np.arange(nh)
    for h in range(nh):
        cost[..., h] += np.where(hs[h] > most + 0.6, 60, 0)
    s = np.empty_like(cost)
    L.smooth(fp(cost), nh, f32(4), f32(22), fp(s))
    H[:] = hs[s.argmin(-1)]


def small(rounds, lam):
    "each cell tries its neighbours' heights, means, and small steps; roughness costs"
    dE = np.empty((MH * MW, 8), np.float32)
    for r in range(rounds):
        nb = [np.roll(H, s, a) for s, a in ((1, 0), (-1, 0), (1, 1), (-1, 1))]
        med = np.median(np.stack(nb + [H]), 0)
        g = cv2.GaussianBlur(H, (0, 0), 1.0)
        W = (
            np.stack(
                [
                    nb[r % 4],
                    nb[(r + 1) % 4],
                    nb[(r + 2) % 4],
                    med,
                    g,
                    (H + g) / 2,
                    H + rng.choice([0.25, 0.5, 1.0, 2.0]),
                    H - rng.choice([0.25, 0.5, 1.0, 2.0]),
                ],
                -1,
            )
            .clip(0, 63.75)
            .astype(np.float32)
        )
        W = np.minimum(W, most[..., None] + 0.5)
        u = rng.permutation(fit)[: len(fit) // 2].astype(np.int32)
        L.changeTo(fp(u), len(u), fp(W), 8, fp(dE))
        E = dE.reshape(MH, MW, 8).copy()
        Q = np.stack(nb)

        def rough(h):
            e = np.abs(h - Q)
            return (np.minimum(e, 6) + 0.1 * e).sum(0)

        r0 = rough(H)
        for i in range(8):
            E[..., i] += lam * (rough(W[..., i]) - r0)
        E[..., 3] -= np.where(np.abs(H - med) > 5, 150.0, 0.0)
        b = E.argmin(-1)
        q = np.take_along_axis(E, b[..., None], -1)[..., 0]
        go = (q < -4) & (rng.random(H.shape) < 0.6)
        H[go] = np.take_along_axis(W, b[..., None], -1)[..., 0][go]
        if r % 2 == 0:
            colours(1)


if ON:
    b = np.fromfile("build/voxel/map.bin", np.uint8)[4:]
    m = b[384 + 140 :].view("<u2").reshape(MH, MW)
    H[:] = (m >> 8) / 4
    q = b[:384].reshape(128, 3)[m & 127].astype(np.float32)
    fog[:] = b[384:524] / 255.0
    lost = (q[..., 1] - q[..., 0] > -12) & (H > most + 1)
    q[lost] = np.median(q[xx[:, 0] >= 0][:, ::7].reshape(-1, 3), 0)
    C[:] = to(q[..., ::-1])
    say("the map before")
np.minimum(H, most, out=H)
colours(4)
say("flat")
for r in range(0 if ON else 2):
    sweep()
    colours(3)
    say("sweep")
    [small(12, l) for l in (60, 30)]
    say("changed")
for r in range(ROUNDS):
    for l in (24, 14, 9):
        small(10, l)
    a, b = np.zeros(140), np.zeros(140)
    L.haze(fp(fit), len(fit), fp(a), fp(b))
    f = a / np.maximum(b, 1)
    g = [
        (f[max(i - 3, 0) : i + 4] * b[max(i - 3, 0) : i + 4]).sum() / max(b[max(i - 3, 0) : i + 4].sum(), 1)
        for i in range(140)
    ]
    fog[:] = np.maximum.accumulate(np.clip(g, 0, 1))
    seen = colours(2)
    say("round %d" % (r + 1))

# two things that the tape's blur leaves in the map: the plants' green on the ground beside them, and thin spikes in the colour of the sky
from scipy.ndimage import distance_transform_edt


def clean():
    c = rgb(C)
    g = np.zeros((MH, MW), bool)
    for o in OB:
        if o[0] in ("aloe", "agave", "yucca"):
            g |= np.hypot(xx + 0.5 - o[1], zz + 0.5 - o[2]) < (14 if o[0] == "aloe" else 8)
    g &= c[..., 1] - c[..., 2] > -22
    i = distance_transform_edt(g, return_distances=False, return_indices=True)
    C[:] = C[i[0], i[1]]
    m = median_filter(H, 9)
    s = (H > m + 4) & (np.abs(c - SKY).sum(-1) < 75)
    H[s] = m[s]
    print("cleaned: green %d, spikes %d" % (g.sum(), s.sum()))


clean()
small(6, 9)
clean()
say("clean")

# 128 colours, by how much is seen of each; then the files
C8 = rgb(C)
w = np.minimum(seen, 20) * (seen > 0.05)
s = np.vstack(
    [C8.reshape(-1, 3)[rng.choice(MH * MW, 60000, p=(w / w.sum()).ravel())]]
    + [c[a][rng.integers(0, a.sum(), 2500)] for c, a in cuts.values()]
)
pal = kmeans2(s.astype(np.float32), 128, iter=25, minit="++", seed=4)[0].clip(0, 255)
near = lambda P: np.concatenate(
    [((P[a : a + 65536, None] - pal[None]) ** 2).sum(-1).argmin(1) for a in range(0, len(P), 65536)]
).astype(np.uint8)
h = np.round(H * 4).clip(0, 255).astype(np.uint16)
open("build/voxel/map.bin", "wb").write(
    b"VOXL"
    + pal[:, ::-1].round().astype(np.uint8).tobytes()
    + (fog * 255).round().astype(np.uint8).tobytes()
    + (h << 8 | near(C8.reshape(-1, 3)).reshape(MH, MW)).astype("<u2").tobytes()
)
for k, (c, a) in cuts.items():
    open(f"build/voxel/{k}.bin", "wb").write(
        b"VOXP"
        + np.array(a.shape[::-1], "<u2").tobytes()
        + np.where(a.ravel(), near(c.reshape(-1, 3)), 255).astype(np.uint8).tobytes()
    )


def foot(m):
    x, z, y = float(m[2]), float(m[3]), float(m[4])
    return "thing %s %s %s %.2f   # %s" % (m[1], m[2], m[3], y - h[int(z) % MH, int(x) % MW] / 4, m[4])


open("scenes/voxel.txt", "w").write(re.sub(r"^thing (\S+) (\S+) (\S+) \S+ *# (\S+)", foot, scene, flags=re.M))
