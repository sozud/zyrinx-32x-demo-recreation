#!/usr/bin/env python3
"""The ride of YouTube 2:08 (134.98 s on the tape): a new sample, instrument and pattern in a Furnace song. It plays on rows 2, 5 and 8 of every 16. What was there stays byte for byte.
usage: ride_to_fur.py IN.fur OUT.fur ORDER BELL.flac [RING]     ORDER (hex): the patterns go there, on the tambourine's PWM channel and PSG 1, which have to be silent; RING: the PSG's volume at the last, loudest hit (1 to F)
BELL: a ride bell of Virtuosity Drums (Versilian Studios and Karoryfer, CC0): github.com/sfzinstruments/virtuosity_drums, Samples/*/ride. A match EQ gives it the spectrum of the tape's ride (build/sound/tape.wav is only measured, no sound of it is used).
The loudest tone, 10196 Hz, comes from the PSG (period 11: 10169 Hz): at 22050 samples a second it would sound a second time at 11854 Hz, nearly as loud, which the tape hasn't."""

import os, subprocess, sys, wave
import numpy as np
from scipy.signal import resample_poly

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from insert import Song, pcm_instrument, pcm_sample, psg_instrument, macro
from add_to_fur import pattern, OFF
from stack_to_fur import cells

PSG, RING, PSGNOTE = 6, [13, 15, 15, 15, 15, 13, 11, 9, 8, 7, 0], 146  # the ring's volume at each tick of 1/34 s
CHANNEL, NOTE, RATE, HI, LONG = 13, 108, 22050, 88200, 0.42
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UP = (0, 0, 1, 2, 3, 3, 4, 4, 4.5, 5, 5, 5)  # the tape turns it up from hit to hit, dB


def rd(path, a, b):
    with wave.open(path) as w:
        r = w.getframerate()
        w.setpos(int(a * r))
        assert r == SR
        return np.frombuffer(w.readframes(int((b - a) * r)), "<i2").reshape(-1, w.getnchannels()).mean(1) / 32768


SR, N, LONG = 44100, int(0.16 * 44100), 0.42
WIN = np.r_[np.linspace(0, 1, 60), np.ones(N - 600), np.linspace(1, 0, 540)]
F = np.fft.rfftfreq(1 << 15, 1 / SR)
power = lambda x: np.abs(np.fft.rfft(x[:N] * WIN, 1 << 15)) ** 2 / N


def smooth(p, octave=1 / 48):  # the mean over a share of an octave
    c = np.r_[0, np.cumsum(p)]
    i = np.arange(len(p))
    h = 2 ** (octave / 2)
    a = np.floor(i / h).astype(int)
    b = np.minimum(np.ceil(i * h).astype(int) + 1, len(p))
    return (c[b] - c[a]) / (b - a)


def target(
    tape,
):  # what a hit adds to the tape: the middle of 36 hits less the middle of what sounded before them; the ring left out, the PSG plays it
    row = 11.29412 / 64
    at = [10.8385 + (part * 64 + b * 16 + k) * row for part in (10, 11, 12) for b in range(4) for k in (2, 5, 8)]
    a, b = (np.median([power(rd(tape, t + o, t + o + 0.17)) for t in at], 0) for o in (0.002, -0.174))
    p = np.maximum(a - b, a * 0.05)
    k = abs(F - 10196) < 160
    p[k] = np.median(p[(abs(F - 10196) < 500) & ~k])
    return p


def ride(
    bell, tape
):  # a match EQ: the target's spectrum over the hit's own, as a filter that doesn't ring ahead (minimum phase)
    raw = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", bell, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    x = np.frombuffer(raw, "<f4").astype(float)
    x = x[max(int(np.argmax(np.abs(x) > 0.1 * np.abs(x).max())) - 60, 0) :][: int(LONG * SR)]
    X = smooth(power(x))
    g = np.sqrt(smooth(target(tape)) / np.maximum(X, X.max() * 1e-7))
    k = F < 1500
    g[k] *= (F[k] / 1500) ** 2
    g *= 1 / np.sinc(np.minimum(F, 10900) / RATE)
    g[F > 10900] = 0
    m = len(x) + (1 << 15)
    m += m % 2
    f = np.fft.rfftfreq(m, 1 / SR)
    l = np.log(np.maximum(np.interp(f, F, g), 1e-6))  # sinc: the player's steps take that much off the top
    c = np.fft.ifft(np.r_[l, l[-2:0:-1]]).real
    c[1 : m // 2] *= 2
    c[m // 2 + 1 :] = 0
    y = np.fft.irfft(np.fft.rfft(x, m) * np.exp(np.fft.fft(c))[: len(f)], m)[: len(x)]
    y *= np.minimum(1, (LONG - np.arange(len(y)) / SR) / 0.05)
    y = resample_poly(y, 1, SR // RATE)
    return np.append(y, np.zeros(-len(y) % 32))


def main(src, dst, order, bell, ring="8"):
    s = Song(src)
    o = int(order, 16)
    assert s.channels == 14 and s.plen == 64
    for ch in (CHANNEL, PSG):
        own = s.where.get((ch, s.table[o][ch]))
        assert own is None or all(not c or c[1] in (None, OFF) and c[2] is None for m, c in cells(s.d, own)), (
            "channel %d is in use there" % (ch + 1)
        )
    y = ride(bell, ROOT + "/build/sound/tape.wav")
    peak = np.abs(y).max()
    data = np.round(y / peak * 127).astype(np.int8).tobytes()
    top = min(
        255, 255 * peak / 0.678 * 10 ** (2 / 20)
    )  # .678: a PWM voice at FF; 2 dB: from the middle hit to the last
    hits = [b * 16 + k for b in range(4) for k in (2, 5, 8)]
    rows = {0: (OFF, None, None, [])}
    rows.update({r: (NOTE, s.ni, max(1, round(top * 10 ** ((u - UP[-1]) / 20))), []) for r, u in zip(hits, UP)})
    tone = {0: (OFF, None, None, [])}
    tone.update(
        {r: (PSGNOTE, s.ni + 1, max(1, round(int(ring, 16) + (u - UP[-1]) / 2)), []) for r, u in zip(hits, UP)}
    )  # 2 dB a step
    table = [list(r) for r in s.table]
    table[o][CHANNEL] = table[o][PSG] = s.fresh
    s.write(
        dst,
        [pcm_instrument("ride: stroke", s.ns), psg_instrument("ride: ring", [macro(0, RING)])],
        [pcm_sample("ride", data, RATE)],
        [pattern(CHANNEL, s.fresh, rows, "ride: stroke"), pattern(PSG, s.fresh, tone, "ride: ring")],
        table,
    )
    print(
        "order %02X, PWM 4 and PSG 1: pattern %02X, instruments %02X and the next, sample %02X, %d bytes"
        % (o, s.fresh, s.ni, s.ns, len(data))
    )


if __name__ == "__main__":
    main(*sys.argv[1:])
