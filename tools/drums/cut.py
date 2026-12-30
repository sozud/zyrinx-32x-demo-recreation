#!/usr/bin/env python3
"""Cuts the drum samples for the 32X's PWM out of Virtuosity Drums (CC0): mono, 22050 Hz, signed 8 bits.
usage: cut.py DIR_WITH_FLACS OUT_DIR [LOOPS_DIR]     LOOPS_DIR holds hp22.wav and b33.wav, the averaged bars of the tape; with it the tone curves in OUT_DIR/eq.json are measured again (numbers only, no sound of the tape is used)"""

import sys, os, json, subprocess, wave
import numpy as np
from scipy.signal import resample_poly, butter, sosfiltfilt, firwin2

R = 44100
STEP = 2.82355 / 16
BANDS = np.geomspace(200, 9500, 14)
# name: file, length factor (above 1 is lower and longer), high-pass, seconds, (loop, steps where the tape plays it), lowest frequency of the tone curve
CUTS = {
    "kick_hp": ("kick/lofi_kick_snoff_vl3_rr4", 1, 1, 300, 0.16, ("hp22", (0.02, 3.13)), 300),
    "snare_hp": ("snare/lofi_snare_stickshot1_vl6", 8, 5, 300, 0.20, ("hp22", (4.03, 10.08)), 300),
    "ghost_hp": ("snare/lofi_snare_muted_vl16", 10, 9, 300, 0.12, ("hp22", (2.15, 8.2)), 300),
    "hat_hp": ("hh/lofi_hh_34_vl1_rr1", 9, 8, 2000, 0.07, None, 0),
    "kick": ("kick/lofi_kick_snon_vl4_rr3", 10, 9, 30, 0.20, ("b33", (3.13,)), 400),
    "snare": ("snare/lofi_snare_offcenter_vl9", 10, 9, 90, 0.22, ("b33", (4.04, 12.12)), 300),
    "ghost": ("snare/lofi_snare_muted_vl16", 10, 9, 120, 0.14, ("b33", (9.26,)), 400),
    "hat": ("hh/lofi_hh_closed_vl3_rr4", 7, 5, 1200, 0.09, ("b33", (2.0, 14.05)), 2000),
    "tambourine": ("Tamb1_Shake_rr7_Close.wav", 1, 1, 2500, 0.165, None, 0),
}  # Samples/perc/close/tambourine


def flac(d, f):
    p = os.path.join(d, f if f.endswith(".wav") else "lofi__%s__%s.flac" % tuple(f.split("/")))
    return np.frombuffer(
        subprocess.run(
            ["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", str(R), "-f", "f32le", "-"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=True,
        ).stdout,
        "<f4",
    ).astype(float)


def tone(a):
    X = np.abs(np.fft.rfft(a[: int(0.08 * R)] * np.hanning(int(0.16 * R))[int(0.08 * R) :], 8192)) ** 2
    f = np.fft.rfftfreq(8192, 1 / R)
    return np.array([10 * np.log10(X[(f >= u) & (f < v)].mean() + 1e-12) for u, v in zip(BANDS, BANDS[1:])])


def main(src, out, loops=None):
    os.makedirs(out, exist_ok=True)
    ej = os.path.join(out, "eq.json")
    eq = {} if loops else json.load(open(ej))
    mid = np.sqrt(BANDS[:-1] * BANDS[1:])
    for name, (f, p, q, hp, sec, where, low) in CUTS.items():
        a = flac(src, f)
        i = int(np.argmax(np.abs(a) > 0.08 * np.abs(a).max()))
        a = resample_poly(a[max(0, i - 20) : i + R], p, q)
        if loops and where:
            with wave.open(os.path.join(loops, where[0] + ".wav")) as w:
                t = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
            d = np.mean([tone(t[int(s * STEP * R) :][: int(0.08 * R)]) for s in where[1]], 0) - tone(a)
            ok = mid >= low
            d = np.convolve(np.pad(np.where(ok, d - d[ok].mean(), 0), 1, "edge"), (0.25, 0.5, 0.25), "valid")
            eq[name] = [round(float(v), 1) for v in np.clip(np.where(ok, d, 0), -8, 8)]
        g = eq.get(name)
        if g:
            a = np.convolve(
                a, firwin2(511, [0] + list(mid / (R / 2)) + [1], 10 ** (np.array([g[0]] + g + [g[-1]]) / 20))
            )[255 : 255 + len(a)]
        a = sosfiltfilt(butter(2, hp, "highpass", fs=R, output="sos"), a)
        a = resample_poly(a, 1, 2)
        n = int(sec * R / 2)
        a = a[:n]
        k = int(0.4 * n)
        a[-k:] *= np.linspace(1, 0, k) ** 1.5
        b = np.clip(np.round(a / np.abs(a).max() * 126), -127, 127).astype(np.int8)
        b.tofile(os.path.join(out, name + ".s8"))
        print("%-9s %5d bytes from %s" % (name, len(b), f))
    if loops:
        json.dump(eq, open(ej, "w"), indent=0)


if __name__ == "__main__":
    main(*sys.argv[1:4])
