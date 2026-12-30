#!/usr/bin/env python3
"""The hall of the corridor scene (229.7 to 243.7 s) as a floor plan: named walls square to each other, and a camera that never turns and keeps its height, so it has
two numbers a picture. Starts from the solve in build/sfm/room90 and edges read off the tape. Lengths in the solve's measure divided by its eye height.
usage: hall_plan.py   writes build/hall/plan.json: walls (x0 x1 z back), the camera (time x z), the eye's height and the horizon's row"""

import json, os, numpy as np, pycolmap
from scipy.optimize import least_squares
from tape import ROOT, FOCAL

_ = None
# name: x0, x1, front, back (a first guess)
WALL = dict(
    back=(-9, 12, 5.15, _),
    pier=(2.4, 3.8, 4.9, _),
    statue=(2.6, 3.7, 2.65, 3.0),
    pillar1=(6.4, 7.4, 3.28, 3.72),
    pillar2=(-1.45, -0.15, 3.2, 3.6),
    block1=(-6.0, -3.9, 3.86, _),
    block2=(-8.44, -6.0, 2.6, _),
    block3=(-10.4, -8.4, 4.06, _),
    door=(-13.5, -12.1, 5.15, _),
    block4=(-17.0, -15.26, 4.11, _),
)
# time: (wall, corner, column), corners: l r (front, left and right), L R (the back ones); (wall, "floor", row of the front's foot)
SEEN = {
    230.0: [
        ("pier", "l", 44),
        ("pier", "r", 91),
        ("pier", "floor", 142.5),
        ("back", "floor", 138),
        ("pillar1", "L", 288),
    ],
    231.0: [
        ("statue", "r", 47),
        ("statue", "R", 68),
        ("pier", "l", 76),
        ("pier", "r", 108),
        ("pier", "floor", 131.5),
        ("back", "floor", 128.5),
        ("pillar1", "L", 239.5),
        ("pillar1", "l", 252),
        ("pillar1", "r", 308),
        ("pillar1", "floor", 150),
    ],
    232.0: [
        ("statue", "l", 37),
        ("statue", "r", 83),
        ("statue", "R", 95),
        ("statue", "floor", 144.5),
        ("pier", "r", 118),
        ("back", "floor", 123.5),
        ("pillar1", "L", 220.5),
        ("pillar1", "l", 227),
        ("pillar1", "r", 268),
        ("pillar1", "floor", 137),
    ],
    233.5: [
        ("statue", "l", 139),
        ("statue", "r", 185),
        ("statue", "floor", 143.5),
        ("back", "floor", 123.5),
        ("pillar2", "r", 16),
        ("pillar2", "R", 32),
        ("pillar1", "L", 290),
        ("pillar1", "l", 306),
    ],
    234.6: [
        ("pillar2", "l", 55),
        ("pillar2", "r", 105),
        ("pillar2", "R", 111),
        ("pillar2", "floor", 144),
        ("pier", "l", 221),
        ("pier", "r", 256),
        ("pier", "floor", 129),
        ("back", "floor", 127.5),
        ("statue", "L", 268),
        ("statue", "l", 291),
    ],
    236.0: [
        ("block1", "r", 100),
        ("block1", "floor", 135),
        ("back", "floor", 126.5),
        ("pillar2", "L", 213),
        ("pillar2", "l", 220),
        ("pillar2", "r", 267),
        ("pillar2", "floor", 143),
    ],
    237.6: [
        ("block2", "r", 107),
        ("block2", "floor", 143),
        ("block1", "r", 196.5),
        ("block1", "floor", 130),
        ("back", "floor", 123),
        ("pillar2", "L", 300),
    ],
    239.4: [
        ("door", "r", 66),
        ("door", "floor", 129.5),
        ("block3", "l", 107),
        ("block3", "r", 193),
        ("block3", "floor", 135),
        ("block2", "l", 212),
        ("block2", "floor", 154.5),
    ],
}


def solved():
    r = pycolmap.Reconstruction(ROOT + "/build/sfm/room90/0")
    im = sorted(r.images.values(), key=lambda x: x.name)
    R = np.array([x.cam_from_world().rotation.matrix() for x in im])
    C = np.array([x.projection_center() for x in im])
    up = -R[:, 1].mean(0)
    up /= np.linalg.norm(up)
    F = R[:, 2].mean(0)
    F -= up * (F @ up)
    F /= np.linalg.norm(F)
    X = np.cross(up, F)
    X *= np.sign(X @ R[:, 0].mean(0))
    return np.array([int(x.name[:5]) / 25 for x in im]), np.stack([C @ X, C @ F], 1) / 0.76


if __name__ == "__main__":
    T, C = solved()
    names = [
        (w, k)
        for w, v in WALL.items()
        for k, q in enumerate(v)
        if q is not None and not (w == "back" and k < 2) and not (w == "door" and k == 0)
    ]
    v0 = np.array([WALL[w][k] for w, k in names], float)
    at = {t: C[max(0, np.searchsorted(T, t + 0.01) - 1)] for t in SEEN}

    def unpack(x):
        W = {w: list(v) for w, v in WALL.items()}
        [W[w].__setitem__(k, q) for (w, k), q in zip(names, x)]
        return W, x[len(names)], x[len(names) + 1], x[len(names) + 2 :].reshape(-1, 2)

    def resid(x, tell=False):
        W, eye, row, J = unpack(x)
        out = []
        tag = []
        for (t, seen), j in zip(SEEN.items(), J):
            cx, cz = at[t] + j
            for w, k, val in seen:
                x0, x1, z, b = W[w]
                got = (
                    row + FOCAL * eye / (z - cz)
                    if k == "floor"
                    else 160 + FOCAL * ({"l": x0, "L": x0}.get(k, x1) - cx) / ((b if k in "LR" else z) - cz)
                )
                out.append(got - val)
                tag.append((t, w, k))
        return (
            (np.array(out), tag)
            if tell
            else np.r_[out, (x[: len(names)] - v0) / 1.5, (eye - 1) / 0.5, (row - 102) / 4, J.ravel() / 0.08]
        )

    x = least_squares(resid, np.r_[v0, 0.95, 102, np.zeros(2 * len(SEEN))], loss="soft_l1", f_scale=1.5).x
    r, tag = resid(x, True)
    W, eye, row, J = unpack(x)
    print("miss: middle %.2f px, worst %.1f" % (np.median(abs(r)), abs(r).max()))
    for i in np.argsort(-abs(r))[:6]:
        print("  ", tag[i], round(r[i], 1))
    print("eye %.3f, horizon at row %.1f, camera moved at most %.2f" % (eye, row, abs(J).max()))
    [print(f"  {w:<8}", [q if q is None else round(float(q), 2) for q in v]) for w, v in W.items()]
    ts = np.array(list(SEEN))
    cam = C + np.stack([np.interp(T, ts, J[:, k]) for k in (0, 1)], 1)
    os.makedirs(ROOT + "/build/hall", exist_ok=True)
    json.dump(
        dict(
            walls={w: [None if q is None else float(q) for q in v] for w, v in W.items()},
            eye=float(eye),
            row=float(row),
            camera=np.c_[T, cam].tolist(),
        ),
        open(ROOT + "/build/hall/plan.json", "w"),
    )
