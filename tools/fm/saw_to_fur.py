#!/usr/bin/env python3
"""The intro's lead with a harder, saw-like patch: copies of the orders 01 and 02 at the song's end, in which every "intro stack: FM" note has the new instrument.
Nothing that was there changes. The tape's overtones were read again with the smear beside each one, which belongs to the synth: 0 -13 -16 -18 -20 -22 -23 -24 -24 -26 ... dB, a saw with a strong fundamental in several detuned voices.
usage: saw_to_fur.py IN.fur OUT.fur PATCH.tfi [QUIETER [DETUNE]]     QUIETER: steps of .75 dB for the operators that are heard; DETUNE: the lead again on FM 6, which is empty there, the two so many 1/128 semitones up and down"""

import sys, os, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from insert import Song
from add_to_fur import instrument, pattern
from set_instrument import HEARD


def rows_of(d, at):  # {row: (note, instrument, volume, [(effect, value), ...])}
    q = d.index(b"\0", at + 12) + 1
    r = 0
    out = {}
    while d[q] != 0xFF:
        m = d[q]
        q += 1
        if m & 0x80:
            r += (m & 0x7F) + 2
            continue
        if m == 0:
            r += 1
            continue
        e = 0
        if m & 0x20:
            e = d[q]
            q += 1
        if m & 0x40:
            e |= d[q] << 8
            q += 1
        if not m & 0x20:
            e |= m >> 3 & 3
        v = []
        for b in (1, 2, 4):
            v.append(d[q] if m & b else None)
            q += bool(m & b)
        fx = {}
        for b in range(16):
            if e >> b & 1:
                fx.setdefault(b // 2, [None, None])[b % 2] = d[q]
                q += 1
        out[r] = (*v, [tuple(fx[k]) for k in sorted(fx)])
        r += 1
    return out


def main(src, dst, tfi, quieter=0, detune=0):
    s = Song(src)
    d = s.d
    names = []
    for q in s.pointers(s.ptrs, s.ni):
        i = d.index(b"NA", q) + 4
        names.append(d[i : d.index(b"\0", i)].decode("latin1"))
    old = names.index("intro stack: FM")
    t = bytearray(open(tfi, "rb").read())
    new, fresh, table, cols = [], s.fresh, [list(r) for r in s.table], {}
    for k in HEARD[t[0]]:
        t[2 + 10 * k + 2] = max(0, min(127, t[2 + 10 * k + 2] + quieter))  # below 0: louder
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "x.tfi")
        open(f, "wb").write(t)
        ins = [instrument(f, "intro lead: saw, doubled" if detune else "intro lead: saw")]
    made = {}
    for o in (1, 2):
        line = list(s.table[o])
        assert s.where.get((5, line[5])) is None or not [
            1 for c in rows_of(d, s.where[5, line[5]]).values() if c[0] is not None and c[0] < 180
        ], "FM 6 is not empty in order %02X" % o
        for c, to, turn in [(0, 0, 0), (1, 1, -detune), (2, 2, 0), (3, 3, 0)] + [(1, 5, detune)] * bool(detune):
            key = c, s.table[o][c], to
            if key not in made:
                R = {
                    r: (n, s.ni if i == old else i, v, list(fx))
                    for r, (n, i, v, fx) in rows_of(d, s.where[c, s.table[o][c]]).items()
                }
                if turn:  # E5: fine tuning, 80 is none; put back on the last row, or it would stay
                    for r, v in ((0, 0x80 + turn), (63, 0x80)):
                        n, i, l, fx = R.get(r, (None, None, None, []))
                        R[r] = (n, i, l, fx + [(0xE5, v)])
                k = max([sum(1 for q in new if q[0] == to), 0])
                made[key] = fresh + k
                new.append((to, pattern(to, fresh + k, R, "intro saw")))
                cols[to] = max(cols.get(to, 1), max(len(c[3]) for c in R.values()))
            line[to] = made[key]
        table.append(line)
    s.write(dst, ins, [], [p for _, p in new], table, cols)
    print("orders %02X and %02X: 01 and 02 with instrument %02X" % (s.olen, s.olen + 1, s.ni))


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], a[3], *map(int, a[4:6]))
