#!/usr/bin/env python3
"""Makes src/titlefont.h from the Mac's Futura Medium, squeezed: of all fonts on the Mac its proportions suit the tape best. 24 lines, 4 bits of brightness for a point. Needs pillow.
usage: titlefont.py [HEIGHT WIDTH] (the size in points, down and across)"""

import os, sys
from PIL import Image, ImageDraw, ImageFont

(SIZE, ACROSS), TALL, BASE = map(float, sys.argv[1:3]) if len(sys.argv) > 2 else (23.0, 20.0), 24, 18
WIDE = ACROSS / SIZE
# measured on the tape's four cards by tools/titlespace.py: every letter moves the next one by whole points, and all twelve lines begin at whole points.
# SHIFT: how far right of Futura's place a letter's drawing lies in its cell. Futura's own distance for letters that aren't on the cards
TAPE = {
    " ": 4,
    "!": 7,
    "%": 16,
    ".": 6,
    "0": 12,
    "1": 7,
    "2": 11,
    "3": 10,
    "A": 14,
    "E": 9,
    "F": 8,
    "G": 16,
    "S": 10,
    "T": 9,
    "X": 11,
    "a": 12,
    "b": 10,
    "c": 9,
    "d": 10,
    "e": 10,
    "f": 6,
    "g": 11,
    "h": 10,
    "i": 4,
    "l": 5,
    "m": 13,
    "n": 8,
    "o": 10,
    "p": 10,
    "r": 6,
    "s": 8,
    "t": 6,
    "u": 9,
    "w": 15,
    "x": 10,
    "y": 11,
    "z": 10,
}
SHIFT = {
    "!": 0.5,
    "%": -0.5,
    ".": 0.5,
    "1": -1.25,
    "2": 0.88,
    "3": 0.38,
    "A": 0.75,
    "G": 0.25,
    "S": -0.5,
    "T": -0.5,
    "X": 0.38,
    "a": 0.75,
    "b": -0.25,
    "d": -0.25,
    "e": 0.75,
    "f": 1.25,
    "g": 0.5,
    "h": -0.25,
    "i": -0.25,
    "l": 0.75,
    "m": -0.75,
    "n": -0.25,
    "o": 0.25,
    "p": -0.12,
    "s": 0.75,
    "t": 1.0,
    "u": -0.12,
    "w": 0.75,
    "x": 0.25,
    "y": 1.38,
    "z": 1.0,
}
DX, DY = (float(v) for v in os.environ.get("TITLESHIFT", "0 -.25").split())  # for trials
path = "/System/Library/Fonts/Supplemental/Futura.ttc"
for i in range(8):
    f = ImageFont.truetype(path, 400, index=i)
    if f.getname()[1] == "Medium":
        break
else:
    sys.exit("no Futura Medium")
k = SIZE / 400
out = []
adv = []
for c in range(32, 127):
    im = Image.new("L", (1400, 900))
    ImageDraw.Draw(im).text((100, 600), chr(c), font=f, fill=255, anchor="ls")
    WIDE = ACROSS / SIZE * (0.86 if c == 37 else 1)  # the % would not fit into 18 points
    # one point of ours covers 1/(k*WIDE) x 1/k points of the large one
    sx = SHIFT.get(chr(c), 0) + DX
    s = im.resize(
        (18, TALL),
        Image.BOX,
        box=(
            100 - (1 + sx) / (k * WIDE),
            600 - (BASE + DY) / k,
            100 + (17 - sx) / (k * WIDE),
            600 + (TALL - BASE - DY) / k,
        ),
    )
    out.append([[min(15, round(s.getpixel((x, y)) / 17)) for x in range(18)] for y in range(TALL)])
    adv.append(round((TAPE.get(chr(c)) or f.getlength(chr(c)) * k * WIDE) * 16))
with open(os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/src/titlefont.h", "w") as h:
    h.write(
        f"/* made by tools/titlefont.py */\n#define TALL {TALL}\n#define BASE {BASE}\nstatic const unsigned short titlewide[95] = {{ {', '.join(map(str, adv))} }}; /* sixteenths */\n"
    )
    h.write(
        "static const unsigned char title[95][TALL][9] = {\n"
        + "".join(
            "{ "
            + ", ".join("{" + ",".join(str(r[x] << 4 | r[x + 1]) for x in range(0, 18, 2)) + "}" for r in g)
            + " },\n"
            for g in out
        )
        + "};\n"
    )
