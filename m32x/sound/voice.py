"""Speech for the drums' mixer: 7350 Hz, 4 bits a sample (ADPCM with IMA's tables), a sixth of what 22050 Hz with 8 bits takes. ../port/drums.c unpacks it the same way, bit for bit.
Three blocks of 32 for the PWM come from 32 samples, 16 bytes. Between two samples lie two on the line from one to the next, so that they don't buzz."""

import math

RATE = 7350
STEPS = [
    7,
    8,
    9,
    10,
    11,
    12,
    13,
    14,
    16,
    17,
    19,
    21,
    23,
    25,
    28,
    31,
    34,
    37,
    41,
    45,
    50,
    55,
    60,
    66,
    73,
    80,
    88,
    97,
    107,
    118,
    130,
    143,
    157,
    173,
    190,
    209,
    230,
    253,
    279,
    307,
    337,
    371,
    408,
    449,
    494,
    544,
    598,
    658,
    724,
    796,
    876,
    963,
    1060,
    1166,
    1282,
    1411,
    1552,
    1707,
    1878,
    2066,
    2272,
    2499,
    2749,
    3024,
    3327,
    3660,
    4026,
    4428,
    4871,
    5358,
    5894,
    6484,
    7132,
    7845,
    8630,
    9493,
    10442,
    11487,
    12635,
    13899,
    15289,
    16818,
    18500,
    20350,
    22385,
    24623,
    27086,
    29794,
    32767,
]
MOVE = [-1, -1, -1, -1, 2, 4, 6, 8]


def third(x):  # 22050 Hz -> 7350: what lies above 3.5 kHz goes, then every third sample
    n = 24
    w = [
        (math.sin(math.pi * k * 0.315) / (math.pi * k) if k else 0.315) * (0.5 + 0.5 * math.cos(math.pi * k / (n + 1)))
        for k in range(-n, n + 1)
    ]
    total = sum(w)
    y = [0] * n + list(x) + [0] * n
    return [
        min(max(round(sum(a * b for a, b in zip(w, y[i : i + 2 * n + 1])) / total), -32512), 32512)
        for i in range(0, len(x), 3)
    ]


def go(value, at, n):  # one step: (new value, new place in STEPS)
    d = STEPS[at] * (2 * (n & 7) + 1) >> 3
    return value - d if n & 8 else value + d, min(max(at + MOVE[n & 7], 0), 88)


def pack(
    x, keep=12
):  # 16 bit samples -> (first place in STEPS, bytes). The best of `keep` ways at every sample; none may leave 16 bits, so the SH-2 needn't look
    x = list(x) + [0] * (-len(x) % 32)
    ways = [(0, 0, at, at, None) for at in range(0, 60, 4)]
    for want in x:
        new = {}
        for e, v, at, first, way in ways:
            q = min(int(abs(want - v) * 4 / STEPS[at]), 7)
            for m in {max(q - 1, 0), q, min(q + 1, 7)}:
                for s in (0, 8):
                    w, b = go(v, at, m | s)
                    if -32768 <= w <= 32767:
                        c = e + (w - want) ** 2
                        if (w, b) not in new or c < new[w, b][0]:
                            new[w, b] = (c, w, b, first, (m | s, way))
        ways = sorted(new.values(), key=lambda k: k[0])[:keep]
    e, _, _, first, way = ways[0]
    out = []
    while way:
        out.append(way[0])
        way = way[1]
    out.reverse()
    return first, bytes(a << 4 | b for a, b in zip(out[::2], out[1::2]))


def unpack(first, data):  # -> what the mixer gets: 8 bits unsigned at 22050 Hz
    v, at, a, out = 0, first, 128, bytearray()
    for byte in data:
        for n in (byte >> 4, byte & 15):
            v, at = go(v, at, n)
            b = (v >> 8) + 128
            d = (b - a) * 85 >> 8
            out += bytes((a, a + d, b - d))
            a = b
    return bytes(out)
