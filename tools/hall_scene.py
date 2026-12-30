#!/usr/bin/env python3
"""The hall for the renderer: cuts the textures of build/hall/tex.npz into sheets (build/sheets/hall_*.raw) and writes scenes/hall.txt and scenes/hall.path.
usage: hall_scene.py     after hall_plan.py and hall_texture.py. The textures come from the tape, so they stay in build/."""

import os, numpy as np, cv2
from scipy.ndimage import distance_transform_edt
import hall_texture as ht
from tape import ROOT

S = 4.0
z = np.load(ROOT + "/build/hall/tex.npz")
X, n, H, dark, cam = (z[k] for k in ("X", "n", "H", "dark", "cam"))
D = ROOT + "/build/sheets/"
os.makedirs(D, exist_ok=True)
for f in os.listdir(D):
    if f.startswith("hall_"):
        os.remove(D + f)
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.47


def filled(i, h, w):  # points no picture showed get their nearest neighbour's colour
    o = ht.OFF[i]
    a = X[o : o + h * w].reshape(h, w, 3)
    m = n[o : o + h * w].reshape(h, w) < 0.5
    if m.all():
        return None, None
    j = distance_transform_edt(m, return_distances=False, return_indices=True)
    return a[j[0], j[1]], ~m


def p2(v):
    return 1 << int(np.ceil(np.log2(max(v, 1))))


half = set()


def sheet(name, a, whole=False):  # a: h w 3; padded to powers of two with its own edge
    h, w = a.shape[:2]
    H2, W2 = p2(h), p2(w)
    a = np.pad(a, ((0, H2 - h), (0, W2 - w), (0, 0)), mode="edge")
    if not whole and min(H2, W2) >= 32:
        half.add(name)
        H2 //= 2
        W2 //= 2
        a = cv2.resize(
            a.astype(np.float32), (W2, H2), interpolation=cv2.INTER_AREA
        )  # the cartridge has no room for more
    q = np.clip(
        np.floor(a / 8.226 + 0.5 + BAYER[np.arange(H2) % 4][:, np.arange(W2) % 4][..., None] * 0.6), 0, 31
    ).astype(np.uint16)
    (q[..., 0] | q[..., 1] << 5 | q[..., 2] << 10).astype("<u2").tofile(D + name + ".raw")
    out.append(f"sheet {name} {W2} {H2}")


d = ht.BIN
use = (d >= 3.5) & (d <= 5.5)
k, c = np.polyfit(d[use], H[use], 1)
near, far = (1 - c) / k, -c / k
print("haze from %.2f to %.2f" % (near, far))
out = [
    f"# the hall of the corridor, made by tools/hall_scene.py from the tape: change it there. One eye height of the plan is {S:g} units",
    "kind world",
    f"time 229.28 {ht.T[-1] + 0.04:.2f}",
    "sky %d %d %d" % tuple(np.round(dark)),
    f"fog {near * S:.2f} {far * S:.2f}",
    "unlit 1",
    f"rows 0 {ht.BOTTOM}",
]


def pane(name, bias, P, uv):
    out.append(
        f"pane {name} {bias} "
        + "  ".join(
            "%.4f %.4f %.4f %d %d" % (*(np.array(p) * S), *(int(v) // (2 if name in half else 1) for v in t))
            for p, t in zip(P, uv)
        )
    )


# floor and ceiling first; a level strip is right along x as it is, so only depth is cut into pieces
def level(name, y, x0, x1, z0, z1, h, w, piece):
    cut = np.linspace(0, h - 1, max(1, int(np.ceil(h / piece))) + 1).round().astype(int)
    at = lambda v: z0 + (z1 - z0) * v / (h - 1)
    for v0, v1 in zip(cut[:-1], cut[1:]):
        pane(
            name,
            0,
            [(x0, y, at(v0)), (x1, y, at(v0)), (x1, y, at(v1)), (x0, y, at(v1))],
            [(0, v0), (w, v0), (w, v1), (0, v1)],
        )


for i, (nm, y) in enumerate((("hall_floor", -ht.EYE), ("hall_ceiling", ht.TOP))):
    pic, _ = filled(ht.NF + i, 256, 64)
    sheet(nm, pic, True)
    P = 3 * ht.FT[i]
    for gx in range(int(np.floor(-17 / P)), int(np.ceil(13 / P))):
        level(nm, y, gx * P, (gx + 1) * P, *ht.ZR, 256, 192, 16)
for q, (k, x0, x1, z0, z1) in enumerate(ht.PATCH):
    pic, _ = filled(ht.NF + 2 + q, *ht.PS[q])
    if pic is not None:
        sheet(f"hall_lit_{q}", pic)
        level(f"hall_lit_{q}", (-ht.EYE, ht.TOP)[k], x0, x1, z0, z1, ht.PS[q][0], ht.PS[q][1] - 1, 14)
out.append("flat")
for i, (nm, along, c, a, b) in enumerate(ht.F):
    h, w = ht.SIZE[i]
    pic, seen = filled(i, h, w)
    nm = "hall_" + nm.replace(" ", "_")
    if pic is None:
        print("never seen:", nm)
        continue
    step = 112 if along else 14
    parts = max(1, int(np.ceil(w / 224)))
    ends = np.linspace(0, w - 1, parts + 1).astype(int)
    for q in range(parts):
        s0, s1 = ends[q], ends[q + 1]
        name = nm + (f"_{q}" if parts > 1 else "")
        sheet(name, pic[:, s0 : s1 + 1])
        m = max(1, int(np.ceil((s1 - s0) / step)))
        cut = np.linspace(s0, s1, m + 1).round().astype(int)
        for u0, u1 in zip(cut[:-1], cut[1:]):
            at = lambda u: a + (b - a) * u / (w - 1)
            y0, y1 = ht.TOP, -ht.EYE
            pt = (lambda u, y: (at(u), y, c)) if along else (lambda u, y: (c, y, at(u)))
            pane(
                name,
                0,
                [pt(u0, y0), pt(u1, y0), pt(u1, y1), pt(u0, y1)],
                [(u0 - s0, 0), (u1 - s0, 0), (u1 - s0, h - 1), (u0 - s0, h - 1)],
            )
out.append("path hall.path")
open(ROOT + "/scenes/hall_full.txt", "w").write("\n".join(out) + "\n")
pitch = np.degrees(np.arctan((ht.ROW - 0.85 - 100) / 160))
open(ROOT + "/scenes/hall.path", "w").write(
    "".join("%.4f %.4f 0 %.4f %.4f %.4f 0\n" % (t, x * S, zz * S, np.degrees(0.35 / 160), pitch) for t, x, zz in cam)
)
used = cam[::3, 0]
open(ROOT + "/scenes/hall.fitted", "w").write("".join("%.2f\n" % t for t in used))
print(len(out), "lines")
