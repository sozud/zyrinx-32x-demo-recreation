#!/usr/bin/env python3
"""A page to say by hand which squares of Lemon's map are the same block: the map from above in its blocks of 32 x 32 points, for the chosen one the tape's pictures that show it best, with its outline, and the
squares that look most like it. Squares with the same number are the same block.
usage: voxel_label.py [MAP] [--port N]     serves http://localhost:8133 on this computer only; needs the tape. MAP: build/voxel/map.bin, or another one
Best with a map that voxel_tiles.py hasn't been through yet ("VOXL"): in one of blocks ("VOXT") those that share one are equal already.
Begins with scenes/voxel.blocks and saves review/voxel.blocks, in the same form: copy it over the other for voxel_ground.py to use it."""

import functools, json, os, re, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
import cv2, numpy as np
from scipy.ndimage import gaussian_filter
import tape

os.chdir(tape.ROOT)
args = sys.argv[1:]
PORT = int(args.pop(args.index("--port") + 1)) if "--port" in args else 8133
MAP = next((a for a in args if a[0] != "-"), "build/voxel/map.bin")
SAVE, FIRST = "review/voxel.blocks", "scenes/voxel.blocks"
N = 1024
D = (17 + 1.0625 * np.arange(140))[:, None]
OFF = (np.arange(160) * 2 + 1 - 160) / 212


def read(name):  # heights and colours of a map, in blocks or not
    raw = np.fromfile(name, np.uint8)
    pal = raw[4:388].reshape(128, 3).astype(float)
    if bytes(raw[:4]) == b"VOXL":
        m = raw[528:].view("<u2").reshape(N, N)
    elif bytes(raw[:4]) == b"VOXT":
        b = raw[528:].view("<u2")
        m = b[1027:].reshape(-1, 32, 32)[b[3:1027]].reshape(32, 32, 32, 32).swapaxes(1, 2).reshape(N, N)
        m = np.roll(m, (-int(b[1]), -int(b[0])), (0, 1))
    else:
        sys.exit(name + " is not a map")
    return (m >> 8).astype(float), pal[m & 127]


H, C = read(MAP)
cam = np.loadtxt("scenes/voxel.path")[:-1]
vid = tape.video(259.1, 277.5)
# Which part of which picture each point of the map fills: picture, z, x, column, from row, to row, step
parts = []
for f, (_, px, py, pz, yaw, pitch) in enumerate(cam[:, :6]):
    s, c = np.sin(np.radians(yaw)), np.cos(np.radians(yaw))
    z, x = np.floor(pz + D * (c - OFF * s)).astype(int) % N, np.floor(px + D * (s + OFF * c)).astype(int) % N
    y = (100 + 212 * np.radians(pitch) - 212 * (H[z, x] / 4 - py) / D).clip(0, 200)
    before = np.vstack([np.full(160, 200.0), np.minimum.accumulate(y, 0)[:-1]])
    i, j = np.nonzero(before > y)
    rows = y[i, j].round(), before[i, j].round()
    parts.append(np.c_[np.full(len(i), f), z[i, j], x[i, j], j, rows[0], rows[1], i].astype(np.int32))
parts = np.concatenate(parts)
W = np.zeros((N, N))
np.add.at(W, (parts[:, 1], parts[:, 2]), parts[:, 5] - parts[:, 4])
# From here on z goes up, as on the page: row r there is row 31 - r in voxel.blocks
H, C, W = H[::-1], C[::-1], W[::-1]
parts[:, 1] = N - 1 - parts[:, 1]
seen = W > 0


def smooth(a, s):
    return gaussian_filter(a * seen, s) / np.maximum(gaussian_filter(seen.astype(float), s), 0.05)


# What two squares are compared by: brightness, tint and height, without what changes slowly
look = [(C @ [0.3, 0.59, 0.11], 1), (C[..., 0] - C[..., 2], 0.8), (H * 2, 0.6)]
look = np.stack([(smooth(a, 0.7) - smooth(a, 9)) * seen * k for a, k in look], -1).astype(np.float32)


@functools.lru_cache(2048)
def alike(r, k):
    a, m = look[32 * r : 32 * r + 32, 32 * k : 32 * k + 32], W[32 * r : 32 * r + 32, 32 * k : 32 * k + 32] > 0.5
    found = []
    for R in range(32):
        for K in range(32):
            if (R, K) == (r, k) or (W[32 * R : 32 * R + 32, 32 * K : 32 * K + 32] > 0.5).mean() < 0.4:
                continue
            best = 0
            for z in range(32 * R - 4, 32 * R + 5, 2):  # the map may be a little out of place there
                for x in range(32 * K - 4, 32 * K + 5, 2):
                    if min(z, x) < 0 or max(z, x) > N - 32:
                        continue
                    both = m & (W[z : z + 32, x : x + 32] > 0.5)
                    if both.sum() < 330:
                        continue
                    p, q = a[both], look[z : z + 32, x : x + 32][both]
                    best = max(best, float((p * q).sum() / np.sqrt((p * p).sum() * (q * q).sum() + 1e-6)))
            if best > 0:
                found.append((round(best, 2), R, K))
    return sorted(found, reverse=True)[:8]


def views(r, k):  # up to four pictures, half a second apart, that show most of the square
    e = parts[(parts[:, 1] // 32 == r) & (parts[:, 2] // 32 == k)]
    if not len(e):
        return []
    much = np.bincount(e[:, 0], np.minimum(e[:, 5] - e[:, 4], 6), len(cam))  # near ground counts only up to a point
    left, out = much.copy(), []
    for _ in range(4):
        f = int(left.argmax())
        if left[f] < max(25, 0.12 * much.max()):
            break
        px = [[int(a) * 2, int(b), int(c - b)] for a, b, c in e[e[:, 0] == f][:, 3:6]]
        out.append(dict(f=f, t=round(float(cam[f, 0]) + 0.04, 2), px=px))
        left[max(0, f - 12) : f + 13] = 0
    return out


def load():
    labels, unsure = {}, []
    text = open(SAVE if os.path.exists(SAVE) else FIRST).read()
    for n, (kind, l) in enumerate(re.findall(r"^(same|# alone|# unsure) ([\d ]+)$", text, re.M), 1):
        q = list(map(int, l.split()))
        for k, r in zip(q[::2], q[1::2]):
            if kind == "# unsure":
                unsure.append(f"{31 - r},{k}")
            else:
                labels[f"{31 - r},{k}"] = n
    return dict(labels=labels, unsure=unsure)


def save(d):
    groups, name = {}, lambda q: "%d %d" % (int(q.split(",")[1]), 31 - int(q.split(",")[0]))
    for q, n in d["labels"].items():
        groups.setdefault(int(n), []).append(name(q))
    out = ["# Blocks that are the same: column and row of each, from x = 0 and z = 0. Made with tools/voxel_label.py"]
    out += [("same " if len(g) > 1 else "# alone ") + "  ".join(g) for _, g in sorted(groups.items())]
    if d["unsure"]:
        out.append("# unsure " + "  ".join(map(name, d["unsure"])))
    os.makedirs("review", exist_ok=True)
    open(SAVE + ".new", "w").write("\n".join(out) + "\n")
    os.replace(SAVE + ".new", SAVE)


def png(a):
    return cv2.imencode(".png", a)[1].tobytes()


low, high = np.percentile(H[seen], [1, 99])
z, x = np.nonzero(seen)
PICTURES = {
    "/map.png": png((C * np.where(seen, 1.3, 0)[..., None]).clip(0, 255).astype(np.uint8)[..., ::-1]),
    "/high.png": png(np.where(seen, ((H - low) / (high - low) * 255).clip(0, 255), 0).astype(np.uint8)),
}
BOX = [int(v) for v in (x.min(), z.min(), x.max() + 1, z.max() + 1)]


class Page(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def answer(self, b, kind="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b if isinstance(b, bytes) else json.dumps(b).encode())

    def do_GET(self):
        u = urlparse(self.path)
        a = {k: int(v[0]) for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/":
                self.answer(open("tools/voxel_label.html", "rb").read(), "text/html; charset=utf-8")
            elif u.path in PICTURES:
                self.answer(PICTURES[u.path], "image/png")
            elif u.path == "/info":
                self.answer(dict(size=N, box=BOX, **load()))
            elif u.path == "/frame.png":
                f = min(int(round((cam[a["f"], 0] + 0.04) * 25)) - 6478, len(vid) - 1)
                self.answer(png(vid[f]), "image/png")
            elif u.path in ("/views", "/alike"):
                self.answer((views if u.path == "/views" else alike)(a["r"], a["k"]))
            else:
                self.send_error(404)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        if self.path != "/save" or self.headers.get("Content-Type") != "application/json":
            return self.send_error(404)
        save(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.answer({"ok": 1})


if __name__ == "__main__":
    print(f"http://localhost:{PORT}   (stop: ctrl-C)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Page).serve_forever()
