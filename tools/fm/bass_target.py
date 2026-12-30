#!/usr/bin/env python3
"""The tape's bass where it is nearly alone (orders 06 and 07, 67.3 to 90 s): its overtones (of 32.7 Hz), what lies between them, and how long the notes last.
usage: bass_target.py TAPE.wav OUT.txt     writes the pitch, then a line an overtone: dB under the loudest early in the note, late in it, and the most there could be between it and the next"""

import sys, wave
import numpy as np
from scipy.signal import firwin, fftconvolve

ROW, T0, BARS, HZ, COUNT = 6 / 34, 56.05 + 64 * 6 / 34, 8, 32.74, 48
NOTES = [(5, 6.6), (8, 9.6), (11, 13.5)]  # rows, as heard; the kick is on 0, 3, 7, 10 and 12


def main(tape, out):
    w = wave.open(tape)
    r = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()).mean(1) / 32768

    def spectrum(row, n):
        i = int((T0 + row * ROW) * r) - n // 2
        return np.abs(np.fft.rfft(x[i : i + n] * np.hanning(n), 1 << 16)) ** 2 / (np.hanning(n).sum() ** 2)

    f = np.fft.rfftfreq(1 << 16, 1 / r)
    # the pitch, from the clear overtones
    s = np.median([spectrum(b * 16 + q, 12000) for b in range(BARS) for q in (12.3, 5.8, 8.8)], 0)
    peaks = [(k, f[m][np.argmax(s[m])]) for k in (3, 5, 8, 9) for m in [abs(f - k * HZ) < 8]]
    hz = np.mean([p / k for k, p in peaks])
    print("pitch %.2f Hz from" % hz, " ".join("%d:%.1f" % p for p in peaks))

    def lines(rows, n=8192):
        s = np.median([spectrum(b * 16 + q, n) for b in range(BARS) for q in rows], 0)
        on = np.array([s[abs(f - k * hz) < 5].max() for k in range(1, COUNT + 1)])
        off = np.array([np.median(s[abs(f - (k + 0.5) * hz) < 5]) for k in range(1, COUNT + 1)])
        return on, off

    early, late, rest = lines((5.7, 8.7, 11.7)), lines((12.9,)), lines((4.45, 10.6, 7.55), 4096)
    top = early[0].max()
    db = lambda v: 10 * np.log10(v / top)
    print("overtone: early, late | between: early, late | the same place with the bass silent")
    for k in range(COUNT):
        print(
            "%3d %5.0f Hz: %4.0f %4.0f | %4.0f %4.0f | %4.0f"
            % (k + 1, (k + 1) * hz, *(db(v[k]) for v in (early[0], late[0], early[1], late[1], rest[1])))
        )
    with open(out, "w") as file:
        print("%.3f" % hz, file=file)
        for k in range(COUNT):
            print(*("%.1f" % db(v[k]) for v in (early[0], late[0], early[1])), file=file)
    # when the notes begin and end: the level of overtones 5, 8 and 9 together, every sixth of a row
    t = np.arange(int(T0 * r) - r // 2, int((T0 + BARS * 16 * ROW) * r) + r // 2)
    h = firwin(3001, 14, fs=r)
    e = sum(np.abs(fftconvolve(x[t] * np.exp(-2j * np.pi * k * hz * t / r), h, "same")) ** 2 for k in (5, 8, 9))
    v = np.median([[e[r // 2 + int((b * 16 + k / 6) * ROW * r)] for k in range(96)] for b in range(BARS)], 0)
    print("level of 5, 8 and 9 each tick, dB under the loudest")
    for q in range(16):
        print("  row %X:" % q, " ".join("%4.0f" % (10 * np.log10(z / v.max())) for z in v[q * 6 : q * 6 + 6]))


main(*sys.argv[1:3])
