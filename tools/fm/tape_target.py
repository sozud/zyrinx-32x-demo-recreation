"""Targets for evolve.cpp from the synth's near solo on the tape (138 to 146 s; 15 notes C4 and 14 notes C5, medians): the levels of 20 overtones in dB and the fade.
A note falls about 15 dB a second while held; after its end it is at least 18 dB down one row (0.176 s) later.   usage: tape_target.py OUT.f32 (C4; C5 goes to OUT.f32.hi)
With "riff" after it: the 8th-note riff that joins at 146.5 s, from its C#4 (19 notes) and C#5 (4) over the same rows of the solo before it. Soft start, then about 40 dB a second."""

import sys, numpy as np

RATE = 7670453 // 144
n = RATE * 6 // 10
t = np.arange(n) / RATE
C4 = [0, -11, -20, -26, -26, -31, -31, -29, -33, -30, -39, -34, -42, -34, -39, -38, -37, -33, -39, -34]
C5 = [0, -18, -17, -22, -22, -26, -28, -26, -26, -26, -32, -28, -28, -30, -33, -36, -33, -33, -39, -41]
fade = np.where(t < 0.25, -15 * t, -15 * 0.25 - 100 * (t - 0.25)) + np.interp(t, [0, 0.008], [-40, 0])
if sys.argv[2:] == ["riff"]:
    C4 = [0, -10, -6, -15, -18, -18, -21, -28, -22, -22, -25, -29, -30, -27, -29, -30, -25, -29, -25, -25]
    C5 = [0, -10, -6, -19, -16, -23, -22, -21, -20, -18, -24, -19, -28, -25, -27, -30, -29, -27, -30, -28]
    fade = np.interp(t, [0, 0.01, 0.04, 0.08, 0.25, 0.6], [-40, -14, -4, 0, -3, -17])
if (
    sys.argv[2:] == ["intro"]
):  # the lead of 10.7 to 22 s after its echo (0.360 s) was taken off: nearly a sine, 15 ms to start, flat, gone within 40 ms of its end
    C4 = [0, -17, -26, -34, -36, -33, -36, -38, -40, -42, -44, -46] + [-50] * 8
    C5 = [0, -19, -25, -30, -32, -31, -36, -38, -40, -42, -44, -46] + [-50] * 8
    fade = np.interp(t, [0, 0.004, 0.015, 0.25, 0.28, 0.32, 0.6], [-40, -12, 0, 0, -18, -36, -60])
if (
    sys.argv[2:] == ["intro2"]
):  # the same lead, its overtones read again from the longest and cleanest notes (C#5, C5; G4, C4) with the noise between them left out
    C4 = [0, -15, -17, -24, -32, -24, -31, -36, -33, -31, -38, -38, -42, -42, -44, -44]
    C5 = [0, -18, -23, -27, -29, -27, -34, -31, -32, -35, -41, -41, -43, -43, -44, -44]
    fade = np.interp(t, [0, 0.004, 0.015, 0.25, 0.28, 0.32, 0.6], [-40, -12, 0, 0, -18, -36, -60])
if (
    sys.argv[2:] == ["hook"]
):  # the resonant synth that comes in at 157.7 s (YouTube 2:31): rows 0, 3, 5, 13 (C4) and 12, 14 (C5) of its 16, less the same rows one part earlier, without it. A fixed peak at 2.1 kHz
    C4 = [-1, -10, -12, -13, -14, -20, -9, 0, -5, -14, -22, -25, -32, -34] + [-45] * 6
    C5 = [-5, -11, -12, -2, 0, -16, -24, -26, -40] + [-50] * 11
    fade = np.interp(t, [0, 0.003, 0.012, 0.25, 0.6], [-40, -12, 0, -1, -40])
low = []
if sys.argv[2:] == [
    "hook"
]:  # its C3 (row 9), as read; overtones 1, 2 and 4 are shared with other sounds and lowered. Goes to OUT.f32.lo
    low = [
        (
            sys.argv[1] + ".lo",
            130.81,
            [
                -4,
                -7,
                -11,
                -9,
                -9,
                -14,
                -12,
                -14,
                -10,
                -10,
                -10,
                -13,
                -6,
                0,
                -11,
                -7,
                -19,
                -13,
                -19,
                -21,
                -29,
                -30,
                -36,
                -40,
            ],
        )
    ]
for name, f, level in ((sys.argv[1], 261.63, C4), (sys.argv[1] + ".hi", 523.25, C5), *low):
    s = sum(10 ** (d / 20) * np.sin(2 * np.pi * f * (h + 1) * t + 1.7 * h * h) for h, d in enumerate(level))
    (s * 10 ** (fade / 20) * 0.1).astype("<f4").tofile(name)
