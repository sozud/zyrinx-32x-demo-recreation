#!/usr/bin/env python3
"""Adds FM instruments (.tfi) and orders to a Furnace song (Genesis, format 157 to 232); everything that was there stays byte for byte, except the number of effect columns.
usage: add_to_fur.py IN.fur OUT.fur RIFF.tfi SOLO.tfi     the 8th-note riff on FM 1 to 4 (with the song's own FM 5 of the order before), and the solo loop of 138 to 146 s on FM 1 to 6
       (intro_to_fur.py uses `add` for the intro)"""

import sys, struct, zlib


def instrument(path, name):
    t = open(path, "rb").read()
    assert len(t) == 42
    alg, fb = t[:2]
    ops = [list(t[2 + i * 10 : 12 + i * 10]) for i in range(4)]
    fm = bytes([0xF4, alg << 4 | fb, 0, 0x20, 0])  # version 224 and later have a fifth byte
    for mul, dt, tl, rs, a, dr, sr, rr, sl, ssg in ops:
        fm += bytes(
            [dt << 4 | mul, tl, rs << 6 | a, dr, 2 << 5 | sr, sl << 4 | rr, ssg, 0]
        )  # 2 << 5: the volume column works on the carriers (Furnace's default)
    na = name.encode() + b"\0"
    body = (
        struct.pack("<HH", 232, 1)
        + b"NA"
        + struct.pack("<H", len(na))
        + na
        + b"FM"
        + struct.pack("<H", len(fm))
        + fm
        + b"EN"
    )
    return b"INS2" + struct.pack("<I", len(body)) + body


OFF = 180


def pattern(
    ch, index, rows, name
):  # rows: {row: (note or None, instrument or None, volume or None, [(effect, value), ...])}, notes in Furnace's numbers (C-4 = 108)
    b = b""
    at = 0
    for r in sorted(rows):
        while r - at >= 2:
            k = min(r - at, 129)
            b += bytes([0x80 | k - 2])
            at += k
        if r - at:
            b += b"\0"
            at += 1
        note, ins, vol, fx = rows[r]
        m = (note is not None) | (ins is not None) << 1 | (vol is not None) << 2
        assert len(fx) <= 4 and (m or fx)
        if len(fx) == 1:
            m |= 0x18
        if len(fx) > 1:
            m |= 0x20
        b += (
            bytes([m])
            + (bytes([(1 << 2 * len(fx)) - 1]) if len(fx) > 1 else b"")
            + bytes(v for v in (note, ins, vol) if v is not None)
            + bytes(v for e in fx for v in e)
        )
        at += 1
    body = bytes([0, ch]) + struct.pack("<H", index) + name.encode() + b"\0" + b + b"\xff"
    return b"PATN" + struct.pack("<I", len(body)) + body


def add(
    src, dst, tfis, orders_
):  # tfis: [(file, name)]; orders_: [(name, {channel: rows}, {channel: "last" to keep the song's pattern of its last order})], instrument numbers in the rows count from 0 for the first new one
    raw = open(src, "rb").read()
    d = raw if raw[:4] == b"-Fur" else zlib.decompress(raw)
    I = lambda o: struct.unpack_from("<I", d, o)[0]
    H = lambda o: struct.unpack_from("<H", d, o)[0]
    assert d[:16] == b"-Furnace module-" and 157 <= H(16) <= 232, "not a song I know"
    ip = I(20)
    assert d[ip : ip + 4] == b"INFO"
    end = ip + 8 + I(ip + 4)
    o = ip + 8
    olen = H(o + 10)
    ni, nw, ns = H(o + 14), H(o + 16), H(o + 18)
    np_ = I(o + 20)
    assert d[o + 24] in (0x83, 0x02)
    first = o + 24 + 32 * 3
    p = first + 128
    for _ in range(2):
        p = d.index(b"\0", p) + 1  # name, author
    ptrs = p + 24
    pats = ptrs + 4 * (ni + nw + ns)
    orders = pats + 4 * np_
    channels = 10
    after = orders + channels * olen
    fresh = 0
    for k in range(np_):
        q = I(pats + 4 * k)
        assert d[q : q + 4] == b"PATN"
        fresh = max(fresh, H(q + 10) + 1)
    fresh = max(fresh, max(d[orders:after]) + 1)
    assert fresh + len(orders_) <= 256 and olen + len(orders_) <= 256
    newins = [instrument(*t) for t in tfis]
    newpat = [
        pattern(c, fresh + k, {r: (n, None if i is None else i + ni, v, f) for r, (n, i, v, f) in rows.items()}, nm)
        for k, (nm, chans, _) in enumerate(orders_)
        for c, rows in sorted(chans.items())
    ]
    grow = 4 * (len(newins) + len(newpat)) + len(orders_) * channels
    at = len(d) + grow
    pi, pp = [], []
    for b in newins:
        pi.append(at)
        at += len(b)
    for b in newpat:
        pp.append(at)
        at += len(b)
    mv = lambda v: v + grow if v >= end else v
    pk = lambda a: b"".join(struct.pack("<I", v) for v in a)
    lst = lambda a, n: [mv(I(a + 4 * k)) for k in range(n)]
    tail = bytearray(d[after:end])
    q = after + channels * 3
    for c in range(channels):
        tail[c] = max(
            [tail[c]] + [len(e[3]) for _, chans, _ in orders_ for e in chans.get(c, {}).values()]
        )  # effect columns
    for _ in range(channels * 2 + 1):
        q = d.index(b"\0", q) + 1  # channel names, short names, comment
    q += 4 + 28 + 4
    for _ in range(2):
        q = d.index(b"\0", q) + 1
    nsub = d[q]
    q += 4
    for k in range(nsub):
        struct.pack_into("<I", tail, q - after + 4 * k, mv(I(q + 4 * k)))
    for k in range(1, 4):
        assert d[I(end - 4 * k) :][:4] == b"ADIR"
        struct.pack_into("<I", tail, len(tail) - 4 * k, mv(I(end - 4 * k)))
    od = b""
    for c in range(channels):
        own = d[orders + c * olen : orders + (c + 1) * olen]
        od += own + bytes(own[-1] if keep.get(c) == "last" else fresh + k for k, (_, _, keep) in enumerate(orders_))
    h = bytearray(d[ip:first])
    struct.pack_into("<I", h, 4, I(ip + 4) + grow)
    struct.pack_into("<H", h, 18, olen + len(orders_))
    struct.pack_into("<H", h, 22, ni + len(newins))
    struct.pack_into("<I", h, 28, np_ + len(newpat))
    info = (
        bytes(h)
        + pk(lst(first, 32))
        + d[first + 128 : ptrs]
        + pk(lst(ptrs, ni) + pi + lst(ptrs + 4 * ni, nw + ns))
        + pk(lst(pats, np_) + pp)
        + od
        + bytes(tail)
    )
    assert len(info) == end - ip + grow
    out = d[:ip] + info + d[end:] + b"".join(newins) + b"".join(newpat)
    assert len(out) == at
    open(dst, "wb").write(zlib.compress(out, 9))
    print("new orders %d to %d, instruments %d to %d" % (olen, olen + len(orders_) - 1, ni, ni + len(newins) - 1))


def voices(
    notes, n, length, ins
):  # notes in turn over n channels; each is let go a row later, unless its channel plays again
    ch = [dict() for _ in range(n)]
    v = 0
    last = []
    for r in range(length):
        for c in last:
            ch[c][r] = (OFF, None, None, [])
        last = []
        for m in notes[r % len(notes)]:
            ch[v][r] = (m + 48, ins, None, [])
            last.append(v)
            v = (v + 1) % n
    return dict(enumerate(ch))


if __name__ == "__main__":
    RIFF = [[60], [61], [72], [73], [72], [61], [60], [61]]
    SOLO = [
        [60, 67, 72],
        [72],
        [60],
        [60],
        [60],
        [60],
        [60, 72],
        [60],
        [72],
        [72],
        [72, 84],
        [72],
        [60, 72],
        [72],
        [60, 67, 72],
        [72],
    ]
    add(
        sys.argv[1],
        sys.argv[2],
        [(sys.argv[3], "riff (8th notes)"), (sys.argv[4], "solo")],
        [("riff", voices(RIFF, 4, 64, 0), {4: "last"}), ("solo", voices(SOLO, 6, 64, 1), {})],
    )
