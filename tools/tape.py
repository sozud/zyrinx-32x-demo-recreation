#!/usr/bin/env python3
"""Cuts the tape for the viewer: build/tape/SCENE.raw, 320x200, 15 bits.  usage: tape.py [SCENE...] (about 3 MB for a second)"""

import os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PICTURE = "crop=293:198:16:21,scale=320:200:flags=bicubic"  # where the 32X's picture is on the tape


def times(scene):
    return map(float, re.search(r"^time\s+(\S+)\s+(\S+)", open(f"{ROOT}/scenes/{scene}.txt").read(), re.M).groups())


def last(
    scene, b
):  # where the viewer's strip ends: with `fadeout` the scene goes on until the music is gone, src/ending.h
    return 299.0 if re.search(r"^fadeout", open(f"{ROOT}/scenes/{scene}.txt").read(), re.M) else b + 0.08


if __name__ == "__main__":
    os.makedirs(ROOT + "/build/tape", exist_ok=True)
    for s in sys.argv[1:] or open(ROOT + "/scenes/demo.txt").read().split():
        a, b = times(s)
        to = f"{ROOT}/build/tape/{s}.raw"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-ss",
                str(a),
                "-t",
                str(last(s, b) - a),
                "-i",
                ROOT + "/video/original_hirmu.wmv",
                "-an",
                "-vf",
                PICTURE,
                "-pix_fmt",
                "bgr555le",
                "-f",
                "rawvideo",
                to + ".new",
            ],
            check=True,
        )
        os.replace(to + ".new", to)  # an open viewer goes on with the old one
FOCAL = 160  # of the 320 wide picture: 90 degrees across


def video(a, b):  # every tape picture from second a to b, 320x200, blue first
    import subprocess, numpy as np

    return np.frombuffer(
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-ss",
                f"{a - 0.01:.2f}",
                "-t",
                f"{b - a + 0.2:.2f}",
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
        ).stdout,
        np.uint8,
    ).reshape(-1, 200, 320, 3)


# Two scenes begin elsewhere on the tape than the polygon scenes, whose 200 lines PICTURE cuts out (from raw row 20: ffmpeg rounds the 21 down). Read off the raw tape, halfway
# from the black border: polygons 20.6 to 218.4, voxel 19.2 to 220.6 (Lemon's landscape has about 203 lines), swirl 22.4 to 220.6. Here are the first rows' brightness against
# the picture's middle, measured in flat parts, for the landscape's sky and the swirl; their last row is whole
TOPS = {"voxel": [0.81, 1.05, 1.05, 1.04, 1.03, 1.03, 1.02, 1.02, 1.01, 1.01, 1.01], "swirl": [0.05, 0.05, 0.35, 0.84]}


def edge(
    scene=None,
):  # what the tape does to the brightness at its edges, measured in the island, canyon and night scenes: a factor for each point
    import numpy as np

    if scene in TOPS:
        e = np.repeat(edge()[100:101], 200, 0)
        e[: len(TOPS[scene])] *= np.float32(TOPS[scene])[:, None, None]
        return e
    e = np.ones((200, 320, 1), np.float32)
    e[:14] *= np.float32([0.35, 0.88, 1.06, 1.06, 1.06, 1.06, 1.05, 1.05, 1.05, 1.04, 1.03, 1.02, 1.01, 1.01])[
        :, None, None
    ]
    e[-1] *= 0.94
    e[:, :16] *= np.float32(
        [0.88, 1.04, 1.07, 1.05, 1.07, 1.06, 1.06, 1.06, 1.05, 1.04, 1.03, 1.03, 1.02, 1.02, 1.01, 1.01]
    )[:, None]
    return e


def snap(
    c,
):  # the 32X colour (5 bits each) that looks nearest: brightness first, then the tint; as the middle of its step, so that nothing rounds it away
    import itertools, numpy as np

    c = np.asarray(c, float)
    a = np.floor(c / 8)
    q = np.array(list(itertools.product((-1, 0, 1), repeat=3))) + a
    q = q[((q >= 0) & (q < 32)).all(1)]
    d = q * 8 + np.floor(q / 4) - c
    y = d @ [0.299, 0.587, 0.114]
    e = 3 * y**2 + ((d - y[:, None]) ** 2).sum(1)
    return (q[e.argmin()] * 8 + 4).astype(int)
