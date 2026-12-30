#!/usr/bin/env python3
"""Turns a scene's sheets of 16 bits into tiles of 8 bits with one palette of up to 128 colours for the scene (k-means, weighted by how often a colour is used).
usage: tiles8.py SCENE [OUT [haze]]   haze: palettes for light and haze apart, for a scene whose haze is not dark   reads scenes/SCENE.txt and build/sheets/*.raw, writes scenes/OUT.txt, build/sheets/*.t8 and build/sheets/OUT.pal"""

import re, sys, numpy as np
from tape import ROOT
import os

POWER = float(os.environ.get("POWER", 0.35))
A = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else A
L = open(ROOT + f"/scenes/{A}.txt").read().splitlines()
D = ROOT + "/build/sheets/"
S = [q.split() for q in L if q.startswith("sheet ")]
pic = {q[1]: np.fromfile(D + q[1] + ".raw", "<u2")[: int(q[2]) * int(q[3])] for q in S}
c, n = np.unique(np.concatenate(list(pic.values())) & 0x7FFF, return_counts=True)
K = min(128, len(c))
rgb = lambda c: np.stack([c & 31, c >> 5 & 31, c >> 10 & 31], 1) * np.array([1.0, 1.3, 0.8])
X, w = rgb(c), n**POWER
m = X[[int(w.argmax())]]
while len(m) < K:
    m = np.vstack([m, X[(((X[:, None] - m[None]) ** 2).sum(2).min(1) * w).argmax()]])
for _ in range(30):
    k = ((X[:, None] - m[None]) ** 2).sum(2).argmin(1)
    m = np.stack([np.average(X[k == i], 0, w[k == i]) if (k == i).any() else m[i] for i in range(K)])
q = np.clip((m / [1.0, 1.3, 0.8]).round(), 0, 31).astype(int)
(q[:, 0] | q[:, 1] << 5 | q[:, 2] << 10).astype("<u2").tofile(D + OUT + ".pal")
k = ((X[:, None] - rgb(q[:, 0] | q[:, 1] << 5 | q[:, 2] << 10)[None]) ** 2).sum(2).argmin(1)
table = np.zeros(32768, np.uint8)
table[c] = (k * 2 - 128).astype(np.int8).view(np.uint8)
for name, p in pic.items():
    table[p & 0x7FFF].tofile(D + name + ".t8")
i = next(i for i, q in enumerate(L) if q.startswith("sheet "))
L.insert(i, f"palette {OUT} {K}" + (" haze" if "haze" in sys.argv else ""))
open(ROOT + f"/scenes/{OUT}.txt", "w").write("\n".join(re.sub("^sheet ", "tile ", q) for q in L) + "\n")
print("%d colours made %d, %d KB" % (len(c), K, sum(map(len, pic.values())) // 1024))
