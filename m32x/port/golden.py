"""golden.py DIR SCENE...: prints the C lines for `golden` in main.c: for each scene which picture the self-test draws, and the sums of its eight bands of 25
rows as build/demo draws them. All as compare.py does it: the ROM must show the same, bit for bit."""

import os, subprocess, sys

root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
out = os.path.abspath(sys.argv[1])
W, H, BANDS = 320, 200, 8
# swirl: every step from the first on has to be made, so an early one. sega: before it goes dark, which needs the picture from before. The others in their middle
AT = {"swirl": 120, "sega": 250}
print("#define GOLDEN \\")
for s in sys.argv[2:]:
    times = open(f"{out}/{s}.times").read().split()
    tick = AT.get(s, len(times) // 2)
    raw = out + "/golden.raw"
    subprocess.run(
        [
            "build/demo",
            "--dump-smooth" + "-loop" * (os.environ.get("ENDING") == "loop"),
            f"scenes/{s}.txt",
            raw,
            times[tick],
        ],
        cwd=root,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    p = open(raw, "rb").read()
    os.remove(raw)
    sums = []
    for b in range(BANDS):
        h = 0
        for i in range(b * W * H // BANDS * 3, (b + 1) * W * H // BANDS * 3, 3):
            h = ((h << 1 | h >> 31) + (p[i] >> 3 | p[i + 1] >> 3 << 5 | p[i + 2] >> 3 << 10)) & 0xFFFFFFFF
        sums.append(h)
    print("    {%d, {%s}}, \\" % (tick, ", ".join("0x%x" % h for h in sums)))
print()
