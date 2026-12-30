"""The second road as a line: heading, slope and bank (how far it leans in the curve) at points along it. Shared by turn_place.py and turn.py"""

import numpy as np
from scipy.interpolate import PchipInterpolator

FROM = np.array([-34.3, 0, -28.5])
NODE = np.arange(-20, 311, 15.0)
FINE = np.arange(-20, 310, 1.0)  # FROM: where the road leaves the crossing


def line(turn, slope, bank=None):
    h = PchipInterpolator(NODE, turn)(FINE)
    g = PchipInterpolator(NODE, slope)(FINE)
    d = np.stack([np.sin(h) * np.cos(g), np.sin(g), np.cos(h) * np.cos(g)], 1)
    P = np.cumsum(d, 0) - d
    P = P - P[20] + FROM
    R = np.stack([np.cos(h), 0 * h, -np.sin(h)], 1)
    if bank is not None:
        b = PchipInterpolator(NODE, bank)(FINE)[:, None]
        R = R * np.cos(b) + np.cross(d, R) * np.sin(b)  # leaning about the road's own direction
    return P, R, h


def road_line(st):  # -> a function: along s, o to the right of the middle, up
    P, R, _ = line(np.array(st["turn"]), np.array(st["slope"]), np.array(st["bank"]) if "bank" in st else None)
    at = lambda A, s: np.stack([np.interp(s, FINE, A[:, i]) for i in range(3)], -1)
    return lambda s, o=0, up=0: (
        at(P, s) + at(R, s) * np.asarray(o)[..., None] + np.array([0, 1, 0]) * np.asarray(up)[..., None]
    )
