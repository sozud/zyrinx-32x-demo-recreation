#!/usr/bin/env python3
"""The tape's bass note by itself: all its note starts in orders 06 and 07 lined up and averaged, so that what isn't the same every time (voices, wash, most of the drums) cancels.
Prints how alike two separate halves of the notes are, band by band: near 1 is bass, near 0 is what is left of the rest.
usage: bass_average.py TAPE.wav OUT.wav [PLUCK.txt]     PLUCK.txt: for bass.cpp, dB under the held 60 to 200 Hz in five bands (lines) at 0, 25, 50 and 75 ms (36 ms each)"""

import sys, wave
import numpy as np
from scipy.signal import butter, sosfiltfilt

ROW, T0 = 6 / 34, 56.05 + 64 * 6 / 34
ROWS = (2, 5, 8, 11, 14, 15)  # not 0: the kick is on it
w = wave.open(sys.argv[1])
r = w.getframerate()
x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()).mean(1) / 32768
PRE, LEN = int(0.03 * r), int(0.115 * r)
low = sosfiltfilt(butter(3, [80, 420], "band", fs=r, output="sos"), x)
starts = [(b, q, int((T0 + (b * 16 + q) * ROW) * r)) for b in range(8) for q in ROWS]
SPAN = int(0.012 * r)


def cut(y, i):
    return y[i - PRE : i + LEN]


shift = {s: 0 for s in starts}
template = np.mean([cut(low, s[2]) for s in starts if s[1] == 11], 0)
for _ in range(8):  # line up on the clear part of the bass, then average again
    score = {}
    for s in starts:
        best = max(
            range(-SPAN, SPAN + 1, 4),
            key=lambda d: np.dot(cut(low, s[2] + d)[PRE:], template[PRE:]) / np.linalg.norm(cut(low, s[2] + d)[PRE:]),
        )
        best = max(
            range(best - 4, best + 5),
            key=lambda d: np.dot(cut(low, s[2] + d)[PRE:], template[PRE:]) / np.linalg.norm(cut(low, s[2] + d)[PRE:]),
        )
        shift[s] = best
        v = cut(low, s[2] + best)[PRE:]
        score[s] = np.dot(v, template[PRE:]) / np.linalg.norm(v) / np.linalg.norm(template[PRE:])
    good = [s for s in starts if score[s] > 0.8]
    template = np.mean([cut(low, s[2] + shift[s]) for s in (good or starts)], 0)
print(
    len(good),
    "of",
    len(starts),
    "notes alike; by row",
    {q: "%.2f" % np.median([score[s] for s in starts if s[1] == q]) for q in ROWS},
)
print(
    "shifts, ms, by row",
    {q: "%.1f" % (np.median([shift[s] for s in good if s[1] == q] or [0]) / r * 1000) for q in ROWS},
)
# rows 5 and 11 against 8, 14, 15 and 2: other drums, so only the bass is alike
one, two = ([s for s in good if s[1] in rows] for rows in ((5, 11), (2, 8, 14, 15)))
A, B = (np.mean([cut(x, s[2] + shift[s]) for s in g], 0) for g in (one, two))
print("bands: likeness of the two halves in the first 40 ms, and from 50 to 110 ms")
for lo, hi in [(60, 200), (200, 420), (420, 700), (700, 1100), (1100, 1700), (1700, 2600), (2600, 4000), (4000, 7000)]:
    f = butter(3, [lo, hi], "band", fs=r, output="sos")
    a, b = sosfiltfilt(f, A), sosfiltfilt(f, B)
    part = lambda s, e: (a[PRE + int(s * r) : PRE + int(e * r)], b[PRE + int(s * r) : PRE + int(e * r)])
    like = [np.dot(*v) / np.linalg.norm(v[0]) / np.linalg.norm(v[1]) for v in (part(0, 0.04), part(0.05, 0.11))]
    # the common part's level: their product, not their power
    level = [
        10 * np.log10(max(np.dot(*v) / len(v[0]), 1e-9))
        for v in (part(0, 0.03), part(0.03, 0.06), part(0.06, 0.09), part(0.08, 0.11))
    ]
    print(
        "  %5d-%4d Hz  %5.2f %5.2f   common level at 0/30/60/80 ms, dB: %s"
        % (lo, hi, *like, " ".join("%4.0f" % v for v in level))
    )
mean = np.mean([cut(x, s[2] + shift[s]) for s in good], 0)
o = wave.open(sys.argv[2], "wb")
o.setparams((1, 2, r, 0, "NONE", ""))
o.writeframes((np.clip(mean / abs(mean).max() * 0.9, -1, 1) * 32767).astype("<i2").tobytes())
o.close()
if sys.argv[3:]:
    n = int(0.036 * r)
    f = np.fft.rfftfreq(1 << 14, 1 / r)

    def common(ms, lo, hi):
        i = PRE + int(ms / 1000 * r)
        a, b = (np.fft.rfft(v[i : i + n] * np.hanning(n), 1 << 14) for v in (A, B))
        m = (f > lo) & (f < hi)
        return max((a * b.conj()).real[m].sum(), 1e-9)

    base = common(75, 60, 200)
    with open(sys.argv[3], "w") as out:
        for lo, hi in ((60, 200), (200, 420), (420, 700), (700, 1100), (1100, 1700)):
            v = [max(-50, 10 * np.log10(common(ms, lo, hi) / base)) for ms in (0, 25, 50, 75)]
            print(lo, hi, *("%.1f" % q for q in v), file=out)
            print("  target %5d-%4d Hz" % (lo, hi), " ".join("%5.1f" % q for q in v))
