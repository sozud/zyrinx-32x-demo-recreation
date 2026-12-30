#!/usr/bin/env python3
"""Makes every picture and texture of the show that isn't in the repository, from the tape: the logos, the tiles of canyon, hall and corridor, Lemon's landscape.
usage: assets.py [logos] [canyon] [hall] [corridor] [voxel]     all of them without a name; the landscape takes about a quarter of an hour, the rest one or two
Needs video/original_hirmu.wmv, build/demo (make build/demo), ffmpeg, a C compiler, and Python with numpy, scipy and opencv-python. The same tape gives the same files."""

import os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEPS = {
    "logos": [
        "stillmean.py sega 283.8 298.8 167 sega_glass sega_mean --ref",
        "drawlogo.py lemon",
        "drawlogo.py zyrinx",
        "drawlogo.py sega",
        "sega_glass.py",
    ],
    "canyon": ["canyon_spots.py"],
    "hall": ["tiles_from_tape.py hall 150 5"],
    "corridor": ["tiles_from_tape.py corridor 150"],
    "voxel": [
        "voxel_map.py",
        "voxel_things.py",
        "voxel_sky.py 8",
        "voxel_start.py",
        "voxel_refit.py",
        "voxel_things.py",
        "voxel_start.py",  # once more, after the refit
        "voxel_masts.py",
        "voxel_sky.py 8",
        "voxel_masts.py",  # that has shortened them
        "voxel_ground.py",
        "voxel_tiles.py",
    ],
}  # the landscape's tools leave cameras and things where scenes/voxel.path and voxel.txt have them; only how far a thing stands above the ground follows the map


def run(name):
    t = time.time()
    for s in STEPS[name]:
        r = subprocess.run([sys.executable, *("tools/" + s).split()], cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            return f"{name}: {s} failed\n{r.stderr[-1500:]}"
    print(f"{name}: done in {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    names = sys.argv[1:] or list(STEPS)
    if any(n not in STEPS for n in names):
        sys.exit(__doc__)
    for f, what in (("video/original_hirmu.wmv", "the tape's video"), ("build/demo", "the viewer: make build/demo")):
        if not os.path.exists(f"{ROOT}/{f}"):
            sys.exit(f"assets.py: {f} is missing ({what})")
    for d in ("stills", "stills_tape", "sheets", "voxel", "look"):
        os.makedirs(f"{ROOT}/build/{d}", exist_ok=True)
    L = ROOT + "/video/unique_frames.tsv"  # which of the tape's pictures are new, and which the one before again
    if not os.path.exists(L):
        subprocess.run(
            [sys.executable, "tools/unique_frames.py", "video/original_hirmu.wmv", L + ".new"],
            cwd=ROOT,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        os.replace(L + ".new", L)
        print("unique_frames: done", flush=True)
    with ThreadPoolExecutor(3) as pool:
        bad = [b for b in pool.map(run, names) if b]
    sys.exit("\n".join(bad) if bad else 0)
