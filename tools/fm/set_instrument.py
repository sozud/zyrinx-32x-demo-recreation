#!/usr/bin/env python3
"""Adds one FM instrument (.tfi) to a Furnace song and puts it on every note of one channel in one order. Every other block stays byte for byte.
usage: set_instrument.py IN.fur OUT.fur PATCH.tfi "NAME" ORDER CHANNEL [QUIETER [VOLUME]]     ORDER as Furnace shows it (hex), CHANNEL counts from 1; QUIETER: steps of .75 dB for the operators that are heard; VOLUME (hex): put on the first note if it has none, else it takes the one before it on that channel"""

import sys, os, struct, zlib, tempfile
from add_to_fur import instrument

HEARD = [(3,), (3,), (3,), (3,), (2, 3), (1, 2, 3), (1, 2, 3), (0, 1, 2, 3)]  # in the file's order of operators


def main(src, dst, tfi, name, order, channel, quieter=0, volume=None):
    raw = open(src, "rb").read()
    d = raw if raw[:4] == b"-Fur" else zlib.decompress(raw)
    I = lambda o: struct.unpack_from("<I", d, o)[0]
    H = lambda o: struct.unpack_from("<H", d, o)[0]
    assert d[:16] == b"-Furnace module-" and 200 <= H(16) <= 232
    ip = I(20)
    assert d[ip : ip + 4] == b"INFO"
    end = ip + 8 + I(ip + 4)
    o = ip + 8
    olen, ni, nw, ns, npat = H(o + 10), H(o + 14), H(o + 16), H(o + 18), I(o + 20)
    flags = o + 120
    p = flags + 128
    assert order < olen
    for _ in range(2):
        p = d.index(b"\0", p) + 1
    ptrs = p + 24
    pats = ptrs + 4 * (ni + nw + ns)
    orders = pats + 4 * npat
    index = d[orders + (channel - 1) * olen + order]
    used = [k for k in range(olen) if d[orders + (channel - 1) * olen + k] == index]
    if used != [order]:
        print("that pattern is in orders %s: it changes in all of them" % " ".join("%02X" % k for k in used))
    at = [
        q
        for q in (I(pats + 4 * k) for k in range(npat))
        if d[q + 8] == 0 and d[q + 9] == channel - 1 and H(q + 10) == index
    ]
    assert len(at) == 1
    at = at[0]
    size = I(at + 4)
    q = d.index(b"\0", at + 12) + 1
    new = bytearray(d[at + 8 : q])
    n = 0
    while d[q] != 0xFF:  # a row: which cells there are, then the cells; see papers/format.md
        m = d[q]
        q += 1
        if m & 0x80 or m == 0:
            new.append(m)
            continue
        e1 = d[q] if m & 0x20 else 0
        q += bool(m & 0x20)
        e2 = d[q] if m & 0x40 else 0
        q += bool(m & 0x40)
        note = d[q] if m & 1 else None
        q += m & 1
        ins = d[q] if m & 2 else None
        q += m >> 1 & 1
        rest = (
            (m >> 2 & 1)
            + ((m >> 3 & 1) + (m >> 4 & 1) if not m & 0x20 else 0)
            + bin(e1).count("1")
            + bin(e2).count("1")
        )
        if note is not None and note < 180:
            ins = ni
            n += 1
            if n == 1 and volume is not None and not m & 4:
                new += (
                    bytes([m | 6])
                    + (bytes([e1]) if m & 0x20 else b"")
                    + (bytes([e2]) if m & 0x40 else b"")
                    + bytes([note, ins, volume])
                    + d[q : q + rest]
                )
                q += rest
                continue
        new += (
            bytes([m | (2 if ins is not None else 0)])
            + (bytes([e1]) if m & 0x20 else b"")
            + (bytes([e2]) if m & 0x40 else b"")
            + (bytes([note]) if note is not None else b"")
            + (bytes([ins]) if ins is not None else b"")
            + d[q : q + rest]
        )
        q += rest
    new += b"\xff"
    assert q + 1 == at + 8 + size and n
    t = bytearray(open(tfi, "rb").read())
    for k in HEARD[t[0]]:
        t[2 + 10 * k + 2] = min(127, t[2 + 10 * k + 2] + quieter)
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "x.tfi")
        open(f, "wb").write(t)
        block = instrument(f, name)
    more = len(new) - size
    mv = lambda v: v + (4 if v >= end else 0) + (more if v > at else 0)
    out = bytearray(d)
    for a in (
        [flags + 4 * k for k in range(32)]
        + [ptrs + 4 * k for k in range(ni + nw + ns + npat)]
        + [end - 4 * k for k in (1, 2, 3)]
    ):
        if I(a):
            struct.pack_into("<I", out, a, mv(I(a)))
    for k in (1, 2, 3):
        assert d[I(end - 4 * k) :][:4] == b"ADIR"
    struct.pack_into("<I", out, ip + 4, I(ip + 4) + 4)
    struct.pack_into("<H", out, o + 14, ni + 1)
    assert at >= end
    slot = ptrs + 4 * ni
    out = (
        out[:slot]
        + struct.pack("<I", len(d) + 4 + more)
        + out[slot:at]
        + b"PATN"
        + struct.pack("<I", len(new))
        + new
        + out[at + 8 + size :]
        + block
    )
    open(dst, "wb").write(zlib.compress(bytes(out), 9))
    print(
        'instrument %02X "%s" on %d notes of channel %d in order %02X (its pattern %02X)'
        % (ni, name, n, channel, order, index)
    )


if __name__ == "__main__":
    a = sys.argv
    main(
        a[1],
        a[2],
        a[3],
        a[4],
        int(a[5], 16),
        int(a[6]),
        int(a[7]) if len(a) > 7 else 0,
        int(a[8], 16) if len(a) > 8 else None,
    )
