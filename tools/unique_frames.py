#!/usr/bin/env python3
"""Find the frames of the capture that show a new picture, and write them to a TSV.

A frame is a repeat if it differs from the one before much less than its neighbours do (RATIO), so slow camera
moves aren't mistaken for repeats. Where nothing moves (STILL: tape noise only) that can't be told: 'still'.
usage: unique_frames.py VIDEO OUT.tsv     needs ffmpeg and numpy
"""

import subprocess, sys
import numpy as np

W, H, FPS = 280, 180, 25
RATIO, STILL = 0.5, 1.15  # STILL: times the noise floor of the whole tape


def differences(video):
    p = subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            video,
            "-an",
            "-vf",
            f"crop={W}:{H}:20:26,format=gray,gblur=sigma=1.5",
            "-f",
            "rawvideo",
            "-",
        ],
        stdout=subprocess.PIPE,
    )
    last, out = None, []
    while len(b := p.stdout.read(W * H)) == W * H:
        f = np.frombuffer(b, np.uint8).astype(np.int16)
        out.append(0.0 if last is None else float(np.abs(f - last).mean()))
        last = f
    if p.wait():
        sys.exit("ffmpeg failed")
    return np.array(out)


def classify(d):
    lit = d[d > 0.02]
    floor = np.percentile(lit, 10)
    kind = []
    for i, v in enumerate(d):
        near = np.r_[d[max(0, i - 4) : i], d[i + 1 : i + 5]]
        m = np.median(near)
        kind.append("still" if m < floor * STILL else "repeat" if v < m * RATIO else "new")
    return floor, kind


if __name__ == "__main__":
    d = differences(sys.argv[1])
    floor, kind = classify(d)
    with open(sys.argv[2], "w") as f:
        f.write("frame\ttime\tdifference\tkind\n")
        for i, (v, k) in enumerate(zip(d, kind)):
            f.write(f"{i}\t{i / FPS:.2f}\t{v:.3f}\t{k}\n")
    print(f"{len(d)} frames, noise floor {floor:.3f}")
    print("from  new repeat still  share of repeats in each phase of 5   gaps between repeats")
    for s in range(0, min(len(d), 300 * FPS), 10 * FPS):
        k = kind[s : s + 10 * FPS]
        r = [i + s for i, x in enumerate(k) if x == "repeat"]
        ph = np.bincount([i % 5 for i in r], minlength=5)
        g = np.bincount(np.diff(r), minlength=1) if len(r) > 1 else []
        print(
            f"{s // FPS:4d}s {k.count('new'):4d} {len(r):5d} {k.count('still'):5d}   {ph.tolist()}   { ({n: int(c) for n, c in enumerate(g) if c}) }"
        )
