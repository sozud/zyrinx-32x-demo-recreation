"""The road at night as named things. model: a dictionary of numbers, kept in build/night/model.json; faces(model) makes the faces of it, night.py writes them
into scenes/night.txt. Metres; the road runs along z, its own dashes give the scale."""

import numpy as np

NODE = 13.8
KNOTS = NODE * np.arange(-1, 19)
Z = np.array([-6, 6, 18, 30, 42, 54, 66, 78, 90, 102, 114, 126, 137, 147.6, 167.5, 178, 190, 199, 207.0])
CROSS = 13  # the side road on the left lies between stations 13 and 14; the world ends at 207, seen from 198.2 s on
OFF = np.array([7.8, 13, 20, 29, 40, 55, 75.0])
COLS = len(OFF)
PEAKS = ["pyramid left", "dark hill right"]


def start(t2):  # from the first fit of lamps, kerbs and dashes
    m = dict(
        rx=[t2.get(f"rx{i}", 0.0) for i in range(20)],
        ry=[t2.get(f"ry{i}", 0.0) for i in range(20)],
        pairs=[t2[n] for n in "ABCDEF"],
        lamp_x=t2["Lx"],
        lamp_y=t2["H"],
        pole_x=t2["Px"],
        pole_y=9.3,
        pole_w=0.55,
        inner=6.8,
        dash=t2["dash"],
        a0=t2["a0"],
        e=t2["e"],
        dash_len=t2["len"],
        dash_w=0.42,
        up=[[t2.get(f"y{n}{s}", 0.0) for s in "LR"] for n in "ABCDEF"],
    )
    m["off"] = np.tile(OFF, (2, len(Z), 1)).tolist()
    m["h"] = np.tile([0, 0.3, 0.8, 1.5, 2.5, 4, 6.0], (2, len(Z), 1)).tolist()
    m["dz"] = np.zeros((2, len(Z), COLS)).tolist()
    return m


def road(m, x, y, z):
    z = np.asarray(z, float)
    return np.stack([x + np.interp(z, KNOTS, m["rx"]), y + np.interp(z, KNOTS, m["ry"]), z], -1)


def stations(m):
    z = Z.copy()
    z[[CROSS, CROSS + 1]] = m.get("cross", z[[CROSS, CROSS + 1]])
    return z


def ground(m):
    s = np.array([-1, 1])[:, None, None]
    zz = stations(m)[None, :, None] + np.array(m["dz"])
    return road(m, s * np.array(m["off"]), np.array(m["h"]), zz)


def box(a, b, wide, deep):  # a beam from a to b; wide: across, in the picture's plane, deep: along the road
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    n = np.array([-d[1], d[0], 0])
    n = n / np.linalg.norm(n) * wide / 2
    e = np.array([0, 0, deep / 2])
    c = [p + s * n + t * e for p in (a, b) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return [[c[i], c[(i + 1) % 4], c[(i + 1) % 4 + 4], c[i + 4]] for i in range(4)] + [
        [c[4], c[5], c[6], c[7]],
        [c[0], c[1], c[2], c[3]],
    ]


def faces(m):  # (thing, lies on the ground, bias, corners, the name of the colour of each corner)
    o = []
    add = lambda part, flat, bias, c, col: o.append(
        (part, flat, bias, [np.asarray(p, float) for p in c], [col] * len(c) if isinstance(col, str) else col)
    )
    G = ground(m)
    w = m["inner"]
    Z = stations(m)
    n = len(Z)
    zz = np.unique(np.r_[KNOTS[(KNOTS > Z[0]) & (KNOTS < Z[-1])], Z])
    L, R = road(m, -w - 0.6, 0, zz), road(m, w + 0.6, 0, zz)  # reaches under the kerbs
    for i in range(len(zz) - 1):
        add("road", 1, 0, [L[i], L[i + 1], R[i + 1], R[i]], "road")
    for s, name in ((0, "left"), (1, "right")):
        E = road(m, (-w, w)[s], 0, Z)
        for i in range(n - 1):
            if s == 0 and i == CROSS:
                continue
            k = [np.r_[E[i][:3]], E[i + 1], G[s, i + 1, 0], G[s, i, 0]]
            add(f"kerb {name}", 1, 1, k, ["road", "road", f"g{s}.{i + 1}.0", f"g{s}.{i}.0"])
            for j in range(COLS - 1):
                add(
                    f"ground {name}",
                    0,
                    0,
                    [G[s, i, j], G[s, i + 1, j], G[s, i + 1, j + 1], G[s, i, j + 1]],
                    [f"g{s}.{i}.{j}", f"g{s}.{i + 1}.{j}", f"g{s}.{i + 1}.{j + 1}", f"g{s}.{i}.{j + 1}"],
                )
    for i, k in enumerate(
        m.get("peaks", [])
    ):  # hills that stand by themselves: a top, five corners halfway down, five at the foot
        k = road(m, *np.array(k).T)
        r = 5
        for a in range(r):
            b = (a + 1) % r
            c = [f"p{i}.{x}" for x in range(11)]
            add(PEAKS[i], 0, 4 + i, [k[0], k[1 + a], k[1 + b]], [c[0], c[1 + a], c[1 + b]])
            add(PEAKS[i], 0, 4 + i, [k[1 + a], k[6 + a], k[6 + b], k[1 + b]], [c[1 + a], c[6 + a], c[6 + b], c[1 + b]])
    a, b = CROSS, CROSS + 1
    q = np.array([0, 0, 1.0])
    E = road(m, -w, 0, Z[[a, b]])
    for j in range(COLS - 1):
        p, r, s_, t = G[0, a, j], G[0, b, j], G[0, b, j + 1], G[0, a, j + 1]
        add("side road", 1, 0, [p + q, r - q, s_ - q, t + q], "road")
        add("side road's kerbs", 1, 1, [p, p + q, t + q, t], [f"g0.{a}.{j}", "road", "road", f"g0.{a}.{j + 1}"])
        add("side road's kerbs", 1, 1, [r - q, r, s_, s_ - q], ["road", f"g0.{b}.{j}", f"g0.{b}.{j + 1}", "road"])
    add("side road", 1, 0, [E[0] + q, E[1] - q, G[0, b, 0] - q, G[0, a, 0] + q], "road")
    for i, z in [(i, m["a0"] + m["dash"] * i) for i in range(-1, 11)] + [
        (i + 11, m["e"] + m["dash"] * i) for i in range(4)
    ]:
        if z > Z[-1] - 0.5:
            continue
        e = np.minimum([z, z + m["dash_len"]], Z[-1])
        A, B = road(m, -m["dash_w"] / 2, 0.0, e), road(m, m["dash_w"] / 2, 0.0, e)
        add(f"dash {i + 1}", 1, 3, [A[0], A[1], B[1], B[0]], "dash")
    for i, z in enumerate(m["pairs"]):
        for s, name in ((-1, "left"), (1, "right")):
            up = m["up"][i][(s + 1) // 2]
            foot = road(m, s * m["pole_x"], m["foot"][i][(s + 1) // 2] if "foot" in m else 0, z)
            top = road(m, s * m["pole_x"], m["pole_y"] + up, z)
            tip = road(m, s * m["arm"][0], m["arm"][1] + up, z)
            for c in box(foot, top, m["pole_w"], m["pole_w"]) + box(
                road(m, s * (m["pole_x"] + 0.2), m["arm"][2] + up, z), tip, m["arm"][3], m["pole_w"]
            ):
                add(f"lamp {i + 1} {name}", 0, 8, c, "black")
    if "extra" in m:
        from night_things import things

        things(m, add)
    return o


def lamps(m):
    return [
        road(m, s * m["lamp_x"], m["lamp_y"] + m["up"][i][(s + 1) // 2], z)
        for i, z in enumerate(m["pairs"][:4])
        for s in (-1, 1)
    ] + ([] if "extra" not in m else __import__("night_things").lights(m))


def mesh(F):  # triangles for night_draw.py: corners, corner numbers, bias, colour numbers, the colours' names
    V, T, B, G, names = [], [], [], [], {}
    for part, flat, bias, c, col in F:
        k = len(V)
        V += c
        g = [names.setdefault(x, len(names)) for x in col]
        for t in ((0, 1, 2), (0, 2, 3))[: len(c) - 2]:
            T.append([k + i for i in t])
            G.append([g[i] for i in t])
            B.append(1 + 0.0015 * bias)
    return np.array(V, np.float32), np.array(T, np.int32), np.array(B, np.float32), np.array(G, np.int32), list(names)
