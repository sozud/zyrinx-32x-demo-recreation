#!/usr/bin/env python3
"""The plants, stones and lamps of Lemon's landscape put in their places by hand: on the tape's pictures each is dragged to where it stands and to its size. Two or three pictures of each, near and far, are
enough; between them its place is worked out from the camera and shown dashed.
usage: voxel_place.py [--port N]     serves http://localhost:8134 on this computer only; needs the tape and build/voxel (make tape). Begins with the things of scenes/voxel.txt
       voxel_place.py --solve        works out where on the map each thing stands that was set in two pictures or more, and prints it as lines for scenes/voxel.txt
Saved in review/sprites.json: for each thing and picture the foot (x, y) and the height, in points of the 320 x 200 picture."""

import json, os, re, shutil, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cv2, numpy as np
from scipy.optimize import least_squares
import tape

os.chdir(tape.ROOT)
SAVE = "review/sprites.json"
PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8134
text = open("scenes/voxel.txt").read()
HIGH = {k: float(h) for k, h in re.findall(r"^picture (\S+) \S+ \S+ (\S+)", text, re.M)}
THINGS = [(k, *map(float, v)) for k, *v in re.findall(r"^thing (\S+) (\S+) (\S+) \S+ *# (\S+)", text, re.M)]
path = np.loadtxt("scenes/voxel.path")[:-1]
# x, z, height, direction (0: along x) and how far the horizon is from the middle of the picture
CAM = np.c_[path[:, 1], path[:, 3], path[:, 2], np.radians(90 - path[:, 4]), 212 * np.radians(path[:, 5])]


def seen(f, w, high):  # foot and height in picture f of a thing that stands at w = x, z, height of the ground
    x, z, y, way, up = CAM[f]
    a, b, c, s = w[0] - x, w[1] - z, np.cos(way), np.sin(way)
    d = max(a * c + b * s, 1)
    return np.array([160 + 212 * (a * s - b * c) / d, 100 + up - 212 * (w[2] - y) / d, 212 * high / d])


def back(f, k, high):  # the other way round
    x, z, y, way, up = CAM[f]
    d = 212 * high / k[2]
    s = (k[0] - 160) * d / 212
    c, n = np.cos(way), np.sin(way)
    return np.array([x + d * c + s * n, z + d * n - s * c, y - (k[1] - 100 - up) * d / 212])


def solve(keys, high, size):  # size: how much the height counts beside the place
    start = np.mean([back(f, k, high) for f, k in keys], 0)
    off = lambda w: np.concatenate([(seen(f, w, high) - k) * [1, 1, size] for f, k in keys])
    s = least_squares(off, start, loss="soft_l1", x_scale=[1, 1, 0.2])
    miss = np.median([np.hypot(*(seen(f, s.x, high) - k)[:2]) for f, k in keys])
    return s.x, miss


def ground():  # heights of the map, in blocks or not
    raw = np.fromfile("build/voxel/map.bin", np.uint8)
    b = raw[528:].view("<u2")
    if bytes(raw[:4]) == b"VOXL":
        return (b.reshape(1024, 1024) >> 8) / 4
    m = b[1027:].reshape(-1, 32, 32)[b[3:1027]].reshape(32, 32, 32, 32).swapaxes(1, 2).reshape(1024, 1024)
    return (np.roll(m, (-int(b[1]), -int(b[0])), (0, 1)) >> 8) / 4


def report():
    H, sizes = ground(), {}
    for t in json.load(open(SAVE))["tracks"]:
        keys = [(int(f), np.array(k, float)) for f, k in t["keys"].items()]
        if len(keys) < 2:
            if keys:
                print(f"# {t['spr']}: set in one picture only, at {path[keys[0][0], 0] + 0.04:.2f} s")
            continue
        w, miss = solve(keys, HIGH[t["spr"]], 0.3)
        x, z = w[:2] % 1024
        foot = w[2] - H[int(z), int(x)]
        print(f"thing {t['spr']} {x:.1f} {z:.1f} {foot:.2f}   # {w[2]:.2f}", end="")
        print(f"     {len(keys)} pictures, {miss:.1f} points off" if miss > 2 else "")
        # The size by itself, from the place alone: only if the pictures are from different distances
        far = [212 * HIGH[t["spr"]] / k[2] for _, k in keys]
        if max(far) > 1.3 * min(far):
            w, _ = solve(keys, HIGH[t["spr"]], 0.02)
            sizes.setdefault(t["spr"], []).extend(k[2] / seen(f, w, HIGH[t["spr"]])[2] for f, k in keys)
    for k, v in sizes.items():
        print(f"# {k}: set {np.median(v):.2f} times as high as in the scene ({len(v)} pictures)")


def picture(name):  # in colour, clear where nothing is; as a PNG
    a = np.fromfile(f"build/voxel/{name}.bin", np.uint8)
    w, h = map(int, a[4:8].view("<u2"))
    a = a[8:].reshape(h, w)
    pal = np.fromfile("build/voxel/map.bin", np.uint8)[4:388].reshape(128, 3)
    png = cv2.imencode(".png", np.dstack([pal[a & 127][..., ::-1], np.where(a < 128, 255, 0).astype(np.uint8)]))[1]
    return png.tobytes(), dict(id=name, name="", w=w, h=h, high=HIGH[name])


def serve():
    pictures = {k: picture(k) for k in HIGH}
    vid = tape.video(259.1, 277.5)
    info = dict(
        sprites=[p[1] for p in pictures.values()],
        known=[dict(spr=k, w=w) for k, *w in THINGS],
        t=(path[:, 0] + 0.04).round(2).tolist(),
        cam=CAM.round(5).tolist(),
    )

    class Page(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def answer(self, b, kind="application/json", code=200):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            p = self.path.split("?")[0]
            if p == "/":
                return self.answer(open("tools/voxel_place.html", "rb").read(), "text/html; charset=utf-8")
            if p == "/info":
                return self.answer(json.dumps(info).encode())
            if p == "/saved":
                return self.answer(open(SAVE, "rb").read() if os.path.exists(SAVE) else b"null")
            if p.startswith("/s/") and p[3:] in pictures:
                return self.answer(pictures[p[3:]][0], "image/png")
            if p.startswith("/f/") and p[3:].isdigit() and int(p[3:]) < len(path):
                f = min(int(round(info["t"][int(p[3:])] * 25)) - 6478, len(vid) - 1)
                return self.answer(cv2.imencode(".png", vid[f])[1].tobytes(), "image/png")
            self.answer(b"{}", code=404)

        def do_POST(self):
            if self.path != "/save" or self.headers.get("Content-Type") != "application/json":
                return self.answer(b"{}", code=404)
            d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            os.makedirs("review", exist_ok=True)
            if os.path.exists(SAVE):
                if json.load(open(SAVE)).get("rev", 0) != d.get("rev", 0):  # made anew meanwhile by somebody else
                    return self.answer(b"{}", code=409)
                if time.time() - os.path.getmtime(SAVE) > 300:
                    shutil.copy(SAVE, SAVE[:-5] + time.strftime("-%d%H%M.json"))
            open(SAVE + ".new", "w").write(json.dumps(d))
            os.replace(SAVE + ".new", SAVE)
            self.answer(b'{"ok":1}')

    print(f"http://localhost:{PORT}   (stop: ctrl-C)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Page).serve_forever()


if __name__ == "__main__":
    report() if "--solve" in sys.argv else serve()
