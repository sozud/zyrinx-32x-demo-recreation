"""profile.py COUNTERS.json [PROGRAM.elf NM]: where each SH-2's clocks went, and with an elf (run ares-headless with --profile) by function"""

import bisect, json, subprocess, sys

d = json.load(open(sys.argv[1]))
names = d["costs"]
syms = []
if len(sys.argv) > 3:
    for l in subprocess.run(
        [sys.argv[3], "-n", sys.argv[2]], capture_output=True, text=True, check=True
    ).stdout.splitlines():
        p = l.split()
        if len(p) == 3 and p[1] in "tTdD" and not p[2].startswith((".L", "__")):
            syms.append((int(p[0], 16), p[2]))
flips = d["flips"]
if len(flips) > 1:
    print(f"{len(flips)} pictures, {23011360 * (len(flips) - 1) / (flips[-1] - flips[0]):.1f} a second (estimate)")
r = d["rom68k"]
print(f"68000 on the cartridge: {r['reads']} reads, waited {r['waits']} of its clocks")
for i, c in enumerate(d["cpu"]):
    total = sum(c["cost"].values()) or 1
    n = c["count"]
    print(
        f"\n{'second' if i else 'main'} SH-2: {total} clocks, {n['instructions']} instructions, {total / (n['instructions'] or 1):.2f} each"
    )
    print(
        "  "
        + ", ".join(
            f"{k} {100 * v / total:.1f}%"
            for k, v in sorted(c["cost"].items(), key=lambda x: -x[1])
            if v / total > 0.0005
        )
    )
    print("  " + ", ".join(f"{k} {v}" for k, v in n.items() if v and k != "instructions"))
    if not syms:
        continue
    by = {}
    for row in c["code"]:
        k = bisect.bisect_right(syms, (row[0], "\x7f")) - 1
        f = by.setdefault(syms[k][1] if k >= 0 else "?", [0] * len(names))
        for j, v in enumerate(row[1:]):
            f[j] += v
    for f, v in sorted(by.items(), key=lambda x: -sum(x[1]))[:20]:
        top = sorted(range(len(names)), key=lambda j: -v[j])[:5]
        print(
            f"  {100 * sum(v) / total:5.1f}%  {f:24} "
            + ", ".join(f"{names[j]} {100 * v[j] / sum(v):.0f}%" for j in top if v[j])
        )
