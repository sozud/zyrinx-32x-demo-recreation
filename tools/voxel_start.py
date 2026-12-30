#!/usr/bin/env python3
"""The ground of the landscape's first 1.2 seconds, which no later picture shows. voxel_map.py lets it grow up to the camera there, so that a few points fill the whole
picture: this lays it down as low under the camera as it is everywhere else, then moves its points up and down until those pictures match. The camera stays where it is.
usage: voxel_start.py    changes build/voxel/map.bin; tools/assets.py has the whole order"""

import sys, os

sys.argv = ["tools/voxel_map.py", "--on", "0"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(sys.path[0] + "/..")
src = open("tools/voxel_map.py").read()
src = src[: src.index("\nif ON:\n")].replace("build/voxel_fit.dylib", "build/voxel_fit_start.dylib")
exec(src)  # its first part: the pictures, the cameras, the masks
from scipy.ndimage import distance_transform_edt, gaussian_filter

raw = np.fromfile("build/voxel/map.bin", np.uint8)
m = raw[528:].view("<u2").reshape(MH, MW)
pal = raw[4:388].reshape(128, 3).astype(np.float32)
H[:] = (m >> 8) / 4
C[:] = to(pal[m & 127][..., ::-1])
fog[:] = raw[388:528] / 255.0
K = int(np.argmin(abs(p[:, 0] - 260.36)))  # from here on the ground is seen again and again
for n in range(18):  # the tape settles from white: its first pictures are too bright by one factor
    w = v[n] * (SKY.sum() / np.median(v[n, 20:60, 20:300].reshape(-1, 3), 0).sum())
    u = to(w + 0.5 * (w - cv2.GaussianBlur(w, (0, 0), 1.0)))
    img[n] = ((u[:, 0::2] + u[:, 1::2]) / 2).clip(0, 255).round().astype(np.uint8).transpose(1, 0, 2)


def view(n):
    out = np.empty((160, 200, 3), np.uint8)
    cell = np.empty((160, 200), np.int32)
    e = L.render(int(n), fp(out), fp(cell))
    return e, cell


seen = np.zeros(MH * MW, int)
for n in range(K, N):
    c = view(n)[1]
    seen[np.unique(c[c >= 0])] += 1
good = (seen >= 3).reshape(MH, MW)
zz, xx = np.mgrid[:MH, :MW] + 0.5
way = [np.hypot((xx - x + 512) % 1024 - 512, (zz - z + 512) % 1024 - 512) for x, z in cam[:K:3, :2]]
free = (np.min(way, 0) < 97) & ~good
i = distance_transform_edt(~good, return_distances=False, return_indices=True)
under = cam[np.argmin(way, 0) * 3, 2] - 13.6  # the camera is about 14 over the ground everywhere
base = gaussian_filter(np.minimum(H[i[0], i[1]], under), 4)
H[free] = base[free]
C[free] = C[i[0], i[1]][free]
use = np.arange(K + 20).astype(np.int32)
print("%d points laid down; pictures off by %.2f" % (free.sum(), np.mean([view(n)[0] for n in range(K)])), flush=True)


def paint():
    keep = C.copy()
    num, sn = np.empty((MH * MW, 3), np.float32), np.empty(MH * MW, np.float32)
    L.colours(fp(use), len(use), fp(num), fp(sn), f32(40), f32(0.02))
    C[~free] = keep[~free]


dE = np.empty((MH * MW, 8), np.float32)
paint()
for r in range(ROUNDS := 48):
    lam = 14 - 8 * r / ROUNDS  # how much a point is held to its neighbours
    nb = [np.roll(H, s, a) for s, a in ((1, 0), (-1, 0), (1, 1), (-1, 1))]
    med = np.median(np.stack(nb + [H]), 0)
    g = cv2.GaussianBlur(H, (0, 0), 1.0)
    W = [nb[r % 4], nb[(r + 1) % 4], nb[(r + 2) % 4], med, g, (H + g) / 2]
    W += [H + rng.choice([0.25, 0.5, 1.0, 2.0]), H - rng.choice([0.25, 0.5, 1.0, 2.0])]
    W = np.minimum(np.stack(W, -1), under[..., None] + 8).clip(0, 63.75).astype(np.float32)
    L.changeTo(fp(use), len(use), fp(W), 8, fp(dE))
    E = dE.reshape(MH, MW, 8).copy()
    Q = np.stack(nb)
    rough = lambda h: (np.minimum(abs(h - Q), 6) + 0.1 * abs(h - Q)).sum(0)
    r0 = rough(H)
    for k in range(8):
        E[..., k] += lam * (rough(W[..., k]) - r0)
    b_ = E.argmin(-1)[..., None]
    go = (np.take_along_axis(E, b_, -1)[..., 0] < -2) & (rng.random(H.shape) < 0.6) & free
    H[go] = np.take_along_axis(W, b_, -1)[..., 0][go]
    if r % 2 == 0:
        paint()
    if r % 12 == 11:
        print("round %d: off by %.2f" % (r + 1, np.mean([view(n)[0] for n in range(K)])), flush=True)
c = rgb(C)[..., ::-1][free]
near = ((c[:, None] - pal[None]) ** 2).sum(-1).argmin(1).astype(np.uint16)
m[free] = np.round(H[free] * 4).clip(0, 255).astype(np.uint16) << 8 | near
raw.tofile("build/voxel/map.bin")
