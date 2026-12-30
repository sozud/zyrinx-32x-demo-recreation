#!/usr/bin/env python3
"""Finds a scene's camera and a cloud of points from the tape alone (structure from motion, with COLMAP).
usage: solve_camera.py SCENE [FROM TO] [--frames N]   writes build/sfm/SCENE/: frames, model*/ and cameras.tsv, and solve.npz, the largest model as plain numbers:
time, camera (world to camera, y down), lens, points, and where which point was seen in which picture
Only new pictures are used. Needs pycolmap, numpy, opencv-python-headless and ffmpeg."""

import argparse, os, shutil, subprocess, time
import cv2, numpy as np, pycolmap
from tape import ROOT, times

UP, CW, CH = 1, 292, 198  # ffmpeg rounds the crop in tape.py to this
a = argparse.ArgumentParser()
a.add_argument("scene")
a.add_argument("range", nargs="*", type=float)
a.add_argument("--frames", type=int, default=200)
a.add_argument("--as", dest="name")
a.add_argument("--lens", type=float, default=90)
a = a.parse_args()
t0, t1 = a.range if a.range else times(a.scene)
out = f"{ROOT}/build/sfm/{a.name or a.scene}"
shutil.rmtree(out, ignore_errors=True)
os.makedirs(out + "/images")
new = [
    int(l.split("\t")[0])
    for l in open(ROOT + "/video/unique_frames.tsv").readlines()[1:]
    if l.split("\t")[3].strip() == "new" and t0 + 0.1 < float(l.split("\t")[1]) < t1 - 0.1
]
first = round(t0 * 25)
raw = subprocess.run(
    [
        "ffmpeg",
        "-v",
        "error",
        "-ss",
        str(first / 25),
        "-t",
        str(t1 - t0 + 0.2),
        "-i",
        ROOT + "/video/original_hirmu.wmv",
        "-an",
        "-vf",
        f"crop={CW}:{CH}:16:20",
        "-pix_fmt",
        "bgr24",
        "-f",
        "rawvideo",
        "-",
    ],
    capture_output=True,
    check=True,
).stdout
v = np.frombuffer(raw, np.uint8).reshape(-1, CH, CW, 3)
start = time.time()
f = CW / 2 / np.tan(np.radians(a.lens / 2))
fy = f * (320 / CW) * (CH / 200)
# --lens: degrees across, with square 32X pixels. A stretch flown straight ahead says little about it; the turn at the junction does
new = [n for n in new if n - first < len(v)]
gray = []
for n in new:
    g = cv2.createCLAHE(3, (6, 4)).apply(
        cv2.GaussianBlur(cv2.cvtColor(v[n - first], cv2.COLOR_BGR2GRAY), (0, 0), 0.8)
    )  # the scenes are dark
    gray.append(g)
    cv2.imwrite(f"{out}/images/{n:05d}.png", v[n - first])
# follow corners from picture to picture; a track ends when following it back does not return to where it came from
lk = dict(winSize=(13, 13), maxLevel=3, criteria=(3, 30, 0.01))
EDGE = 5
pos = np.zeros((0, 2), np.float32)
ids = np.zeros(0, int)
count = 0
seen = []
for k, g in enumerate(gray):
    if k and len(pos):
        q, ok, _ = cv2.calcOpticalFlowPyrLK(gray[k - 1], g, pos[:, None], None, **lk)
        r, ok2, _ = cv2.calcOpticalFlowPyrLK(g, gray[k - 1], q, None, **lk)
        q = q.reshape(-1, 2)
        r = r.reshape(-1, 2)
        good = (
            (ok.ravel() > 0)
            & (ok2.ravel() > 0)
            & (np.abs(r - pos).max(1) < 0.5)
            & (q > EDGE).all(1)
            & (q[:, 0] < CW - EDGE)
            & (q[:, 1] < CH - EDGE)
        )
        pos, ids = q[good], ids[good]
    free = np.zeros((CH, CW), np.uint8)
    free[EDGE:-EDGE, EDGE:-EDGE] = 255
    for x, y in pos:
        cv2.circle(free, (int(x), int(y)), 4, 0, -1)
    if len(pos) < 700:
        c = cv2.goodFeaturesToTrack(g, 700 - len(pos), 0.01, 4, mask=free, blockSize=5)
        if c is not None:
            pos = np.vstack([pos, c.reshape(-1, 2)])
            ids = np.r_[ids, np.arange(count, count + len(c))]
            count += len(c)
    seen.append((pos.copy(), ids.copy()))
life = np.bincount(np.concatenate([i for _, i in seen]))
pick = np.unique(
    np.linspace(0, len(new) - 1, min(a.frames, len(new))).astype(int)
)  # corners are followed through all, solved for these
for k in set(range(len(new))) - set(pick):
    os.remove(f"{out}/images/{new[k]:05d}.png")
new = [new[k] for k in pick]
seen = [
    (q[life[i] >= 6], i[life[i] >= 6]) for q, i in (seen[k] for k in pick)
]  # shorter ones are mostly noise of the tape
print(
    f"{a.scene}: {len(new)} pictures, {(life >= 6).sum()} of {count} tracks are long enough, middle length {np.median(life[life >= 6]):.0f}, {np.mean([len(i) for _, i in seen]):.0f} in a picture, {time.time() - start:.1f} s",
    flush=True,
)
db = out + "/db.db"
ro = pycolmap.ImageReaderOptions()
ro.camera_model = "PINHOLE"
ro.camera_params = f"{f},{fy},{CW / 2},{CH / 2}"
pycolmap.Database(db).close()
pycolmap.import_images(db, out + "/images", camera_mode=pycolmap.CameraMode.SINGLE, options=ro)
d = pycolmap.Database(db)
im = {x.name: x.image_id for x in d.read_all_images()}
name = [f"{n:05d}.png" for n in new]
pairs = []
for k, (q, _) in enumerate(seen):
    d.write_keypoints(im[name[k]], (q + 0.5).astype(np.float32))
for k in range(len(seen)):
    for gap in (1, 2, 4, 7, 11, 16, 24, 36, 54):
        if k + gap >= len(seen):
            break
        _, x, y = np.intersect1d(seen[k][1], seen[k + gap][1], return_indices=True)
        if len(x) >= 20:
            d.write_matches(im[name[k]], im[name[k + gap]], np.stack([x, y], 1).astype(np.uint32))
            pairs.append(f"{name[k]} {name[k + gap]}")
d.close()
open(out + "/pairs.txt", "w").write("\n".join(pairs) + "\n")
tv = pycolmap.TwoViewGeometryOptions()
tv.ransac.max_error = 1.5
pycolmap.verify_matches(db, out + "/pairs.txt", options=tv)
print(f"{a.scene}: {len(pairs)} pairs checked after {time.time() - start:.1f} s", flush=True)
io = pycolmap.IncrementalPipelineOptions()
io.num_threads = 2
io.extract_colors = False
io.min_model_size = 8
io.max_num_models = 3
io.ba_refine_focal_length = io.ba_refine_principal_point = io.ba_refine_extra_params = False
io.ba_global_frames_ratio = io.ba_global_points_ratio = 1.3
# flying forward gives points that hardly shift: with COLMAP's own limits they are thrown away and the path falls apart; below .5 they run off to infinity
m = io.mapper
m.init_min_tri_angle = 3
m.filter_min_tri_angle = 0.7
m.init_min_num_inliers = 40
m.abs_pose_min_num_inliers = 15
m.filter_max_reproj_error = 2.5
m.abs_pose_max_error = 4
m.init_max_forward_motion = 1.0
io.triangulation.min_angle = 0.7
io.triangulation.ignore_two_view_tracks = True
pycolmap.set_random_seed(1)
maps = pycolmap.incremental_mapping(db, out + "/images", out, options=io)
for i, m in sorted(maps.items(), key=lambda q: -q[1].num_reg_images()):
    c = next(iter(m.cameras.values()))
    n = sorted(int(x.name[:5]) for x in m.images.values() if x.has_pose)
    print(
        f"{a.scene} model {i}: {m.num_reg_images()} pictures {n[0] / 25:.1f}-{n[-1] / 25:.1f} s, {m.num_points3D()} points, error {m.compute_mean_reprojection_error() / UP:.2f} tape px, fx {c.params[0] / CW / UP:.3f} fy {c.params[1] / CW / UP:.3f} of the width"
    )
    with open(f"{out}/cameras{i}.tsv", "w") as h:
        for x in sorted(m.images.values(), key=lambda x: x.name):
            if x.has_pose:
                p = x.projection_center()
                r = (
                    x.cam_from_world().rotation.matrix()
                    if callable(x.cam_from_world)
                    else x.cam_from_world.rotation.matrix()
                )
                h.write("\t".join([f"{int(x.name[:5]) / 25:.2f}"] + [f"{q:.5f}" for q in [*p, *r.ravel()]]) + "\n")
m = max(maps.values(), key=lambda q: q.num_reg_images())
im = sorted((x for x in m.images.values() if x.has_pose), key=lambda x: x.name)
number = {k: i for i, k in enumerate(m.points3D)}
at = [(i, number[p.point3D_id], *p.xy) for i, x in enumerate(im) for p in x.points2D if p.has_point3D()]
np.savez_compressed(
    out + "/solve.npz",
    t=[int(x.name[:5]) / 25 for x in im],
    camera=[x.cam_from_world().matrix() for x in im],
    lens=next(iter(m.cameras.values())).params,
    points=[p.xyz for p in m.points3D.values()],
    error=[p.error for p in m.points3D.values()],
    seen=np.array(at),
)
print(f"{a.scene}: done after {time.time() - start:.0f} s")
