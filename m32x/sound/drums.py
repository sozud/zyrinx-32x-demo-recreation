# Checks the drums' mixer (../port/mix.s, drums.c): every sample that reached the PWM in the emulator against the same sum worked out here.
#   python3 drums.py DRUMS.bin RAW COMM     RAW: 16 bits a sample, how full the FIFO was in bits 12 to 14 and an overflow in bit 15; COMM: "samples so far, register, value, ..."
import sys, os, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import voice as speech

d = open(sys.argv[1], "rb").read()
raw = np.fromfile(sys.argv[2], "<u2")
notes = [tuple(map(int, l.split()[:3])) for l in open(sys.argv[3])]
notes = [n for n in notes if n[1] < 4]
B, CYCLE = 32, 1045
word = lambda o: int.from_bytes(d[o : o + 4], "big")
value = (raw & 0xFFF).astype(int)
level = raw >> 12 & 7


def sound(k, known={}):
    a, n = word(k * 8 - 4), word(k * 8)
    if n >> 31:
        if k not in known:
            known[k] = (
                np.frombuffer(speech.unpack(n >> 16 & 127, d[a : a + (n & 65535) * B // 6]), np.uint8)
                .reshape(-1, B)
                .astype(int)
            )
        return known[k]
    q = np.frombuffer(d, np.uint8, n * B, a).reshape(-1, 4)
    return q[:, [1, 3, 0, 2]].reshape(n, B).astype(int)  # stored as 2 0 3 1


first = next(i for i, v in enumerate(value) if v != value[0])
at = None


def mixed(v):
    all_ = sum(x[1] for x in v if x[2] < len(x[0]))
    s = sum((x[0][x[2]] * x[1] for x in v if x[2] < len(x[0])), np.zeros(B, int))
    return (s + 32768 + (CYCLE - 1024) * 32 - all_ * 128) >> 6


def check(start, end):  # the blocks from `start` on
    voice = [(np.zeros((0, B)), 0, 0)] * 4
    todo = [n for n in notes if n[2] and n[0] > 100]
    good = bad = heard = 0
    late = []
    for k in range(start, min(end, len(value)) - B, B):
        mixat = k - B
        got = value[k : k + B]
        new = list(voice)
        due = [n for n in todo if n[0] <= mixat + 2][-4:]
        ok = False
        options = sorted(
            ([n for b, n in enumerate(due) if m >> b & 1] for m in range(1 << len(due))), key=len, reverse=True
        )  # the SH-2 may look while the 68000 is writing them
        for opt in options:
            new = list(voice)
            for t, r, v in opt:
                s = v >> 8 & 31
                new[r] = (sound(s) if s else np.zeros((0, B)), (v & 255) * 2, 0)
            if (mixed(new) == got).all():
                ok = True
                break
        if not ok:  # a sound that begins with silence: whether it began a block later shows only now
            young = [i for i, x in enumerate(voice) if 0 < x[2] < 12]
            for m in range(1, 1 << len(young)):
                new = [(x[0], x[1], x[2] - (i in young and m >> young.index(i) & 1)) for i, x in enumerate(voice)]
                if (mixed(new) == got).all():
                    ok = True
                    opt = []
                    break
        good += ok
        bad += not ok
        heard += any(x[2] < len(x[0]) for x in new)
        if not ok and bad < 4 and end > 1e9:
            print("block at sample %d: %s, ours %s" % (k, got[:8], mixed(new)[:8]))
        for n in opt:
            todo.remove(n)
            late.append(k - n[0])
        voice = [(a, b, c + 1) for a, b, c in new]
    return good, bad, heard, late


# a sound may begin at the level of silence, so the first sample that moves needn't begin a block: the place that fits most of the first blocks
start = max(range(first - B + 1, first + 1), key=lambda s: check(s - B * 4 if s >= B * 5 else s, first + B * 40)[0]) % B
good, bad, heard, late = check(start, 1 << 40)
print(
    "%d blocks of %d samples right, %d wrong; %d of them with drums; %d notes, heard %.1f to %.1f ms after the 68000 wrote them; the FIFO was empty %d times, overflowed %d times; values %d to %d of %d"
    % (
        good,
        B,
        bad,
        heard,
        len(late),
        min(late, default=0) / 22.0415,
        max(late, default=0) / 22.0415,
        (level[100:] == 0).sum(),
        (raw[100:] >> 15).sum(),
        value[100:].min(),
        value[100:].max(),
        CYCLE,
    )
)
sys.exit(bad > 0)
