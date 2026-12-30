#!/usr/bin/env python3
"""The howl's target with its grit, for grit.cpp: for four notes, dB under the note, each overtone up to 6.5 kHz as three numbers:
the tone (within 35 Hz), the buzz (45 to 100 Hz to either side: the tape's howl is shaken at 65 Hz) and the hiss from there to the next overtone.
The drums are taken out: from the buzz by what lies between the overtones at the same instant, from the hiss by the same place of the drum loop without the howl (rows 0 to 5 against rows 16 to 21).
usage: grit_target.py TAPE.wav OUT.txt"""

import sys, wave
import numpy as np

T0, ROW, N = 56.05, 6 / 34, 4096
NOTES = [(6.5, 9.6, 392), (13.0, 21.5, 915), (36.8, 41.0, 1805), (24.0, 29.5, 1005)]
# the howl's own hiss, dB under the note in a band 650 Hz wide: measured at 915 Hz and at 1966 Hz, their mean
HISS_AT, HISS = [1350, 2350, 3200, 4150, 5000, 6500], [-13.3, -17.5, -19.8, -30, -39, -41]


def main(tape, out):
    w = wave.open(tape)
    r = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()).mean(1) / 32768
    win = np.hanning(N)
    f = np.fft.rfftfreq(N, 1 / r)
    with open(out, "w") as file:
        for a, b, near in NOTES:
            tone, buzz = [], []
            for row in np.arange(a, b, 0.1):
                i = int((T0 + row * ROW) * r) - N // 2
                s = np.abs(np.fft.rfft(x[i : i + N] * win)) ** 2
                m = np.where(abs(f - near) < 45)[0]
                hz = (f[m] * s[m]).sum() / s[m].sum()  # the note glides a little
                n = int(6500 / near)
                t, z = [], []
                for k in range(1, n + 1):
                    d = abs(f - k * hz)
                    floor = np.median(s[(d > 110) & (d < min(0.5 * hz, 400))])
                    t.append(max(s[d < 35].sum() - floor * (d < 35).sum(), 1e-9))
                    side = (d > 45) & (d < 100)
                    z.append(max(s[side].sum() - 1.4 * floor * side.sum(), 1e-9))  # 1.4: mean over median of noise
                tone.append(t)
                buzz.append(z)
            tone, buzz = np.median(tone, 0), np.median(buzz, 0)
            db = lambda v: np.maximum(10 * np.log10(v / tone[0]), -60).round(1)
            centre = (np.arange(1, n + 1) + 0.5) * near
            width = max(near - 200, 60)
            hiss = (np.interp(centre, HISS_AT, HISS) + 10 * np.log10(width / 650)).round(1)
            print(near, n, *db(tone), *db(buzz), *hiss, file=file)
            print(near, "Hz\n  tone", *db(tone), "\n  buzz", *db(buzz), "\n  hiss", *hiss)


main(*sys.argv[1:3])
