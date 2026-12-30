#!/usr/bin/env python3
"""The intro's lead as a stack: a new FM patch on the six FM channels of one order (notes, volumes and effects stay), and quiet PSG squares on top for the overtones.
usage: stack_to_fur.py IN.fur OUT.fur PATCH.tfi [QUIETER [SQUARE [OCTAVE [SLIDE [UP]]]]]
PSG 1: a square at the lead's pitch, PSG 2: one an octave higher, PSG 3: the first echo's, at its pitch. Where the lead rests they play the low C. SQUARE, OCTAVE: their volumes (0 to 15, 2 dB each) for the loudest note.
The notes come from intro_to_fur.py, so order 05 must still hold them. QUIETER: steps of .75 dB for the FM operators that are heard
SLIDE: dB to take off the slide down (step 16) and its echoes; UP: dB to take off the PSG alone in the slide up (step 2) and its echo"""

import sys, os, struct, zlib, tempfile
from add_to_fur import instrument, pattern, OFF
from set_instrument import HEARD
import intro_to_fur as intro

ORDER = 5


def named(name, kind):
    na = name.encode() + b"\0"
    b = struct.pack("<HH", 232, kind) + b"NA" + struct.pack("<H", len(na)) + na + b"EN"
    return b"INS2" + struct.pack("<I", len(b)) + b


def cells(d, at):  # a pattern's rows: {row: [note, instrument, rest of the bytes, mask, e1, e2]}
    q = d.index(b"\0", at + 12) + 1
    r = 0
    out = []
    while d[q] != 0xFF:
        m = d[q]
        q += 1
        if m & 0x80 or m == 0:
            out.append((m, None))
            continue
        e = []
        for b in (0x20, 0x40):
            e.append(d[q] if m & b else None)
            q += bool(m & b)
        note = d[q] if m & 1 else None
        q += m & 1
        ins = d[q] if m & 2 else None
        q += m >> 1 & 1
        n = (m >> 2 & 1) + ((m >> 3 & 1) + (m >> 4 & 1) if not m & 0x20 else 0) + sum(bin(v or 0).count("1") for v in e)
        out.append((m, [e, note, ins, d[q : q + n]]))
        q += n
    return out


def bytes_of(rows):
    b = bytearray()
    for m, c in rows:
        if c is None:
            b.append(m)
            continue
        e, note, ins, rest = c
        b += bytes([m]) + bytes(v for v in e if v is not None) + bytes(v for v in (note, ins) if v is not None) + rest
    return bytes(b) + b"\xff"


def psg(notes, delay, loud, up, ins, slide, rise):
    rows = {}
    for r, (n, i, v, fx) in intro.channel(notes, delay, 0).items():
        if v is not None:
            v = max(
                0, loud - round(((127 - v) * 0.75 + (slide if r == 16 + delay else rise if r == 2 + delay else 0)) / 2)
            )  # the volume column of FM counts .75 dB, the PSG's 2 dB
        if n is not None and n != OFF:
            n += up - 24
            i = ins  # Furnace's PSG sounds two octaves above the note's name
        rows[r] = (n, i, v, fx)
    if max((r for r in rows if rows[r][0] is not None), default=0) > max(
        (r for r in rows if any(e[0] == intro.CUT for e in rows[r][3])), default=0
    ):  # still sounding at the end: nothing in the next order would stop it
        n, i, v, fx = rows.get(63, (None, None, None, []))
        rows[63] = (n, i, v, list(fx) + [(intro.CUT, 5)])
    return rows


def main(src, dst, tfi, quieter=0, square=7, octave=5, slide=0, rise=0):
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
    for _ in range(2):
        p = d.index(b"\0", p) + 1
    ptrs = p + 24
    pats = ptrs + 4 * (ni + nw + ns)
    orders = pats + 4 * npat
    where = {(d[q + 9], H(q + 10)): q for q in (I(pats + 4 * k) for k in range(npat)) if d[q + 8] == 0}
    idx = [d[orders + c * olen + ORDER] for c in range(9)]
    for c in range(9):
        assert [k for k in range(olen) if d[orders + c * olen + k] == idx[c]] == [ORDER], (
            "a pattern of this order is used elsewhere"
        )
    new, change = [], {}
    n = 0
    t = bytearray(open(tfi, "rb").read())
    for k in HEARD[t[0]]:
        t[2 + 10 * k + 2] = min(127, t[2 + 10 * k + 2] + quieter)
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "x.tfi")
        open(f, "wb").write(t)
        inss = [instrument(f, "intro stack: FM"), named("intro stack: PSG", 0)]
    want = {
        c + 2 * k: intro.channel(v, 2 * k, q)
        for k, q in enumerate((0, 3, 14))
        for c, v in enumerate((intro.LOW, intro.LEAD))
    }
    for c in range(6):
        at = where[c, idx[c]]
        rows = cells(d, at)
        r = 0
        seen = {}
        for m, cell in rows:
            if m & 0x80:
                r += (m & 127) + 2
                continue
            if cell:
                seen[r] = cell[1]
                if cell[1] is not None and cell[1] < 180:
                    assert cell[2] is not None
                    cell[2] = ni
                    n += 1
                if slide and c & 1 and r == 16 + c - 1 and cell[1] is not None:
                    assert m & 4
                    cell[3] = bytes([max(0, cell[3][0] - round(slide / 0.75))]) + cell[3][1:]
            r += 1
        assert {r: v for r, v in seen.items() if v is not None} == {
            r: v[0] for r, v in want[c].items() if v[0] is not None
        }, "the notes were changed"
        q = d.index(b"\0", at + 12) + 1
        change[at] = d[at + 8 : q] + bytes_of(rows)
    solo = {
        s: v
        for s, v in intro.LOW.items()
        if not any(s <= a < s + v[1] or a <= s < a + b[1] for a, b in intro.LEAD.items())
    }
    solo.update(intro.LEAD)
    for k, (delay, loud, up) in enumerate(((0, square, 0), (0, octave, 12), (2, square - 1.5, 0))):
        rows = {
            r: (a, i, None if v is None else int(round(v)), fx)
            for r, (a, i, v, fx) in psg(solo, delay, loud, up, ni + 1, slide, rise).items()
        }
        b = pattern(6 + k, idx[6 + k], rows, "intro stack")
        at = where.get((6 + k, idx[6 + k]))
        if at is None:
            new.append(b)
        else:
            assert not any(c for _, c in cells(d, at)), "the PSG plays something there already"
            change[at] = b[8:]
    # effect columns of the three PSG channels: two
    channels = sum({0x83: 6, 0x03: 4, 0x02: 10, 0xC0: 1}[c] for c in d[o + 24 : o + 56] if c)
    cols = orders + channels * olen
    head = bytearray(d)
    for k in range(3):
        head[cols + 6 + k] = max(2, head[cols + 6 + k])
    grow = 4 * (len(inss) + len(new))
    moves = sorted((at, len(b) - I(at + 4)) for at, b in change.items())
    mv = lambda v: v + (grow if v >= end else 0) + sum(g for at, g in moves if at < v)
    for a in (
        [flags + 4 * k for k in range(32)]
        + [ptrs + 4 * k for k in range(ni + nw + ns + npat)]
        + [end - 4 * k for k in (1, 2, 3)]
    ):
        if I(a):
            struct.pack_into("<I", head, a, mv(I(a)))
    struct.pack_into("<I", head, ip + 4, I(ip + 4) + grow)
    struct.pack_into("<H", head, o + 14, ni + len(inss))
    struct.pack_into("<I", head, o + 20, npat + len(new))
    body = bytearray()
    q = end
    for at, b in sorted(change.items()):
        assert at >= end
        body += d[q:at] + b"PATN" + struct.pack("<I", len(b)) + b
        q = at + 8 + I(at + 4)
    body += d[q:]
    a = end + grow + len(body)
    P = []
    for b in inss + new:
        P.append(struct.pack("<I", a))
        a += len(b)
    k = len(inss)
    out = (
        head[: ptrs + 4 * ni]
        + b"".join(P[:k])
        + head[ptrs + 4 * ni : orders]
        + b"".join(P[k:])
        + head[orders:end]
        + body
        + b"".join(inss + new)
    )
    assert len(out) == a
    open(dst, "wb").write(zlib.compress(bytes(out), 9))
    print("order %02X: instrument %02X on %d FM notes, instrument %02X on PSG 1 to 3" % (ORDER, ni, n, ni + 1))


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], a[3], *map(int, a[4:]))
