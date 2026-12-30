"""movie.py ARES ROM NM ELF OUT.mp4 [options for ARES]: plays the ROM without a window and makes a video of it: every frame of the television
(59.92 a second), each picture on the screen for as long as the 32X took for the next one, with the sound of the FM, PSG and PWM chips mixed as ares does it.
The rates are the emulator's, with clock counts from the manuals (--timed); nobody has compared them with a real 32X.
Needs ffmpeg, and ares with --video (emu/README.md). It runs slower than real time; the video doesn't."""

import os, re, subprocess, sys, tempfile

ares, rom, nm, elf, out = sys.argv[1:6]
extra = sys.argv[6:]
RATE = 48000
FPS = "59.92"
sym = {
    q[2]: int(q[0], 16)
    for q in (
        l.split() for l in subprocess.run([nm, elf], capture_output=True, text=True, check=True).stdout.splitlines()
    )
    if len(q) == 3
}
with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(out))) as d:
    r = subprocess.run([ares, rom, "--frames", "20", "--video", d + "/probe"], capture_output=True, text=True)
    w, h = map(int, re.search(r"video: (\d+)x(\d+)", r.stderr).groups())
    os.remove(d + "/probe")
    pipe = d + "/video"
    os.mkfifo(pipe)
    enc = subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{w}x{h}",
            "-r",
            FPS,
            "-i",
            pipe,
            "-c:v",
            "libx264rgb",
            "-preset",
            "ultrafast",
            "-qp",
            "0",
            d + "/raw.mkv",
        ],
        stdin=subprocess.DEVNULL,
    )
    until = (
        []
        if "--frames" in extra
        else ["--frames", "60000", "--until", "0x%x=0x444f4e45" % sym.get("_over", sym["_finished"])]
    )
    r = subprocess.run(
        [ares, rom, "--timed", *until, "--video", pipe, *extra],
        env=dict(os.environ, SOUNDPCM=d + "/s"),
        capture_output=True,
        text=True,
    )
    print(r.stdout.strip().split("\n")[-1], flush=True)
    if enc.wait():
        sys.exit("ffmpeg failed")
    for n in ("fm", "psg", "pwm"):
        print(n, "%.2f s" % (os.path.getsize(d + "/s." + n) / 4 / (1 if n == "psg" else 2) / RATE))
    a = [
        x
        for n, c in (("fm", 2), ("psg", 1), ("pwm", 2))
        for x in ("-f", "f32le", "-ar", str(RATE), "-ac", str(c), "-i", d + "/s." + n)
    ]
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            d + "/raw.mkv",
            *a,
            "-filter_complex",
            f"[0:v]scale={w * 4}:{h * 4}:flags=neighbor,format=yuv420p[v];[2:a]pan=stereo|c0=c0|c1=c0[p];[1:a][p][3:a]amix=inputs=3:normalize=0,alimiter=limit=0.98:level=0[a]",
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "17",
            "-c:a",
            "aac",
            "-b:a",
            "224k",
            "-movflags",
            "+faststart",
            out,
        ],
        check=True,
    )
print(out, "%.1f MB" % (os.path.getsize(out) / 1e6))
