#!/usr/bin/env python3
"""How assets/voices was made: the five lines that stand in for the film's. Nothing in the build runs this; the finished files are in the project.
usage: make.py MODEL_FOLDER OUT_FOLDER [--again]     (--again: with the takes that lie in OUT_FOLDER/raw already, without the model)
The voices are Qwen3-TTS's (Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign, revision 5ecdb67327fd37bb2e042aab12ff7391903235d3, Apache 2.0), described in words; nobody's voice was copied.
The seeds give the same bytes again on the same computer with the packages in requirements.txt; another computer may give another take. Needs ffmpeg too; 5 GB to fetch, 5 minutes on a CPU."""

import os, subprocess, sys
import numpy as np, soundfile as sf

NAMES = ["1_my_time_is_yours", "2_new_unity", "3_discourages_dissent", "4_creative_dissent", "5_harmonious_chorus"]
SONG = [2.86, 2.43, 4.81, 2.12, 7.40]  # seconds each has in the song
DOWN = 2 ** (2 / 12)  # the speech is two semitones lower and slower in the song, as the film's lines are on the tape
COMPUTER = dict(
    seed=1139,
    tokens=70,
    text="My tiiime... is yours.",
    voice="A gentle, deep-voiced male confessor, hushed and intimate, endlessly patient, yet empty behind the kindness, as if reciting a recording."
    " He begins low and flat on 'My', lets 'time' glide upward and lingers on it with a long soft hum, pauses, then sinks very low and quiet on 'is yours'. Slow, unhurried. Neutral American accent.",
)
SPEECH = dict(
    seed=1995,
    tokens=400,
    text="We need a new unity!\n\nAnd not a unity which discourages dissent. We need dissent,\n\nbut we need a creative dissent!\n\nOur voices are not raised in any harmonious chorus, but our differences are differences of emphasis!",
    voice="An old male wartime leader addressing the nation from a podium. Low, gravelly, thunderous voice. Grand, solemn, theatrical oratory, slow heavy emphasis on key words, rising to a defiant climax."
    " He has a refined Mid-Atlantic (Transatlantic) American accent, like a 1940s newsreel announcer or classically trained American stage actor. Not British.",
)
CUTS = (2.5, 7.745, 9.945)  # seconds: the pauses between the four lines of the speech
FALL = ((0, 300), (0.35, 300), (0.62, 272), (0.8, 235), (1, 165))  # line 2 goes down instead of up: Hz along it
HALL = "highpass=f=110,acompressor=threshold=0.08:ratio=5:attack=3:release=120:makeup=2.5,equalizer=f=150:t=q:w=1:g=3,equalizer=f=2200:t=q:w=1:g=4,aecho=0.85:0.6:70|135|230|340:0.28|0.22|0.15|0.09,alimiter=limit=0.7"
SPEAKER = "highpass=f=420:p=2,highpass=f=300:p=1,lowpass=f=2300:p=2,lowpass=f=3000:p=1,equalizer=f=950:t=q:w=2.2:g=7,equalizer=f=1700:t=q:w=3:g=4,volume=9dB,asoftclip=type=atan:threshold=0.55,highpass=f=300:p=2,lowpass=f=3200:p=2,aecho=0.9:0.5:23|41:0.18|0.10,alimiter=limit=0.7"


def take(model, path, seed, tokens, text, voice):
    import torch

    torch.manual_seed(seed)
    w, rate = model.generate_voice_design(text=text, instruct=voice, language="English", max_new_tokens=tokens)
    sf.write(path, np.asarray(w[0], np.float32), rate)


def ff(x, rate, effects, *out):
    return subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "-", "-af", effects, *out],
        input=x.astype(np.float32).tobytes(),
        stdout=subprocess.PIPE,
        check=True,
    ).stdout


def save(path, x, rate, effects):
    x = np.asarray(x, np.float32)
    ff(x / np.abs(x).max() * 0.7, rate, effects, "-ar", "44100", "-c:a", "pcm_s16le", path)


def trim(x, rate):
    i = np.flatnonzero(np.abs(x) > np.abs(x).max() * 0.02)
    return x[max(0, i[0] - int(0.02 * rate)) : i[-1] + int(0.06 * rate)]


def tight(x, rate, most=0.2):  # no pause inside a line longer than this, so that the words needn't be hurried
    w = int(0.01 * rate)
    e = np.array([np.sqrt(np.mean(x[i : i + w] ** 2)) for i in range(0, len(x) - w, w)])
    q = e < e.max() * 0.03
    keep = np.ones(len(x), bool)
    i = 0
    while i < len(q):
        j = i
        while j < len(q) and q[j]:
            j += 1
        if (j - i) * 0.01 > most:
            keep[int((i * 0.01 + most / 2) * rate) : int((j * 0.01 - most / 2) * rate)] = False
        i = max(j, i + 1)
    return x[keep]


def fit(x, rate, want):
    return np.frombuffer(
        ff(x, rate, "atempo=%.4f" % float(np.clip(len(x) / rate / want, 0.75, 1.6)), "-f", "f32le", "-"), np.float32
    )


def falling(x, rate):  # the pitch led down FALL; the voice, the words and their timing stay
    import parselmouth
    from parselmouth.praat import call
    from pitch import track

    T = len(x) / rate
    f, v = track(np.interp(np.arange(0, T, 1 / 24000), np.arange(len(x)) / rate, x).astype(float))
    t = np.arange(len(f)) * 0.005
    ok = v > 0.35
    own = np.interp(t, t[ok], 12 * np.log2(f[ok]))
    want = np.interp(t / T, [a for a, _ in FALL], [12 * np.log2(b) for _, b in FALL])
    slow = np.convolve(np.pad(own, 60, "edge"), np.ones(121) / 121, "valid")
    new = want + np.clip(own - slow, -1.5, 1.5) * 0.5  # half of the quick movements within the words
    s = parselmouth.Sound(x.astype(float), rate)
    m = call(s, "To Manipulation", 0.005, 75, 450)
    p = call("Create PitchTier", "p", 0, s.xmax)
    for a, b in zip(t[::3], new[::3]):
        if a < s.xmax:
            call(p, "Add point", float(a), float(2 ** (b / 12)))
    call([m, p], "Replace pitch tier")
    return call(m, "Get resynthesis (overlap-add)").values[0].astype(np.float32)


def main(folder, out, *more):
    raw = out + "/raw"
    os.makedirs(raw, exist_ok=True)
    if "--again" not in more:
        import torch
        from qwen_tts import Qwen3TTSModel

        torch.set_num_threads(4)
        model = Qwen3TTSModel.from_pretrained(folder, device_map="cpu", dtype=torch.float32, attn_implementation="sdpa")
        take(model, raw + "/computer.wav", **COMPUTER)
        take(model, raw + "/speech.wav", **SPEECH)
    x, rate = sf.read(raw + "/computer.wav", dtype="float32")
    save(f"{out}/{NAMES[0]}.wav", trim(x, rate), 23595, SPEAKER)  # a little lower than it was spoken
    x, rate = sf.read(raw + "/speech.wav", dtype="float32")
    c = [0] + [int(t * rate) for t in CUTS] + [len(x)]
    for n, a, b, room in zip(NAMES[1:], c, c[1:], SONG[1:]):
        y = tight(trim(x[a:b], rate), rate)
        y = falling(y, rate) if n == NAMES[1] else y
        save(f"{out}/{n}.wav", fit(y, rate, (room - 0.15) / DOWN), int(round(rate / DOWN)), HALL)


if __name__ == "__main__":
    sys.exit(__doc__) if len(sys.argv) < 3 else main(*sys.argv[1:])
