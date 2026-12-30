"""check.py ARES ROM DIR: runs the timing ROM on ares's own clocks and on ours, with the lowest and the highest documented waits,
and compares with what the manuals say. The numbers below come from the manuals, not from the emulator."""

import struct, subprocess, sys

ares, rom, out = sys.argv[1:4]
# HW: Sega 32X Hardware Manual p. 77-78, waits + 2 clocks. HI: Sega 32X H/W Information p. 3. TB: 32X Technical Bulletin 32.
# SH: Hitachi SH7604 manual, section. PM: Hitachi SH7600 Programming Manual, section.
FAST = dict(rom=8, fbRead=7, arbIdle=1, arbBusy=1, arbBack=1)
SLOW = dict(rom=17, fbRead=14, arbIdle=3, arbBusy=2, arbBack=2)
FLAT = dict(FAST, sdramFlat=1)
L = 0.5  # the loop itself: dt, bf = 4 clocks for 8 accesses


def both(length):  # two SH-2s at once: the bus is never idle, both transfers and both handovers
    return lambda p: 2 * length(p) + p["arbBusy"] + p["arbBack"]


line = lambda p: 12 if p.get("sdramFlat") else 10  # same row open
closed = lambda p: 12 if p.get("sdramFlat") else 12  # row closed by the other SH-2, and precharged for it
E = {
    "nop": (1.25, "PM 8.3"),
    "branch bf": (4, "PM 8.3: 3 when taken"),
    "branch bf/s": (4, "PM 8.3: 2 and the slot"),
    "jsr rts": (10, "PM 8.3"),
    "load at 4n": (4.5, "PM 8.4"),
    "load at 4n+2": (5.5, "PM 8.4: 1 more"),
    "load then use": (3.5, "PM 8.5: 1 more"),
    "divide": (lambda p: (46, 52), "SH 10.3: 39, and three accesses"),
    "sdram long raw": (lambda p: 2 + L + line(p), "SH 7.5.6; HW: 12"),
    "sdram word raw": (lambda p: 2 + L + line(p), "the same: always 8 words"),
    "sdram long new row": (lambda p: 2 + L + 12, "SH 7.5.6; HW: 12"),
    "sdram write long": (lambda p: 4.1 if p.get("sdramFlat") else 2.5, "SH 7.5.6: 1 a word; HW: 2"),
    "sdram write word": (2.5, "SH 7.5.6, 7.11.2"),
    "sdram write slow": (8.5, "SH 7.11.2: written while the CPU goes on"),
    "cart word raw": (lambda p: 2 + L + p["rom"], "HW: 8 to 17"),
    "cart long raw": (lambda p: 2 + L + 2 * p["rom"], "HW: two words"),
    "fb read word": (lambda p: 2 + L + p["fbRead"], "HW: 7 to 14"),
    "fb read long": (lambda p: 2 + L + 2 * p["fbRead"], "HW: two words"),
    "fb write word": (5, "HW, HI: 5 with the FIFO full"),
    "fb write long": (10, "HW, HI: two words"),
    "fb write slow": (8.5, "HW: 3 with room, CPU goes on"),
    "fb write 4 read 1": (
        lambda p: 4 * 3 + 4 * 2 + p["fbRead"] + 1 + 1 + L,
        "HW Supplement 1 p. 4: the read waits for the FIFO",
    ),
    "system register": (5.5, "HW: 3"),
    "vdp register": (9.5, "HW: 7"),
    "palette read": (9.5, "HW: 7 at least"),
    "dma register": (4.5, "TB: 3"),
    "timer register": (12.5, "TB: 11"),
    "dma cart sdram": (lambda p: 8 * p["rom"] + (17 if p.get("sdramFlat") else 9), "HW, SH 9.3: 8 words in, 8 out"),
    "dma sdram fb": (lambda p: line(p) + 8 * 5 - 8, "HW, HI"),
    "read sdram hit": (2.5, "SH 8: no bus"),
    "read cart hit": (2.5, "SH 8: no bus"),
    "read sdram miss": (lambda p: 2 + L + line(p), "SH 7.5.6; HW: 12"),
    "read cart miss": (lambda p: 2 + L + 8 * p["rom"], "HW: 8 words"),
    "read sdram raw": (lambda p: 2 + L + line(p), "SH 7.5.6"),
    "read cart raw": (lambda p: 2 + L + 2 * p["rom"], "HW"),
    "code sdram hit": (1, "SH 8"),
    "code cart hit": (1, "SH 8"),
    "code sdram miss": (lambda p: 1 + line(p) / 8, "SH 7.5.6"),
    "code cart miss": (lambda p: 1 + p["rom"], "HW"),
    "code sdram raw": (lambda p: 1 + line(p) / 2, "SH 7.5.6"),
    "code cart raw": (lambda p: 1 + p["rom"], "HW"),
    "write sdram": (lambda p: 4.1 if p.get("sdramFlat") else 2.5, "SH 7.11.2; HW: 2"),
    "write fb": (5, "HW"),
}
BOTH = {
    "read sdram miss": both(closed),
    "read cart miss": both(lambda p: 8 * p["rom"]),
    "read sdram raw": both(closed),
    "read cart raw": both(lambda p: 2 * p["rom"]),
    "code cart miss": lambda p: both(lambda p: 8 * p["rom"])(p) / 8,
    "code sdram raw": lambda p: both(closed)(p) / 2,
    "code cart raw": lambda p: both(lambda p: 2 * p["rom"])(p) / 2,
    "write fb": lambda p: max(2 * 5, both(lambda p: 3)(p)),  # the FIFO lets a word out every 5 clocks, whoever wrote it
}


def run(tag, args):
    file = f"{out}/timing-{tag}.bin"
    r = subprocess.run(
        [ares, rom, "--frames", "3000", "--until", "0x2602fff4=0x444f4e45", "--mem", "0x06030000,16384," + file] + args,
        capture_output=True,
        text=True,
    )
    if r.returncode:
        sys.exit(f"{tag}: {r.stdout}{r.stderr}")
    b = open(file, "rb").read()
    d = {}
    for i in range(0, len(b), 32):
        if not b[i]:
            break
        t, n = struct.unpack(">II", b[i + 24 : i + 32])
        d[b[i : i + 24].split(b"\0")[0].decode()] = t * 8 / n
    return d


sets = lambda p: [x for k, v in p.items() for x in ("--set", f"{k}={v}")]
runs = [
    run("before", []),
    run("fast", ["--timed"] + sets(FAST)),
    run("default", ["--timed"]),
    run("slow", ["--timed"] + sets(SLOW)),
    run("flat", ["--timed"] + sets(FLAT)),
]
print(
    f"clocks each, loop included\n{'':24}{'ares':>8}{'lowest':>9}{'expected':>9}{'highest':>9}{'expected':>9}{'flat':>8}{'expected':>9}   source"
)
bad = checked = 0


def expect(e, p):
    v = e(p) if callable(e) else e
    return v if isinstance(v, tuple) else (v, v)


for name in runs[0]:
    e = E.get(name)
    part = name.rsplit(" ", 1)
    if not e and len(part[-1]) == 2 and part[-1] == "1r":
        e = E.get(part[0])
    if not e and part[-1] in ("2r", "sr") and part[0] in BOTH:
        e = (BOTH[part[0]], "both: two transfers, two handovers")
    if not e and part[-1][-1] == "r" and part[0].endswith("hit"):
        e = E[part[0]]
    row, marks = f"{name:24}{runs[0][name]:8.2f}", ""
    for r, p in ((runs[1], FAST), (runs[3], SLOW), (runs[4], FLAT)):
        row += f"{r[name]:9.2f}" if p is not FLAT else f"{r[name]:8.2f}"
        if not e:
            row += f"{'-':>9}"
            continue
        lo, hi = expect(e[0], p)
        row += f"{(lo + hi) / 2:9.2f}"
        checked += 1
        # refresh takes 7 of 360 clocks (2 %), more for whoever waits for the bus
        if not lo - 0.06 * lo - 0.1 <= r[name] <= hi * 1.06 + 0.2:
            marks += " <-- " + ("lowest" if p is FAST else "highest" if p is SLOW else "flat")
            bad += 1
    print(row + "   " + (e[1] if e else "") + marks)
print(f"{checked} checked, {bad} off")
sys.exit(bad > 0)
