#!/usr/bin/env python3
"""Scores scenes against the tape: SSIM of brightness and colour, only on frames that show a new picture.

usage: compare.py [-n FRAMES] [-s SHEET.png] [--plain] [--all] [SCENE...]     needs numpy, ffmpeg and build/demo
Ours goes through a rough copy of what the tape does: blur, more for colour, and the tape's edges (two dark rows on top, then a little too bright there and on the left), which were measured in the
island, canyon and night scenes and moved where a scene begins elsewhere on the tape (TOPS in tape.py). --plain leaves the edges out. Each frame may be up to one frame early or late.
'grey': the score of a plain picture in the tape's mean colour. A scene that isn't clearly better shows nothing yet.
'held back': the score of the pictures the scene was not fitted to (not in scenes/SCENE.fitted).
Left out are the seconds in BROKEN, where the recording is torn, and the frames that `torn` finds in the scenes of STILL; --all keeps those."""

import argparse, csv, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tape import PICTURE, ROOT, edge, times

W, H = 320, 200
BROKEN = [(240.26, 241.34)]  # the hall: the tape shows nothing but tracking errors

# scenes whose picture stands still: from, to, rows from the top that never change, and a second of it where the tape is whole. A frame is torn if one of these rows
# is more than 8 levels off that second's median, seen on the tape alone. Whole frames are 1 to 7 off.
STILL = dict(sega=(279.3, 299, 145, 286.3, 287.5))
ALL = SMOOTH = False


def torn(s, frames):
    if s not in STILL or ALL:
        return set()
    a, b, rows, c, d = STILL[s]
    look = lambda i: blur(tapeframe(i).mean(2), 1.5)[:rows]
    pool = ThreadPoolExecutor(8)
    m = np.median(list(pool.map(look, range(int(c * 25), int(d * 25)))), 0)
    F = [i for i in frames if a <= i / 25 < b]
    return {i for i, x in zip(F, pool.map(look, F)) if np.abs(x - m).mean(1).max() > 8}


def blur(a, s):
    r = int(2.5 * s + 0.5)
    k = np.exp(-(np.arange(-r, r + 1) ** 2) / (2 * s * s))
    k = (k / k.sum()).astype(np.float32)
    a = a.astype(np.float32)
    for ax in (0, 1):
        p = np.pad(a, [(r, r) if i == ax else (0, 0) for i in range(a.ndim)], mode="edge")
        n = a.shape[ax]
        cut = lambda i: p[i : i + n] if ax == 0 else p[:, i : i + n]
        a = cut(r) * k[r]
        for i in range(r):
            a += (cut(i) + cut(2 * r - i)) * k[i]
    return a


EDGE = edge()


def ycc(rgb, tape, e=None):
    if not tape:
        rgb = rgb * (EDGE if e is None else e)
    y = rgb @ [0.299, 0.587, 0.114]
    cb = (rgb[..., 2] - y) * 0.564
    cr = (rgb[..., 0] - y) * 0.713
    s = 1.5 if tape else 1.7  # 1.5 hides the noise; the tape is a bit soft already
    return np.stack([blur(y, s), blur(cb, s + 1.5), blur(cr, s + 1.5)], -1)


def ssim(a, b):
    ma, mb = blur(a, 1.5), blur(b, 1.5)
    va, vb, c = blur(a * a, 1.5) - ma * ma, blur(b * b, 1.5) - mb * mb, blur(a * b, 1.5) - ma * mb
    m = (2 * ma * mb + 6.5) * (2 * c + 58.5) / ((ma * ma + mb * mb + 6.5) * (va + vb + 58.5))
    return m[..., 0] * 0.8 + m[..., 1] * 0.1 + m[..., 2] * 0.1


def tapeframe(i):
    b = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            f"{i / 25 + 0.002:.3f}",
            "-i",
            ROOT + "/video/original_hirmu.wmv",
            "-frames:v",
            "1",
            "-vf",
            PICTURE,
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-",
        ],
        capture_output=True,
        check=True,
    ).stdout
    return np.frombuffer(b, np.uint8).reshape(H, W, 3).astype(np.float32)


def scene(s, n):
    a, b = times(s)
    new = [
        int(r["frame"])
        for r in csv.DictReader(open(ROOT + "/video/unique_frames.tsv"), delimiter="\t")
        if a + 0.1 <= float(r["time"]) < b - 0.1
        and r["kind"] != "repeat"
        and not any(p <= float(r["time"]) < q for p, q in BROKEN)
    ]
    bad = torn(s, new)
    whole = len(new)
    new = [i for i in new if i not in bad]
    if bad:
        print(f"{s}: {len(bad)} of {whole} frames are torn on the tape and left out")
    pick = [new[int((k + 0.5) * len(new) / n)] for k in range(n)]
    with tempfile.NamedTemporaryFile() as f:
        info = subprocess.run(
            [ROOT + "/build/demo", "--dump-smooth" if SMOOTH else "--dump", f"{ROOT}/scenes/{s}.txt", f.name]
            + [f"{(i + d) / 25:.3f}" for i in pick for d in (-1, 0, 1)],
            capture_output=True,
            text=True,
            check=True,
        )
        ours = np.fromfile(f.name, np.uint8).reshape(n, 3, H, W, 3).astype(np.float32)
    score, grey, pairs = [], [], []
    e = EDGE if (EDGE == 1).all() else edge(s)
    for k, i in enumerate(pick):
        t = tapeframe(i)
        ty = ycc(t, True)
        m = [ssim(ycc(o, False, e), ty) for o in ours[k]]
        j = int(np.argmax([x.mean() for x in m]))
        score.append(m[j].mean())
        grey.append(ssim(ycc(np.broadcast_to(t.mean((0, 1)), t.shape).astype(np.float32), False, e), ty).mean())
        pairs.append((t, ours[k][j], m[j]))
    return s, np.array(score), np.array(grey), pairs, (info.stdout + info.stderr).strip(), pick


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=12)
    ap.add_argument("-s")
    ap.add_argument("--plain", action="store_true")
    ap.add_argument("--smooth", action="store_true", help="with the release's cameras (tools/camera_keys.py)")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("scene", nargs="*")
    o = ap.parse_args()
    ALL = o.all
    SMOOTH = o.smooth
    if o.plain:
        EDGE[:] = 1
    names = o.scene or open(ROOT + "/scenes/demo.txt").read().split()
    rows = []
    with ThreadPoolExecutor(min(6, os.cpu_count())) as ex:
        for s, sc, gr, pairs, info, pick in ex.map(lambda s: scene(s, o.n), names):
            print(
                f"{s:9s} {sc.mean():.3f}  worst {sc.min():.3f} at {pick[int(sc.argmin())] / 25:.1f}s  grey {gr.mean():.3f}  | {info}",
                flush=True,
            )
            fitted = f"{ROOT}/scenes/{s}.fitted"
            if os.path.exists(fitted):
                seen = np.array([min(abs(i / 25 - u) for u in np.loadtxt(fitted)) < 0.03 for i in pick])
                if 0 < seen.sum() < len(seen):
                    print(
                        f"{'':9s} fitted {sc[seen].mean():.3f} ({seen.sum()})  held back {sc[~seen].mean():.3f} ({(~seen).sum()})",
                        flush=True,
                    )
            rows += [
                np.concatenate(
                    [
                        np.concatenate([p[0] for p in pairs], 1),
                        np.concatenate([p[1] for p in pairs], 1),
                        np.concatenate([np.repeat((1 - np.clip(p[2], 0, 1))[..., None] * 255, 3, 2) for p in pairs], 1),
                    ],
                    0,
                )
            ]
    if o.s:
        a = np.concatenate(rows, 0).clip(0, 255).astype(np.uint8)
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-s",
                f"{a.shape[1]}x{a.shape[0]}",
                "-i",
                "-",
                o.s,
            ],
            input=a.tobytes(),
            check=True,
        )
