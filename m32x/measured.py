"""measured.py NUMBERS TIMING.bin...: a real 32X's answers beside ares's. NUMBERS: typed from the photos of the speed test, a line
for each: its number, its value as shown (hundredths of a clock); and for each page a line 'sum' and the six digits below.
TIMING.bin: build/m32x/timing-fast.bin and so on, which check.py leaves behind; the names come from the first."""

import os, re, struct, sys

PAGE = 66  # as in timing.c


def ares(file):
    b, r = open(file, "rb").read(), []
    for i in range(0, len(b), 32):
        if not b[i]:
            break
        t, n = struct.unpack(">II", b[i + 24 : i + 32])
        r.append((b[i : i + 24].split(b"\0")[0].decode(), t * 800 // n))
    return r


runs = [ares(f) for f in sys.argv[2:]]
names = [n for n, _ in runs[0]]
seen, sums = {}, []
for k, line in enumerate(open(sys.argv[1]), 1):
    line = line.split("#")[0].strip()
    if not line:
        continue
    m = re.fullmatch(r"(sum|\d{1,3})\s+(\d{1,6})", line, re.I)
    if not m:
        sys.exit(f"line {k}: not understood: {line}")
    if m[1].lower() == "sum":
        sums.append(int(m[2]))
    elif int(m[1]) in seen or int(m[1]) >= len(names):
        sys.exit(f"line {k}: number {m[1]} twice, or there is no such one")
    else:
        seen[int(m[1])] = int(m[2])
bad = 0
for p in range(0, len(names), PAGE):
    here = range(p, min(p + PAGE, len(names)))
    missing = [i for i in here if i not in seen]
    if missing:
        print(f"page {p // PAGE + 1}: missing {missing}")
        bad = 1
    elif p // PAGE >= len(sums):
        print(f"page {p // PAGE + 1}: no sum")
        bad = 1
    elif sum(seen[i] * (i - p + 1) for i in here) % 1000000 != sums[p // PAGE]:
        print(f"page {p // PAGE + 1}: a digit is wrong, the sum doesn't fit")
        bad = 1
tags = [os.path.basename(f).removeprefix("timing-").removesuffix(".bin") for f in sys.argv[2:]]
print(f"clocks each, loop included\n{'':28}{'32X':>9}" + "".join(f"{t:>9}" for t in tags))
for i, name in enumerate(names):
    if i in seen:
        print(f"{i:3} {name:24}{seen[i] / 100:9.2f}" + "".join(f"{r[i][1] / 100:9.2f}" for r in runs))
sys.exit(bad)
