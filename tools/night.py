#!/usr/bin/env python3
"""Writes scenes/night.txt, night.path and night.fitted from the numbers that night_fit.py keeps in build/night.  usage: night.py
What is in the scene: tools/night_scene.py (road, ground, lamps) and tools/night_things.py (sign, stub, barrier). Turns are in degrees in the path file."""

import csv, json, os, numpy as np
from tape import ROOT, snap
from night_draw import SKY, FOG
import night_scene as S

KEEP = ROOT + "/build/night/"
EVERY = 3  # night_fit.py makes shapes and colours from every third picture; the camera is solved for all


def store(back=False):  # build/night can be thrown away: scenes/night.model.json has the same numbers
    f = ROOT + "/scenes/night.model.json"
    names = ("model", "colours", "lamps")
    if back:
        d = json.load(open(f))
        os.makedirs(KEEP, exist_ok=True)
        np.save(KEEP + "path.npy", np.array(d["path"]))
        for n in names:
            json.dump(d[n], open(KEEP + n + ".json", "w"))
    else:
        d = {n: json.load(open(KEEP + n + ".json")) for n in names}
        d["path"] = np.load(KEEP + "path.npy").round(6).tolist()
        json.dump(d, open(f, "w"))


def main(PEAK=(40, 0)):
    m = json.load(open(KEEP + "model.json"))
    path = np.load(KEEP + "path.npy")
    col = json.load(open(KEEP + "colours.json"))
    F = S.faces(m)
    lift = lambda b: {0: 0, 1: 1, 3: 3, 4: PEAK[0], 5: PEAK[1], 6: 28, 7: 30, 8: 32, 9: 36}[b]
    sky = snap(SKY)
    o = [
        "# the road at night, made by tools/night.py from the tape: change it there. Metres, by the road's own marks",
        "kind world",
        "time 183.4 201.4",
        "sky " + " ".join(str(int(x)) for x in sky),
        "fog %.2f %.2f" % FOG,
        "unlit 1",
    ]
    last = None
    for n in col:  # five bits a colour: flat ones become the nearest there is, the others get half a step, because the renderer cuts the rest off
        col[n] = [int(x) for x in snap(col[n])] if n[0] not in "gp" or n == "paint" else [x + 3.5 for x in col[n]]

    def out(part, bias, c, k):
        nonlocal last
        if part != last:
            o.append("# part " + part)
            last = part
        o.append(
            f"shaded {bias}"
            + "".join("  %.3f %.3f %.3f %.0f %.0f %.0f" % (*p, *np.clip(col[x], 0, 255)) for p, x in zip(c, k))
        )

    for want in (1, 0):
        for part, flat, bias, c, k in F:
            if flat == want:
                out(part, lift(bias), c, k)
        if want:
            o.append("flat")
    z = -300
    col["slab"] = [
        28,
        28,
        28.0,
    ]  # the canyon goes on until 183.4, when its door fills the picture; then this, in the same colour, until 183.8
    out(
        "the canyon's last slab, black, close to the eye",
        0,
        [[0.12, -4, z + 5], [-0.1, 4, z + 5], [30, 4, z + 5], [30, -4, z + 5]],
        ["slab"] * 4,
    )
    o += ["# the lamps that burn, with their reflections in the lens"] + [
        "shine %.3f %.3f %.3f" % tuple(l) for l in S.lamps(m)
    ]
    o.append("path night.path")
    open(ROOT + "/scenes/night.txt", "w").write("\n".join(o) + "\n")
    new = np.array(
        [
            int(r["frame"])
            for r in csv.DictReader(open(ROOT + "/video/unique_frames.tsv"), delimiter="\t")
            if r["kind"] != "repeat"
        ]
    )
    used = np.r_[[4577, 4580, 4583, 4590], path[::EVERY, 0].astype(int)]
    o = []
    for u in used:
        o += [x / 25 for x in range(u, new[np.searchsorted(new, u + 1)])]  # with the repeats of the picture on the tape
    open(ROOT + "/scenes/night.fitted", "w").write("".join("%.2f\n" % x for x in o))
    rows = (
        [
            (t, (160 - e) / 32, 0, z, 0, 0, 0)
            for t, e in ((183.0, 70), (183.04, 59), (183.08, 49), (183.2, 22), (183.32, 5), (183.4, -12), (183.8, -12))
        ]
        + [(r[0] / 25, *r[1:4], *np.degrees(r[4:])) for r in path if r[0] / 25 < 198.62]
        + [(198.64, 0, 60, 215, 0, 60, 0)]
    )
    open(ROOT + "/scenes/night.path", "w").write("".join("%.4f %.4f %.4f %.4f %.4f %.4f %.4f\n" % r for r in rows))
    print(len(F), "faces", len(rows), "pictures")


if __name__ == "__main__":
    if not os.path.exists(KEEP + "model.json"):
        store(True)
    main()
    store()
