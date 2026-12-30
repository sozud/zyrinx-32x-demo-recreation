#!/usr/bin/env python3
"""Puts a body under the full beat's kick: a sine that falls in pitch, fitted to the tape's own kick below 220 Hz (its hits on steps 7 and 10, where no bass note plays). The libre sample has a hole of 25 dB at 90 to 120 Hz and nothing under 55.
usage: fatten.py KICK.s8 OUT.s8 START_HZ END_HZ FALL_MS DECAY_MS LEVEL [LENGTH_S]     LEVEL: the sine against the sample's peak, 1 = as high
Peaks are rounded off (tanh), so the sample can be loud although it is 8 bits."""

import sys, numpy as np

R = 22050


def body(n, start, end, fall, decay):
    t = np.arange(n) / R
    f = end + (start - end) * np.exp(-t / fall)
    return np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-t / decay) * np.minimum(1, t / 0.003)


def fat(x, start, end, fall, decay, level, length=0.26):
    n = int(length * R)
    y = np.zeros(n)
    y[: min(n, len(x))] = x[:n]
    m = int(0.04 * R)
    g = np.ones(n)
    g[-m:] = np.cos(np.linspace(0, np.pi / 2, m)) ** 2
    return (y + level * body(n, start, end, fall, decay)) * g


def squeeze(y, most=1.0):
    return np.tanh(y / most) * most


def pack(y):
    return np.clip(np.round(y / np.abs(y).max() * 126), -127, 127).astype(np.int8)


if __name__ == "__main__":
    a = sys.argv
    v = [float(q) for q in a[3:]]
    x = np.fromfile(a[1], np.int8) / 126
    y = fat(x, v[0], v[1], v[2] / 1000, v[3] / 1000, v[4], *(v[5:6] or [0.26]))
    z = squeeze(y)
    pack(z).tofile(a[2])
    print("%d bytes; the old sound sits %.1f dB lower in it" % (len(z), -20 * np.log10(1 / np.abs(z).max())))
