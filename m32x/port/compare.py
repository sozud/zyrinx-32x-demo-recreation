"""compare.py ARES DIR NM "SCENE ..." [options for ARES]: plays the ROM without a window and compares every picture it showed with
what build/demo draws at the same time on the tape. The ROM notes which pictures it has shown (shownlog in main.c)."""

import array, collections, hashlib, os, re, subprocess, sys

ares, out, nm, scenes = sys.argv[1:5]
extra = sys.argv[5:]
scenes = scenes.split()
root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
out = os.path.abspath(out)
W, H = 320, 200
LOG = 6656  # MOSTLOG in main.c
L = os.environ.get("SEGA_LIBS", "")
env = dict(os.environ, DYLD_LIBRARY_PATH=L, LD_LIBRARY_PATH=L) if L else dict(os.environ)
sym = {
    l.split()[2]: int(l.split()[0], 16)
    for l in subprocess.run(
        [nm, out + "/demo.elf"], capture_output=True, text=True, env=env, check=True
    ).stdout.splitlines()
    if len(l.split()) == 3
}
shots = out + "/pictures.raw"
mem = []
for name, size in (
    ("shownlog", LOG),
    ("nlog", 4),
    ("fullin", 4),
    ("spent", 384),
    ("longest", 96),
    ("spare", 96),
    ("oncart", 96),
    ("polymost", 8),
):
    mem += ["--mem", "0x%x,%d,%s/%s.bin" % (sym["_" + name], size, out, name)]
T = [open(f"{out}/{n}.times").read().split() for n in scenes]
most = (
    int(sum(float(t[-1]) - float(t[0]) for t in T) * 60 * 1.1) + 60 * 65
)  # of the television's pictures: the show, and the end's fade. After that it has crashed
r = subprocess.run(
    [ares, out + "/demo.32x", "--frames", str(most), "--until", "0x%x=0x444f4e45" % sym["_finished"], "--fb", shots]
    + mem
    + extra,
    capture_output=True,
    text=True,
    env=dict(os.environ, SOUNDPCM=out + "/sound"),
)
print(r.stdout.strip(), r.stderr.strip())
print(
    "Polys, at most:",
    *(int.from_bytes(open(out + "/polymost.bin", "rb").read()[i : i + 4], "big") for i in (0, 4)),
    "bytes",
)
if r.returncode:
    sys.exit(
        "the ROM did not reach its end: look at its screen, ares-headless ROM --timed --frames 600 --shot a.ppm@599"
    )


# the pictures can all be right while the 68000 has got stuck: the FM chip must be heard in every ten seconds until the end's fade
quiet, at = [], 0
with open(out + "/sound.fm", "rb") as f:
    while len(b := f.read(48000 * 8 * 10)) == 48000 * 8 * 10:  # left and right, 32 bits each
        a = array.array("f", b)[::32]
        if max(a) - min(a) < 0.01:
            quiet.append(at)
        at += 10
for n in ("fm", "psg", "pwm", "raw", "comm"):
    if os.path.exists(f"{out}/sound.{n}"):
        os.remove(f"{out}/sound.{n}")
quiet = [t for t in quiet if 40 <= t < at - 30]
print(f"music: {at} s, " + (f"NOT HEARD at {quiet} s" if quiet else "heard all the time"))


def words(name):
    b = open(f"{out}/{name}.bin", "rb").read()
    return [int.from_bytes(b[i : i + 4], "big", signed=True) for i in range(0, len(b), 4)]


log, b = [], open(out + "/shownlog.bin", "rb").read()[: words("nlog")[0]]
for v in b:  # one list for each scene, see `note`
    if v == 255:
        log.append([])
        at = -1
    elif v == 254:
        at += 253
    else:
        at += v
        log[-1].append(at)
if len(b) == LOG:
    sys.exit("the list of pictures is full: MOSTLOG in main.c")
log = log[: len(scenes)]
if len(log) < len(scenes):
    sys.exit("%d scenes shown, not %d" % (len(log), len(scenes)))
for i, name in enumerate(scenes):
    if words("fullin")[0] >> i & 1:
        print(name + ": more in sight than there is room for, some of it left out: see m32x.h")


def digest(b):
    return hashlib.sha1(b).digest()


def dump(name, times):  # the PC's pictures as the 32X has them, low byte first
    subprocess.run(
        [
            "build/demo",
            "--dump-smooth" + "-loop" * (os.environ.get("ENDING") == "loop"),
            f"scenes/{name}.txt",
            out + "/pc.raw",
        ]
        + times,
        cwd=root,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    lo = bytes(x >> 3 for x in range(256))
    size = W * H * 3
    with open(out + "/pc.raw", "rb") as f:
        while q := f.read(size):
            v = bytearray(W * H * 2)
            R, G, B = (q[k::3].translate(lo) for k in range(3))
            v[0::2] = bytes(a | (g & 7) << 5 for a, g in zip(R, G))
            v[1::2] = bytes(g >> 3 | c << 2 for g, c in zip(G, B))
            yield bytes(v)


want, gaps = [], {}  # gaps: before this picture the ROM shows black ones, as the tape does (RomScene.gap)
ended = 1e9
for name, l in zip(scenes, log):
    times = open(f"{out}/{name}.times").read().split()
    use = [times[i] for i in l]
    if float(times[0]) > ended + 0.1:
        gaps[len(want)] = 1
    ended = float(times[-1])
    want += [(name, t, digest(v)) for t, v in zip(use, dump(name, use))]
got, edge, size = [], False, W * 224 * 2
with open(shots, "rb") as f:
    while g := f.read(size):
        got.append(digest(g[12 * W * 2 : 212 * W * 2]))
        edge |= any(g[: 12 * W * 2]) or any(g[212 * W * 2 :])


def same(
    skip,
):  # for each picture: the one caught and whether it is equal. The emulator looks once a frame, so two swaps between two looks are missed: both pictures then count as not caught
    j, r, miss = skip, [], 0
    for i, w in enumerate(want):
        if i in gaps:
            j += max(
                range(4),
                key=lambda e: sum(
                    got[j + e + k] == want[i + k][2] for k in range(min(20, len(want) - i, len(got) - j - e))
                ),
            )
        if miss:
            miss -= 1
            r.append((None, False))
            continue
        g = got[j] if j < len(got) else None
        if g is not None and g != w[2] and i + 2 < len(want) and g == want[i + 2][2]:
            miss = 1
            r.append((None, False))
            continue
        r.append((j if g else None, g == w[2]))
        j += 1
    return r


pairs = max(
    (same(k) for k in range(len(scenes) + 12)), key=lambda r: (sum(k for _, k in r), sum(g is None for g, _ in r))
)
i = 0
spent = words("spent")
spare = words("spare")
longest = words("longest")
cart = words("oncart")
bad = 0
missing = 0
for n, (name, l) in enumerate(zip(scenes, log)):
    p = pairs[i : i + len(l)]
    ok = sum(k for _, k in p)
    miss = sum(g is None for g, _ in p)
    i += len(l)
    missing += miss
    bad += len(p) - ok - miss
    s = [v * 128 // len(l) for v in spent[n * 4 : n * 4 + 4]]
    sec = (l[-1] - l[0]) / 59.94
    most = max(collections.Counter(y - x for x, y in zip(l, l[1:])).items(), default=(0, 0)) if any(s) else 0
    print(
        f"{name}: {len(l)} pictures, {ok} equal bit for bit, {miss} not caught; "
        + (
            f"{(len(l) - 1) / sec:.2f} a second, at most {most[0]} of the television's for one; clocks a picture, main SH-2: "
            + (f"turn and sort {s[0]}, cut and project {s[1]}, " if s[0] else "")
            + f"flip and sky {s[2]}, draw {s[3]}, all {sum(s)}, the longest {longest[n] * 128}; "
            if any(s)
            else ""
        )
        + f"{spare[n]} bytes of SDRAM free"
        + (", faces or corners on the cartridge" if cart[n] else "")
    )
print(
    f"{len(want)} pictures, {bad} differ, {missing} not caught by the emulator (two swaps within one of its frames show as none, and the last one has no time to be shown); black borders {'wrong' if edge else 'right'}. Speeds are this emulator's, not measured on a 32X"
)
worst = [(j, w) for (j, k), w in zip(pairs, want) if j is not None and not k][:12]
with open(shots, "rb") as f:
    for j, (name, t, _) in worst:
        f.seek(j * size)
        g = f.read(size)[12 * W * 2 : 212 * W * 2]
        w = next(dump(name, [t]))
        d = [k // 2 for k in range(0, len(g), 2) if g[k : k + 2] != w[k : k + 2]]
        print(
            f"  {name} {t} s: {len(d)} points differ, rows {d[0] // W} to {d[-1] // W}, the first at {d[0] % W}, {d[0] // W}"
        )
os.remove(out + "/pc.raw")
os.remove(shots)
sys.exit(bad > 0 or missing > 1 + len(want) // 10 or bool(quiet) or words("fullin")[0] != 0)
