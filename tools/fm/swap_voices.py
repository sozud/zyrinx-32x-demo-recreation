#!/usr/bin/env python3
"""The song with other voice lines, at the same places: the film's, cut from your own copy by ../voices.py, or the stand-ins of assets/voices. Only the five samples change, and their names:
"voice: ..." is the film's, "stand: ..." a stand-in; tools/notice.py goes by that. IN is only read, and OUT must be a new file.
usage: swap_voices.py IN.fur OUT.fur film|stand-ins      (needs numpy and scipy)
show_sound.py puts the film's lines into a song with stand-ins by itself, if build/voices has all five."""

import os, struct, sys, wave, zlib
import numpy as np
from scipy.signal import resample

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from voices_to_fur import CLIPS, ROOT, clip

FILM, STANDINS = ROOT + "/build/voices", ROOT + "/assets/voices"


def have_film():
    return all(os.path.exists(f"{FILM}/{c[0]}.wav") for c in CLIPS)


def samples(
    d,
):  # the lines in a song's bytes: whose, which, where the name is, where the sound is, how many, bytes each
    at = 0
    while (at := d.find(b"SMP2", at)) >= 0:
        e = d.index(0, at + 8)
        name = d[at + 8 : e].decode("latin1")
        n = struct.unpack_from("<I", d, e + 1)[0]
        b = d[e + 13] // 8
        k = [i for i, c in enumerate(CLIPS) if c[1][6:] == name[6:]]
        if name[:6] in ("voice:", "stand:") and k and n:
            yield name[:6], k[0], at + 8, at + 8 + struct.unpack_from("<I", d, at + 4)[0] - n * b, n, b
        at += 8


def whose(path):
    d = open(path, "rb").read()
    s = {q[0] for q in samples(d if d[:4] == b"-Fur" else zlib.decompress(d))}
    return "stand-ins" if "stand:" in s else "film" if s else None


def standin(
    path, old
):  # 7350 samples a second and two between each two, as voices_to_fur.py does it; as loud as what was there
    with wave.open(path) as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float)
        rate = w.getframerate()
    m = round(len(x) * 22050 / rate / 3)
    x = np.interp(np.arange(m * 3) / 3, np.arange(m), resample(x, m))
    loud = lambda v: np.sqrt(np.mean(v[np.abs(v) > np.abs(v).max() * 0.05] ** 2))
    x *= min(loud(old) / loud(x), 32000 / np.abs(x).max())
    k = min(len(old), len(x))
    y = np.zeros(len(old))
    y[:k] = x[:k]
    q = min(k, 1800)
    y[k - q : k] *= np.linspace(1, 0, q)
    return y


def swap(src, dst, to):
    raw = open(src, "rb").read()
    d = bytearray(raw if raw[:4] == b"-Fur" else zlib.decompress(raw))
    done = 0
    for _, k, name, p, n, b in list(samples(bytes(d))):
        c = CLIPS[k]
        if to == "film":
            y = np.zeros(n)
            x = np.frombuffer(clip(f"{FILM}/{c[0]}.wav", *c[2:])[0], "<i2")
            y[: min(n, len(x))] = x[:n]
        else:
            y = standin(
                f"{STANDINS}/{c[0]}.wav",
                np.frombuffer(bytes(d[p : p + n * b]), "<i2" if b == 2 else "i1").astype(float)
                * (1 if b == 2 else 256),
            )
        d[p : p + n * b] = (
            y.round().astype("<i2").tobytes() if b == 2 else (y / 256).round().clip(-127, 127).astype("i1").tobytes()
        )
        d[name : name + 6] = b"voice:" if to == "film" else b"stand:"
        done += 1
    assert done == len(CLIPS), "%d of the five lines are in %s" % (done, src)
    open(dst, "wb").write(zlib.compress(bytes(d)))


if __name__ == "__main__" and len(sys.argv) == 4 and os.path.exists(sys.argv[2]):
    sys.exit(
        "swap_voices.py: %s is there already, and nothing here writes over a song. Choose another name" % sys.argv[2]
    )
if __name__ == "__main__" and sys.argv[3:] == ["film"] and not have_film():
    sys.exit(
        "swap_voices.py: the film's lines aren't in build/voices yet: make voices FILM=\"/path/to/your copy\" cuts them out of your copy"
    )
if __name__ == "__main__":
    swap(*sys.argv[1:]) if len(sys.argv) == 4 and sys.argv[3] in ("film", "stand-ins") else sys.exit(__doc__)
