#!/usr/bin/env python3
"""A scene's faces as lines over the tape, hidden ones left out, and the land from above.   usage: wire.py OUT.png TIME[,TIME...] SCENE [SCENE ...]"""

import sys, numpy as np, cv2
from pick import *
from tape import video

out, times, names = sys.argv[1], [float(t) for t in sys.argv[2].split(",")], sys.argv[3:]
Z = 3
rows = []


def clip(p, near=0.4):
    o = []
    for a, b in zip(p, np.roll(p, -1, 0)):
        if a[2] >= near:
            o.append(a)
        if (a[2] >= near) != (b[2] >= near):
            o.append(a + (b - a) * (near - a[2]) / (b[2] - a[2]))
    return np.array(o)


S_ = {}
for s in names:
    L = open(f"{ROOT}/scenes/{s}.txt").read().splitlines()
    S_[s] = (
        list(faces(L)),
        np.loadtxt(f"{ROOT}/scenes/" + next(l.split()[1] for l in L if l.startswith("path"))),
        L.index("# part gate, left post") if "# part gate, left post" in L else 1 << 30,
    )
for t in times:
    row = []
    for s in names:
        FA, P, end = S_[s]
        e, M = camera(P, t - 0.04)
        im = cv2.resize(
            np.clip(video(t, t)[0] * 1.5, 0, 255).astype(np.uint8), (320 * Z, 200 * Z), interpolation=cv2.INTER_CUBIC
        )
        ink = np.zeros_like(im)
        q = []
        for n, w, v in FA:
            c = clip((v - e) @ M.T)
            if len(c) > 2 and c[:, 2].mean() < 90:
                q.append((c[:, 2].mean(), n, c))
        for _, n, c in sorted(q, key=lambda a: -a[0]):
            p = np.int32(
                np.clip(
                    np.c_[(160 + FOCAL * c[:, 0] / c[:, 2]) * Z, (100 - FOCAL * c[:, 1] / c[:, 2]) * Z], -9000, 9000
                )
            )
            cv2.fillConvexPoly(ink, p, (1, 1, 1))
            cv2.polylines(ink, [p], True, (90, 255, 255) if n < end else (255, 160, 60), 1, cv2.LINE_AA)
        m = ink.max(-1) > 1
        im = (im * 0.75).astype(np.uint8)
        im[m] = np.maximum(im[m], ink[m])
        cv2.putText(im, f"{s} {t:.1f}  {len(q)} faces", (8, 20), 0, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
        row.append(im)
    rows.append(np.hstack(row))
cv2.imwrite(out, np.vstack(rows))
