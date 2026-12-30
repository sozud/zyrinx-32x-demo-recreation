#!/usr/bin/env python3
"""The pictures of TECHNICAL.md: docs/*.png and *.svg.
usage: writeup.py [NAME...]    (make docs) all of them, or only these; needs build/demo, and make tape for the real textures
What is needed for one and isn't there leaves that one as it was, and says so:
  solved, stages   build/sfm and build/lines, with pycolmap: tools/solve_camera.py road 55 64 --as crossing && tools/lines.py crossing"""

import base64, glob, os, re, subprocess, sys, tempfile
import cv2, numpy as np
import tape

ROOT = tape.ROOT
os.chdir(ROOT)
os.makedirs("docs", exist_ok=True)
SHOW = open("scenes/demo.txt").read().split()
SHOW[SHOW.index("canyonsix4")] = "canyonp"  # as the ROM shows it
WHAT = dict(
    opening="Flight over the letters",
    intro="Typed card",
    zyrinx="Zyrinx's logo",
    card1="Typed card",
    world="Road and crossing",
    card2="Typed card",
    island="Island",
    card3="Typed card",
    canyonp="Canyon",
    night="Night drive",
    swirl="Swirl",
    hall="Hall",
    corridor="Corridor",
    lemon="Lemon's logo",
    voxel="Voxel landscape",
    sega="Sega's logo",
)
INK, SOFT, GRID, BLUE, ORANGE = "#191919", "#666666", "#e4e4e4", "#257de0", "#f47230"


def ours(
    scene, times, fitted=False, root=ROOT
):  # PICTURES x 200 x 320 x 3, red first, and what the viewer says about them
    with tempfile.NamedTemporaryFile() as f:
        r = subprocess.run(
            [ROOT + "/build/demo", "--dump" if fitted else "--dump-smooth", f"scenes/{scene}.txt", f.name]
            + ["%.3f" % t for t in times],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
        return np.fromfile(f.name, np.uint8).reshape(-1, 200, 320, 3), r.stdout


def label(img, text):
    k = img.shape[0] / 200 if img.shape[0] <= 200 else 1.4  # on a dark strip of its own, whatever is behind it
    (w, h), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.42 * k, 1)
    y = img.shape[0]
    img[y - h - int(8 * k) :, : w + int(10 * k)] = 0
    cv2.putText(img, text, (int(5 * k), y - int(4 * k)), cv2.FONT_HERSHEY_SIMPLEX, 0.42 * k, (255,) * 3, 1, cv2.LINE_AA)
    return img


def sheet(name, pictures, wide, gap=4):  # pictures of one size in rows of WIDE
    h, w = pictures[0].shape[:2]
    rows = -(-len(pictures) // wide)
    out = np.full((rows * (h + gap) - gap, wide * (w + gap) - gap, 3), 255, np.uint8)
    for i, p in enumerate(pictures):
        y, x = i // wide * (h + gap), i % wide * (w + gap)
        out[y : y + h, x : x + w] = p
    cv2.imwrite(f"docs/{name}.png", out[..., ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 9])


def svg(name, w, h, body, title):
    open(f"docs/{name}.svg", "w").write(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}" '
        f'font-family="system-ui, sans-serif" font-size="13" fill="{INK}">\n<rect width="{w}" height="{h}" fill="#ffffff"/>\n'
        + "\n".join(body)
        + "\n</svg>\n"
    )


def text(x, y, s, anchor="start", fill=SOFT, more=""):
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" fill="{fill}" {more}>{s}</text>'


def line(x0, y0, x1, y1, c=GRID, w=1, more=""):
    return f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{c}" stroke-width="{w}" {more}/>'


def path(points, c, w=2, more=""):
    return (
        '<polyline points="'
        + " ".join("%.1f,%.1f" % (x, y) for x, y in points)
        + f'" fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" {more}/>'
    )


# ---- pictures

MOMENTS = [
    ("opening", 13.0),
    ("world", 58.5),
    ("island", 100.0),
    ("canyonp", 139.0),
    ("night", 190.0),
    ("swirl", 215.0),
    ("hall", 231.4),
    ("corridor", 248.0),
    ("voxel", 262.4),
]


def scenes():
    sheet("scenes", [label(ours(s, [t])[0][0].copy(), f"{WHAT[s]}, {t:.1f} s") for s, t in MOMENTS], 3)


def beside():
    out = []
    for s, t in (
        ("world", 58.52),
        ("island", 100.0),
        ("canyonp", 139.0),
        ("hall", 243.52),
        ("voxel", 262.4),
        ("voxel", 274.0),
    ):
        out.append(label(tape.video(t, t + 0.02)[0][..., ::-1].copy(), f"tape, {t:.1f} s"))
        out.append(label(ours(s, [t], True)[0][0].copy(), "ours"))
    sheet("beside", out, 4)


def corrected():  # a mark made in the viewer: what the person saw and clicked, and the same place as it is now
    out = []
    text = open("corrections/polys.txt").read()
    for n in (36,):
        scene, t, cam = re.search(rf"^done {n} (\S+) (\S+) cam (.*?) at", text, re.M).groups()
        scene = "canyonp" if scene == "canyon" else scene
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(d + "/scenes")
            os.symlink(ROOT + "/build", d + "/build")
            open(d + "/scenes/mark.path", "w").write("".join(f"{float(t) + k:.3f} {cam}\n" for k in (-1, 0, 1)))
            lines = [l for l in open(f"scenes/{scene}.txt").read().split("\n") if not l.startswith("cam ")]
            lines = ["path mark.path" if l.startswith("path") else l for l in lines]
            open(f"{d}/scenes/{scene}.txt", "w").write("\n".join(lines))
            now = ours(scene, [float(t)], True, d)[0][0].copy()
        out.append(label(cv2.imread(f"corrections/marks/{n}.png")[..., ::-1].copy(), f"mark {n}"))
        out.append(label(now, "now"))
    sheet("corrected", out, 2)


def placed_by_hand():  # one picture of the landscape with what was set by hand, and ours
    if not os.path.exists("video/original_hirmu.wmv"):
        return "no video"
    import json
    import voxel_place as v

    f = int(abs(v.path[:, 0] + 0.04 - 262.68).argmin())
    a = np.repeat(np.repeat(tape.video(262.68, 262.7)[0][..., ::-1], 2, 0), 2, 1).copy()
    for t in json.load(open("corrections/sprites.json"))["tracks"]:
        keys = [(int(k), np.array(q, float)) for k, q in t["keys"].items()]
        here = dict(keys).get(f)
        if here is None:
            if len(keys) < 2:
                continue
            w, _ = v.solve(keys, v.HIGH[t["spr"]], 0.3)
            x, z, _, way, _ = v.CAM[f]
            if not 5 < (w[0] - x) * np.cos(way) + (w[1] - z) * np.sin(way) < 100:
                continue
        x, y, h = here if here is not None else v.seen(f, w, v.HIGH[t["spr"]])
        b = np.fromfile(f"build/voxel/{t['spr']}.bin", np.uint8)[4:8].view("<u2")
        half = h * b[0] / b[1] / 2
        corners = [tuple(int(round(2 * q)) for q in p) for p in ((x - half, y - h), (x + half, y))]
        cv2.rectangle(a, *corners, (255, 227, 58) if here is not None else (110, 190, 255), 2)
    b = np.repeat(np.repeat(ours("voxel", [262.64], True)[0][0], 2, 0), 2, 1).copy()
    sheet("placed", [label(a, "the tape, 262.7 s"), label(b, "ours")], 2)


def traced():  # outlines set corner by corner on the tape with build/demo --trace, and what was built from them
    if not os.path.exists("video/original_hirmu.wmv"):
        return "no video"
    t = 166.92  # the walls beside the canyon's gate
    big = lambda a: np.repeat(np.repeat(a, 2, 0), 2, 1).copy()
    a, b = big(tape.video(t, t + 0.02)[0][..., ::-1]), big(ours("canyonsix4", [t], True)[0][0])
    for l in open("corrections/trace.txt"):
        if l.startswith("%.2f " % t):
            p = (np.array(l.split()[2:], float).reshape(-1, 2) * 2).round().astype(int)
            cv2.polylines(a, [p], True, (255, 227, 58), 2, cv2.LINE_AA)
            for q in p.tolist():
                cv2.circle(a, q, 4, (255, 227, 58), -1, cv2.LINE_AA)
    sheet("traced", [label(a, "traced on the tape, %.1f s" % t), label(b, "ours")], 2)


def same_blocks():  # the squares of the landscape's map that were marked as one block: from above, and two of them on the tape
    if not os.path.exists("video/original_hirmu.wmv"):
        return "no video"
    colour, high = landmap()[:2]
    q = re.search(r"^same (.*)", open("scenes/voxel.blocks").read(), re.M)[1].split()
    squares = list(zip(map(int, q[::2]), map(int, q[1::2])))  # x, z
    ink = (255, 150, 40)
    im = np.rot90(colour).copy()  # z to the right
    for i, (x, z) in enumerate(squares):
        a, b = z * 32, (31 - x) * 32
        cv2.rectangle(im, (a, b), (a + 31, b + 31), ink, 2)
        cv2.putText(im, str(i + 1), (a + 4, b + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
    out = [label(im[440:840, 9 * 32 : 29 * 32].copy(), "the map from above")]
    # which square each point of a tape picture shows, by the drawing of src/voxel.c
    cam = np.loadtxt("scenes/voxel.path")[:-1]
    D, off = (17 + 1.0625 * np.arange(140))[:, None], (np.arange(160) * 2 + 1 - 160) / 212
    best = {}
    for f, (_, px, py, pz, yaw, pitch) in enumerate(cam[:, :6]):
        s, c = np.sin(np.radians(yaw)), np.cos(np.radians(yaw))
        z = np.floor(pz + D * (c - off * s)).astype(int) % 1024
        x = np.floor(px + D * (s + off * c)).astype(int) % 1024
        y = (100 + 212 * np.radians(pitch) - 212 * (high[z, x] - py) / D).clip(0, 200)
        above = np.vstack([np.full(160, 200.0), np.minimum.accumulate(y, 0)[:-1]])
        for i, (sx, sz) in enumerate(squares):
            m = np.zeros((200, 160), np.uint8)
            for a, b in zip(*np.nonzero((above > y) & (x // 32 == sx) & (z // 32 == sz))):
                m[int(y[a, b].round()) : int(above[a, b].round()), b] = 1
            whole = int(m.sum()) if not m[:, [0, -1]].any() and not m[-1].any() else 0
            if whole > best.get(i, (0,))[0]:
                best[i] = whole, f, m
    for i in sorted(sorted(best, key=lambda i: -best[i][0])[:3]):
        _, f, m = best[i]
        t = cam[f, 0] + 0.04
        a = np.repeat(np.repeat(tape.video(t, t + 0.02)[0][..., ::-1], 2, 0), 2, 1).copy()
        edge, _ = cv2.findContours(np.repeat(np.repeat(m, 2, 0), 4, 1), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(a, edge, -1, ink, 2, cv2.LINE_AA)
        out.append(label(a, f"square {i + 1} on the tape, {t:.1f} s"))
    sheet("same", out, 2)


def texels():  # how tools/tiles_from_tape.py finds out which texel each point shows
    scene, t = "hall", 242.0
    s = open(f"scenes/{scene}.txt").read()
    pal = re.search(r"^palette (\S+)", s, re.M)[1]
    tiles = [(a, int(w) * int(h)) for a, w, h in re.findall(r"^tile (\S+) (\d+) (\d+)", s, re.M)]
    total = sum(n for _, n in tiles)
    with tempfile.TemporaryDirectory() as d:
        os.symlink(ROOT + "/scenes", d + "/scenes")
        os.makedirs(d + "/build/sheets")
        two = np.zeros(128, "<u2")
        two[64:] = 0x7FFF
        two.tofile(f"{d}/build/sheets/{pal}.pal")

        def draw(which):
            i = 0
            for a, n in tiles:
                (which(np.arange(i, i + n)).astype(np.int16) * 254 - 128).astype(np.int8).tofile(
                    f"{d}/build/sheets/{a}.t8"
                )
                i += n
            return ours(scene, [t], True, d)[0][0].astype(int).sum(2)

        black, white = draw(lambda k: k * 0), draw(lambda k: k * 0 + 1)
        bits = [draw(lambda k, b=b: k >> b & 1) for b in range(total.bit_length())]
    seen = white - black > 90
    number = sum((b > (black + white) / 2).astype(int) << k for k, b in enumerate(bits))
    owner = np.searchsorted(np.cumsum([n for _, n in tiles]), number, "right")
    hue = (owner * 47 % 180).astype(np.uint8)
    light = 110 + number % 64 * 2
    c = np.stack([hue, np.full_like(hue, 150), light.astype(np.uint8)], -1)
    c = cv2.cvtColor(c, cv2.COLOR_HSV2RGB) * seen[..., None]
    grey = lambda b: np.repeat(
        np.where(seen, (b > (black + white) / 2) * 200 + 30, 0).astype(np.uint8)[..., None], 3, 2
    )
    out = [ours(scene, [t], True)[0][0].copy(), grey(bits[2]), grey(bits[9]), c.astype(np.uint8)]
    names = ["the picture", "tiles hold bit 2 of the texel's number", "bit 9", "all bits: tile (hue) and texel"]
    sheet("texels", [label(p.copy(), n) for p, n in zip(out, names)], 2)


def changed(
    scene, t, lines, pal=None, colours=None
):  # the picture that other lines, or other colours in the palette, give
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(d + "/scenes")
        os.makedirs(d + "/build/sheets")
        for p in glob.glob("scenes/*.path") + glob.glob("build/sheets/*"):
            if colours is None or p != f"build/sheets/{pal}.pal":
                os.symlink(f"{ROOT}/{p}", f"{d}/{p}")
        if colours is not None:
            colours.astype("<u2").tofile(f"{d}/build/sheets/{pal}.pal")
        open(f"{d}/scenes/{scene}.txt", "w").write("\n".join(lines))
        return ours(scene, [t], True, d)[0][0].copy()


def owners(
    scene, t, lines
):  # which of the lines each point of the picture shows, -1: none. Every face gets a colour of its own: its number
    out, number = [], []
    for i, l in enumerate(lines):
        w = l.split()
        if w and w[0] in FACE:
            number.append(i)
            c = " ".join("%d" % ((len(number) >> b & 31) * 8 + 4) for b in (0, 5, 10))
            bias = w[2] if w[0] in ("tinted", "lit", "pane", "poly") else w[1] if w[0] == "shaded" else 0
            q = ["%g %g %g %s" % (*q[:3], c) for q in corners_of(w)]
            pieces = [q] if len(q) < 5 else [[q[0], q[k], q[k + 1]] for k in range(1, len(q) - 1)]
            l = "\n".join(f"shaded {bias} " + "  ".join(p) for p in pieces)
        elif w and w[0] in ("fog", "fall", "sunat"):
            continue
        out.append(l)
    who = (changed(scene, t, out + ["fog 100000 200000"]) >> 3).astype(int) @ [1, 32, 1024]
    who[who > len(number)] = 0
    return np.array([-1] + number)[who]


FACE = dict(
    tinted=(3, 7), lit=(3, 6), pane=(3, 5), shaded=(2, 6), poly=(3, 3), level=(0, 0)
)  # where a face's corners begin in its line, and how long each is


def corners_of(w):
    if w[0] == "level":  # SHEET Y X0 X1 Z0 Z1 ...
        y, x0, x1, z0, z1 = map(float, w[2:7])
        return [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
    k, n = FACE[w[0]]
    return np.array(w[k:], float).reshape(-1, n)


def outlines(
    who, special
):  # the borders between what OWNERS says, twice as large; those of the faces in SPECIAL orange
    big = who.repeat(2, 0).repeat(2, 1)
    edge = np.zeros(big.shape, bool)
    edge[:, 1:] |= big[:, 1:] != big[:, :-1]
    edge[1:] |= big[1:] != big[:-1]
    of = np.isin(big, list(special))
    of[:, 1:] |= of[:, :-1].copy()
    of[1:] |= of[:-1].copy()
    wire = np.full((400, 640, 3), 24, np.uint8)
    wire[edge] = (110, 170, 240)
    wire[edge & of] = (244, 150, 80)
    return wire


def twice(p):
    return p.repeat(2, 0).repeat(2, 1).copy()


def layers():  # the canyon taken apart: the renderer draws changed copies of its scene
    scene, t = "canyonp", 169.0
    lines = [l for l in open(f"scenes/{scene}.txt").read().split("\n") if l != "pairs"]  # all rows
    clear = [l for l in lines if not l.startswith("fog")] + ["fog 100000 200000"]

    def corners(
        change,
    ):  # change(numbers of a face, how many a corner has, which of them is the first of colour or light)
        out = []
        for l in clear:
            w = l.split()
            if w and w[0] in ("tinted", "shaded"):
                k, n = (3, 7) if w[0] == "tinted" else (2, 6)
                v = change(w[0], np.array(w[k:], float).reshape(-1, n))
                l = " ".join(w[:k] + ["%g" % a for a in v.ravel()])
            out.append(l)
        return out

    WHITE = 216  # what stands for white; a face with a colour at each corner has colour and light in one: its brightest part is the light
    DARK = lambda v: np.maximum(v[:, 3:].max(1, keepdims=True), 100)  # nearly black says nothing about the colour

    def colour(kind, v):
        if kind == "tinted":
            v[:, 5] = 255
        else:
            v[:, 3:] *= WHITE / DARK(v)
        return v

    def light(kind, v):
        if kind == "shaded":
            v[:, 3:] = DARK(v)
        return v

    grey = np.full(128, (WHITE >> 3) * 0x421)
    who = owners(scene, t, clear)
    wire = outlines(who, [i for i, l in enumerate(clear) if l.startswith("tinted")])
    shown = len(np.unique(who[who >= 0]))
    rest = [
        (changed(scene, t, corners(colour)), "colour and pattern, no light, no haze"),
        (changed(scene, t, corners(light), "canyonsix4", grey), "light alone"),
        (changed(scene, t, clear), "colour x light"),
        (changed(scene, t, lines), "and the haze: the picture"),
    ]
    out = [(wire, f"{shown} faces show: with a pattern (orange), plain (blue)")]
    out += [(twice(p), n) for p, n in rest]
    if os.path.exists("video/original_hirmu.wmv"):
        out.append((twice(tape.video(t, t + 0.02)[0][..., ::-1]), "the tape"))
    sheet("layers", [label(p, n) for p, n in out], 2, 8)


def placed(scene, lines, cams):  # the pictures that a scene gives from other places: x y z yaw pitch
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(d + "/scenes")
        os.symlink(ROOT + "/build", d + "/build")
        open(d + "/scenes/placed.path", "w").write(
            "".join("%.2f %.3f %.3f %.3f %.3f %.3f 0\n" % (i, *c) for i, c in enumerate(cams))
        )
        leave = "time path cam until later rows".split()
        out = [l for l in lines if (l.split() or [""])[0] not in leave]
        k = next(i for i, l in enumerate(out) if l.startswith("kind")) + 1
        out[k:k] = ["time 0 999", "path placed.path"]
        open(f"{d}/scenes/{scene}.txt", "w").write("\n".join(out))
        return ours(scene, range(len(cams)), True, d)[0]


def from_above(
    scene, x0, x1, z0, z1, k, ceiling=1e9
):  # a plan, K points a unit, z up: shots from high up, side by side
    lines = []
    for l in open(f"scenes/{scene}.txt"):
        w = l.split() or [""]
        if w[0] in ("fog", "fall", "split", "shine", "pairs", "sky", "drop", "lens"):
            continue
        if w[0] == "level" and float(w[2]) > ceiling:
            continue
        lines.append(" ".join(w[:5] + ["0", "0"]) if w[0] == "clouds" else l.rstrip("\n"))  # they stand still
    k0 = next(i for i, l in enumerate(lines) if l.startswith("kind")) + 1
    lines[k0:k0] = ["lens 12", "fog 100000 200000", "sky 236 236 236"]
    w, h = 320 / k, 200 / k
    high = w / 2 / np.tan(np.radians(6))
    nx, nz = int(np.ceil((x1 - x0) / w)), int(np.ceil((z1 - z0) / h))
    shots = [(x0 + (i + 0.5) * w, high, z1 - (j + 0.5) * h, 0, -90) for j in range(nz) for i in range(nx)]
    a = placed(scene, lines, shots).reshape(nz, nx, 200, 320, 3).swapaxes(1, 2).reshape(nz * 200, nx * 320, 3)
    return a[: int((z1 - z0) * k), : int((x1 - x0) * k)].copy()


def flight(scene, smooth=False):
    p = re.search(r"^path (\S+)", open(f"scenes/{scene}.txt").read(), re.M)[1]
    return np.loadtxt("scenes/" + p)


def trail(im, points, ink=(244, 114, 48), wide=2):  # a line through points of the picture, with a pale rim
    q = [np.int32(np.asarray(points) * 8)]
    cv2.polylines(im, q, False, (255, 255, 255), wide + 3, cv2.LINE_AA, 3)
    cv2.polylines(im, q, False, ink, wide, cv2.LINE_AA, 3)


def plans():  # the levels from above, drawn by the renderer, with the camera's way
    out = []
    for scene, x0, x1, z0, z1, k, ceiling in (
        ("world", -294, 66, -285, 43, 2.5, 1e9),
        ("canyonp", -88, 485, -224, 173, 2, 1e9),
        ("island", -263, 227, -289, 411, 1.25, 1e9),
        ("hall", -77, 64, -3, 24, 8, 2),
    ):
        im = from_above(scene, x0, x1, z0, z1, k, ceiling)
        im = np.where(
            (im == im[0, 0]).all(-1, keepdims=True) | (im > 230).all(-1, keepdims=True), 255, np.minimum(im * 1.5, 255)
        ).astype(np.uint8)
        p = flight(scene)
        q = np.c_[(p[:, 1] - x0) * k, (z1 - p[:, 3]) * k]
        trail(im, q)
        cv2.circle(im, tuple(int(v) for v in q[0]), 7, (255, 255, 255), -1, cv2.LINE_AA)
        cv2.circle(im, tuple(int(v) for v in q[0]), 5, (244, 114, 48), -1, cv2.LINE_AA)
        out.append((im, WHAT[scene]))
    wide = 1180
    gap = 26
    (a, an), (b, bn), (c, cn), (d, dn) = out
    fit = lambda im, w: cv2.resize(im, (w, round(im.shape[0] * w / im.shape[1])), interpolation=cv2.INTER_AREA)
    left, right = fit(a, 620), fit(c, wide - 620 - gap)
    under = fit(b, 620)
    foot = fit(d, wide)
    high = max(left.shape[0] + gap + under.shape[0], right.shape[0]) + 30
    page = np.full((high + gap + foot.shape[0], wide, 3), 255, np.uint8)
    for im, name, x, y in (
        (left, an, 0, 24),
        (under, bn, 0, 24 + left.shape[0] + gap),
        (right, cn, 620 + gap, 24),
        (foot, dn, 0, high + gap),
    ):
        page[y : y + im.shape[0], x : x + im.shape[1]] = im[: page.shape[0] - y]
        cv2.putText(page, name, (x + 4, y - 7), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (25, 25, 25), 1, cv2.LINE_AA)
    cv2.imwrite("docs/plans.png", page[..., ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 9])


SOLVE, MOMENT = "crossing", 57.6


def solve():  # COLMAP's camera and points, and what lays them on the finished scene
    z = dict(np.load(f"build/sfm/{SOLVE}/solve.npz"))
    turn, move = z["camera"][:, :, :3], z["camera"][:, :, 3]
    centre = -np.einsum("nji,nj->ni", turn, move)
    p = flight("world")
    want = np.stack([np.interp(z["t"], p[:, 0], p[:, k]) for k in (1, 2, 3)], 1)
    a, b = centre - centre.mean(0), want - want.mean(0)
    u, s, v = np.linalg.svd(b.T @ a / len(a))
    d = np.array([1, 1, np.sign(np.linalg.det(u @ v))])
    scale, rot = (s * d).sum() / a.var(0).sum(), u * d @ v
    onto = lambda q: scale * (q - centre.mean(0)) @ rot.T + want.mean(0)
    off = np.linalg.norm(onto(centre) - want, axis=1)
    z.update(centre=onto(centre), ahead=turn[:, 2] @ rot.T, right=turn[:, 0] @ rot.T, onto=onto, off=off)
    return z


def through(z, i, q):  # places in COLMAP's space as picture I shows them, twice as large; and how far ahead
    c = q @ z["camera"][i, :, :3].T + z["camera"][i, :, 3]
    f = z["lens"]
    far = np.maximum(c[:, 2], 1e-6)
    x, y = c[:, 0] / far * f[0] + f[2], c[:, 1] / far * f[1] + f[3]
    return np.c_[x * 640 / 292, y * 400 / 198], c[:, 2]


def solved():  # what COLMAP is given and what it finds
    if not os.path.exists(f"build/sfm/{SOLVE}/solve.npz"):
        return "no solved camera"
    z = solve()
    i = int(abs(z["t"] - MOMENT).argmin())
    tapes = twice(tape.video(z["t"][i], z["t"][i] + 0.02)[0][..., ::-1])
    tapes = np.minimum(tapes * 1.4, 255).astype(np.uint8)
    seen = z["seen"]
    here = seen[seen[:, 0] == i]
    for _, number, *_ in here:
        s = seen[(seen[:, 1] == number) & (seen[:, 0] <= i) & (seen[:, 0] > i - 14)]
        q = s[np.argsort(s[:, 0]), 2:] * [640 / 292, 400 / 198]
        cv2.polylines(tapes, [np.int32(q * 8)], False, (255, 214, 80), 1, cv2.LINE_AA, 3)
        cv2.circle(tapes, tuple(int(v) for v in q[-1]), 2, (244, 114, 48), -1, cv2.LINE_AA)
    x0, x1, z0, z1, k = -62, 38, -52, 10.5, 6.4
    im = from_above("world", x0, x1, z0, z1, k)
    im = (0.35 * np.minimum(im * 1.5, 255) + 0.65 * 255).astype(np.uint8)
    at = lambda q: np.c_[(q[:, 0] - x0) * k, (z1 - q[:, 2]) * k]
    good = (np.bincount(seen[:, 1].astype(int), minlength=len(z["points"])) >= 8) & (z["error"] < 1.5)
    for x, y in at(z["onto"](z["points"][good])):
        if 0 <= x < 640 and 0 <= y < 400:
            cv2.circle(im, (int(x), int(y)), 1, (30, 30, 30), -1, cv2.LINE_AA)
    for j in range(0, len(z["t"]), 12):
        a = z["centre"][j]
        side, ahead = z["right"][j], z["ahead"][j]
        tri = at(np.array([a, a + 3 * (ahead - side), a + 3 * (ahead + side)]))
        cv2.polylines(im, [np.int32(tri * 8)], True, (37, 125, 224), 1, cv2.LINE_AA, 3)
    trail(im, at(z["centre"]))
    sheet(
        "solved",
        [
            label(tapes, f"{len(here)} corners, and where they came from"),
            label(im, f"camera and {good.sum()} points, on the finished scene"),
        ],
        2,
    )
    print(
        f"solved: {len(z['t'])} pictures, {len(z['points'])} points, camera off the finished one by {np.median(z['off']):.2f} units (middle), {z['off'].max():.2f} at most"
    )


def stages():  # one moment on its way from the tape to the scene
    if not os.path.exists(f"build/sfm/{SOLVE}/solve.npz") or not os.path.exists(f"build/lines/{SOLVE}.npz"):
        return "no solved camera or edges"
    z = solve()
    i = int(abs(z["t"] - MOMENT).argmin())
    t = z["t"][i]
    tapes = np.minimum(twice(tape.video(t, t + 0.02)[0][..., ::-1]) * 1.4, 255).astype(np.uint8)
    q, far = through(z, i, z["points"])
    good = (np.bincount(z["seen"][:, 1].astype(int), minlength=len(q)) >= 8) & (z["error"] < 1.5) & (far > 0)
    near, away = np.percentile(far[good], [3, 90])
    cloud = np.full((400, 640, 3), 24, np.uint8)
    for (x, y), d in sorted(zip(q[good].tolist(), far[good]), key=lambda a: -a[1]):
        if 0 <= x < 640 and 0 <= y < 400:
            w = float(np.clip((d - near) / (away - near), 0, 1)) ** 0.6
            c = tuple(int(a * (1 - w) + b * w) for a, b in zip((255, 190, 90), (60, 110, 190)))
            cv2.circle(cloud, (int(x), int(y)), 3, c, -1, cv2.LINE_AA)
    e = np.load(f"build/lines/{SOLVE}.npz")
    edges = (tapes * 0.45).astype(np.uint8)
    count = 0
    for a, b, on in zip(e["A"], e["B"], e["on"][:, i]):
        if on < 0:
            continue
        w = np.linspace(0, 1, 200)[:, None]
        p, d = through(z, i, a * (1 - w) + b * w)
        p = p[d > 0.02 * np.median(far)]
        if len(p) > 1:
            count += 1
            cv2.polylines(edges, [np.int32(p.clip(-3000, 3000) * 8)], False, (255, 214, 80), 2, cv2.LINE_AA, 3)
    lines = open("scenes/world.txt").read().split("\n")
    part, things = "", set()
    for n, l in enumerate(lines):
        if l.startswith("# part "):
            part = l[7:]
        elif re.match("garage|doorway|box|SH-2|STOP|street light", part):
            things.add(n)
    who = owners("world", t, lines)
    shown = len(np.unique(who[who >= 0]))
    # from beside the road, where the tape never was
    spot = (-48.0, 22.0, -58.0, 42.0, -24.0)
    bright = lambda p: np.minimum(twice(p) * 1.4, 255).astype(np.uint8)
    other = bright(
        placed("world", [l for l in lines if not l.startswith("fog")] + ["fog 100000 200000"], [spot] * 2)[0]
    )
    a, b = np.radians(spot[3:])
    M = np.array(
        [
            [np.cos(a), 0, -np.sin(a)],
            [-np.sin(a) * np.sin(b), np.cos(b), -np.cos(a) * np.sin(b)],
            [np.sin(a) * np.cos(b), np.sin(b), np.cos(a) * np.cos(b)],
        ]
    )
    see = lambda q: (lambda c: np.c_[320 + 320 * c[:, 0] / c[:, 2], 200 - 320 * c[:, 1] / c[:, 2], c[:, 2]])(
        (q - spot[:3]) @ M.T
    )
    way = see(z["centre"])
    trail(other, way[way[:, 2] > 0.5][:, :2])
    out = [
        (tapes, "the tape"),
        (cloud, "points in space, near ones yellow"),
        (edges, f"{count} edges in space"),
        (outlines(who, things), f"{shown} faces of named things: orange, road: blue"),
        (bright(ours("world", [t], True)[0][0]), "ours"),
        (other, "from elsewhere, with the camera's way"),
    ]
    sheet("stages", [label(p, n) for p, n in out], 2, 8)


def upright(w):  # src/wall.h, isWall: such a face is drawn in columns
    if w[0] not in ("lit", "pane"):
        return False
    a, b, c, d = corners_of(w)
    same = lambda p, q, *k: all(p[i] == q[i] for i in k)
    return same(a, d, 0, 2, 3) and same(b, c, 0, 2, 3) and same(a, b, 1, 4) and same(c, d, 1, 4) and a[1] > d[1]


HALL = "hall", 231.4


def runs():  # the hall taken apart: which faces are drawn in columns, which in rows
    scene, t = HALL
    lines = open(f"scenes/{scene}.txt").read().split("\n")
    who = owners(scene, t, lines)
    words = [l.split() or [""] for l in lines]
    wall = np.isin(who, [i for i, w in enumerate(words) if w[0] in FACE and upright(w)])
    floor = np.isin(who, [i for i, w in enumerate(words) if w[0] == "level"])
    other = (who >= 0) & ~wall & ~floor
    pal = re.search(r"^palette (\S+)", "\n".join(lines), re.M)[1]
    light = changed(scene, t, lines, pal, np.full(128, 27 * 0x421))
    level = light.astype(float).max(2) / 216
    ink = np.zeros((200, 320, 3))
    for m, c in (wall, (255, 150, 70)), (floor, (90, 165, 255)), (other, (200, 200, 200)):
        ink[m] = c
    p = twice(ink * (0.25 + 0.75 * level[..., None]))
    big = lambda m: m.repeat(2, 0).repeat(2, 1)
    yy, xx = np.mgrid[:400, :640]
    p[big(wall) & (xx % 8 == 0)] *= 0.55  # every fourth column and row is marked
    p[big(floor) & (yy % 8 == 0)] *= 0.55
    share = lambda m: "%.0f%%" % (100 * m.sum() / (who >= 0).sum())
    out = [
        (
            outlines(who, [i for i, w in enumerate(words) if w[0] in FACE and upright(w)]),
            f"{len(np.unique(who[who >= 0]))} faces show, upright walls in orange",
        ),
        (
            p.clip(0, 255).astype(np.uint8),
            f"walls in columns ({share(wall)}), floors in rows ({share(floor)}), others ({share(other)})",
        ),
        (twice(light), "light alone: one level for each column or row"),
        (twice(changed(scene, t, lines)), "the picture"),
    ]
    sheet("runs", [label(p, n) for p, n in out], 2, 8)


def straight():  # why a column of a wall and a row of the floor need one division each
    scene, t = "corridor", 248.0  # long walls beside the camera
    words = [l.split() for l in open(f"scenes/{scene}.txt") if l.strip()]
    p = np.loadtxt("scenes/" + [w for w in words if w[0] == "path"][0][1])
    _, ex, ey, ez = p[abs(p[:, 0] - t).argmin()][:4]
    shot = ours(scene, [t], True)[0][0].copy()
    walls = [(corners_of(w), w) for w in words if w[0] in FACE and upright(w)]
    lens = 160  # 90 degrees across

    def met(col):  # the nearest wall of this column: distance, how far along it, the wall
        k = (col + 0.5 - 160) / lens
        best = None
        for q, w in walls:
            ax, az, bx, bz = q[0][0] - ex, q[0][2] - ez, q[1][0] - ex, q[1][2] - ez
            low = (bx - ax) - k * (bz - az)
            if abs(low) < 1e-9:
                continue
            s_ = (k * az - ax) / low
            z = az + s_ * (bz - az)
            if 0 <= s_ <= 1 and z > 0.1 and (best is None or z < best[0]):
                best = z, s_, q, w
        return best

    long = max(
        range(20, 300),
        key=lambda c: (
            lambda m: (
                0
                if m is None or m[0] > 24 or abs(m[2][1][2] - m[2][0][2]) < 2 or not 5 < m[0] < 9
                else abs(m[2][1][2] - m[2][0][2])
            )
        )(met(c)),
    )
    z, along, q, w = met(long)
    top, foot = (100 - lens * (q[i][1] - ey) / z for i in (0, 3))
    tile = w[1]
    tw, th = next((int(a[2]), int(a[3])) for a in words if a[0] == "tile" and a[1] == tile)
    pal = np.fromfile("build/sheets/" + next(a[1] for a in words if a[0] == "palette") + ".pal", "<u2").astype(int)
    texels = (np.fromfile(f"build/sheets/{tile}.t8", np.int8).astype(int) + 128) >> 1
    rgb = np.stack([pal >> b & 31 for b in (0, 5, 10)], -1) * 255 // 31
    texture = rgb[texels.reshape(th, tw) & 127].astype(np.uint8)
    u = q[0][3] + along * (q[1][3] - q[0][3])
    k, cx, cy = 10, 210, 372  # points for a unit; the camera in the drawing
    X, Y = lambda v: cx + v * k, lambda v: cy - v * k
    body = [text(20, 26, "A wall, from above", fill=INK, more='font-weight="600"')]
    body.append('<clipPath id="a"><rect x="20" y="40" width="380" height="350"/></clipPath><g clip-path="url(#a)">')
    body.append(area([(cx, cy), (X(-30), Y(30)), (X(30), Y(30))], "#f3f6fa"))
    for a, _ in walls:
        body.append(line(X(a[0][0] - ex), Y(a[0][2] - ez), X(a[1][0] - ex), Y(a[1][2] - ez), "#9a9a9a", 2.5))
    side = (long + 0.5 - 160) / lens * z
    body.append(line(X(q[0][0] - ex), Y(q[0][2] - ez), X(q[1][0] - ex), Y(q[1][2] - ez), INK, 5))
    body.append(line(cx, cy, X(side), Y(z), ORANGE, 2))
    body.append(f'<circle cx="{X(side):.1f}" cy="{Y(z):.1f}" r="5" fill="{ORANGE}"/>')
    body.append(
        line(cx, cy, cx, Y(z), INK, 1, 'stroke-dasharray="4 4"')
        + line(cx, Y(z), X(side), Y(z), INK, 1, 'stroke-dasharray="4 4"')
    )
    body.append(f'</g><circle cx="{cx}" cy="{cy}" r="6" fill="{ORANGE}" stroke="#ffffff" stroke-width="1.5"/>')
    body.append(text(cx + (7 if side < 0 else -7), Y(z / 2), f"distance {z:.1f}", "start" if side < 0 else "end", INK))
    x1 = 430
    body += [
        text(x1, 26, f"Column {long} of the picture", fill=INK, more='font-weight="600"'),
        picture_in(shot, x1, 40, 320, 200),
    ]
    a, b = max(top, 0), min(foot, 200)
    body.append(
        f'<rect x="{x1 + long - 1.5}" y="{40 + a:.1f}" width="4" height="{b - a:.1f}" fill="none" stroke="{ORANGE}" stroke-width="2"/>'
    )
    x2, big = 790, min(200 / tw, 200 / th)
    body += [
        text(x2, 26, f"Its texture, {tw} x {th}", fill=INK, more='font-weight="600"'),
        picture_in(texture, x2, 40, tw * big, th * big),
    ]
    tu = int(u) % tw
    v0, v1 = (q[i][4] % 256 for i in (0, 3))
    v0 = v0 % th
    v1 = v0 + (q[3][4] - q[0][4])
    body.append(
        f'<rect x="{x2 + tu * big - 1:.1f}" y="{40 + v0 * big:.1f}" width="{big + 2:.1f}" height="{(v1 - v0 + 1) * big:.1f}" fill="none" stroke="{ORANGE}" stroke-width="2"/>'
    )
    for i, s_ in enumerate(
        (
            "The camera looks straight ahead, so all of the column is equally far away. For all its points together:",
            f"one division, for the distance ({z:.1f}); one light and haze level, so one palette;",
            f"one column of the texture ({tu}); one step down it ({(v1 - v0 + 1) / (foot - top):.2f} texels a point).",
            "Per point that leaves: read the texel, look up its colour, write it, add the step.",
            "From column to column 1 / distance changes evenly: true perspective, however long the wall.",
        )
    ):
        body.append(text(x1, 268 + i * 20, s_))
    # the floor
    y0 = 430
    level = next(w for w in words if w[0] == "level" and float(w[2]) < ey)
    down = ey - float(level[2])
    row = 160
    zf = lens * down / (row + 0.5 - 100)
    body.append(text(20, y0, "The floor, from the side", fill=INK, more='font-weight="600"'))
    k2, bx, by = 20, 40, y0 + 60
    fy = by + down * k2
    body += [line(bx - 20, fy, 400, fy, INK, 4)]
    for r_ in range(104, 200, 8):
        zr = lens * down / (r_ + 0.5 - 100)
        if bx + zr * k2 < 400:
            body.append(line(bx, by, bx + zr * k2, fy, "#c9d8ea", 1))
    plane = 2.2 * k2
    body += [
        line(bx + plane, by - plane * 0.625, bx + plane, by + plane * 0.625, "#9a9a9a", 2),
        text(bx + plane + 6, by - plane * 0.625 + 6, "the picture"),
    ]
    body += [
        line(bx, by, bx + zf * k2, fy, BLUE, 2),
        f'<circle cx="{bx + zf * k2:.1f}" cy="{fy:.1f}" r="5" fill="{BLUE}"/>',
    ]
    body += [f'<circle cx="{bx}" cy="{by}" r="6" fill="{ORANGE}" stroke="#ffffff" stroke-width="1.5"/>']
    body += [
        text(20, fy + 22, f"distance = height x {lens} / rows below the middle"),
        text(20, fy + 40, f"= {down:.2f} x {lens} / {row - 100} = {zf:.1f}"),
    ]
    x3 = 430
    fw = shot.copy()
    body += [
        text(x3, y0, f"Row {row} of the picture", fill=INK, more='font-weight="600"'),
        picture_in(fw, x3, y0 + 14, 320, 200),
    ]
    who = owners(scene, t, [" ".join(w) for w in words])[row]
    on = np.nonzero(np.isin(who, [i for i, w in enumerate(words) if w[0] == "level"]))[0]
    for part in np.split(on, np.nonzero(np.diff(on) > 1)[0] + 1):
        if len(part) > 3:
            body.append(
                f'<rect x="{x3 + part[0]}" y="{y0 + 14 + row - 1.5}" width="{len(part)}" height="4" fill="none" stroke="{BLUE}" stroke-width="2"/>'
            )
    for i, s_ in enumerate(
        (
            "Floor and ceiling are the same thing",
            "turned round: all of a row is",
            "equally far away. One division, one",
            "level, one row of the tile, and the",
            "same loop with its step on the",
            "screen set to 1 instead of 320.",
        )
    ):
        body.append(text(x2, y0 + 30 + i * 20, s_))
    svg("straight", 1040, y0 + 232, body, "How a column of a wall and a row of the floor are drawn in the corridor")


def landmap():
    b = np.fromfile("build/voxel/map.bin", np.uint8)
    if (
        bytes(b[:4]) == b"VOXT"
    ):  # blocks of 32 x 32 points: the shift, how many, which is where, the blocks (src/voxel.c)
        x, z, n = b[528:534].view("<u2").astype(int)
        blocks = b[2582:].view("<u2").reshape(n, 32, 32)[b[534:2582].view("<u2")]
        m = np.roll(blocks.reshape(32, 32, 32, 32).swapaxes(1, 2).reshape(1024, 1024), (-z, -x), (0, 1))
    else:
        m = b[528:].view("<u2").reshape(1024, 1024)
    return b[4:388].reshape(128, 3)[m & 127], (m >> 8) / 4, b[388:528] / 255.0


def landscape():
    colour, height, _ = landmap()
    p = np.loadtxt("scenes/voxel.path")
    h = np.repeat((height / 54 * 255).clip(0, 255).astype(np.uint8)[..., None], 3, 2)
    out = []
    for im in colour, h:
        im = np.rot90(cv2.resize(im, None, fx=2, fy=2, interpolation=cv2.INTER_AREA)).copy()  # z to the right
        q = [(int(z % 1024 * 2), int((1023 - x % 1024) * 2)) for x, z in p[:, [1, 3]]]
        for ink, wide in ((0, 0, 0), 10), ((255, 255, 255), 5):
            for a, c in zip(q, q[1:]):
                if abs(a[0] - c[0]) + abs(a[1] - c[1]) < 200:  # not across the map's edge
                    cv2.line(im, a, c, ink, wide, cv2.LINE_AA)
        out.append(cv2.resize(im[2 * (1023 - 760) : 2 * (1023 - 60)], (820, 561), interpolation=cv2.INTER_AREA))
    sheet("landscape", out, 1)


def column():  # one column of the landscape: the map cut along the line of sight
    _, height, _ = landmap()
    t = AT
    p = np.loadtxt("scenes/voxel.path")
    _, x, y, z, yaw, pitch, _ = p[abs(p[:, 0] - t).argmin()]
    col = COLUMN
    n = steps()
    a = np.radians(yaw)
    off = (col - 160) / 212
    d = FIRST + STEP * np.arange(140)
    ix = np.floor(x + d * (np.sin(a) + off * np.cos(a))).astype(int) % 1024
    iz = np.floor(z + d * (np.cos(a) - off * np.sin(a))).astype(int) % 1024
    h = height[iz, ix]
    row = 100 + 212 * np.radians(pitch) - 212 * (h - y) / d
    top = np.minimum.accumulate(np.r_[200, row])[:-1]
    shown = (row < top) & (np.arange(140) < n)
    W, H, X, Y = 860, 300, lambda v: 60 + v * 3.3, lambda v: 250 - v * 3.8
    body = [text(20, 24, f"One column of the picture (x = {col}, {t} s): the ground along its line of sight", fill=INK)]
    for v in range(0, 51, 10):
        body += [line(X(0), Y(v), X(166), Y(v)), text(X(0) - 8, Y(v) + 4, v, "end")]
    for v in range(0, 161, 20):
        body.append(text(X(v), Y(0) + 20, v, "middle"))
    body.append(text(X(83), Y(0) + 40, f"distance in map points; {n} steps from 17 on, then only haze", "middle"))
    for i in range(140):
        w = STEP * 3.3 - 0.6
        body.append(
            f'<rect x="{X(d[i]):.1f}" y="{Y(h[i]):.1f}" width="{w:.1f}" height="{Y(0) - Y(h[i]):.1f}" fill="{BLUE if shown[i] else "#d5d5d5" if i < n else "#f1f1f1"}"/>'
        )
    last = np.nonzero(shown)[0][-1]
    body += [
        line(X(0), Y(y), X(d[last]), Y(h[last]), ORANGE, 2),
        f'<circle cx="{X(0):.1f}" cy="{Y(y):.1f}" r="5" fill="{ORANGE}"/>',
    ]
    body += [text(X(0) + 10, Y(y) - 8, "camera", fill=INK)]
    kx = 560
    body += [
        f'<rect x="{kx}" y="38" width="11" height="11" fill="{BLUE}"/>',
        text(kx + 17, 48, f"draws points ({shown.sum()} steps)"),
    ]
    body += [
        f'<rect x="{kx}" y="58" width="11" height="11" fill="#d5d5d5"/>',
        text(kx + 17, 68, f"hidden, nothing to do ({n - shown.sum()})"),
        f'<rect x="{kx}" y="78" width="11" height="11" fill="#f1f1f1" stroke="#d5d5d5"/>',
        text(kx + 17, 88, "only haze, never looked at"),
    ]
    svg("column", W, H, body, "A cut through the height map along one line of sight")


FIRST, STEP, LENS = 17, 1.0625, 212  # as in src/voxel.c: map points, map points, points for a slope of 1
AT, COLUMN = 262.4, 268  # the picture and the column that the landscape's drawings show


def steps():  # how many are drawn: src/voxel.c, SIGHT
    return int(re.search(r"^#define SIGHT (\d+)", open("src/voxel.c").read(), re.M)[1])


def rays(cam, n):  # the map points under the first n steps of all 160 columns
    _, x, _, z, yaw = cam[:5]
    s, c = np.sin(np.radians(yaw)), np.cos(np.radians(yaw))
    d = (FIRST + STEP * np.arange(n))[:, None]
    off = (np.arange(160) * 2 + 1 - 160) / LENS
    return x + d * (s + off * c), z + d * (c - off * s), d


def picture_in(img, x, y, w, h):  # a picture inside a drawing, its points left square
    png = base64.b64encode(cv2.imencode(".png", img[..., ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 9])[1]).decode()
    return f'<image x="{x:.1f}" y="{y:.1f}" width="{w}" height="{h}" style="image-rendering:pixelated" preserveAspectRatio="none" href="data:image/png;base64,{png}"/>'


def area(points, fill, more=""):
    return '<polygon points="' + " ".join("%.1f,%.1f" % p for p in points) + f'" fill="{fill}" {more}/>'


def wedge(cam, n):  # the corners of what is looked at: near left, far left, far right, near right
    x, z, _ = rays(cam, n)
    return [(x[i, j], z[i, j]) for i, j in ((0, 0), (-1, 0), (-1, -1), (0, -1))]


def above():  # one picture of the landscape from above: which points of the map it is made of
    colour, height, _ = landmap()
    p = np.loadtxt("scenes/voxel.path")
    cam = p[abs(p[:, 0] - AT).argmin()]
    n = steps()
    x, z, d = rays(cam, n)
    ix, iz = np.floor(x).astype(int), np.floor(z).astype(int)
    row = 100 + LENS * np.radians(cam[5]) - LENS * (height[iz % 1024, ix % 1024] - cam[2]) / d
    shown = row < np.minimum.accumulate(np.vstack([np.full(160, 200.0), row]), 0)[:-1]
    size, k = 150, 4
    x0 = int((x.min() + x.max()) / 2 - size / 2)
    z0 = int((min(cam[3], z.min()) + max(cam[3], z.max())) / 2 - size / 2)
    zz, xx = np.mgrid[z0 + size - 1 : z0 - 1 : -1, x0 : x0 + size]
    look = colour[zz % 1024, xx % 1024].astype(float)
    lit, touched = np.zeros((2, size, size), bool)
    inside = lambda a, b: (a >= x0) & (a < x0 + size) & (b >= z0) & (b < z0 + size)
    for m, on in (touched, inside(ix, iz)), (lit, inside(ix, iz) & shown):
        m[z0 + size - 1 - iz[on], ix[on] - x0] = True
    pale = 0.25 * look + 0.75 * 255
    look = np.where(lit[..., None], look, np.where(touched[..., None], 0.45 * look + 0.55 * 255, pale)).astype(np.uint8)
    X, Y = lambda v: 20 + (v - x0) * k, lambda v: 40 + (z0 + size - v) * k
    if abs((cam[4] + 180) % 360 - 180) > 90:  # so that the camera looks up the page
        look = look[::-1, ::-1]
        X, Y = lambda v: 20 + (x0 + size - v) * k, lambda v: 40 + (v - z0) * k
    c = COLUMN // 2
    body = [
        text(20, 26, "The map from above", fill=INK, more='font-weight="600"'),
        picture_in(look, 20, 40, size * k, size * k),
    ]
    body.append(area([(X(a), Y(b)) for a, b in wedge(cam, n)], "none", f'stroke="{INK}" stroke-width="1.5"'))
    for i, name in (
        (0, "step 1: 17 points ahead"),
        (n // 2, f"step {n // 2 + 1}"),
        (n - 1, f"step {n}: only haze beyond"),
    ):
        body.append(line(X(x[i, 0]), Y(z[i, 0]), X(x[i, -1]), Y(z[i, -1]), INK, 1, 'stroke-dasharray="4 4"'))
    for i in range(n):
        body.append(
            f'<circle cx="{X(x[i, c]):.1f}" cy="{Y(z[i, c]):.1f}" r="{2.6 if shown[i, c] else 1.6}" fill="{ORANGE if shown[i, c] else "#ffffff"}" stroke="{ORANGE}" stroke-width="0.8"/>'
        )
    body.append(line(X(cam[1]), Y(cam[3]), X(x[0, c]), Y(z[0, c]), ORANGE, 1, 'stroke-dasharray="3 3"'))
    body.append(
        f'<circle cx="{X(cam[1]):.1f}" cy="{Y(cam[3]):.1f}" r="6" fill="{ORANGE}" stroke="#ffffff" stroke-width="1.5"/>'
    )
    right = 20 + size * k + 28
    shot = ours("voxel", [AT], True)[0][0].copy()
    body += [text(right, 26, "The picture", fill=INK, more='font-weight="600"'), picture_in(shot, right, 40, 320, 200)]
    body.append(
        f'<rect x="{right + COLUMN // 2 * 2 - 1}" y="40" width="4" height="200" fill="none" stroke="{ORANGE}" stroke-width="2"/>'
    )
    y = 272
    key = [
        (f'<circle cx="{right + 7}" cy="{{}}" r="6" fill="{ORANGE}"/>', "the camera"),
        (f'<circle cx="{right + 7}" cy="{{}}" r="3" fill="{ORANGE}"/>', "a step of the marked column that is drawn"),
        (
            f'<circle cx="{right + 7}" cy="{{}}" r="2.4" fill="#ffffff" stroke="{ORANGE}"/>',
            "a step that is hidden: looked at, not drawn",
        ),
        (
            f'<line x1="{right}" x2="{right + 14}" y1="{{0}}" y2="{{0}}" stroke="{INK}" stroke-width="1.5"/>',
            "the edge of what is looked at",
        ),
    ]
    for mark, what in key:
        body += [mark.format(y - 4), text(right + 24, y, what)]
        y += 22
    y += 8
    for t in (
        "Full colour: map points in the picture.",
        "Paler: looked at, but behind something higher.",
        "Palest: not looked at.",
        "",
        f"{160 * n:,} places are looked at, {int(shown.sum()):,} of them",
        f"are drawn, from {int(lit.sum()):,} points of the map.",
        "",
        f"Dashed lines: step 1 (17 points ahead), step {n // 2 + 1}",
        f"and step {n}, where the haze hides everything.",
        "All points of a step are equally far ahead,",
        "so the distance is divided by only once a step.",
    ):
        body.append(text(right, y, t))
        y += 19
    svg("above", right + 340, 40 + size * k + 20, body, "One picture of the landscape from above, and the picture")


def loads():  # which cells of 8 x 8 points m32x/loops/voxel.c copies for each picture of the flight: the same whole numbers
    p = np.loadtxt("scenes/voxel.path")
    b = np.fromfile("build/voxel/map.bin", np.uint8)
    sx, sz = b[528:532].view("<u2").astype(int) if bytes(b[:4]) == b"VOXT" else (0, 0)
    n = steps()
    sine = np.round(16384 * np.sin(np.arange(5121 + 1024) * np.pi / 2048)).astype(int).tolist()
    have, out = np.full((16, 32), -1), []
    first, deep = int(FIRST * 16), int(FIRST * 16 + STEP * 16 * n) >> 4
    for cam in p:
        x, z = int(cam[1] * 256) + int(sx) * 256, int(cam[3] * 256) + int(sz) * 256
        yaw = int(np.rint(cam[4] * 65536 / 360))
        a, f = yaw >> 4 & 4095, yaw & 15
        sa = sine[a] + ((sine[a + 1] - sine[a]) * f >> 4)
        ca = sine[a + 1024] + ((sine[a + 1025] - sine[a + 1024]) * f >> 4)
        half = deep * 160 // LENS + 1
        far = [(x + (deep * sa + i * ca >> 6), z + (deep * ca - i * sa >> 6)) for i in (-half, half)] + [(x, z)]
        x0, x1 = min(q[0] for q in far) >> 11, max(q[0] for q in far) >> 11
        z0, z1 = min(q[1] for q in far) >> 11, max(q[1] for q in far) >> 11
        sides = [
            (-sa, -ca, deep << 14),
            (160 * sa - LENS * ca >> 7, 160 * ca + LENS * sa >> 7, 0),
            (160 * sa + LENS * ca >> 7, 160 * ca - LENS * sa >> 7, 0),
            (sa, ca, -(first << 10)),
        ]
        zz, xx = np.mgrid[z0 : z1 + 1, x0 : x1 + 1]
        view = np.ones(zz.shape, bool)
        for ex, ez, at in sides:
            reach = abs(ex) + abs(ez)
            at += (
                (ex * ((x0 * 2048 + 1024 - x) >> 4) + ez * ((z0 * 2048 + 1024 - z) >> 4) >> 4)
                + reach * 4
                + (reach >> 2)
                + 16
            )
            view &= at + (xx - x0) * ex * 8 + (zz - z0) * ez * 8 >= 0
        cells = list(zip(zz[view].tolist(), xx[view].tolist()))
        new = []
        for cz, cx in cells:
            number, place = (cz & 127) << 7 | (cx & 127), (cz & 15, (cx ^ cz) & 31)
            if have[place] != number:
                have[place] = number
                new.append((cz, cx))
        rx, rz, _ = rays(cam, n)
        rx, rz = np.floor(rx + sx).astype(int) >> 3, np.floor(rz + sz).astype(int) >> 3
        missing = (have[rz & 15, (rx ^ rz) & 31] != ((rz & 127) << 7 | (rx & 127))).sum()
        out.append(dict(cam=cam, cells=cells, new=new, have=have.copy(), missing=int(missing)))
    return out, int(sx), int(sz)


def window():  # what of the map is in the 32X's RAM, and where
    flight, sx, sz = loads()
    lost = sum(q["missing"] for q in flight)
    assert lost == 0, f"{lost} points are looked at that aren't in the window"
    count = np.array([len(q["new"]) for q in flight])
    t = np.array([q["cam"][0] for q in flight])
    at = int(np.where(abs(t - AT) < 1.5, count, -1).argmax())  # a picture near it for which much is copied
    q = flight[at]
    colour = landmap()[0]
    cam = q["cam"]
    cells = np.array(q["cells"])
    new = set(q["new"])
    use = set(q["cells"])
    span, k = 22, 18
    z0 = int((cells[:, 0].min() + cells[:, 0].max() + 1) / 2 - span / 2)
    x0 = int((cells[:, 1].min() + cells[:, 1].max() + 1) / 2 - span / 2)
    zz, xx = np.mgrid[(z0 + span) * 8 - 1 : z0 * 8 - 1 : -1, x0 * 8 : (x0 + span) * 8]
    look = (0.5 * colour[(zz - sz) % 1024, (xx - sx) % 1024] + 0.5 * 255).astype(np.uint8)
    top = 48
    turned = abs((cam[4] + 180) % 360 - 180) > 90  # so that the camera looks up the page
    X, Y = lambda v: 20 + (v - x0) * k, lambda v: top + (z0 + span - v) * k
    if turned:
        look = look[::-1, ::-1]
        X, Y = lambda v: 20 + (x0 + span - v) * k, lambda v: top + (v - z0) * k
    side = span * k
    NEW, OLD, KEPT = ORANGE, BLUE, "#8a8a8a"
    box = lambda x, y, c, a: (
        f'<rect x="{x + 1:.1f}" y="{y + 1:.1f}" width="{k - 2}" height="{k - 2}" fill="{c}" fill-opacity="{a}" stroke="{c}" stroke-width="1"/>'
    )
    body = [
        text(20, 22, "The map, in cells of 8 x 8 points", fill=INK, more='font-weight="600"'),
        picture_in(look, 20, top, side, side),
    ]
    right = 20 + side + 56
    ram = np.zeros((128, 256, 3), np.uint8)
    marks = []
    for cz in range(16):
        for cx in range(32):
            n = int(q["have"][cz, cx ^ cz])  # drawn in the map's order: the window has the cells of a row changed about
            X1, Y1 = (right + (31 - cx) * k, top + cz * k) if turned else (right + cx * k, top + (15 - cz) * k)
            if n < 0:
                ram[(15 - cz) * 8 : (16 - cz) * 8, cx * 8 : cx * 8 + 8] = 235
                continue
            mz, mx = n >> 7, n & 127
            c = colour[np.ix_((mz * 8 + 7 - np.arange(8) - sz) % 1024, (mx * 8 + np.arange(8) - sx) % 1024)]
            ram[(15 - cz) * 8 : (16 - cz) * 8, cx * 8 : cx * 8 + 8] = 0.5 * c + 0.5 * 255
            here = [(a, b) for a, b in use if (a & 127, b & 127) == (mz, mx)]
            kind = KEPT if not here else NEW if here[0] in new else OLD
            marks.append(box(X1, Y1, kind, 0.12 if kind == KEPT else 0.45))
            for a in range(z0, z0 + span):
                for b in range(x0, x0 + span):
                    if (a & 127, b & 127) == (mz, mx):
                        body.append(box(min(X(b), X(b + 1)), min(Y(a), Y(a + 1)), kind, 0.12 if kind == KEPT else 0.45))
    for v in range(span + 1):
        if (z0 + v) % 16 == 0:
            body.append(line(20, Y(z0 + v), 20 + side, Y(z0 + v), INK, 2, 'stroke-dasharray="6 4"'))
    for a in range(z0 // 16, (z0 + span) // 16 + 1):
        low, high = max(a * 16, z0), min(a * 16 + 16, z0 + span)
        for b in range(x0, x0 + span + 1):
            if (b + a % 2 * 16) % 32 == 0 and low < high:
                body.append(line(X(b), Y(low), X(b), Y(high), INK, 2, 'stroke-dasharray="6 4"'))
    clip = f'<clipPath id="m"><rect x="20" y="{top}" width="{side}" height="{side}"/></clipPath>'
    corners = [(X((a + sx) / 8), Y((b + sz) / 8)) for a, b in wedge(cam, steps())]
    body += [clip, area(corners, "none", f'stroke="{INK}" stroke-width="2" clip-path="url(#m)"')]
    body.append(
        f'<circle cx="{X((cam[1] + sx) / 8):.1f}" cy="{Y((cam[3] + sz) / 8):.1f}" r="6" fill="{INK}" stroke="#ffffff" stroke-width="1.5" clip-path="url(#m)"/>'
    )
    body += [
        text(right, 22, "The window in RAM: 32 x 16 cells, 64 KB", fill=INK, more='font-weight="600"'),
        picture_in(ram[::-1, ::-1] if turned else ram, right, top, 32 * k, 16 * k),
    ] + marks
    body.append(
        f'<rect x="{right}" y="{top}" width="{32 * k}" height="{16 * k}" fill="none" stroke="{INK}" stroke-width="2" stroke-dasharray="6 4"/>'
    )
    text_y = top + 16 * k + 22
    body.append(text(right, text_y, "The map is cut at the dashed lines, and all pieces share the window."))
    body.append(text(right, text_y + 18, "Every other row of them lies half a window to the side: see the text."))
    y = top + side + 26
    a = 20
    for c, what in (
        (NEW, f"copied for this picture ({len(new)})"),
        (OLD, f"in view, already there ({len(use) - len(new)})"),
        (KEPT, "left from before, may be overwritten"),
    ):
        body += [
            f'<rect x="{a}" y="{y - 11}" width="13" height="13" fill="{c}" fill-opacity="0.5" stroke="{c}"/>',
            text(a + 20, y, what),
        ]
        a += 40 + 7.2 * len(what)
    # how much is copied, along the flight
    y0, high, w = y + 128, 80, right + 32 * k - 60
    most = int(count[1:].max())
    X2, Y2 = lambda v: 60 + (v - t[0]) / (t[-1] - t[0]) * w, lambda v: y0 - v / most * high
    body.append(text(20, y + 34, "Cells copied for each picture of the flight", fill=INK, more='font-weight="600"'))
    for v in 0, most:
        body += [line(60, Y2(v), 60 + w, Y2(v)), text(52, Y2(v) + 4, v, "end")]
    for v in range(260, 278, 2):
        body.append(text(X2(v), y0 + 18, f"{v} s", "middle"))
    body += [line(X2(a), Y2(0), X2(a), Y2(b), BLUE, 1.6) for a, b in zip(t[1:], count[1:]) if b]
    body.append(line(X2(t[at]), Y2(0), X2(t[at]), Y2(count[at]), ORANGE, 2.4))
    svg("window", right + 32 * k + 20, y0 + 32, body, "Which cells of the map are in RAM for one picture")
    print(
        f"window: {count[0]} cells for the first picture, then {count[1:].mean():.1f} on average, {most} at most; at {t[at]:.2f} s {len(new)} of {len(use)}"
    )


def blocks():  # the map as it is kept: blocks of 32 x 32 points
    b = np.fromfile("build/voxel/map.bin", np.uint8)
    if bytes(b[:4]) != b"VOXT":
        return "the map isn't in blocks"
    sx, sz, n = b[528:534].view("<u2").astype(int)
    index = b[534:2582].view("<u2").reshape(32, 32)
    colour = np.roll(landmap()[0], (sz, sx), (0, 1))
    many = np.bincount(index.ravel(), minlength=n)
    im = colour.copy()
    im[(index == 0).repeat(32, 0).repeat(32, 1)] = 236
    im = np.rot90(im).copy()  # z to the right
    shared = [k for k in np.argsort(-many, kind="stable").tolist() if k and many[k] > 1]  # the most used first
    for iz in range(32):
        for ix in range(32):
            k = int(index[iz, ix])
            x, y = iz * 32, (31 - ix) * 32
            cv2.rectangle(im, (x, y), (x + 31, y + 31), (205, 205, 205) if not k else (90, 90, 90), 1)
            if k in shared:
                name = str(shared.index(k) + 1)
                cv2.rectangle(im, (x + 1, y + 1), (x + 5 + 8 * len(name), y + 13), (0, 0, 0), -1)
                cv2.putText(im, name, (x + 3, y + 11), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (255, 255, 255), 1, cv2.LINE_AA)
    used = np.nonzero(index.any(0))[0]
    sheet("blocks", [im[(31 - used[-1]) * 32 : (32 - used[0]) * 32]], 1)
    print(
        f"blocks: {(index > 0).sum()} places filled from {n - 1} blocks, {len(shared)} used more than once, the most {many[1:].max()} times"
    )


def swirl():
    t = [203.0, 206.0, 210.0, 214.0, 219.0, 224.0]
    sheet("swirl", [label(p.copy(), "%.0f s" % a) for p, a in zip(ours("swirl", t)[0], t)], 3)


def nod():
    a, b = np.loadtxt("scenes/voxel.path"), np.loadtxt("scenes/voxel.keys")
    a, b = a[a[:, 0] >= 275.9], b[b[:, 0] >= 275.9]
    W, H, X, Y = 860, 300, lambda t: 60 + (t - 275.9) * 500, lambda v: 135 - v * 11
    body = [text(20, 24, "How far the camera looks up or down at the end of the landscape, degrees", fill=INK)]
    for v in range(-10, 7, 5):
        body += [
            line(X(275.9), Y(v), X(277.4), Y(v)),
            text(X(275.9) - 8, Y(v) + 4, str(v).replace("-", "\u2212"), "end"),
        ]
    for v in np.arange(276, 277.5, 0.25):
        body.append(text(X(v), 270, "%.2f" % v, "middle"))
    body.append(text(X(276.65), 290, "seconds on the tape", "middle"))
    body.append(path([(X(r[0]), Y(r[5])) for r in b], BLUE))
    body += [f'<circle cx="{X(r[0]):.1f}" cy="{Y(r[5]):.1f}" r="4" fill="{ORANGE}" stroke="#ffffff"/>' for r in a]
    late = a[abs(a[:, 0] - 276.88).argmin()]
    body.append(text(X(late[0]) + 10, Y(late[5]) + 4, "a picture from 0.4 s before", fill=INK))
    body += [
        f'<circle cx="566" cy="47" r="4" fill="{ORANGE}"/>',
        text(577, 51, "fitted to each of the tape's pictures"),
    ]
    body += [line(560, 66, 573, 66, BLUE, 2), text(577, 70, "what the show plays")]
    svg("nod", W, H, body, "The camera's nod, as on the tape and as shown")


def rows():
    out = []
    for s, n in ("canyonsix4", "all rows"), ("canyonp", "every row twice"):
        p = ours(s, [139.0])[0][0][60:160, 110:270]
        p = cv2.resize(p, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)
        cv2.putText(p, n, (8, 290), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(p, n, (8, 290), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        out.append(p)
    sheet("rows", out, 2)


ALL = [
    scenes,
    beside,
    corrected,
    traced,
    placed_by_hand,
    same_blocks,
    solved,
    stages,
    plans,
    layers,
    runs,
    straight,
    texels,
    landscape,
    above,
    column,
    window,
    blocks,
    swirl,
    nod,
    rows,
]
want = sys.argv[1:] or [f.__name__ for f in ALL]
for f in ALL:
    if f.__name__ in want:
        if f is beside and not os.path.exists("video/original_hirmu.wmv"):
            print("beside: left as it was, no video")
            continue
        why = f()
        print(f.__name__ + (f": left as it was, {why}" if why else ""), flush=True)
