#!/usr/bin/env python3
"""Writes an FM instrument of a Furnace song as a .tfi.
usage: fur_to_tfi.py SONG.fur NUMBER(hex) OUT.tfi"""

import sys, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from insert import Song

s = Song(sys.argv[1])
d = s.d
at = s.pointers(s.ptrs, s.ni)[int(sys.argv[2], 16)]
end = at + 8 + s.I(at + 4)
q = at + 12
while q < end:
    code, size = d[q : q + 2], s.H(q + 2)
    body = d[q + 4 : q + 4 + size]
    if code == b"NA":
        print("instrument", sys.argv[2], body.split(b"\0")[0].decode("latin1"))
    if code == b"FM":
        out = bytes([body[1] >> 4 & 7, body[1] & 7])
        ops = body[5:] if s.H(16) >= 224 else body[4:]
        for k in range(4):
            dm, tl, ar, dr, sr, sl, ssg, _ = ops[k * 8 : k * 8 + 8]
            out += bytes(
                [dm & 15, dm >> 4 & 7, tl & 127, ar >> 6, ar & 31, dr & 31, sr & 31, sl & 15, sl >> 4, ssg & 15]
            )
        open(sys.argv[3], "wb").write(out)
        print(
            "algorithm, feedback",
            *out[:2],
            "| mul dt tl rs ar dr sr rr sl:",
            *(list(out[2 + k * 10 : 11 + k * 10]) for k in range(4)),
        )
    if code in (b"MA", b"O1", b"O2", b"O3", b"O4"):
        print("has macros:", code.decode())
    if code == b"EN":
        break
    q += 4 + size
