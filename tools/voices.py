#!/usr/bin/env python3
"""Cuts the song's voice lines out of your own copy of THX 1138 into build/voices/NAME.wav (mono, 16 bits).

The film's sound is not part of this project, only the times are. They are seconds into the director's cut
as on the 1080p Blu-ray (5312.3 s, 24000/1001 pictures a second, English 5.1), good to about 0.02 s. Another
rip of that release may start earlier or later: find "My time is yours" (a computer voice, 577.66 s here) and
give the difference as --offset. A 25 pictures a second copy (PAL) runs 4% faster, which no offset can mend.
Needs Python 3 and ffmpeg (with ffprobe), nothing else."""

import argparse, array, os, subprocess, sys, wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LENGTH = 5312.3  # of the release the times are for
# name, scene, start, end, words. Each cut lies in a pause. A scene's clips share one gain, so 4 and 5, which meet in a pause, can be joined without a step.
# On the tape (video/original_hirmu.wmv) the words are lower and slower: 1 by a semitone (1.06 times as long), the others by two (1.12). Where they start there:
#   1 at 7.9 s;  2 at 68.1, 203.9, 214.7, 225.8 and 237.1 s;  3 at 72.6 s, its second sentence at 76.5;  4 at 78.6 s, going straight on into 5
LINES = [
    (
        "1_my_time_is_yours",
        "computer",
        577.50,
        580.30,
        "My time is yours.",
    ),  # the computer says it again, in another take, at 1008.4: the tape has this one
    ("2_new_unity", "SEN", 3132.35, 3134.60, "We need a new unity."),
    ("3_discourages_dissent", "SEN", 3135.30, 3139.66, "And not a unity which discourages dissent. We need dissent,"),
    ("4_creative_dissent", "SEN", 3140.36, 3142.42, "but we need a creative dissent."),
    (
        "5_harmonious_chorus",
        "SEN",
        3142.42,
        3149.90,
        "Our voices are not raised in any harmonious chorus, but our differences are differences of emphasis",
    ),  # the words start at 3143.4; the tape leaves out "rather than of fundamentals"
]
PEAK, MOST = (
    10 ** (-3 / 20),
    10 ** (12 / 20),
)  # the loudest point of a scene's clips goes to -3 dB, but nothing is raised by more than 12 dB


def probe(film, what):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", what, "-of", "default=nw=1:nk=1", film],
        capture_output=True,
        text=True,
    )
    if r.returncode or not r.stdout.strip():
        sys.exit(f"voices.py: cannot read the sound of {film}\n{r.stderr}")
    return r.stdout.split()[0]


def cut(film, start, end, rate, mono):  # floats; decoding begins a second early, so that the decoder has settled
    early = min(1, start)
    r = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-ss",
            f"{start - early:.3f}",
            "-t",
            f"{end - start + early + 1:.3f}",
            "-i",
            film,
            "-map",
            "0:a:0",
            "-af",
            f"{mono},aresample={rate},atrim=start_sample={round(early * rate)}:end_sample={round(early * rate) + round((end - start) * rate)}",
            "-f",
            "f32le",
            "-c:a",
            "pcm_f32le",
            "-",
        ],
        capture_output=True,
    )
    x = array.array("f", r.stdout)
    if sys.byteorder == "big":
        x.byteswap()
    if r.returncode or len(x) != round((end - start) * rate):
        sys.exit(f"voices.py: no sound at {start:.2f} to {end:.2f} s of {film}\n{r.stderr.decode()}")
    return x


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("film", help="your copy of the film (quote the path)")
    p.add_argument(
        "--offset",
        type=float,
        default=0,
        metavar="S",
        help="seconds to add to every time, if your copy runs later (default 0)",
    )
    p.add_argument("--rate", type=int, default=44100, help="samples a second (default 44100)")
    p.add_argument("--out", default=ROOT + "/build/voices", help="folder for the clips (default build/voices)")
    a = p.parse_args()
    length = float(probe(a.film, "format=duration"))
    if abs(length - LENGTH) > 2:
        print(
            f"voices.py: this copy is {length:.1f} s long, not {LENGTH}: the times may not fit, see --help",
            file=sys.stderr,
        )
    # the voices are in the centre channel alone; a copy without one gets a plain downmix
    mono = (
        "pan=mono|c0=FC" if int(probe(a.film, "stream=channels")) in (3, 5, 6, 7, 8) else "aformat=channel_layouts=mono"
    )
    clips = [cut(a.film, s + a.offset, e + a.offset, a.rate, mono) for _, _, s, e, _ in LINES]
    peak = {}
    for (_, scene, *_), x in zip(LINES, clips):
        peak[scene] = max(peak.get(scene, 1e-9), max(x), -min(x))
    os.makedirs(a.out, exist_ok=True)
    for (name, scene, s, e, words), x in zip(LINES, clips):
        gain = min(PEAK / peak[scene], MOST)
        y = array.array("h", (round(v * gain * 32767) for v in x))
        if sys.byteorder == "big":
            y.byteswap()
        with wave.open(f"{a.out}/{name}.wav", "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(a.rate)
            w.writeframes(y.tobytes())
        print(f"{a.out}/{name}.wav  {e - s:.2f} s  {words}")
