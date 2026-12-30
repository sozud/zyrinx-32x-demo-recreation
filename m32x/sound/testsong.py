# Makes test songs: a song's patterns filled with random notes, volumes, effects and macros on the ten FM and PSG channels; no drums.  python3 testsong.py SONG.fur OUT.fur SEED
import random, struct, sys, zlib, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import song

s = song.read(sys.argv[1])
R = random.Random(int(sys.argv[3]))
d = bytearray(zlib.decompress(open(sys.argv[1], "rb").read()))
cols = 3
d[s["columns at"] : s["columns at"] + 10] = bytes([cols] * 10)
wild = R.random() < 0.5


def macro(kind):
    n = R.randrange(1, 14)
    form = 3 if kind == 1 else 2 if kind == 4 else 0
    end = lambda: R.randrange(n) if R.random() < 0.5 else 255
    one = {
        0: lambda: R.randrange(R.choice([16, 128])),
        1: lambda: 1 << 30 | R.randrange(60, 170) if R.random() < 0.2 else R.randrange(-24, 25),
        2: lambda: R.randrange(4),
        4: lambda: R.randrange(-300, 300),
    }[kind]
    return struct.pack(
        "<8B",
        kind,
        n,
        end(),
        end(),
        kind == 4 and R.random() < 0.4,
        form << 6 | 8 * (R.random() < 0.5),
        R.randrange(9) * (R.random() < 0.4),
        R.randrange(1, 5),
    ) + b"".join(struct.pack("<" + "Bbhi"[form], one()) for _ in range(n))


for k, ins in enumerate(s["ins"]):  # new macros for most of the instruments that aren't samples
    if "sample" in ins or R.random() < 0.3:
        continue
    p = struct.unpack_from("<I", d, s["ins at"] + 4 * k)[0]
    b = d[p + 8 : p + 8 + struct.unpack_from("<I", d, p + 4)[0]]
    q = 4
    out = b[:4]
    while b[q : q + 2] not in (b"EN", b""):
        z = q + 4 + struct.unpack_from("<H", b, q + 2)[0]
        out += b[q:z] if b[q : q + 2] != b"MA" else b""
        q = z
    m = b"\x08\0" + b"".join(macro(kind) for kind in (0, 1, 2, 4) if R.random() < 0.5) + b"\xff"
    out += b"MA" + struct.pack("<H", len(m)) + m + b"EN"
    struct.pack_into("<I", d, s["ins at"] + 4 * k, len(d))
    d += b"INS2" + struct.pack("<I", len(out)) + out


def effect(ch):
    if ch < 6 and R.random() < 0.15:
        e = R.randrange(0x11, 0x17)
        return e, R.randrange(8) if e == 0x11 else R.randrange(1, 5) << 4 | R.randrange(
            16
        ) if e == 0x16 else R.randrange(128)
    e = R.choice([0xE5, 0xE5, 0xED, 0xED, 0, 0, 1, 2, 3, 3, 3, 4, 4, 10, 10, 1, 2, 0xEC, 0xEC] + [0x20] * (ch == 9))
    if R.random() < 0.004:
        e = R.choice([9, 15, 11, 13])
    v = 0 if R.random() < 0.25 else R.randrange(256)
    if e in (1, 2, 3) and v and not wild:
        v = R.randrange(1, 40)
    if e == 10 and v:
        v = R.randrange(1, 16) << 4 * R.randrange(2)
    if e == 0xED:
        v = R.randrange(15)
    if e == 0xEC:
        v = R.randrange(9)
    if e in (9, 15):
        v = R.randrange(1, 12)
    if e == 11:
        v = R.randrange(6)
    if e == 13:
        v = R.randrange(s["rows"])
    if e == 0x20:
        v = R.choice([0, 1, 16, 17])
    return e, v


for n, (ch, index) in enumerate(s["patterns"]):
    b = bytearray(struct.pack("<BBH", 0, ch, index) + b"\0")
    for row in range(s["rows"] if ch < 10 else 0):
        fx = [effect(ch) for _ in range(cols) if R.random() < 0.15]
        note = i = v = None
        if R.random() < 0.3:
            note = (
                R.choice([180, 181, 182])
                if R.random() < 0.2
                else R.randrange(60, 180)
                if wild
                else R.randrange(84, 144)
            )
        if R.random() < 0.1:
            i = R.choice([k for k, x in enumerate(s["ins"]) if ch != 5 or "sample" not in x])
        if R.random() < 0.2:
            v = R.randrange(128 if ch < 6 else 16)
        mask = sum(3 << 2 * k for k in range(len(fx)))
        m = (note is not None) | (i is not None) << 1 | (v is not None) << 2 | (32 if fx else 0) | (24 if fx else 0)
        b.append(m)
        if fx:
            b.append(mask)
        b += bytes(x for x in (note, i, v) if x is not None) + bytes(sum(fx, ()))
    b.append(255)
    at = len(d)
    d += b"PATN" + struct.pack("<I", len(b)) + b
    struct.pack_into("<I", d, s["at"] + 4 * n, at)
open(sys.argv[2], "wb").write(zlib.compress(bytes(d)))
