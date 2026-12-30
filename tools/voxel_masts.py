#!/usr/bin/env python3
"""Two repairs of Lemon's map, after tools/voxel_refit.py: the thin masts on the round buildings, and the plants' green on the ground around them. Doing it twice changes nothing more.
usage: voxel_masts.py [--no-green]     changes build/voxel/map.bin
A mast is one point of the map, as in Amok. Place and top were solved from its track over the tape's pictures (12 to 31 of them, half a point off on the screen) with the cameras of scenes/voxel.path.
The last two were read off a fitted map. What the fitting had left of a mast beside it, up to a point or two above the roof, is levelled."""

import os, re, sys
import numpy as np
from scipy.ndimage import distance_transform_edt, median_filter

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
F = "build/voxel/map.bin"
data = np.fromfile(F, np.uint8)
b = data[4:]
pal = b[:384].reshape(128, 3).astype(int)
m = b[524:].view("<u2").reshape(1024, 1024).copy()
h = m >> 8
k = m & 127
MASTS = [
    (539.6, 718.7, 48.7),
    (539.3, 586.0, 49.5),
    (443.2, 508.5, 51.1),
    (190.3, 523.8, 51.2),
    (174.9, 260.6, 51.7),
    (482.3, 532.3, 52.0),
    (488.7, 531.9, 52.0),
]  # x, z, top; the second and the fifth half a point back, onto the roof
dark = ((pal - (30, 26, 38)) ** 2).sum(1).argmin()
for x, z, top in MASTS:
    x, z = int(x), int(z)
    w = np.s_[z - 5 : z + 6, x - 5 : x + 6]
    near = h[w]
    on = near > (top - 16) * 4
    roof = int(np.median(near[on]))
    high = near > roof + 4
    c = np.bincount(k[w][on & ~high]).argmax()
    near[high] = roof
    k[w][high] = c
    # on the roof, not on its edge: there it would reach down to the ground
    inside = lambda q: (h[q[0] - 1 : q[0] + 2, q[1] - 1 : q[1] + 2] > roof - 16).all()
    spots = [(z + a, x + b) for a in range(-4, 5) for b in range(-4, 5) if inside((z + a, x + b))]
    z, x = min(spots or [(z, x)], key=lambda q: (q[0] - z) ** 2 + (q[1] - x) ** 2)
    h[z, x] = round(top * 4)
    k[z, x] = dark
if "--no-green" not in sys.argv:
    zz, xx = np.mgrid[:1024, :1024] + 0.5
    g = np.zeros(h.shape, bool)
    for a, x, z in re.findall(r"^thing (aloe|agave|yucca) (\S+) (\S+)", open("scenes/voxel.txt").read(), re.M):
        g |= np.hypot(xx - float(x), zz - float(z)) < (14 if a == "aloe" else 8)
    c = pal[k]
    g &= c[..., 1] - c[..., 0] > -22
    for a, x, z in re.findall(
        r"^thing (aloe) (\S+) (\S+)", open("scenes/voxel.txt").read(), re.M
    ):  # its shadows were read as dark lumps, which hid its foot
        d = np.hypot(xx - float(x), zz - float(z)) < 12
        g |= d & (c.sum(-1) < 270)
        h[d] = np.minimum(h, median_filter(h, 9))[d]
    i = distance_transform_edt(g, return_distances=False, return_indices=True)
    k = k[i[0], i[1]]
    print("green points of the ground:", g.sum())
b[524:].view("<u2")[:] = (h << 8 | k).astype("<u2").ravel()
data.tofile(F)
