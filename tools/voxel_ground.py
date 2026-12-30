#!/usr/bin/env python3
"""The ground of Lemon's landscape painted from all the tape's pictures at once, with the cameras and things of scenes/voxel.path and scenes/voxel.txt.
usage: voxel_ground.py    changes build/voxel/map.bin and how far the things stand above it in scenes/voxel.txt; a few minutes, 3 processes. tools/assets.py has the whole order
Colours and heights are averaged over everything that shows a point, and what is left of plants and stones in the dirt goes. Then the colours are sharpened until the map, made as soft as the tape is, gives the
tape's pictures. Buildings and masts keep their heights. Blocks that scenes/voxel.blocks calls the same are painted as one."""

import os, re, time
from multiprocessing import get_context
import cv2, numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, grey_opening, label, median_filter
from scipy.spatial import cKDTree
import tape

cv2.setNumThreads(1)
os.chdir(tape.ROOT)
F = "build/voxel/map.bin"
MH, MW = 1024, 1024
D = (17 + 1.0625 * np.arange(140))[:, None]
OFF = (np.arange(160) * 2 + 1 - 160) / 212
COL = np.arange(160)[None]
SKY = np.array([149, 142, 166.0])

raw = np.fromfile(F, np.uint8)
assert bytes(raw[:4]) == b"VOXL", "the map is in tiles already: voxel_map.py makes it anew"
m = raw[528:].view("<u2").reshape(MH, MW)
pal = raw[4:388].reshape(128, 3).astype(float)
fog = raw[388:528] / 255.0
H = (m >> 8) / 4.0
C = pal[m & 127]
cam = np.loadtxt("scenes/voxel.path")
vid = tape.video(259.1, 277.5)[..., ::-1]
N = len(cam) - 1
ALL = list(range(N))
scene = open("scenes/voxel.txt").read()
SIZE = {k[0]: float(k[1]) for k in re.findall(r"^picture (\S+) \S+ \S+ (\S+)", scene, re.M)}
THINGS = [(k[0], *map(float, k[1:])) for k in re.findall(r"^thing (\S+) (\S+) (\S+) \S+ *# (\S+)", scene, re.M)]
zz, xx = np.mgrid[:MH, :MW] + 0.5
soft = lambda a, s=1.0, t=0.0: cv2.GaussianBlur(a.astype(np.float32), (0, 0), sigmaX=s, sigmaY=t)
AS_TAPE = 0.42, 0.8  # how soft the tape is, across (points two wide) and down
grow = lambda a, n: cv2.dilate(a.astype(np.uint8), np.ones((n, n))) > 0


def shot(f):
    t = vid[min(int(round((cam[f, 0] + 0.04) * 25)) - 6478, len(vid) - 1)].astype(np.float32)
    return (t[:, ::2] + t[:, 1::2]) / 2


def cast(f):  # which point of the map each point of the picture shows, at which step; or the sky
    _, x, y, z, yaw, pitch = cam[f, :6]
    s, c = np.sin(np.radians(yaw)), np.cos(np.radians(yaw))
    iz = np.floor(z + D * (c - OFF * s)).astype(int) % MH
    ix = np.floor(x + D * (s + OFF * c)).astype(int) % MW
    row = np.ceil(100 + 212 * np.radians(pitch) - 212 * (H[iz, ix] - y) / D - 0.5).clip(0, 200).astype(int)
    top = np.minimum.accumulate(row, 0)
    at = np.stack([np.searchsorted(-top[:, k], -np.arange(200), "left") for k in range(160)], 1)
    sky = at >= 140
    at = at.clip(0, 139)
    return iz[at, COL], ix[at, COL], at, sky


def drawn(iz, ix, at, sky):
    g = fog[at][..., None]
    return np.where(sky[..., None], SKY, C[iz, ix] * (1 - g) + SKY * g).astype(np.float32)


def shape(name):
    b = np.fromfile(f"build/voxel/{name}.bin", np.uint8)
    w, h = b[4:8].view("<u2")
    return b[8:].reshape(h, w) < 128


SHAPE = {k: shape(k) for k in SIZE}


def covered(f):  # where a thing stands, and a little round it
    out = np.zeros((200, 320), bool)
    _, x, y, z, yaw, pitch = cam[f, :6]
    s, c = np.sin(np.radians(yaw)), np.cos(np.radians(yaw))
    for name, tx, tz, foot in THINGS:
        a, b = (tx - x + 512) % 1024 - 512, (tz - z + 512) % 1024 - 512
        d = a * s + b * c
        high = 212 * SIZE[name] / max(d, 1)
        if d < 4 or high < 3:
            continue
        al = SHAPE[name]
        h, w = int(round(high)), int(round(high * al.shape[1] / al.shape[0]))
        if w < 2:
            continue
        g = 3 + h // 25
        al = grow(np.pad(cv2.resize(al.astype(np.float32), (w, h), interpolation=cv2.INTER_AREA) > 0.1, g), 2 * g + 1)
        x0 = int(round(160 + 212 * (a * c - b * s) / d - w / 2)) - g
        y0 = int(round(100 + 212 * np.radians(pitch) - 212 * (foot - y) / d - h)) - g
        X0, X1, Y0, Y1 = max(x0, 0), min(x0 + al.shape[1], 320), max(y0, 0), min(y0 + al.shape[0], 200)
        if X1 > X0 and Y1 > Y0:
            out[Y0:Y1, X0:X1] |= al[Y0 - y0 : Y1 - y0, X0 - x0 : X1 - x0]
    return out[:, ::2] | out[:, 1::2]


def pool(what, over, size=1):
    with get_context("fork").Pool(3) as p:
        return p.map(what, over, chunksize=size)


def adding(what):  # what the pictures ask of each point, added up
    parts = pool(what, [ALL[k::3] for k in range(3)])
    return [sum(p[k] for p in parts) for k in range(len(parts[0]))]


def usable(f, at, sky):
    ok = ~sky & (fog[at] < 0.8) & ~COVER[f]
    ok[:3] = ok[196:] = False  # the picture's own edge
    return ok


def asked(frames):
    n = MH * MW
    colour, weight, a, b = np.zeros((n, 3)), np.zeros(n), np.zeros(n), np.zeros(n)
    for f in frames:
        seen = iz, ix, at, sky = cast(f)
        t, i, ok = shot(f), drawn(*seen), usable(f, at, sky)
        r = soft(t) - soft(i)
        w = 1 / (1 + (abs(r).mean(2) / 25) ** 2)[ok]
        u, d, g = (iz * MW + ix)[ok], D[at[ok], 0], fog[at[ok]]
        wt = w * (1 - g) ** 2 / (1 + (d / 32) ** 2)
        y = (t[ok] - SKY * g[:, None]) / (1 - g[:, None])
        for k in range(3):
            colour[:, k] += np.bincount(u, wt * y[:, k], n)
        weight += np.bincount(u, wt, n)
        slope = np.gradient(soft(i), axis=0)[ok] * (212 / d)[:, None]
        a += np.bincount(u, w * (slope * slope).sum(1), n)
        b += np.bincount(u, w * (slope * r[ok]).sum(1), n)
    return colour, weight, a, b


SAME = [
    [(int(r) * 32, int(c) * 32) for c, r in zip(l.split()[1::2], l.split()[2::2])]
    for l in open("scenes/voxel.blocks")
    if l.startswith("same ")
]  # the corners of blocks that are one and the same


def together(a, mean=False):  # what one of them shows counts for all
    a = a.reshape(MH, MW, -1)
    for group in SAME:
        s = sum(a[z : z + 32, x : x + 32] for z, x in group) / (len(group) if mean else 1)
        for z, x in group:
            a[z : z + 32, x : x + 32] = s
    return a


def alike():
    H[:], C[:] = together(H.copy(), True)[..., 0], together(C.copy(), True)


def paint():
    global H, C
    colour, weight, a, b = map(together, adding(asked))
    a, b = [gaussian_filter(q.reshape(MH, MW), 1.5, mode="wrap") for q in (a, b)]
    H = np.where(BUILT, H, H + np.clip(b / (a + np.percentile(a[a > 0], 30)), -0.65, 0.65))
    w = weight.reshape(MH, MW)[..., None]
    k = w / (w + 0.03)
    C = C * (1 - k) + colour.reshape(MH, MW, 3) / np.maximum(w, 1e-6) * k


def short(frames):
    n = MH * MW
    colour, weight = np.zeros((n, 3)), np.zeros(n)
    for f in frames:
        seen = iz, ix, at, sky = cast(f)
        r, ok = shot(f) - soft(drawn(*seen), *AS_TAPE), usable(f, at, sky)
        clear = 1 - fog[at[ok]]
        w = clear / (1 + (abs(soft(r)).mean(2) / 20) ** 2)[ok]
        u = (iz * MW + ix)[ok]
        for k in range(3):
            colour[:, k] += np.bincount(u, w * r[ok][:, k], n)
        weight += np.bincount(u, w * clear, n)
    return colour, weight


def sharpen(times):
    global C
    for _ in range(times):
        colour, weight = map(together, adding(short))
        C = np.clip(C + np.clip(1.3 * colour / (weight + 1), -14, 14), 0, 255)


def buildings():  # sheer walls, much higher than the ground two points away; the roofs between them belong to them
    ground = gaussian_filter(grey_opening(H, (105, 105)), 8)
    low = -cv2.dilate(-H.astype(np.float32), np.ones((7, 7)))
    l, k = label((H - low > 9) & (H - ground > 9), np.ones((3, 3)))
    large = np.bincount(l.ravel(), minlength=k + 1) >= 42
    large[0] = False
    b = cv2.morphologyEx(large[l].astype(np.uint8), cv2.MORPH_CLOSE, np.ones((33, 33))) > 0
    return grow(b & (H - ground > 6.5), 7)


def wipe():  # small spots in the dirt that are grey or green: they become like the nearest dirt
    global H, C
    middle = np.stack([cv2.medianBlur(C[..., k].clip(0, 255).astype(np.uint8), 27) for k in range(3)], -1).astype(float)
    odd = (C[..., 0] - C[..., 2] < 32) | (C[..., 1] > C[..., 0] - 8)
    l, k = label(odd, np.ones((3, 3)))
    odd &= (middle[..., 0] - middle[..., 2] > 45) & (np.bincount(l.ravel(), minlength=k + 1)[l] <= 440)
    odd |= PLANTS & (C[..., 1] > C[..., 0] - 22)  # green, however large
    bad = grow(odd, 3) & ~BUILT
    low = median_filter(H, 21)
    i = distance_transform_edt(bad, return_distances=False, return_indices=True)
    C = np.where(bad[..., None], C[tuple(i)], C)
    H = np.where(bad, H.clip(low - 0.5, low + 0.5), H)
    print("wiped %d points" % bad.sum(), flush=True)


def around(names, times):  # the ground within so many of its heights of a plant
    r = [(np.hypot(zz - z % MH, xx - x % MW), times * SIZE[n]) for n, x, z, _ in THINGS if n in names]
    return np.any([d < most for d, most in r], 0)


def patch():  # under aloe, skull and stones the tape never shows the ground: dirt from beside it, from where the rim fits best
    global H, C
    spots = []
    for name, x, z, _ in THINGS:
        if name in ("aloe", "skull", "stones"):
            r = max(4, 0.62 * SIZE[name])
            spots.append((r, (np.hypot(zz - z % MH, xx - x % MW) < r) & ~BUILT))
    under = np.any([s for _, s in spots], 0)
    road = C[..., 0] - C[..., 2] < 25
    smooth, low = gaussian_filter(H, 4), median_filter(H, 33)
    for r, spot in spots:
        z, x = np.nonzero(spot)
        rz, rx = np.nonzero(grow(spot, 5) & ~under & ~BUILT)
        best = 1e9, None
        for dz in range(-44, 45, 2):
            for dx in range(-44, 45, 2):
                a, b = (z + dz) % MH, (x + dx) % MW
                if np.hypot(dz, dx) < r * 1.5 or (under | BUILT)[a, b].any():
                    continue
                if road[a, b].mean() > road[rz, rx].mean() + 0.05:
                    continue
                e = abs(C[rz, rx] - C[(rz + dz) % MH, (rx + dx) % MW]).mean() + 0.05 * np.hypot(dz, dx)
                if e < best[0]:
                    best = e, (a, b)
        if best[1]:
            a, b = best[1]
            C[z, x] = C[a, b]
            H[z, x] = low[z, x] + np.clip(H[a, b] - smooth[a, b], -0.6, 0.6)


def off(f):
    ok = ~COVER[f][70:195]
    return abs(soft(shot(f)) - soft(drawn(*cast(f))))[70:195][ok].mean()


if __name__ == "__main__":
    t0 = time.time()
    say = lambda s: print("%-9s off by %.2f, %.0f s" % (s, np.mean(pool(off, ALL, 20)), time.time() - t0), flush=True)
    COVER = np.stack(pool(covered, ALL, 20))
    PLANTS = around(("aloe", "agave", "yucca"), 1.2)
    MAST = (C.max(-1) < 60) & (H > 36)  # one point wide
    say("before")
    BUILT = buildings()
    H1, C1 = H.copy(), C.copy()
    wipe()
    patch()
    alike()
    for r in range(2):
        paint()
        wipe()
        alike()
        sharpen(3)
        say("round %d" % (r + 1))
    sharpen(6)
    H[MAST], C[MAST] = H1[MAST], C1[MAST]  # averaging loses them
    for name, x, z, _ in THINGS:  # nothing may stand before the foot of these: the ground as it came, softly joined
        if name in ("aloe", "skull"):
            d = np.hypot(zz - z % MH, xx - x % MW) - (14 if name == "aloe" else 9)
            w = 1 / (1 + np.exp(np.minimum(d * 1.5, 50)))
            H = H * (1 - w) + H1 * w
    alike()
    say("sharpened")
    h = np.round(H * 4).clip(0, 255).astype(np.uint16)
    m[:] = h << 8 | cKDTree(pal).query(C.reshape(-1, 3))[1].reshape(MH, MW).astype(np.uint16)
    raw.tofile(F)
    foot = lambda k: (
        "thing %s %s %s %.2f   # %s"
        % (k[1], k[2], k[3], float(k[4]) - h[int(float(k[3])) % MH, int(float(k[2])) % MW] / 4, k[4])
    )
    text = re.sub(r"^thing (\S+) (\S+) (\S+) \S+ *# (\S+)", foot, scene, flags=re.M)
    open("scenes/voxel.txt", "w").write(text)
