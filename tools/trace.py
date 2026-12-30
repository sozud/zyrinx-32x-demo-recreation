#!/usr/bin/env python3
"""Reads positions off the tape with a solved camera, in axes where the ground is level (y = 0). Pixels are of the 320x200 picture.
trace.py SCENE path OUT.path              the camera in those axes
trace.py SCENE grid OUT.png TIME...       pictures with a grid to read pixels from
trace.py SCENE at TIME U,V[,U2,V2]...     ground position of U,V; with U2,V2 also how high the point U2,V2 straight above it is
trace.py SCENE marks FILE [--level]       places the marks of a file: NAME TIME U V, the same name in two or more pictures; names that
                                          start with g_ are on the ground, and --level makes the plane through them y = 0"""

import subprocess, sys, numpy as np, cv2
from tape import ROOT, PICTURE, FOCAL


class Solve:
    def __init__(s, scene):
        d = f"{ROOT}/build/sfm/{scene}"
        K = np.loadtxt(f"{d}/{scene}.path")
        L = np.loadtxt(d + "/level.txt")
        M, o = L[:3], L[3]
        s.t = K[:, 0]
        y, p, r = np.radians(K[:, 4:7]).T
        z0 = 0 * y
        R = np.stack([np.cos(y), z0, -np.sin(y)], 1)
        U = np.stack([-np.sin(y) * np.sin(p), np.cos(p), -np.cos(y) * np.sin(p)], 1)
        s.F = np.stack([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)], 1) @ M.T
        cr, sr = np.cos(r)[:, None], np.sin(r)[:, None]
        s.X = (R * cr + U * sr) @ M.T
        s.Y = (U * cr - R * sr) @ M.T
        s.C = (K[:, 1:4] - o) @ M.T

    def ray(s, t, u, v):
        i = np.abs(s.t - t).argmin()
        return s.C[i], s.F[i] + s.X[i] * (u - 160) / FOCAL + s.Y[i] * (100 - v) / FOCAL

    def ground(s, t, u, v, h=0):
        c, d = s.ray(t, u, v)
        return c + d * (h - c[1]) / d[1]

    def above(s, t, base, u, v):  # the height over base where the ray passes closest to the upright line
        c, d = s.ray(t, u, v)
        w = base - c
        k = (w[0] * d[0] + w[2] * d[2]) / (d[0] ** 2 + d[2] ** 2)
        return c[1] + d[1] * k

    def place(s, seen):  # where the rays of all its pictures meet, and how far they miss it, in pixels
        A, b, rays = np.zeros((3, 3)), np.zeros(3), [s.ray(*q) for q in seen]
        for _ in range(5):
            A[:] = 0
            b[:] = 0
            for c, d in rays:
                w = 1 if _ == 0 else 1 / max(1e-6, (x - c) @ (x - c))
                e = d / np.linalg.norm(d)
                Q = (np.eye(3) - np.outer(e, e)) * w
                A += Q
                b += Q @ c
            x = np.linalg.solve(A, b)
        miss = []
        for t, u, v in seen:
            i = np.abs(s.t - t).argmin()
            e = x - s.C[i]
            z = e @ s.F[i]
            miss.append(np.hypot(160 + FOCAL * (e @ s.X[i]) / z - u, 100 - FOCAL * (e @ s.Y[i]) / z - v))
        return x, max(miss)

    def path(s):
        f, ri = s.F, s.X
        yaw = np.unwrap(np.arctan2(f[:, 0], f[:, 2]))
        pit = np.arcsin(f[:, 1])
        flat = np.stack([np.cos(yaw), 0 * yaw, -np.sin(yaw)], 1)
        up = np.stack([-np.sin(yaw) * np.sin(pit), np.cos(pit), -np.cos(yaw) * np.sin(pit)], 1)
        rol = np.arctan2((ri * up).sum(1), (ri * flat).sum(1))
        return np.c_[s.t, s.C, np.degrees(np.stack([yaw, pit, rol], 1))]


def picture(t):
    return np.frombuffer(
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-ss",
                f"{max(0, t - 0.01):.2f}",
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
        ).stdout,
        np.uint8,
    ).reshape(200, 320, 3)


if __name__ == "__main__":
    s = Solve(sys.argv[1])
    a = sys.argv[3:]
    if sys.argv[2] == "path":
        np.savetxt(a[0], s.path(), fmt="%.3f")
    elif sys.argv[2] == "grid":
        out = []
        for t in map(float, a[1:]):
            t = s.t[np.abs(s.t - t).argmin()]  # only pictures whose camera is known
            g = cv2.convertScaleAbs(cv2.resize(picture(t), None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC), alpha=1.7)
            for q in range(0, 320, 20):
                cv2.line(g, (q * 3, 0), (q * 3, 600), (0, 255, 255) if q % 100 == 0 else (120, 120, 120), 1)
                cv2.putText(g, str(q), (q * 3 + 1, 10), 0, 0.35, (255, 255, 255), 1)
            for q in range(0, 200, 20):
                cv2.line(g, (0, q * 3), (960, q * 3), (0, 255, 255) if q % 100 == 0 else (120, 120, 120), 1)
                cv2.putText(g, str(q), (1, q * 3 + 11), 0, 0.35, (255, 255, 255), 1)
            cv2.putText(g, f"{t:.2f}", (860, 590), 0, 0.7, (0, 255, 0), 2)
            out.append(g)
        cv2.imwrite(a[0], np.vstack(out))
    elif sys.argv[2] == "marks":
        seen = {}
        for l in open(a[0]):
            q = l.split("#")[0].split()
            if q:
                seen.setdefault(q[0], []).append(tuple(map(float, q[1:4])))
        at = {k: s.place(v) for k, v in seen.items() if len(v) > 1}
        if "--level" in a:
            g = [(k, x, 1 / (1 + m)) for k, (x, m) in at.items() if k.startswith("g_") and m < 10]
            if len(g) < 4:
                sys.exit("too few ground marks fit; the level stays as it is")
            G = np.array([x for _, x, _ in g])
            w = np.array([q for _, _, q in g])
            o = w @ G / w.sum()
            n = np.linalg.svd((G - o) * np.sqrt(w)[:, None])[2][2]
            n *= np.sign(n[1])
            off = (G - o) @ n
            if np.abs(off).max() > 0.06 * np.ptp(G, axis=0).max():
                sys.exit("the ground marks aren't on one plane; the level stays as it is")
            print(
                f"level: turned by {np.degrees(np.arccos(n[1])):.2f} degrees; from the plane:",
                ", ".join(f"{k} {q:+.2f}" for (k, _, _), q in zip(g, off)),
            )
            f = f"{ROOT}/build/sfm/{sys.argv[1]}/level.txt"
            L = np.loadtxt(f)
            M, p0 = L[:3], L[3]
            ax = np.array([1.0, 0, 0]) - n * n[0]
            ax /= np.linalg.norm(ax)
            az = np.cross(ax, n)
            az *= np.sign(az[2])
            N = np.stack([ax, n, az])
            np.savetxt(f, np.vstack([N @ M, p0 + o @ M]))
            s = Solve(sys.argv[1])
            at = {k: s.place(v) for k, v in seen.items() if len(v) > 1}
        for k, (x, m) in at.items():
            print(f"{k:14s} {x[0]:8.2f} {x[1]:7.2f} {x[2]:8.2f}   {len(seen[k])} pictures, misses by {m:.1f} px")
    else:
        t = float(a[0])
        for q in a[1:]:
            n = [float(k) for k in q.split(",")]
            b = s.ground(t, *n[:2])
            print(f"{q}: x {b[0]:.2f} z {b[2]:.2f}" + (f" height {s.above(t, b, *n[2:]):.2f}" if len(n) > 2 else ""))
