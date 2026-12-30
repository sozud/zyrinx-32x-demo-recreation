#!/usr/bin/env python3
"""Puts the five voice lines (cut from your own copy of the film by ../voices.py) into the Furnace song, only in new patterns and orders; what was there stays byte for byte.
usage: voices_to_fur.py IN.fur OUT.fur [VOICES_DIR]      (needs numpy and scipy)
The lines go on the PWM voice of the hi-hat. In those orders the hat's hits move to the PSG's noise (hat_search.py bred the two instruments): brighter with tone 3 as its clock where PSG 3 is silent, else at the chip's fastest own rate.
 before order 00: 17 rows with line 1 alone, as far ahead of the riff as on the tape;  after order 03: two copies of 04 with lines 2 to 5;  after 05: four copies of 05 with line 2
A copy shares the patterns of the channels that don't change with the order it comes from.
On the tape line 1 is one semitone lower and slower, the others two. The voices have 7350 samples a second; in the song lie two more between each two, on the line from one to the next, as the SH-2 makes them, so 22050 Hz and 16 bits, played at C-4. For the ROM
m32x/sound/song.py takes every third again and packs it to 4 bits: 72 KB for all five. It knows them by their names, which begin with 'voice:'."""

import sys, os, math, wave
import numpy as np
from scipy.signal import resample
from scipy.ndimage import maximum_filter1d, uniform_filter1d

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from insert import Song, psg_instrument, macro, pcm_instrument, pcm_sample
from add_to_fur import pattern
from stack_to_fur import cells

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RATE, NOTE, DELAY, JUMP = 7350, 108, 0xED, 0x0D
TICK = 1 / 34
ROW = 6
NOISE, HAT = 9, 12  # channels, from 0: PSG noise, PWM hat
# file, name, semitones down, seconds cut off its start (after stretching; the tick it starts at makes up for it), fade in, fade out, loudness: dB of the file's full scale over the song's (tape: drums 5 dB louder than here)
CLIPS = [
    ("1_my_time_is_yours", "voice: my time is yours", 1, 0.1070, 0.05, 0.15, 1.8),
    ("2_new_unity", "voice: new unity", 2, 0.0997, 0.02, 0.08, 1.4),
    ("3_discourages_dissent", "voice: discourages dissent", 2, 0.0866, 0.03, 0.08, 8.4),
    ("4_creative_dissent", "voice: creative dissent", 2, 0.1948, 0.02, 0.05, 0.1),
    ("5_harmonious_chorus", "voice: harmonious chorus", 2, 0.9999, 0.05, 0.08, -0.4),
]
# tape (video/original_hirmu.wmv), seconds: where the order begins by the drums, and where the lines' files begin. Measured: the lines by the correlation of the waveforms, the orders by the kick and the snare of steps 0 and 8
PLACES = {
    "lead": (10.7455 - 17 * ROW * TICK, [(0, 7.7562)]),
    "a": (67.216, [(1, 67.9187), (2, 72.4529)]),
    "b": (78.510, [(3, 78.3152), (4, 80.6277)]),
    "u1": (202.765, [(1, 203.7815)]),
    "u2": (214.064, [(1, 214.5608)]),
    "u3": (225.363, [(1, 225.6374)]),
    "u4": (236.661, [(1, 236.9712)]),
}
HATS = [
    ("hat: PSG noise, tone 3", 148, [14, 13, 7, 0], [0, -6, 0], 3),
    ("hat: PSG noise", 110, [14, 13, 8, 0], None, 1),
]  # name, note (148, E-7: tone 3's period 9, six notes lower 15; 110, D-4: 6991 steps a second), volume and notes up per tick, noise mode


def clip(path, down, cut, fade_in, fade_out, db):
    with wave.open(path) as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
        rate = w.getframerate()
    x = resample(np.pad(x, 2000), round((len(x) + 4000) * RATE / rate * 2 ** (down / 12)))
    edge = round(2000 * RATE / rate * 2 ** (down / 12))
    x = x[edge + round(cut * RATE) : len(x) - edge]
    a, b = int(fade_in * RATE), int(fade_out * RATE)
    x[:a] *= np.linspace(0, 1, a)
    x[-b:] *= np.linspace(1, 0, b)
    full = 10 ** (db / 20) / 0.678
    peak = np.abs(x).max() * full  # .678: a PWM voice at volume FF in Furnace's output
    if peak > 1:
        x = x * full
        need = maximum_filter1d(np.maximum(np.abs(x), 1), 45)
        x = x / uniform_filter1d(need, 23)
        vol = 255  # too loud for one voice: the peaks alone are turned down
    else:
        x = x / np.abs(x).max()
        vol = round(255 * peak)
    s = np.clip(np.round(x * 32512), -32512, 32512)
    s = np.append(s, np.zeros(-len(s) % 32))
    return np.round(np.interp(np.arange(len(s) * 3) / 3, np.arange(len(s)), s)).astype("<i2").tobytes(), vol, peak


def hits(song, order):  # the hat's rows: {row: volume}
    r = 0
    out = {}
    for m, c in cells(song.d, song.where[HAT, song.table[order][HAT]]):
        if m & 0x80:
            r += (m & 127) + 2
            continue
        if c:
            assert m & 0x7F == 7, "a hat with an effect or without a volume"
            out[r] = c[3][0]
        r += 1
    return out


def main(src, dst, folder=ROOT + "/build/voices"):
    s = Song(src)
    f = s.fresh
    assert s.channels == 14 and s.plen == 64
    new = [clip("%s/%s.wav" % (folder, c[0]), *c[2:]) for c in CLIPS]
    for k in (4, 5):
        assert (NOISE, s.table[k][NOISE]) not in s.where or not any(
            c for _, c in cells(s.d, s.where[NOISE, s.table[k][NOISE]])
        ), "the noise is in use in order %02X" % k
    assert not any(c for _, c in cells(s.d, s.where[8, s.table[4][8]])), "PSG 3 is in use in order 04"
    ins = [pcm_instrument(c[1], s.ns + k) for k, c in enumerate(CLIPS)] + [
        psg_instrument(n, [macro(0, v)] + ([macro(1, up)] if up else []) + [macro(2, [mode])])
        for n, _, v, up, mode in HATS
    ]

    def voices(key):
        start, lines = PLACES[key]
        rows = {}
        for k, at in lines:
            t = (at + CLIPS[k][3] - start) / TICK
            n = math.floor(t + 0.5)
            assert n >= 0
            rows[n // ROW] = (NOTE, s.ni + k, new[k][1], [(DELAY, n % ROW)] if n % ROW else [])
            print(
                "  pattern %02X: %-28s row %02X tick %d, %5.1f ms from the tape's place"
                % (names[key], CLIPS[k][1], n // ROW, n % ROW, (n - t) * TICK * 1000)
            )
        return rows

    def noise(order, which):
        return {
            r: (HATS[which][1], s.ni + 5 + which, max(1, math.floor(15.5 + 10 * math.log10(v / 255))), [])
            for r, v in hits(s, order).items()
        }

    names = {k: f + n for n, k in enumerate(PLACES)}
    pats = [pattern(0, f, {16: (None, None, None, [(JUMP, 0)])}, "lead-in")] + [
        pattern(HAT, names[k], voices(k), "voice") for k in PLACES
    ]
    pats += [pattern(NOISE, names["a"], noise(4, 0), "hat"), pattern(NOISE, names["u1"], noise(5, 1), "hat")]

    def copy(order, key, hat):
        r = list(s.table[order])
        r[HAT] = names[key]
        r[NOISE] = names[hat]
        return r

    t = s.table
    table = (
        [[f] * 14]
        + t[:4]
        + [copy(4, "a", "a"), copy(4, "b", "a")]
        + t[4:6]
        + [copy(5, "u%d" % k, "u1") for k in (1, 2, 3, 4)]
        + t[6:]
    )
    s.write(dst, ins, [pcm_sample(c[1], n[0], 3 * RATE, 16) for c, n in zip(CLIPS, new)], pats, table, {0: 1, HAT: 1})
    for c, (d, vol, peak) in zip(CLIPS, new):
        print(
            "  %-28s %6d bytes, %.2f s, volume %02X%s"
            % (
                c[1],
                len(d),
                len(d) / 6 / RATE,
                vol,
                ", peaks %.1f dB down" % (20 * math.log10(peak)) if peak > 1 else "",
            )
        )
    print(
        "  %d bytes of voices here, %d in the ROM; instruments %02X to %02X, new patterns %02X to %02X, %d orders"
        % (sum(len(n[0]) for n in new), sum(len(n[0]) for n in new) // 12, s.ni, s.ni + 6, f, f + 6, len(table))
    )


if __name__ == "__main__":
    main(*sys.argv[1:4])
