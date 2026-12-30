#!/usr/bin/env python3
"""Evolves a PSG noise hi-hat: noise rate and volume for each tick (1/34 s) so that it comes as near as it can to one of the song's PWM samples. Nothing is read but the song itself.
usage: hat_search.py SONG.fur [SAMPLE_NUMBER] [GENERATIONS]
Model: the SN76489's 16 bit shift register (taps 0 and 3) at 3579545 / 512, / 1024 or / 2048 steps a second, or clocked by tone 3 with any period (steps a second: 3579545 / 32 / period); 2 dB a volume step.
Error: difference of loudness (power ^ .3) in third octaves from 1 to 10 kHz, summed over the ticks; what the noise has below that lies under the bass, the kick and the voice. The PWM sample is taken at the song's chip volume (.6)."""

import sys, os
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from insert import Song

CLOCK, SR, HZ = 315e6 / 88, 44100, 34
PSG_FULL, PWM_FULL = (
    0.259,
    0.678,
)  # both measured in a rendering by Furnace: a full noise (+-1), a sample of +-1 at volume FF
EDGES = 1000 * 2 ** (np.arange(0, 10.9) / 3)


def sample(song, n):
    q = song.I(song.ptrs + 4 * (song.ni + song.nw + n))
    assert song.d[q : q + 4] == b"SMP2"
    p = song.d.index(b"\0", q + 8) + 1
    name = song.d[q + 8 : p - 1].decode()
    size = song.I(p)
    rate = song.I(p + 8)
    return name, np.frombuffer(song.d, np.int8, size, p + 12 + 4 + 8 + 16) / 128, rate


def noise(steps, n, rng):  # steps a second; the output is held between them, then brought to SR by averaging
    k = int(n / SR * steps) + 4
    r = 0x8000 >> int(rng.integers(16)) or 1
    out = np.empty(k)
    for i in range(k):
        out[i] = r & 1
        r = r >> 1 | ((r ^ r >> 3) & 1) << 15
    c = np.concatenate([[0], np.cumsum(out - 0.5)])
    t = np.arange(n + 1) / SR * steps
    i = t.astype(int)
    a = c[i] + (t - i) * (out - 0.5)[i]
    return np.diff(a) * SR / steps * 2


def bands(x):
    X = np.abs(np.fft.rfft(x * 1.0, 8192)) ** 2 / 8192 / len(x) * 2
    f = np.fft.rfftfreq(8192, 1 / SR)
    return np.array([X[(f >= a) & (f < b)].sum() for a, b in zip(EDGES, EDGES[1:])])


def main(path, which=7, generations=300):
    s = Song(path)
    name, x, rate = sample(s, which)
    assert rate == 22050
    x = np.repeat(x, 2) * PWM_FULL
    n = round(SR / HZ)
    ticks = -(-len(x) // n)
    x = np.pad(x, (0, ticks * n - len(x)))
    want = np.array([bands(x[k * n : (k + 1) * n]) for k in range(ticks)])
    loud = lambda p: p**0.3
    rng = np.random.default_rng(1)
    periods = [32, 64, 128]
    tone = list(range(1, 65))
    table = {}

    def power(p):  # p: steps every p * 16 clocks
        if p not in table:
            table[p] = np.mean([bands(PSG_FULL * noise(CLOCK / 16 / p, n, rng)) for _ in range(24)], 0)
        return table[p]

    def error(g):
        return sum(
            ((loud(want[k]) - loud(power(p) * (0 if v == 0 else 10 ** (-(15 - v) / 5)))) ** 2).sum()
            for k, (p, v) in enumerate(g)
        ) / sum((loud(w) ** 2).sum() for w in want)

    for label, choice in (("fixed rates (tone 3 stays free)", periods), ("clocked by tone 3", [2 * t for t in tone])):
        pop = [[(int(rng.choice(choice)), int(rng.integers(16))) for _ in range(ticks)] for _ in range(60)]
        for _ in range(generations):
            pop = sorted(pop, key=error)[:20]
            kids = []
            for _ in range(40):
                a, b = rng.integers(20, size=2)
                g = [pop[a][k] if rng.random() < 0.5 else pop[b][k] for k in range(ticks)]
                k = int(rng.integers(ticks))
                p, v = g[k]
                if rng.random() < 0.5:
                    p = int(rng.choice(choice))
                g[k] = (p, int(np.clip(v + rng.integers(-2, 3), 0, 15)))
                kids.append(g)
            pop += kids
        g = min(pop, key=error)
        print(
            '%s "%s", %s: error %.3f; per tick (steps a second, volume): %s'
            % ("against", name, label, error(g), ", ".join("%.0f %d" % (CLOCK / 16 / p, v) for p, v in g))
        )
        for k, (p, v) in enumerate(g):
            v = v or -99
            print(
                "  tick %d  sample dB %s\n          noise  dB %s"
                % (
                    k,
                    np.round(10 * np.log10(want[k] + 1e-9)).astype(int).tolist(),
                    np.round(10 * np.log10(power(p) * 10 ** (-(15 - v) / 5) + 1e-9)).astype(int).tolist(),
                )
            )
        if choice is periods:
            best = g
    return best


if __name__ == "__main__":
    a = sys.argv
    main(a[1], *map(int, a[2:]))
