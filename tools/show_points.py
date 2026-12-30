#!/usr/bin/env python3
"""Draws the solved points over the tape with the scene's own camera, to check SCENE.path. usage: show_points.py SCENE OUT.png TIME..."""

import sys, subprocess, numpy as np, cv2
from tape import ROOT, PICTURE, FOCAL

s, out, ts = sys.argv[1], sys.argv[2], [float(t) for t in sys.argv[3:]]
K = np.loadtxt(f"{ROOT}/scenes/{s}.path")
P = np.loadtxt(f"{ROOT}/build/sfm/{s}/points.txt")
row = []
for t in ts:
    v = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            f"{t:.2f}",
            "-i",
            ROOT + "/video/original_hirmu.wmv",
            "-frames:v",
            "1",
            "-vf",
            PICTURE,
            "-pix_fmt",
            "bgr24",
            "-f",
            "rawvideo",
            "-",
        ],
        capture_output=True,
    ).stdout
    g = cv2.resize(np.frombuffer(v, np.uint8).reshape(200, 320, 3), None, fx=2, fy=2)
    g = cv2.convertScaleAbs(g, alpha=1.3)
    c = K[np.abs(K[:, 0] - t).argmin()]
    y, p, r = np.radians(c[4:7])
    R = np.array([np.cos(y), 0, -np.sin(y)])
    U = np.array([-np.sin(y) * np.sin(p), np.cos(p), -np.cos(y) * np.sin(p)])
    F = np.array([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)])
    d = P[:, :3] - c[1:4]
    x, u, z = d @ (R * np.cos(r) + U * np.sin(r)), d @ (U * np.cos(r) - R * np.sin(r)), d @ F
    o = (z > 1) & (P[:, 3] < 1)
    h = z[o]
    X, Y = 160 + FOCAL * x[o] / h, 100 - FOCAL * u[o] / h
    for a, b, q in sorted(zip(X, Y, h), key=lambda q: -q[2]):
        if 0 <= a < 320 and 0 <= b < 200:
            cv2.circle(
                g,
                (int(a * 2), int(b * 2)),
                2,
                tuple(int(e) for e in cv2.applyColorMap(np.uint8([[min(255, q * 2.5)]]), cv2.COLORMAP_JET)[0, 0]),
                -1,
            )
    cv2.putText(g, f"{t:.2f}", (8, 390), 0, 0.6, (255, 255, 255), 1)
    row.append(g)
while len(row) % 3:
    row.append(row[0] * 0)
cv2.imwrite(out, np.vstack([np.hstack(row[i : i + 3]) for i in range(0, len(row), 3)]))
