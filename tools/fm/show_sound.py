#!/usr/bin/env python3
"""The soundtrack: build/sound/song.wav, the Furnace song laid out along the tape, and build/sound/tape.wav, the tape's own sound, if the video is there. Second 0 of both is second 0 of the tape.
usage: show_sound.py [SONG.fur]     (else track.fur, your own version, or assets/track.fur; it is only read)      needs Furnace (config.mk), ffmpeg, numpy and scipy
The tape is a row of parts of 64 rows, 11.294 s each, from 10.84 s on; assets/cues.txt says which order of the song plays in which part. Orders are the numbers Furnace shows: they move when orders are put in before them.
A song with the stand-in voices gets the film's here, if ../voices.py has cut them out of your copy. The viewer takes a new song.wav up while it runs."""

import os, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from insert import Song
from add_to_fur import pattern
import swap_voices

sys.path.insert(1, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = ROOT + "/build/sound/"
CUES = ROOT + "/assets/cues.txt"
ROW = 6 / 34
PART = 64 * ROW
FIRST = 10.8385
LEAD = 17 * ROW
OFF = 180


def cues():
    return dict(l.split("#")[0].split()[:2] for l in open(CUES) if l.split("#")[0].strip())


def main(path):
    os.makedirs(OUT, exist_ok=True)
    s = Song(path)
    c = cues()
    quiet = s.fresh
    order = lambda k: None if k == "--" else int(k, 16)
    end = "%02X" % (s.olen - 1)  # after the song's end its last order goes on, up to the end of the fade (src/ending.h)
    for k, v in c.items():
        if v != "--" and int(v, 16) >= s.olen:
            print("cues.txt: part %s wants order %s, the song ends at %s: that goes on" % (k, v, end))
            c[k] = end
    use = [order(c.get("lead", "--"))] + [order(c.get(str(n), end if n > 25 else "--")) for n in range(27)]
    table = [s.table[k] if k is not None else [quiet] * s.channels for k in use]
    stop = [pattern(ch, quiet, {0: (OFF, None, None, [])}, "silence") for ch in range(s.channels)]
    lead = use[0] is not None
    table = table if lead else table[1:]
    tmp = OUT + "laid_out.fur"
    s.write(tmp, [], [], stop, table)
    if swap_voices.whose(tmp) == "stand-ins" and swap_voices.have_film():
        swap_voices.swap(tmp, tmp, "film")
        print("the film's voice lines, from build/voices, are in")
    furnace = shutil.which(config.get("FURNACE")) or sys.exit(
        "show_sound.py: Furnace isn't there (%s). Put FURNACE = /where/it/is into local.mk; build/sound/laid_out.fur, for the ROM, is made"
        % config.get("FURNACE")
    )
    r = subprocess.run(
        [furnace, "-console", "-loops", "0", "-output", OUT + "raw.wav", tmp], capture_output=True, text=True
    )
    if not os.path.exists(OUT + "raw.wav"):
        sys.exit(r.stdout[-800:] + r.stderr[-800:])
    ff = lambda *a: subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *a], check=True)
    form = ["-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", "-map_metadata", "-1", "-fflags", "+bitexact"]
    ff(
        "-i",
        OUT + "raw.wav",
        "-af",
        "aresample=44100,adelay=%dS:all=1" % round((FIRST - (LEAD if lead else 0)) * 44100),
        *form,
        OUT + "new.wav",
    )
    os.replace(OUT + "new.wav", OUT + "song.wav")
    os.remove(OUT + "raw.wav")
    if not os.path.exists(OUT + "tape.wav") and os.path.exists(ROOT + "/video/original_hirmu.wmv"):
        ff(
            "-i",
            ROOT + "/video/original_hirmu.wmv",
            "-vn",
            "-af",
            "aresample=44100:async=1:first_pts=0,volume=-5dB",
            *form,
            OUT + "tape.wav",
        )  # as loud as Furnace's output
    subprocess.run([sys.executable, ROOT + "/tools/notice.py"])  # the voices in it may be others now
    print(
        "build/sound/song.wav: parts "
        + " ".join(["lead"] * lead + ["%02X" % k if k is not None else "--" for k in use[1:]])
    )


if __name__ == "__main__":
    main(
        sys.argv[1]
        if len(sys.argv) > 1
        else next(p for p in (ROOT + "/track.fur", ROOT + "/assets/track.fur") if os.path.exists(p))
    )
