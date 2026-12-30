"""The single things by the night road: the sign and the stub, the row of marks across the mouth of the side road, and the lit barrier at the end."""

import numpy as np
import night_scene as S


def start(m):
    m.update(
        extra=1,
        stub=[-7.9, 108, 1.1],
        sign=[-7.7, 148.8, 3.9, 0.62],
        marks=[-5.9, 149.7, 2.2, 1.3, 156.3],
        light=[-0.15, 0.32],
        cross=[147.6, 162.5],
        board=[0.35, 190.4, 1.7, 2.15, 0.5],
        foot=[[0, 0] for _ in range(6)],
    )
    h = np.array(m["h"])
    o = np.array(m["off"])
    st = lambda z: int(np.argmin(np.abs(S.Z - z)))
    h[0, st(114)] = [0, 1.5, 6, 14, 8, 6, 6]
    h[0, st(102)] = [0, 0.3, 1, 3, 5, 6, 6]
    h[0, st(126)] = [0, 0.3, 1, 3, 4, 6, 6]
    h[1, st(102)] = [0, 0.5, 1, 4, 14, 10, 8]
    for z, k in ((178, 0.5), (190, 0.8), (202, 1), (214, 1), (226, 1), (240, 1)):
        h[0, st(z)] = np.array([0, 1, 4, 11, 20, 24, 24]) * k
    m["h"] = h.tolist()
    return m


def board(m):  # the barrier's own axes: right edge minus left edge is six metres
    x, z, top, up, low = m["board"]
    tilt = m.get("board_tilt", 0)
    return lambda a, y, d=0: S.road(m, x + a, y + tilt * a, z + d)


def things(m, add):
    x, z, h = m["stub"]
    for c in S.box(S.road(m, x, -0.2, z), S.road(m, x, h, z), 0.5, 0.5):
        add("stub", 0, 6, c, "black")
    x, z, y, r = m["sign"]
    for c in S.box(S.road(m, x, -0.3, z), S.road(m, x, y, z), 0.16, 0.16)[:4]:
        add("sign", 0, 6, c, "black")
    a = np.arange(8) * np.pi / 4 + np.pi / 8
    k = [S.road(m, x + r * np.cos(t), y + r * np.sin(t), z) for t in a]
    add("sign", 0, 7, k[:4], "black")
    add("sign", 0, 7, [k[0], k[3], k[4], k[7]], "black")
    add("sign", 0, 7, k[4:], "black")
    x, z, step, l, far = m["marks"]
    for i in range(3):
        a = [S.road(m, x + s, 0, z + step * i + t) for s, t in ((-0.12, 0), (-0.12, l), (0.12, l), (0.12, 0))]
        add("marks at the side road", 1, 3, a, "dash")
    for a, b in ((x - 0.2, -14), (-14, -24), (-24, -40)):
        add(
            "side road's own line",
            1,
            3,
            [S.road(m, p, 0, far + q) for p, q in ((a, -0.08), (a, 0.08), (b, 0.08), (b, -0.08))],
            "dash",
        )
    p = board(m)
    _, _, top, up, low = m["board"]
    w = 2.99
    add("barrier", 0, 8, [p(-w, low), p(-w, top), p(w, top), p(w, low)], "board")
    add("barrier", 0, 8, [p(-w, top), p(-w, up), p(w, up), p(w, top)], "paint")
    for i in range(4):
        t = -w + 0.15 + 1.39 * i
        add(
            f"stripe {i + 1}",
            0,
            9,
            [p(t, top, -0.02), p(t + 0.72, top, -0.02), p(min(t + 1.69, w), low, -0.02), p(t + 0.97, low, -0.02)],
            "paint",
        )
    for x in (-2.05, 2.05):
        add("barrier's legs", 0, 8, [p(x - 0.27, -0.5), p(x - 0.27, low), p(x + 0.27, low), p(x + 0.27, -0.5)], "leg")


def lights(m):
    p = board(m)
    return [p(x + m["light"][0], m["board"][2] + m["light"][1], -0.1) for x in (-2.085, -0.695, 0.695, 2.085)]
