"""youtube.py IN.mp4 OUT.mp4 [--height 720] [--from S] [--to S]: a video of m32x/port/movie.py made ready for YouTube.
Cuts off the self-test before the show and the report and speed test after it, and takes the 320 x 240 points round the
picture, each 3 x 3 large for 720 lines (6 x 6 for --height 1440). The rate stays the console's, 59.92 or 49.70 a second.
Encoded as https://support.google.com/youtube/answer/1722171 asks for; the bits go by quality, as it allows.
Needs ffmpeg."""

import argparse, re, subprocess, sys

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("video")
p.add_argument("out")
p.add_argument("--height", type=int, default=720, help="a multiple of 240")
p.add_argument("--from", type=float, dest="start", help="second to start at, if it isn't found")
p.add_argument("--to", type=float, dest="end", help="second to stop at")
a = p.parse_args()
if a.height % 240:
    sys.exit("--height: a multiple of 240, or the points don't all get the same size")

probe = subprocess.run(
    "ffprobe -v error -select_streams v -show_entries stream=width,height,r_frame_rate -of csv=p=0".split() + [a.video],
    capture_output=True,
    text=True,
    check=True,
).stdout.strip()
w, h, rate = probe.split(",")
w, h = int(w) // 4, int(h) // 4  # movie.py makes every point 4 x 4
top = {(353, 243): 3, (353, 294): 30}.get((w, h))  # NTSC, PAL: the 240 lines with the picture in the middle
if top is None:
    sys.exit(f"{w} x {h} points: not a video of movie.py")
fps = int(rate.split("/")[0]) / int(rate.split("/")[1])
small = f"scale={w}:{h}:flags=neighbor:in_color_matrix=bt601"

if a.start is None or a.end is None:
    # black between the parts: the first long one is after the self-test; the last two are before the report and, 30 s later, before the speed test
    log = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", a.video, "-an", "-vf"]
        + [small + ",blackdetect=d=0.3:pix_th=0.02:pic_th=0.9999", "-f", "null", "-"],
        capture_output=True,
        text=True,
    ).stderr
    black = [tuple(map(float, m)) for m in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)]
    first = next((b for b in black if b[1] - b[0] > 1.5), None)
    if a.start is None:
        if not first or not 5 < first[0] < 15:
            sys.exit("can't find the end of the self-test: use --from")
        a.start = first[1] - 1
    if a.end is None:
        if len(black) < 3 or not 28 < black[-1][0] - black[-2][1] < 33:
            sys.exit("can't find the report after the show: use --to")
        a.end = black[-2][1] - 0.1
length = a.end - a.start
print(f"from {a.start:.2f} to {a.end:.2f} s: {int(length // 60)}:{length % 60:04.1f}", flush=True)

n = a.height // 240
picture = (
    f"{small},format=gbrp,crop=320:240:17:{top},scale={320 * n}:{240 * n}:flags=neighbor:out_color_matrix=bt709:out_range=tv,"
    "format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
)
subprocess.run(
    ["ffmpeg", "-v", "error", "-y", "-ss", f"{a.start:.4f}", "-t", f"{length:.4f}", "-i", a.video]
    + ["-vf", picture, "-af", f"afade=t=out:st={length - 0.3:.3f}:d=0.3"]
    # High Profile, closed groups of half a second, two B frames, BT.709, 48 kHz stereo at 384 kbit/s, index in front, no edit list
    + "-c:v libx264 -profile:v high -preset veryfast -crf 8 -bf 2 -x264-params b-pyramid=0 -b_strategy 0 -flags +cgop -sc_threshold 0".split()
    + ["-g", str(round(fps / 2)), "-keyint_min", str(round(fps / 2))]
    + "-color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv".split()
    + "-c:a aac -b:a 384k -ar 48000 -ac 2 -use_editlist 0 -movflags +faststart+negative_cts_offsets".split()
    + [a.out],
    check=True,
)
