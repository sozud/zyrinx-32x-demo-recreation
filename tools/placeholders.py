#!/usr/bin/env python3
"""Stand-ins for the pictures that come from the tape, so that the show runs without it: rock, paving, brick, panels, a desert with a road. All of it is made here from
noise and simple shapes, nothing is taken from the tape. tools/assets.py makes the real ones, over these.
usage: placeholders.py [--force]     writes what is missing in build/sheets and build/voxel (--force: all of it). Needs nothing but Python 3"""

import hashlib, math, os, random, re, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FORCE = "--force" in sys.argv
made = 0


def save(name, data):
    global made
    p = f"{ROOT}/build/{name}"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if FORCE or not os.path.exists(p):
        open(p, "wb").write(data)
        made += 1
        if not name.startswith("stills/"):
            open(f"{ROOT}/build/standins.txt", "a").write(
                f"{hashlib.sha1(data).hexdigest()} {name}\n"
            )  # for tools/notice.py; the logos are no stand-ins


def noise(w, h, cells_x, cells_y, seed):  # smooth, 0 to 1, goes on into itself
    r = random.Random(seed)
    g = [[r.random() for _ in range(cells_x)] for _ in range(cells_y)]
    s = lambda t: t * t * (3 - 2 * t)
    X = [(int(x * cells_x / w), s(x * cells_x / w % 1)) for x in range(w)]
    out = []
    for y in range(h):
        b = y * cells_y / h
        j = int(b)
        f = s(b % 1)
        p, q = g[j], g[(j + 1) % cells_y]
        row = [a + (c - a) * f for a, c in zip(p, q)]
        out.append([row[i] + (row[(i + 1) % cells_x] - row[i]) * u for i, u in X])
    return out


def grain(w, h, seed, first=4, times=4):
    n = [noise(w, h, max(1, min(w, first << k)), max(1, min(h, (first << k) * h // w)), seed + k) for k in range(times)]
    total = sum(0.7**k for k in range(times))
    return [[sum(0.7**k * n[k][y][x] for k in range(times)) / total for x in range(w)] for y in range(h)]


def stones(w, h, n, seed):  # how far in a stone, 0 at its edge; and which stone
    r = random.Random(seed)
    P = [
        ((i % n + r.random() * 0.8 + 0.1) * w / n, (i // n + r.random() * 0.8 + 0.1) * h / n, r.random())
        for i in range(n * n)
    ]
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            d = sorted(
                (math.hypot(min(abs(x - a), w - abs(x - a)), min(abs(y - b), h - abs(y - b))), c) for a, b, c in P
            )[:2]
            row.append((min(1, (d[1][0] - d[0][0]) / 3), d[0][1]))
        out.append(row)
    return out


def tiles(scene):
    t = open(f"{ROOT}/scenes/{scene}.txt").read()
    return re.search(r"^palette (\S+)", t, re.M)[1], [
        (a, int(w), int(h)) for a, w, h in re.findall(r"^tile (\S+) (\d+) (\d+)", t, re.M)
    ]


def palfile(c):
    return b"".join(struct.pack("<H", int(r) | int(g) << 5 | int(b) << 10) for r, g, b in c)


byte = lambda i: (i * 2 - 128) & 255

for n in ("lemon", "zyrinx", "sega_glass"):
    made -= 1 if FORCE or not os.path.exists(f"{ROOT}/build/stills/{n}.raw") else 0
    save(
        f"stills/{n}.raw", open(f"{ROOT}/assets/logos/{n}.raw", "rb").read()
    )  # the logos are drawn, not from the tape: they come along

# the canyon: 16 shades, which the corners colour
pal, T = tiles("canyonsix4")
L = open(f"{ROOT}/scenes/{pal}.colours").read().splitlines()
GROUP = {l.split()[2]: int(l.split()[3]) for l in L if l.startswith("# tile")}
v = [int(x) for l in L if l[:1] != "#" for x in l.split()]
C = list(zip(*[iter(v)] * 3))
save(f"sheets/{pal}.pal", palfile(C))


def near(i, c):
    return min(range(i, i + 16), key=lambda k: sum((a - b) ** 2 for a, b in zip(C[k], c)))


for n, (name, w, h) in enumerate(T):
    kind = name.split("_")[1][0]
    g = grain(w, h, 100 + n, 8, 3)
    st = stones(w, h, 8, 50 + n) if kind == "r" else None
    low, high = min(map(min, g)), max(map(max, g))
    out = bytearray()
    for y in range(h):
        for x in range(w):
            q = (g[y][x] - low) / (high - low)
            i = GROUP[name] * 16
            if kind == "r":
                i += int(min(15, 2 + st[y][x][0] * (6 + 5 * st[y][x][1]) + 3 * q))
            elif kind == "t":
                top = (
                    34
                    + 5 * math.sin(x * math.tau / 64)
                    + 5 * math.sin(x * math.tau / 8 + 3 * math.sin(x * math.tau / 32))
                )
                i = near(i, (q * 17 + 2, q * 19 + 3, q * 9 + 1) if y < top else (q * 16 + 4, q * 14 + 4, q * 12 + 4))
            else:
                i += int(q**1.15 * 15.99)
            out.append(byte(i))
    save(f"sheets/{name}.t8", bytes(out))

# hall and corridor: 128 colours, four of them in 32 steps
RAMPS = ((21, 19, 27), (24, 12, 6), (31, 31, 31), (24, 20, 31))
P = [tuple(min(31, round(c * k / 31)) for c in q) for q in RAMPS for k in range(32)]
GREY, RUST, WHITE, BLUE = 0, 32, 64, 96


def paint(name, w, h):
    n = sum(map(ord, name))
    g = grain(w, h, n, 4, 3)
    out = bytearray()
    st = None
    name = name.split("_", 1)[1] if "_" in name else name
    r = random.Random(n)
    blob = [(r.uniform(0.3, 0.7), r.uniform(0.25, 0.8), r.uniform(0.06, 0.16)) for _ in range(9)]
    for y in range(h):
        for x in range(w):
            q = g[y][x] - 0.5
            u, v = (x + 0.5) / w, (y + 0.5) / h
            base, s = GREY, 9 + 5 * q
            if name == "floor" and w == 16:
                base, s = GREY, 11 + 5 * q
            elif name.startswith("lit"):
                s = 8 + 4 * q
                s += (18 * math.exp(-(((u - 0.43) / 0.09) ** 2) - ((v - 0.5) / 0.3) ** 2)) if name == "lit_8" else 3 + q
            elif name == "ceiling" and w == 32:
                base, s = RUST, 3 + 3 * q
            elif name == "statue":  # a pale figure of stone in a dark niche, under a lamp
                inside = 0.08 < u < 0.88 and 0.16 < v < 0.84
                s = 10 + 3 * q if not inside else 2
                if inside:
                    d = max(
                        [
                            1 - math.hypot((u - 0.47) / 0.12, (v - 0.3) / 0.06),
                            1 - math.hypot((u - 0.47) / (0.2 - 0.1 * abs(v - 0.5)), (v - 0.5) / 0.17),
                            1 - math.hypot((u - 0.38) / 0.07, (v - 0.7) / 0.12),
                            1 - math.hypot((u - 0.58) / 0.07, (v - 0.7) / 0.12),
                        ]
                    )
                    s = 2 if d < 0 else 6 + 20 * math.sqrt(d) * (0.8 + 0.8 * q) * (1.2 - 0.6 * u)
                if v < 0.16 and abs(u - 0.45) < 0.12 + v * 0.6:
                    s = 26 - 60 * v
            elif name == "door":  # half a door: rusty panels under a lintel, the wall beside it
                if x < 40 and y > 40:
                    base, s = RUST, 9 + 5 * q - (5 if x % 20 < 2 or y % 29 < 2 else 0)
                elif x < 45 and y > 34:
                    base, s = GREY, 17 + 4 * q
                elif 66 <= x < 75 and y < 96:
                    s = 2
                else:
                    base, s = (BLUE, 11 + 3 * q) if y < 90 else (GREY, 18 if y < 93 else 9 - (y - 93) * 0.12)
            elif name in ("pipe", "top"):  # a rusty pipe with collars on a purple wall
                d = abs(y - 21) / 5
                collar = w == 256 and x % 109 < 16
                if d < (1.5 if collar else 1):
                    base, s = (
                        (GREY, 15 * (1.1 - d / 2))
                        if collar
                        else (RUST, 25 * math.sqrt(1 - d * d) * (0.8 + 0.5 * q) + 3)
                    )
                else:
                    base, s = BLUE, 7 + 3 * q
            elif name in ("lamp", "panel"):
                s = 17 if 1 <= y <= 2 else 10 - y * 0.16 + 2 * q
                if name == "lamp":
                    d = max(abs(x - 15.5) / 8, abs(y - 25) / 2.6)
                    base, s = (WHITE, 30) if d < 1 else (GREY, s + 16 * math.exp(-(d - 1) * 1.6))
            elif name == "purple":
                base, s = BLUE, 13 + 2 * q
            elif name == "wall":  # courses of brick, a light thrown on them by a grating
                row = y // 8
                s = 5 + 4 * q - (2 if y % 8 == 0 or (x + row % 2 * 8) % 16 == 0 else 0)
                if y < 28:
                    s = 2 + q
                elif x < 64:
                    base, s = (
                        WHITE,
                        max(
                            4,
                            (18 * math.exp(-(((x - 32) / 24) ** 2)) if (x // 4 + y // 8) % 2 and y % 8 > 1 else 5)
                            + 4 * q,
                        ),
                    )
                if y in (54, 100):
                    base, s = GREY, 10
            elif name in ("floor", "floor2"):
                base, s = BLUE, 7 + 4 * q - (2 if y % 16 == 0 or (x + y // 16 % 2 * 8) % 16 == 0 else 0)
                s += (
                    10 * math.exp(-((min(x, w - x) / 22) ** 2))
                    if name == "floor" and (x // 2 + y // 4) % 2 and y < 40
                    else 0
                )
            elif name in ("ceiling", "ceiling2"):
                base, s = GREY, 3 + 2 * q
                s += (
                    14 * math.exp(-((min(x, w - x) / 9) ** 2) - ((y - 58) / 7) ** 2)
                    if name == "ceiling" and (x + y) % 3
                    else 0
                )
            elif name == "glow":
                s = 5 + 4 * q + (14 * math.exp(-((min(x, w - x) / 16) ** 2)) if x % 5 > 1 else 0)
            out.append(byte(base + max(0, min(31, round(s)))))
    return bytes(out)


for scene in ("hall", "corridor"):
    pal, T = tiles(scene)
    if FORCE or not os.path.exists(f"{ROOT}/build/sheets/{pal}.pal"):  # tiles and palette belong together
        save(f"sheets/{pal}.pal", palfile(P))
        for name, w, h in T:
            FORCE = True
            save(f"sheets/{name}.t8", paint(name, w, h))
            FORCE = "--force" in sys.argv

# the landscape: 512 x 1024 points, twice side by side, heights in quarters. The camera flies through it as over the real one, 11 above the ground
SAND, ROAD, STONE, PLANT = 0, 48, 80, 104
ramp = lambda a, b, n: [tuple(round(p + (q - p) * i / (n - 1)) for p, q in zip(a, b)) for i in range(n)]
LAND = (
    ramp((74, 40, 30), (224, 160, 118), 48)
    + ramp((30, 28, 40), (120, 116, 134), 32)
    + ramp((52, 44, 40), (236, 230, 226), 24)
    + ramp((22, 26, 16), (134, 146, 70), 24)
)


def landscape():
    W, D = 512, 1024
    big = noise(W, D, 8, 16, 1)
    mid = noise(W, D, 32, 64, 2)
    fine = noise(W, D, 128, 256, 3)
    streak = noise(W, D, 40, 256, 4)
    path = [tuple(map(float, l.split()[1:4])) for l in open(f"{ROOT}/scenes/voxel.path") if l[:1].isdigit()][::4]
    most = {}
    for x, h, z in path:  # nothing may stand in the camera's way
        for j in range(-16, 17):
            for i in range(-16, 17):
                k = (int(z) + j) % D, (int(x) + i) % W
                most[k] = min(most.get(k, 255), int((h - 9) * 4 + max(0, math.hypot(i, j) - 6) * 2))
    houses = [
        (300, 560, 26, 40, 150),
        (452, 560, 20, 70, 112),
        (60, 420, 30, 24, 160),
        (230, 250, 18, 30, 140),
        (440, 380, 30, 20, 170),
        (30, 200, 16, 40, 120),
    ]
    out = bytearray()
    for z in range(D):
        for x in range(W):
            h = 44 + 24 * big[z][x] + 12 * mid[z][x] + 3 * fine[z][x]
            c = SAND + 10 + 14 * streak[z][x] + 14 * fine[z][x] + 8 * mid[z][x]
            if 370 <= x < 398 and 470 <= z < 740:
                h = 56
                c = (
                    ROAD
                    + 8
                    + 8 * fine[z][x]
                    + (12 if x in (370, 397) else 0)
                    + (10 if x in (383, 384) and z % 16 < 8 else 0)
                )
            for hx, hz, a, b, top in houses:
                if abs(x - hx) < a and abs(z - hz) < b:
                    h = top - (18 if (x // 9 + z // 11) % 5 == 0 else 0)
                    c = STONE + 5 + 4 * fine[z][x] + (3 if (x // 9) % 2 else 0)
            out += bytes((int(max(0, min(127, c))), int(min(h, most.get((z, x), 255)))))
        out += out[-2 * W :]  # the program's map is 1024 wide (VMW in src/r3d.h): the same twice
    fog = bytes(15 if i < 40 else min(255, 15 + (i - 40) * 240 // 68) for i in range(140))
    return b"VOXL" + bytes(v for q in LAND for v in q) + fog + bytes(out)


def thing(w, h, draw):
    a = [[255] * w for _ in range(h)]
    draw(a, w, h)
    return b"VOXP" + struct.pack("<HH", w, h) + bytes(v for r in a for v in r)


def dot(a, x, y, c, r=1.0):
    for j in range(int(y - r), int(y + r) + 1):
        for i in range(int(x - r), int(x + r) + 1):
            if 0 <= j < len(a) and 0 <= i < len(a[0]) and math.hypot(i - x, j - y) <= r + 0.3:
                a[j][i] = int(max(0, min(127, c)))


def leaves(n, spread, thick):
    def f(a, w, h):
        for k in sorted(range(n), key=lambda k: -abs(k - n / 2)):
            t = (k + 0.5) / n * 2 - 1
            for s in range(h * 2):
                q = s / (h * 2)
                dot(
                    a,
                    w / 2 + t * spread * w / 2 * q ** (1.6 if k % 2 else 1),
                    h - 1 - (h - 2) * q * (1 - 0.55 * t * t),
                    PLANT + 4 + 16 * q * (0.6 + 0.4 * (k % 2)),
                    thick * (1 - q),
                )

    return f


def boulder(n, c, tall=1.0):  # a heap: the upper stones first, those on the ground in front of them
    def f(a, w, h):
        r = random.Random(w * h)
        rows = 3 if h > 25 else 2
        for q in range(rows - 1, -1, -1):
            m = n // rows + 2 - q * 2
            s = h / (rows + 0.6) * 0.75
            for k in range(m):
                x = w / 2 + ((k + 0.5) / m - 0.5) * w * (1 - 0.28 * q) + r.uniform(-1.5, 1.5)
                y = h - s - q * s * 1.15
                b = s * r.uniform(1.0, 1.25)
                for j in range(h):
                    for i in range(w):
                        d = math.hypot((i - x) / b, (j - y) / s)
                        if d < 1:
                            a[j][i] = int(
                                max(STONE, min(STONE + 23, c + 11 * (1 - d) - 5 * (i - x) / b - 7 * (j - y) / s))
                            )

    return f


def yucca(a, w, h):
    leaves(5, 0.5, 1.2)(a, w, h)
    for y in range(h):
        if y > h * 0.6:
            a[y] = a[y] if y > h * 0.85 else [255] * w
    for y in range(8, h):
        dot(a, w / 2 + 1.5 * math.sin(y / 14), y, PLANT + 9, 0.7)
    r = random.Random(3)
    for _ in range(60):
        y = r.uniform(3, h * 0.55)
        dot(a, w / 2 + r.uniform(-1, 1) * w * 0.4 * min(1, y / 14), y, STONE + 15 + r.random() * 8, 1.2)


def lamp(a, w, h):
    for y in range(h):
        for x in range(w):
            u = abs(x + 0.5 - w / 2) / (w / 2)
            r = (
                0.45 + 0.35 * (y / h)
                if y > h * 0.4
                else math.sqrt(max(0, 1 - ((y - h * 0.28) / (h * 0.28)) ** 2)) * 0.7
            )
            if u < r:
                a[y][x] = (STONE + 8 + int(14 * (1 - u / r))) if y < h * 0.55 else ROAD + 2 + int(12 * (1 - u / r))


def bones(a, w, h):
    for k in range(4):
        for s in range(60):
            q = s / 59
            dot(
                a,
                w * (0.15 + 0.7 * q),
                h * (0.25 + 0.2 * k) - h * 0.2 * math.sin(q * math.pi),
                STONE + 12 + 10 * q,
                1.2,
            )


def skull(a, w, h):
    for y in range(h):
        for x in range(w):
            d = math.hypot((x - w * 0.4) / (w * 0.3), (y - h * 0.5) / (h * 0.48))
            e = math.hypot((x - w * 0.68) / (w * 0.28), (y - h * 0.7) / (h * 0.28))
            if min(d, e) < 1:
                a[y][x] = STONE + 23 - int(10 * min(d, e))
            if math.hypot((x - w * 0.5) / 5, (y - h * 0.45) / 5) < 1 or (e < 1 and y > h * 0.8 and x % 4 == 0):
                a[y][x] = STONE


def bush(a, w, h):
    r = random.Random(9)
    for _ in range(w * h // 6):
        t, q = r.uniform(-1, 1), r.random()
        y = h - 1 - (h - 3) * q
        dot(a, w / 2 + t * w * 0.47 * math.sqrt(max(0, 1 - (q * 0.95) ** 2)), y, PLANT + 3 + 15 * q + 4 * r.random(), 1)


THINGS = dict(
    yucca=(29, 80, yucca),
    tree=(38, 36, boulder(9, STONE + 6)),
    bone=(24, 47, bones),
    lamp=(26, 36, lamp),
    rock=(34, 18, boulder(6, STONE + 5)),
    stones=(42, 37, boulder(9, STONE + 7)),
    cactus=(42, 16, bush),
    skull=(66, 33, skull),
    agave=(32, 23, leaves(9, 1.6, 1.4)),
    aloe=(96, 103, leaves(13, 1.7, 3.4)),
    tiny=(11, 14, bush),
)
if FORCE or not os.path.exists(f"{ROOT}/build/voxel/map.bin"):  # the pictures use the map's colours
    FORCE = True
    save("voxel/map.bin", landscape())
    for n, (w, h, f) in THINGS.items():
        save(f"voxel/{n}.bin", thing(w, h, f))
print(f"{made} stand-ins made" + (" (the pictures from the tape: tools/assets.py)" if made else ""))
