#!/usr/bin/env python3
"""The plants, stones and lamps of Lemon's landscape. scenes/voxel.shapes has the outline of each, by hand and eye, and where the tape shows it large and clear:
= NAME WIDE HIGH PICTURE X Y WIDE HIGH, first in points, then the number of the tape's picture (25 a second) and the box on it. The colours are read from there.
usage: voxel_things.py    writes build/voxel/NAME.bin with the colours of build/voxel/map.bin"""

import numpy as np, cv2
from tape import ROOT, video, edge

cv2.setNumThreads(1)
pal = np.fromfile(ROOT + "/build/voxel/map.bin", np.uint8)[4:388].reshape(128, 3).astype(float)
things = []
for l in open(ROOT + "/scenes/voxel.shapes"):
    if l[0] == "=":
        things.append((l.split()[1], list(map(float, l.split()[4:])), []))
    elif l[0] in ".#":
        things[-1][2].append([c == "#" for c in l.strip()])
for name, (n, x, y, w, h), rows in things:
    a = np.array(rows)
    H, W = a.shape
    p = np.asarray(video(n / 25, n / 25 + 0.02)[0])[..., ::-1].astype(np.float32) / edge("voxel")
    p = p + 0.5 * (p - cv2.GaussianBlur(p, (0, 0), 1.0))
    c = cv2.warpAffine(
        p,
        np.float32([[w / W, 0, x + w / W / 2 - 0.5], [0, h / H, y + h / H / 2 - 0.5]]),
        (W, H),
        flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
        borderMode=cv2.BORDER_REPLICATE,
    )
    i = ((c[:, :, None] - pal) ** 2).sum(-1).argmin(-1)
    open(f"{ROOT}/build/voxel/{name}.bin", "wb").write(
        b"VOXP" + np.array(a.shape[::-1], "<u2").tobytes() + np.where(a, i, 255).astype(np.uint8).tobytes()
    )
print(len(things), "things")
