#!/usr/bin/env python3
"""Writes scenes/notice.txt, a card for the six seconds before the first scene that says what in this build is a stand-in, or takes it away if nothing is.
usage: notice.py [FOLDER]     (this project). Run by make, by m32x/port/Makefile, and by whatever makes pictures or the song. Needs nothing but Python 3
Pictures: build/standins.txt has the fingerprint of every file tools/placeholders.py made; one that has changed since is no stand-in any more.
Voices: by the names of the samples in build/sound/laid_out.fur, from which song.wav and the ROM's music are made: "voice: ..." is the film's, "stand: ..." a stand-in."""

import hashlib, os, re, struct, sys, zlib

SCENE = {"canyonsix4": "canyon", "hall": "hall", "corridor": "corridor", "voxel": "desert"}


def pictures(root):
    found = set()
    of = {
        n: k
        for k in SCENE
        if k != "voxel"
        for w, n in re.findall(r"^(tile|palette) (\S+)", open(f"{root}/scenes/{k}.txt").read(), re.M)
    }
    p = root + "/build/standins.txt"
    for l in (
        open(p) if os.path.exists(p) else ()
    ):  # not the palettes: the canyon's comes from the repository and is the same with and without the tape
        sha, name = l.split()
        f = root + "/build/" + name
        if name[-4:] != ".pal" and os.path.exists(f) and hashlib.sha1(open(f, "rb").read()).hexdigest() == sha:
            found.add(SCENE["voxel" if name.startswith("voxel/") else of[os.path.splitext(os.path.basename(name))[0]]])
    return [s for s in SCENE.values() if s in found]


def voices(root):  # "film", "stand-ins", "none" (a song without the lines), or "no song"
    p = root + "/build/sound/laid_out.fur"
    if not os.path.exists(p):
        return "no song"
    d = open(p, "rb").read()
    d = d if d[:4] == b"-Fur" else zlib.decompress(d)
    at = 0
    names = set()
    while (at := d.find(b"SMP2", at)) >= 0:
        e = d.index(0, at + 8)
        n = d[at + 8 : e]
        at += 8
        if n[:6] in (b"voice:", b"stand:") and struct.unpack_from("<I", d, e + 1)[0]:
            names.add(n[:6])
    return "stand-ins" if b"stand:" in names else "film" if names else "none"


def card(where, voice):
    text = []
    if where:
        text.append(
            ("No textures from the Zyrinx tape:", "using fallback textures")
            if len(where) == len(SCENE)
            else ("Fallback textures, not the tape's:", ", ".join(where))
        )
    if voice != "film":
        text.append(
            {
                "stand-ins": ("No THX 1138 samples:", "using fallback voices"),
                "none": ("No THX 1138 samples:", "the voice lines are left out"),
                "no song": ("No soundtrack in this build:", "playing without sound"),
            }[voice]
        )
    if not text:
        return ""
    y = 99 - 24 * len(text)
    t = 0.3
    out = ["# made by tools/notice.py: what in this build is a stand-in", "kind card", "time 0 6", "sky 26 22 22"]
    for pair in text:
        for k, l in enumerate(pair):
            out.append(f"line {t:.2f} -1 {y + 20 * k} 0 {l}")
            t += len(l) / 30 + 0.1
        y += 58
    return "\n".join(out) + "\n"


def main(root):
    where, voice = pictures(root), voices(root)
    new = card(where, voice)
    p = root + "/scenes/notice.txt"
    old = open(p).read() if os.path.exists(p) else ""
    if new != old:
        if new:
            open(p, "w").write(new)
        else:
            os.remove(p)
    print("stand-ins: pictures " + (", ".join(where) or "none") + "; voices: " + voice, file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
