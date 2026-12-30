#!/usr/bin/env python3
"""Are the scene's parts where the tape shows them? Every part (lines after "# part NAME" in the scene file) is a rigid thing: its visible edges are
thrown into each picture and the nearest edge of the tape is looked for. A part whose miss grows or drifts has a wrong shape, place or camera.
usage: parts.py SCENE [--video] [--sheet TIME...]   writes build/parts/SCENE.png, and SCENE.mp4 with the wireframe over the tape"""

import argparse, colorsys, os, subprocess, cv2, numpy as np
from tape import ROOT, PICTURE, FOCAL

a = argparse.ArgumentParser()
a.add_argument("scene")
a.add_argument("--video", action="store_true")
a.add_argument("--sheet", type=float, nargs="*", default=[])
a = a.parse_args()
os.makedirs(ROOT + "/build/parts", exist_ok=True)
L = open(f"{ROOT}/scenes/{a.scene}.txt").read().splitlines()
part = "ground"
polys = []
span = next(list(map(float, l.split()[1:3])) for l in L if l.startswith("time "))
for l in L:
    w = l.split()
    if l.startswith("# part "):
        part = l[7:]
    elif l.startswith("# end"):
        part = "ground"
    elif w[:1] == ["poly"]:
        polys.append((part, w[1], np.array(w[3:], float).reshape(-1, 3), int(w[2])))
names = list(dict.fromkeys(p[0] for p in polys))
color = {n: tuple(int(255 * c) for c in colorsys.hsv_to_rgb(i * 0.381 % 1, 0.75, 1)) for i, n in enumerate(names)}
K = np.loadtxt(f"{ROOT}/scenes/{next(l.split()[1] for l in L if l.startswith('path '))}")
K = K[(K[:, 0] >= span[0]) & (K[:, 0] <= span[1])]
y, p, r = np.radians(K[:, 4:7]).T
z0 = 0 * y
R = np.stack([np.cos(y), z0, -np.sin(y)], 1)
Up = np.stack([-np.sin(y) * np.sin(p), np.cos(p), -np.cos(y) * np.sin(p)], 1)
F = np.stack([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)], 1)
cr, sr = np.cos(r)[:, None], np.sin(r)[:, None]
M = np.stack([R * cr + Up * sr, Up * cr - R * sr, F], 1)
raw = subprocess.run(
    [
        "ffmpeg",
        "-v",
        "error",
        "-ss",
        f"{K[0, 0] - 0.01:.2f}",
        "-t",
        f"{K[-1, 0] - K[0, 0] + 0.2:.2f}",
        "-i",
        ROOT + "/video/original_hirmu.wmv",
        "-an",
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
V = np.frombuffer(raw, np.uint8).reshape(-1, 200, 320, 3)
gx, gy = np.meshgrid(np.arange(320) + 0.5 - 160, 100 - np.arange(200) - 0.5)
ray = np.stack([gx / FOCAL, gy / FOCAL, 0 * gx + 1], -1)


def clip(c, n=0.3):
    o = []
    for i in range(len(c)):
        s, e = c[i - 1], c[i]
        if (s[2] > n) != (e[2] > n):
            o.append(s + (e - s) * (n - s[2]) / (e[2] - s[2]))
        if e[2] > n:
            o.append(e)
    return np.array(o)


def look(i):  # the pieces of edge that can be seen, by part
    depth = np.full((200, 320), 1e9, np.float32)
    cam = []
    for part, mat, P, b in polys:
        c = (P - K[i, 1:4]) @ M[i].T
        cam.append(c)
        q = clip(c)
        if len(q) < 3:
            continue
        n = np.linalg.svd(q - q.mean(0))[2][2]
        dn = ray @ n
        z = np.where(np.abs(dn) > 1e-6, (q.mean(0) @ n) / np.where(np.abs(dn) > 1e-6, dn, 1), 1e9).astype(np.float32)
        m = np.zeros((200, 320), np.uint8)
        cv2.fillPoly(
            m,
            [
                np.int32(
                    np.clip(
                        np.stack([160 + FOCAL * q[:, 0] / q[:, 2], 100 - FOCAL * q[:, 1] / q[:, 2]], 1), -9999, 9999
                    )
                    * 16
                )
            ],
            1,
            shift=4,
        )
        m = (m > 0) & (z > 0)
        depth[m] = np.minimum(depth[m], z[m])
    far = cv2.dilate(depth, np.ones((3, 3)))
    out = []
    for (part, mat, P, b), c in zip(polys, cam):
        for j in range(len(c)):
            s, e = c[j - 1], c[j]
            if max(s[2], e[2]) < 0.3:
                continue
            if s[2] < 0.3:
                s = e + (s - e) * (e[2] - 0.3) / (e[2] - s[2])
            if e[2] < 0.3:
                e = s + (e - s) * (s[2] - 0.3) / (s[2] - e[2])
            u, v = (np.array([160 + FOCAL * q[0] / q[2], 100 - FOCAL * q[1] / q[2]]) for q in (s, e))
            n = int(np.clip(np.linalg.norm(v - u), 2, 900))
            w = np.linspace(0, 1, n)[:, None]
            t = u + (v - u) * w
            z = 1 / (1 / s[2] + (1 / e[2] - 1 / s[2]) * w[:, 0])
            ok = (t > 1).all(1) & (t[:, 0] < 319) & (t[:, 1] < 199)
            g = np.clip(t, 0, [319, 199]).astype(int)
            ok &= z < far[g[:, 1], g[:, 0]] * 1.02
            if ok.sum() >= 3:
                out.append((part, t[ok]))
    return out


def miss(i, t):  # signed distance to the strongest tape edge of that direction within 7 pixels
    u = t[-1] - t[0]
    l = np.linalg.norm(u)
    if l < 7:
        return None
    u /= l
    n = np.array([-u[1], u[0]])
    o = np.arange(-7, 7.1, 0.5)
    q = t[::2][:, None] + n * o[None, :, None]
    s = cv2.remap(
        G[i],
        np.float32(q[..., 0] - 0.5),
        np.float32(q[..., 1] - 0.5),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    ).mean(0)
    d = np.abs(np.convolve(s, [1, 1, 0, -1, -1], "same")) / 2
    d[:2] = d[-2:] = 0
    d = d * (1 - np.abs(o) / 14)
    return o[d.argmax()] if d.max() > 3 else None


idx = np.clip(np.round((K[:, 0] - K[0, 0]) * 25).astype(int), 0, len(V) - 1)
G = [cv2.GaussianBlur(cv2.cvtColor(V[k], cv2.COLOR_BGR2GRAY), (0, 0), 0.8).astype(np.float32) for k in idx]
rows = {n: [] for n in names}
frames = []
want = [int(np.abs(K[:, 0] - t).argmin()) for t in a.sheet or np.linspace(K[0, 0], K[-1, 0], 8)[1:-1]]
sheet = []
for i in range(len(K)):
    E = look(i)
    draw = a.video or i in want
    for n in names:
        m = [(q, len(t)) for p, t in E if p == n for q in [miss(i, t)] if q is not None]
        if m:
            q, w = np.array(m).T
            rows[n].append((K[i, 0], np.average(np.abs(q), weights=w)))
    if draw:
        g = cv2.convertScaleAbs(cv2.resize(V[idx[i]], None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC), alpha=1.5)
        for p, t in E:
            for q in np.split(t, np.nonzero(np.linalg.norm(np.diff(t, axis=0), axis=1) > 3)[0] + 1):
                cv2.polylines(g, [np.int32(q * 3)], False, color[p], 1, cv2.LINE_AA)
        cv2.putText(g, f"{K[i, 0]:.2f}", (880, 590), 0, 0.7, (255, 255, 255), 2)
        for k, n in enumerate(names):
            cv2.putText(g, n, (8, 590 - 18 * k), 0, 0.5, color[n], 1, cv2.LINE_AA)
        frames.append(g)
        if i in want:
            sheet.append(g)
print(
    f"{a.scene}: how far each part's edges lie from the tape's, in pixels\n{'part':<16}{'pictures':>9}{'middle':>8}{'worst tenth':>13}  worst at"
)
for n in names:
    if rows[n]:
        q = np.array(rows[n])
        print(
            f"{n:<16}{len(q):>9}{np.median(q[:, 1]):>8.2f}{np.percentile(q[:, 1], 90):>13.2f}  {q[q[:, 1].argmax(), 0]:.2f} s"
        )
sheet += [sheet[-1] * 0] * (len(sheet) % 2)
cv2.imwrite(
    f"{ROOT}/build/parts/{a.scene}.png", np.vstack([np.hstack(sheet[i : i + 2]) for i in range(0, len(sheet), 2)])
)
if a.video:
    o = f"{ROOT}/build/parts/{a.scene}.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            "960x600",
            "-r",
            "25",
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            o,
        ],
        input=b"".join(f.tobytes() for f in frames),
        check=True,
    )
    print(o)
