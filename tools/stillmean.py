#!/usr/bin/env python3
"""A picture that stands still on the tape, recovered: the mean of all its frames that are not torn, the tape's edges taken out, sharpened by as much as the tape is soft, 15 bits with a
fine pattern. From row TEXT on the redrawn picture OLD is kept (the crisp lettering). usage: stillmean.py SCENE FROM TO TEXT OLD OUT   e.g. sega 283.8 298.8 167 sega_glass sega_mean
--ref: instead writes build/stills_tape/SCENE.raw, that the drawn logos are fitted to"""

import csv, sys, numpy as np, compare as c
from concurrent.futures import ThreadPoolExecutor
from tape import ROOT

s, a, b, row, old, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]), *sys.argv[5:7]
SOFT, ROUNDS = 1.0, 12
F = [
    int(r["frame"])
    for r in csv.DictReader(open(ROOT + "/video/unique_frames.tsv"), delimiter="\t")
    if a <= float(r["time"]) < b and r["kind"] != "repeat"
]
bad = c.torn(s, F)
F = [i for i in F if i not in bad]
X = np.stack(list(ThreadPoolExecutor(8).map(c.tapeframe, F)))
m = np.median(X, 0)
k = np.abs(X - m).mean((1, 2, 3))
X = X[k < np.percentile(k, 80)]
t = np.sort(X, 0)[len(X) // 5 : len(X) - len(X) // 5].mean(0) / np.maximum(c.EDGE, 0.5)
print(len(X), "frames of", len(F) + len(bad))
if "--ref" in sys.argv:  # not sharpened, no pattern: what drawlogo.py and sega_glass.py are fitted to
    q = np.clip(np.round(t / 8.226), 0, 31).astype(np.uint16)
    (q[..., 0] | q[..., 1] << 5 | q[..., 2] << 10).astype("<u2").tofile(f"{ROOT}/build/stills_tape/{s}.raw")
    sys.exit()
t = np.maximum(t, 0.3)
p = t.copy()  # Richardson-Lucy, brightness and colour alike
for _ in range(ROUNDS):
    p *= c.blur(t / np.maximum(c.blur(p, SOFT), 0.3), SOFT)
bay = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.47
g = np.clip(np.floor(p / 8.226 + 0.5 + bay[np.arange(200) % 4][:, np.arange(320) % 4][..., None] * 0.7), 0, 31).astype(
    np.uint16
)
dark = np.sort(t.max(2).ravel())[2000] + 6
g[c.blur(t.max(2), 1.5) < dark] = (0, 0, 1)  # the plain ground: no pattern
v = (g[..., 0] | g[..., 1] << 5 | g[..., 2] << 10).astype("<u2")
d = np.fromfile(f"{ROOT}/build/stills/{old}.raw", "<u2").reshape(200, 320)
v[row:] = d[row:]
v.tofile(f"{ROOT}/build/stills/{out}.raw")
