"""What phrase.cpp needs: the tape's first 2.9 s of the intro riff as floats at the chip's rate, and the song's notes for it (order 01, FM 1 and 2).
usage: phrase_target.py SONG.fur TAPE.wav DIR     TAPE.wav: 44.1 kHz, the riff starts at 10.8385 s"""

import sys, os, wave, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy.signal import resample_poly
from insert import Song
from saw_to_fur import rows_of

song, tape, out = sys.argv[1:]
os.makedirs(out, exist_ok=True)
s = Song(song)
T0 = 10.8385
RATE = 7670453 // 144
with open(out + "/events.txt", "w") as f:  # tick, voice, note (0: off, -1: only the slide changes), volume, slide
    for v in (0, 1):
        for r, (n, i, vol, fx) in sorted(rows_of(s.d, s.where[v, s.table[1][v]]).items()):
            fx = dict(fx)
            if r >= 16:
                break
            if n is not None:
                print(r * 6, v, 0 if n >= 180 else n, vol or 127, fx.get(1, 0) or 0, file=f)
            elif 1 in fx:
                print(r * 6, v, -1, 0, fx[1], file=f)
            if 0xEC in fx:
                print(r * 6 + fx[0xEC], v, 0, 0, 0, file=f)
w = wave.open(tape)
r = w.getframerate()
assert r == 44100
w.setpos(int(T0 * r))
x = np.frombuffer(w.readframes(int(3.1 * r)), np.int16).reshape(-1, w.getnchannels()).mean(1) / 32768
np.interp(np.arange(int(2.9 * RATE)) / RATE * r * 4, np.arange(len(x) * 4), resample_poly(x, 4, 1)).astype(
    "<f4"
).tofile(out + "/phrase.f32")
