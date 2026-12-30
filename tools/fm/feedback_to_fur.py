#!/usr/bin/env python3
"""Adds the feedback howl of the break (tape 57.1 to 67.3 s) to a Furnace song as one new order at its end; every other block stays byte for byte, except the number of effect columns.
usage: feedback_to_fur.py IN.fur OUT.fur PATCH.tfi [SQUARE [DIV [LOUD]]]
FM 1: the howl; FM 2 and 3: the other tones that ring with it; FM 4: FM 1 two rows later, 6.5 dB down (the tape's echo); FM 5: the second echo, 13 dB down, and one more ringing tone (rows 22 to 25, hex).
PSG 1, 2, 3: squares under FM 1, 2 and 4. FM 6 is only let go, the drums are silent.
SQUARE: how far down the squares are, in evolve.cpp's dB (heard: 5 dB lower still, as this patch has two loud operators); DIV: what the patch multiplies its note by (evolve.cpp's DIV); LOUD: dB for everything (-4, as if left out: as far above the intro stack of order 05 as on the tape)
VOICES holds what was read from the tape: seconds and Hz of each bend, and dB per row. Every row gets the slide (01xx, 02xx) and the fine pitch (E5xx) that come nearest to that."""

import sys, struct, zlib, math
from add_to_fur import instrument, pattern, OFF
from stack_to_fur import named

START, TICK, UP, DOWN, FINE, CUT, LATE = 56.05, 1 / 34, 1, 2, 0xE5, 0xEC, 0xED  # the order's first row on the tape
PLAIN, SLOW, VIB, PSG = range(4)  # the new instruments
# (row, tick), (row, tick) of the end, instrument, bend [(second, Hz), ...], dB per row
A1 = (
    (6, 0),
    (12, 2),
    PLAIN,
    [(57.1, 392.5), (57.6, 393.5), (57.8, 395), (58.4, 395)],
    [-22, -22, -21.5, -20, -23, -25, -27],
)
B = (
    (12, 3),
    (21, 5),
    PLAIN,
    [(58.2, 911), (58.35, 914), (58.55, 918), (59.0, 920), (60, 920)],
    [-25, -21.5, -22, -21, -21.5, -20.5, -17.5, -16, -18.5, -20],
)
C = (
    (22, 0),
    (32, 2),
    PLAIN,
    [
        (59.93, 981),
        (60.3, 984),
        (60.42, 984),
        (60.55, 1008),
        (60.7, 1015),
        (60.85, 1003),
        (61.0, 988),
        (61.3, 977),
        (61.41, 976),
        (61.45, 955),
        (61.5, 915),
        (61.55, 893),
        (61.6, 873),
        (61.7, 853),
        (61.8, 850),
    ],
    [-20.5, -21.5, -21.5, -22, -22.5, -22.5, -22, -21.5, -19.5, -20.5, -23],
)
D = ((33, 0), (35, 5), PLAIN, [(61.87, 552), (61.95, 562), (62.4, 564)], [-17, -23, -28])
E = (
    (36, 0),
    (55, 0),
    SLOW,
    [
        (62.4, 1780),
        (62.55, 1798),
        (62.75, 1797),
        (62.85, 1814),
        (63.0, 1827),
        (63.25, 1829),
        (63.4, 1838),
        (63.47, 1860),
        (63.55, 1885),
        (63.62, 1906),
        (63.7, 1912),
        (63.76, 1932),
        (63.84, 1960),
        (64, 1964),
        (64.8, 1966),
        (65.5, 1966),
        (65.6, 1900),
        (65.72, 1785),
        (65.8, 1770),
    ],
    [-22, -15, -13.2, -14.5, -14.5, -15, -13, -11.3, -11, -12.5, -14.5, -16.5, -16, -16, -17, -17, -17, -18, -21],
)
G3 = ((56, 0), (59, 5), PLAIN, [(65.9, 521), (66.4, 522.5), (66.7, 524)], [-27, -25, -27, -30])
H1 = ((60, 0), (63, 5), VIB, [(66.6, 1962), (67.4, 1962)], [-21.5, -21, -21, -22])
A2 = (
    (6, 0),
    (17, 5),
    PLAIN,
    [(57, 718.5), (57.6, 720), (58.0, 721), (58.2, 724), (59, 726)],
    [-31, -34, -33, -27, -26, -25, -25, -23.5, -26.5, -29, -29, -31],
)
D2 = ((34, 0), (40, 5), PLAIN, [(62, 680), (63.3, 680)], [-27, -27, -30, -31, -31, -32, -36])
G = ((53, 3), (58, 5), PLAIN, [(65.5, 1420), (66.4, 1420)], [-27, -27, -24.5, -28, -31, -32])
H2 = ((60, 0), (63, 5), VIB, [(66.6, 2087), (67.4, 2085)], [-24, -23, -27, -28])
A3 = ((11, 0), (17, 5), PLAIN, [(57.9, 654.5), (58.6, 656), (59.1, 657.4)], [-19.5, -21, -25, -25.5, -24, -29, -33])
D4 = ((34, 5), (39, 5), PLAIN, [(62, 1416), (63.3, 1416)], [-28, -28, -24, -31, -32.5, -35])
G2 = ((54, 3), (59, 5), PLAIN, [(65.6, 763), (66.35, 762), (66.7, 748)], [-28, -20.5, -25, -29, -25, -31])
D3 = ((34, 4), (37, 5), PLAIN, [(62.1, 1152), (62.2, 1162), (63, 1160)], [-27, -27, -25, -32])
VOICES = {0: [A1, B, C, D, E, G3, H1], 1: [A2, D2, G, H2], 2: [A3, D4, G2]}


def echo(notes, rows, db, skip=()):
    return [
        (
            (a + rows, i),
            (min(z + rows, 63), 5 if z + rows > 63 else j),
            ins,
            [(t + rows * 6 * TICK, f) for t, f in bend],
            [v - db for v in lev],
        )
        for (a, i), (z, j), ins, bend, lev in notes
        if a + rows < 64 and a not in skip
    ]


def macro(code, values, delay=0, loop=255):
    return bytes([code, len(values), loop, 255, 0, 0x40, delay, 1]) + struct.pack("%db" % len(values), *values)


def with_macro(block, m):
    body = block[8:-2] + b"MA" + struct.pack("<HH", len(m) + 3, 8) + m + b"\xff" + b"EN"
    return b"INS2" + struct.pack("<I", len(body)) + body


def wave(k, depth):
    return round(depth * math.sin(2 * math.pi * 7 * k / 20))  # 7 swings in 20 ticks: 11.9 Hz


def cents(f):
    return 1200 * math.log2(f / 440) + 6900


def at(bend, t):
    if t <= bend[0][0]:
        return cents(bend[0][1])
    for (a, f), (b, g) in zip(bend, bend[1:]):
        if t <= b:
            return cents(f) + (cents(g) - cents(f)) * (t - a) / (b - a)
    return cents(bend[-1][1])


STEP, FINEST = 400 / 128, 100 / 128  # cents a tick of 01xx's unit, and of E5xx's


def channel(notes, base, ins, div, volume):  # rows for Furnace; base: added to the note's name
    rows = {0: (OFF, None, None, [])}
    fine = 0
    sliding = 0
    notes = sorted(notes, key=lambda n: n[0])
    for k, ((a, i), (z, j), kind, bend, lev) in enumerate(notes):
        want = lambda x: at(bend, START + (x + 0.5) * TICK) - 1200 * math.log2(div)
        name = round(want(a * 6 + i) / 100)
        slid = 0
        last = None
        for r in range(a, z + 1):
            t0 = r * 6 + (i if r == a else 0)
            t1 = r * 6 + 6 if r < z else z * 6 + j
            fx = []
            n = t1 - t0
            if n <= 0:
                rows[r] = (OFF, None, None, [(UP, 0)] if sliding else [])
                sliding = 0
                break
            goal = [want(x) for x in range(t0, t1)]
            best = None
            for s in range(-40, 41):
                own = [name * 100 + slid + s * STEP * (x + 1) for x in range(n)]
                e = max(-99, min(99, round(sum(g - o for g, o in zip(goal, own)) / n / FINEST)))
                err = (
                    sum((g - o - e * FINEST) ** 2 for g, o in zip(goal, own)) + 9 * n * (s != 0) + 1.5 * n * (e != fine)
                )
                if best is None or err < best[0]:
                    best = (err, s, e)
                if s == 0 and fine != e:
                    err = sum((g - o - fine * FINEST) ** 2 for g, o in zip(goal, own))
                    best = min(best, (err, 0, fine))
            _, s, e = best
            slid += s * STEP * n
            if s != sliding:
                fx.append((UP if s >= 0 else DOWN, abs(s)))
                sliding = s
            if e != fine:
                fx.append((FINE, 128 + e))
                fine = e
            if r == a and i:
                fx.insert(0, (LATE, i))
            v = volume(lev[min(r - a, len(lev) - 1)])
            new = v != last
            last = v
            if r == z and j and not any(m[0][0] == z for m in notes[k + 1 : k + 2]):
                fx.append((CUT, j))
            rows[r] = (
                name + 48 + base if r == a else None,
                ins + (kind if ins is not None and kind < PSG else 0) if r == a else None,
                v if new else None,
                fx,
            )
            if rows[r] == (None, None, None, []):
                del rows[r]
    n, i, v, fx = rows.get(63, (None, None, None, []))
    fx = [e for e in fx if e[0] != FINE] + ([(FINE, 128)] if fine else []) + ([(UP, 0)] if sliding else [])
    rows[63] = (n, i, v, fx)  # nothing bent goes on into the next order
    return {r: c for r, c in rows.items() if c != (None, None, None, [])}


def main(src, dst, tfi, square=10, div=1, loud=-4):
    raw = open(src, "rb").read()
    d = raw if raw[:4] == b"-Fur" else zlib.decompress(raw)
    I = lambda o: struct.unpack_from("<I", d, o)[0]
    H = lambda o: struct.unpack_from("<H", d, o)[0]
    assert d[:16] == b"-Furnace module-" and 200 <= H(16) <= 232
    ip = I(20)
    end = ip + 8 + I(ip + 4)
    o = ip + 8
    assert d[ip : ip + 4] == b"INFO"
    olen, ni, nw, ns, npat = H(o + 10), H(o + 14), H(o + 16), H(o + 18), I(o + 20)
    flags = o + 120
    p = flags + 128
    assert H(o + 8) == 64 and olen < 256
    for _ in range(2):
        p = d.index(b"\0", p) + 1
    ptrs = p + 24
    pats = ptrs + 4 * (ni + nw + ns)
    orders = pats + 4 * npat
    channels = sum({0x83: 6, 0x03: 4, 0x02: 10, 0xC0: 1}[c] for c in d[o + 24 : o + 56] if c)
    cols = orders + channels * olen
    fresh = max(max(d[orders:cols]), max(H(I(pats + 4 * k) + 10) for k in range(npat))) + 1
    assert fresh < 256
    fm = instrument(tfi, "feedback: FM")
    late = lambda name, delay: with_macro(
        instrument(tfi, name),
        macro(4, [wave(k, 14 + 31 * min(1, k / 34)) for k in range(40)] + [wave(k, 45) for k in range(20)], delay, 40)
        if delay
        else macro(4, [wave(k, 45) for k in range(20)], 0, 0),
    )
    blocks = [
        fm,
        late("feedback: FM, late vibrato", 49),
        late("feedback: FM, vibrato", 0),
        with_macro(named("feedback: PSG", 0), macro(0, [8, 11, 13, 14, 15])),
    ]
    main_, second, third = VOICES[0], VOICES[1], VOICES[2]
    first, again = echo(main_, 2, 6.5), echo(main_, 4, 13, (30, 33))
    TOP = -11
    again = (
        [n for n in again if not (n[0][0] < 38 and n[1][0] >= 34)]
        + [((26, 0), (33, 5)) + echo([C], 4, 13)[0][2:]]
        + [D3]
    )
    loudness = lambda db: max(1, min(127, 127 + round((db - TOP + loud) / 0.75)))
    quiet = lambda db: max(0, min(15, 15 + round((db - TOP + loud - square) / 2)))
    voices = {
        0: channel(main_, 0, ni, div, loudness),
        1: channel(second, 0, ni, div, loudness),
        2: channel(third, 0, ni, div, loudness),
        3: channel(first, 0, ni, div, loudness),
        4: channel(again, 0, ni, div, loudness),
        5: {0: (OFF, None, None, [])},
    }
    for c, notes in ((6, main_), (7, second), (8, first)):
        voices[c] = channel(
            [n[:2] + (PSG,) + n[3:] for n in notes], -24, ni + PSG, 1, quiet
        )  # Furnace's PSG sounds two octaves above the note's name
    blocks += [pattern(c, fresh, rows, "feedback") for c, rows in sorted(voices.items())]
    grow = 4 * len(blocks) + channels
    mv = lambda v: v + (grow if v >= end else 0)
    head = bytearray(d)
    for a in (
        [flags + 4 * k for k in range(32)]
        + [ptrs + 4 * k for k in range(ni + nw + ns + npat)]
        + [end - 4 * k for k in (1, 2, 3)]
    ):
        if I(a):
            struct.pack_into("<I", head, a, mv(I(a)))
    for c, rows in voices.items():
        head[cols + c] = max([head[cols + c]] + [len(v[3]) for v in rows.values()])
    struct.pack_into("<I", head, ip + 4, I(ip + 4) + grow)
    struct.pack_into("<H", head, o + 10, olen + 1)
    struct.pack_into("<H", head, o + 14, ni + 4)
    struct.pack_into("<I", head, o + 20, npat + len(blocks) - 4)
    P = []
    a = len(d) + grow
    for b in blocks:
        P.append(struct.pack("<I", a))
        a += len(b)
    od = b"".join(bytes(head[orders + c * olen : orders + (c + 1) * olen]) + bytes([fresh]) for c in range(channels))
    out = (
        head[: ptrs + 4 * ni]
        + b"".join(P[:4])
        + head[ptrs + 4 * ni : orders]
        + b"".join(P[4:])
        + od
        + head[cols:]
        + b"".join(blocks)
    )
    assert len(out) == a
    open(dst, "wb").write(zlib.compress(bytes(out), 9))
    print(
        "order %02X (pattern %02X): instruments %02X to %02X, effect columns %s"
        % (olen, fresh, ni, ni + 3, list(head[cols : cols + 9]))
    )
    return voices


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], a[3], *map(float, a[4:]))
