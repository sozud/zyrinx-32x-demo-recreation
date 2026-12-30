"""Puts new instruments, samples, patterns and orders into a Furnace song (format 200 to 232, one subsong). Orders may go anywhere in the list. Every block that was there stays byte for byte; only the song info grows."""

import struct, zlib


def block(tag, body):
    return tag + struct.pack("<I", len(body)) + body


def feature(code, body):
    return code + struct.pack("<H", len(body)) + body


def psg_instrument(name, macros):
    return block(
        b"INS2",
        struct.pack("<HH", 232, 0)
        + feature(b"NA", name.encode() + b"\0")
        + feature(b"MA", struct.pack("<H", 8) + b"".join(macros) + b"\xff")
        + b"EN",
    )  # 0: the SN76489's kind


def macro(code, values, loop=255):
    return bytes([code, len(values), loop, 255, 0, 0x40, 0, 1]) + struct.pack(
        "%db" % len(values), *values
    )  # code 0: volume, 1: arpeggio, 2: noise mode


def pcm_instrument(name, sample):
    return block(
        b"INS2",
        struct.pack("<HH", 232, 4)
        + feature(b"NA", name.encode() + b"\0")
        + feature(b"SM", struct.pack("<HBB", sample, 2, 31))
        + b"EN",
    )


def pcm_sample(name, data, rate, depth=8):
    return block(
        b"SMP2",
        name.encode()
        + b"\0"
        + struct.pack("<III", len(data) * 8 // depth, rate, rate)
        + bytes([depth, 0, 0, 0])
        + struct.pack("<ii", -1, -1)
        + b"\xff" * 16
        + data,
    )


class Song:
    def __init__(s, path):
        raw = open(path, "rb").read()
        d = s.d = raw if raw[:4] == b"-Fur" else zlib.decompress(raw)
        I, H = s.I, s.H
        assert d[:16] == b"-Furnace module-" and 200 <= H(16) <= 232
        s.ip = I(20)
        assert d[s.ip : s.ip + 4] == b"INFO"
        s.end = s.ip + 8 + I(s.ip + 4)
        o = s.o = s.ip + 8
        s.plen, s.olen, s.ni, s.nw, s.ns, s.npat = H(o + 8), H(o + 10), H(o + 14), H(o + 16), H(o + 18), I(o + 20)
        s.flags = o + 120
        p = s.flags + 128
        for _ in range(2):
            p = d.index(b"\0", p) + 1
        s.ptrs = p + 24
        s.pats = s.ptrs + 4 * (s.ni + s.nw + s.ns)
        s.orders = s.pats + 4 * s.npat
        s.channels = sum({0x83: 6, 0x03: 4, 0x02: 10, 0xC0: 1}[c] for c in d[o + 24 : o + 56] if c)
        s.cols = s.orders + s.channels * s.olen
        s.where = {(d[q + 9], H(q + 10)): q for q in (I(s.pats + 4 * k) for k in range(s.npat)) if d[q + 8] == 0}
        s.table = [[d[s.orders + c * s.olen + k] for c in range(s.channels)] for k in range(s.olen)]
        used = {k for r in s.table for k in r} | {k for _, k in s.where}
        s.fresh = (
            max(k for k in used if k < 224) + 1
        )  # Furnace stops at pattern FF; a lone high number, such as an FF for an empty channel, doesn't count

    def I(s, o):
        return struct.unpack_from("<I", s.d, o)[0]

    def H(s, o):
        return struct.unpack_from("<H", s.d, o)[0]

    def pointers(s, a, n):
        return [s.I(a + 4 * k) for k in range(n)]

    def write(
        s, path, instruments, samples, patterns, table, effects={}
    ):  # table: the whole new order list; effects: {channel: columns it needs}
        d, end = s.d, s.end
        assert all(len(r) == s.channels for r in table) and len(table) < 256
        blocks = instruments + samples + patterns
        grow = 4 * len(blocks) + s.channels * (len(table) - s.olen)
        head = bytearray(d)
        mv = lambda v: v + (grow if v >= end else 0)
        for a in (
            [s.flags + 4 * k for k in range(32)]
            + [s.ptrs + 4 * k for k in range(s.ni + s.nw + s.ns + s.npat)]
            + [end - 4 * k for k in (1, 2, 3)]
        ):
            if s.I(a):
                struct.pack_into("<I", head, a, mv(s.I(a)))
        for k in (1, 2, 3):
            assert d[s.I(end - 4 * k) :][:4] == b"ADIR"
        for c, n in effects.items():
            head[s.cols + c] = max(head[s.cols + c], n)
        struct.pack_into("<I", head, s.ip + 4, s.I(s.ip + 4) + grow)
        o = s.o
        struct.pack_into("<H", head, o + 10, len(table))
        struct.pack_into("<H", head, o + 14, s.ni + len(instruments))
        struct.pack_into("<H", head, o + 18, s.ns + len(samples))
        struct.pack_into("<I", head, o + 20, s.npat + len(patterns))
        P = []
        a = len(d) + grow
        for b in blocks:
            P.append(struct.pack("<I", a))
            a += len(b)
        i, n = len(instruments), len(instruments) + len(samples)
        w = s.ptrs + 4 * s.ni
        od = bytes(r[c] for c in range(s.channels) for r in table)
        out = (
            head[:w]
            + b"".join(P[:i])
            + head[w : s.pats]
            + b"".join(P[i:n])
            + head[s.pats : s.orders]
            + b"".join(P[n:])
            + od
            + head[s.cols :]
            + b"".join(blocks)
        )
        assert len(out) == a
        open(path, "wb").write(zlib.compress(bytes(out), 9))
