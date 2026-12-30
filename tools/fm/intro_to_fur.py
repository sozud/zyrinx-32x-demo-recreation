#!/usr/bin/env python3
"""Adds the intro's lead (10.7 to 22 s of the tape, 64 steps) to a Furnace song as one order.   usage: intro_to_fur.py IN.fur OUT.fur PATCH.tfi [SLIDE [ECHO1 ECHO2]]
FM 1 plays the low C, FM 2 the lead; FM 3 and 4 the same two steps later, FM 5 and 6 four steps later: the original's echo is 0.360 s, a step here is 0.1765 s. Mute 3 to 6 to hear it dry.
SLIDE: speed of the bends for Furnace's 01xx and 02xx; ECHO1, ECHO2: how much quieter the echoes are, in dB"""

import sys
from add_to_fur import add, OFF

slide, e1, e2 = 26, 3, 14
# step: note, steps it lasts, dB below the loudest. All but the bends were read with the echo taken off the recording
LOW = {
    0: (60, 2, 0),
    2: (60, 1, 0),
    8: (60, 1, 0),
    12: (60, 1, 0),
    24: (60, 1, 0),
    27: (60, 1, 0),
    32: (60, 2, 0),
    40: (60, 1, 5),
    44: (60, 1, 5),
    48: (60, 2, 0),
    56: (60, 1, 0),
    59: (60, 1, 5),
}
LEAD = {
    4: (72, 1, 1),
    6: (82, 1, 13),
    7: (67, 1, 10),
    8: (70, 1, 2),
    9: (72, 1, 8),
    11: (67, 1, 10),
    12: (70, 1, 2),
    13: (67, 1, 1),
    14: (73, 2, 0),
    16: (73, 3, 1),
    20: (72, 1, 6),
    22: (82, 1, 16),
    23: (67, 1, 4),
    24: (70, 1, 5),
    25: (72, 1, 8),
    26: (67, 1, 4),
    27: (67, 1, 13),
    28: (72, 1, 3),
    30: (73, 2, 0),
    34: (72, 1, 1),
    36: (72, 1, 0),
    38: (82, 1, 12),
    39: (67, 1, 6),
    40: (70, 1, 1),
    41: (72, 1, 9),
    43: (67, 1, 2),
    44: (70, 1, 2),
    45: (67, 1, 7),
    46: (73, 2, 0),
    52: (72, 1, 7),
    54: (82, 1, 13),
    55: (67, 1, 4),
    56: (70, 1, 11),
    57: (72, 1, 5),
    58: (67, 1, 1),
    61: (73, 2, 0),
}
UP, DOWN, CUT = 1, 2, 0xEC


def channel(notes, delay, quieter):
    rows = {}

    def put(r, note=None, ins=None, vol=None, fx=()):
        if r < 64:
            o = rows.get(r, (None, None, None, []))
            rows[r] = (
                note if note is not None else o[0],
                ins if ins is not None else o[1],
                vol if vol is not None else o[2],
                o[3] + list(fx),
            )

    for s, (m, long, db) in notes.items():
        r = s + delay
        vol = max(0, 127 - round((db + quieter) / 0.75))
        fx = []
        if (s, m) == (2, 60):
            fx = [(UP, slide)]
        if (s, m) == (16, 73):
            fx = [(DOWN, slide)]
        end = 1 if s == 16 else 4 if long == 1 else 3  # ticks into its last step
        put(r, m + 48, 0, vol, fx + ([(CUT, end)] if long == 1 else []))
        if long > 1:
            put(r + long - 1, fx=[(CUT, end)])
        if fx:
            put(r + long, fx=[(fx[0][0], 0)])
    if 0 not in rows:
        rows[0] = (OFF, None, None, [])  # whatever rang before
    return rows


if __name__ == "__main__":
    if len(sys.argv) > 4:
        slide = int(sys.argv[4])
    if len(sys.argv) > 6:
        e1, e2 = float(sys.argv[5]), float(sys.argv[6])
    add(
        sys.argv[1],
        sys.argv[2],
        [(sys.argv[3], "intro lead")],
        [
            (
                "intro",
                {c + 2 * k: channel(v, 2 * k, q) for k, q in enumerate((0, e1, e2)) for c, v in enumerate((LOW, LEAD))},
                {},
            )
        ],
    )
