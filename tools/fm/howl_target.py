"""Targets for howl.cpp from the tape's feedback howl (57 to 67 s): the level of 12 overtones and of the space above each, along the bends in feedback_to_fur.py, dB under the note. Read as the 30th percentile over time, so between the drum hits.
usage: howl_target.py TAPE.wav OUT     writes OUT_low.txt (three notes, 394 to 1014 Hz) and OUT_high.txt (three, 1823 to 1966 Hz)"""

import sys, os, wave, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feedback_to_fur as F

N = 4096
NOTES = {
    "low": [(F.A1, 57.2, 58.15), (F.B, 58.4, 59.85), (F.C, 60.0, 61.35)],
    "high": [(F.E, 62.6, 63.3), (F.E, 63.9, 65.45), (F.H1, 66.65, 67.3)],
}
w = wave.open(sys.argv[1])
r = w.getframerate()
x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()).mean(1) / 32768
g = np.hanning(N)
fr = np.fft.rfftfreq(N, 1 / r)
hz = lambda bend, t: 440 * 2 ** ((F.at(bend, t) - 6900) / 1200)
for name, notes in NOTES.items():
    with open(sys.argv[2] + "_" + name + ".txt", "w") as out:
        for note, a, b in notes:
            on, off = [], []
            for t in np.arange(a + N / 2 / r, b - N / 2 / r, 0.02):
                i = int(t * r) - N // 2
                s = np.abs(np.fft.rfft(x[i : i + N] * g)) ** 2 / (g**2).sum()
                f = hz(note[3], t)
                m = [abs(fr - h * f) < max(25, 0.012 * h * f) for h in range(1, 13)]
                on.append([s[k].sum() if h * f < 12500 else np.nan for h, k in enumerate(m, 1)])
                off.append(
                    [
                        s[abs(fr - (h + 0.5) * f) < 0.3 * f].mean() * k.sum() if (h + 0.5) * f < 12500 else np.nan
                        for h, k in enumerate(m, 1)
                    ]
                )
            on, off = (10 * np.log10(np.percentile(np.array(v), 30, axis=0)) for v in (on, off))
            f = hz(note[3], (a + b) / 2)
            n = min(12, int(12200 / f - 0.5))
            print(f, n, *(on[:n] - on[0]).round(2), *(off[:n] - on[0]).round(2), *[-99] * 2 * n, file=out)
