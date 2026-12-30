# Compares the player with Furnace's own export of the same song: the same writes in the same order for every tick, and the tempo.
#   python3 check.py SONG.vgm HZ PC-OUTPUT            the player on the PC (pc.c)
#   python3 check.py SONG.vgm HZ LOG STEPS            a log of the sound chips' registers from the emulator: "144-clock count, chip, register, value"
import gzip, sys


def vgm(path):
    b = open(path, "rb").read()
    b = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
    word = lambda o: int.from_bytes(b[o : o + 4], "little")
    at = 0x34 + word(0x34)
    t = 0
    out = []
    while b[at] != 0x66:
        c = b[at]
        if c in (0x52, 0x53):
            out.append((t, c - 0x52, b[at + 1], b[at + 2]))
            at += 3
        elif c == 0x50:
            out.append((t, 2, b[at + 1], 0))
            at += 2
        elif c == 0x61:
            t += b[at + 1] | b[at + 2] << 8
            at += 3
        elif c in (0x62, 0x63):
            t += 735 if c == 0x62 else 882
            at += 1
        elif 0x70 <= c < 0x80:
            t += c - 0x6F
            at += 1
        elif c == 0x67:
            at += 7 + word(at + 3)
        elif 0x90 <= c < 0x96:
            at += (5, 5, 6, 11, 2, 5)[c - 0x90]
        else:
            sys.exit("VGM command %02x" % c)
    return out, t


def bytick(writes, tick):
    out = {}
    for w in writes:
        out.setdefault(tick(w[0]), []).append(w[1:])
    return out


ref, total = vgm(sys.argv[1])
hz = float(sys.argv[2])
ref = bytick(ref, lambda t: round(t * hz / 44100))
ticks = round(total * hz / 44100)
log = [tuple(map(int, l.split())) for l in open(sys.argv[3])]
if len(sys.argv) > 4:
    steps = int(sys.argv[4])
    marks = [w[0] for w in log if w[1:3] == (0, 0x27) and w[3] & 16]  # timer A's flag put out: once per step
    ends = [w[0] for w in log if w[1:3] == (0, 0x20)]  # built with EXTRA=-DMARK: the end of each tick's work
    marks = marks[::steps]
    starts = iter(marks[1:] + [1 << 60])
    limit = next(starts)
    n = 0
    mine = {}
    for w in log:
        if w[0] < marks[0] and w[1] < 3 or w[1:3] in ((0, 0x20), (0, 0x24), (0, 0x25), (0, 0x26), (0, 0x27)):
            continue
        while w[0] >= limit:
            limit = next(starts)
            n += 1
        mine.setdefault(n, []).append(w[1:])
    ticks = min(ticks, len(marks) - 1)
    rate = 315e6 / 88 * 15 / 7 / 144 / ((marks[-1] - marks[0]) / (len(marks) - 1))
    print(
        "%d ticks in %.1f s: %.5f a second, %+.4f%% from %g"
        % (len(marks) - 1, (marks[-1] - marks[0]) / 53267.04, rate, (rate / hz - 1) * 100, hz)
    )
    if ends:
        busy = [(e - m) * 144 for m, e in zip(marks, ends)]
        worst = max(range(len(busy)), key=busy.__getitem__)
        print(
            "the 68000's cycles for a tick: %d on average, %d at most (tick %d, %d writes), of %d; %.1f%% of its time"
            % (
                sum(busy) / len(busy),
                busy[worst],
                worst,
                len(mine.get(worst, [])),
                7670454 / hz,
                sum(busy) / len(busy) * hz / 76704.54,
            )
        )
else:
    mine = bytick([w for w in log if w[1] != 3], int)  # 3: the drums, see drums.py
bad = writes = 0
for n in range(ticks):
    a, b = ref.get(n, []), mine.get(n, [])
    if n == 0:
        a = a[a.index((0, 0x22, 8)) + 1 :]
        [a.remove((2, v, 0)) for v in (0x9F, 0xBF, 0xDF, 0xFF, 0xE7)]  # what Furnace does before the song
    writes += len(a)
    if a != b:
        bad += 1
        if bad <= 5:
            i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            print(
                "tick %d, write %d of %d (ours: %d): Furnace %s, ours %s"
                % (n, i, len(a), len(b), a[i : i + 4], b[i : i + 4])
            )
print("%d ticks, %d writes: %s" % (ticks, writes, "all the same" if not bad else "%d ticks differ" % bad))
sys.exit(bad > 0)
