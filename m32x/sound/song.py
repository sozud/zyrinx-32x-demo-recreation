# A Furnace song (.fur) for the player in play.c.  python3 song.py SONG.fur OUT.bin [little]
# Drums: up to four Generic PCM DACs behind the FM and PSG channels. Their samples go into OUT's folder as drums.bin, for the SH-2 (../port/mix.s).
# Format: Furnace's papers/format.md and newIns.md. What the player can't do stops the conversion with a message: nothing is left out silently.
import math, os, struct, sys, zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import voice

PROBLEMS = []


def stop(text):
    sys.exit("song.py: " + text)


def problem(text):
    if text not in PROBLEMS:
        PROBLEMS.append(text)


class Reader:
    def __init__(self, data, at):
        self.d, self.at = data, at

    def take(self, n):
        if self.at + n > len(self.d):
            stop("the file ends too early")
        self.at += n
        return self.d[self.at - n : self.at]

    def __call__(self, f):
        v = struct.unpack("<" + f, self.take(struct.calcsize("<" + f)))
        return v[0] if len(v) == 1 else v

    def text(self):
        e = self.d.index(0, self.at)
        t = self.d[self.at : e]
        self.at = e + 1
        return t.decode("utf-8", "replace")


CLOCK = 315e6 / 88  # NTSC colour clock, as in Furnace
YM = CLOCK * 15 / 7
SCALED = ({3}, {3}, {3}, {3}, {2, 3}, {1, 2, 3}, {1, 2, 3}, {0, 1, 2, 3})  # the operators we hear, by algorithm
DETUNE = (7, 6, 5, 0, 1, 2, 3, 4)
# Furnace's compatibility flags: what the player does. (name, value); None: makes no difference here
FLAGS1 = [
    ("limit slides", 0),
    ("linear pitch", 2),
    ("loop modality", 2),
    ("proper noise layout", None),
    ("wave duty is volume", None),
    ("reset macro on porta", None),
    ("legacy volume slides", 0),
    ("compatible arpeggio", 0),
    ("note off resets slides", 1),
    ("target resets slides", 1),
    ("arpeggio inhibits portamento", None),
    ("wack algorithm macro", None),
    ("broken shortcut slides", None),
    ("ignore duplicate slides", 0),
    ("stop portamento on note off", 0),
    ("continuous vibrato", 0),
    ("broken DAC mode", 0),
    ("one tick cut", 0),
    ("instrument change during porta", 1),
    ("0000 resets the note", 1),
]
FLAGS2 = [
    ("broken speed selection", 0),
    ("no slides on first tick", 0),
    ("next row reset arp pos", 0),
    ("ignore jump at end", 0),
    ("buggy portamento after slide", 0),
    ("new ins affects envelope", None),
    ("ExtCh state is shared", None),
    ("ignore DAC mode change", None),
    ("E1/E2 priority", None),
    ("new Sega PCM", None),
    ("f-num/block pitch slides", None),
    ("SN duty resets phase", None),
    ("pitch macro is linear", None),
    ("pitch slide speed", "slide"),
    ("old octave boundary", 0),
    ("no OPN2 DAC volume", None),
    ("new volume scaling", 1),
    ("volume macro lingers", None),
    ("broken outVol", None),
    ("E1/E2 stop on same note", None),
    ("broken porta after arp", None),
    ("SN periods under 8 are 1", 0),
    ("cut/delay policy", 2),
    ("0B/0D treatment", 0),
    ("automatic system name", None),
    ("disable sample macro", None),
    ("broken outVol 2", None),
    ("old arpeggio strategy", None),
]
FLAGS3 = [
    ("broken portamento during legato", None),
    ("broken macro during note off", None),
    ("pre note", None),
    ("no new DPCM", None),
    ("new note resets arp", 0),
    ("volume scaling rounds up", None),
    ("legacy always set volume", 0),
    ("legacy sample offset", None),
]


def flags(r, names, out):
    for name, want in names:
        v = r("B")
        if want == "slide":
            out["slide"] = v
        elif name == "volume macro lingers":
            out[name] = v
        elif want is not None and v != want:
            problem("compatibility flag '%s' is %d; the player only knows %d" % (name, v, want))


def block(data, at, name):
    r = Reader(data, at)
    if r.take(4) != name:
        stop("no %s block at %d" % (name.decode(), at))
    n = r("I")
    return Reader(data[: at + 8 + n], at + 8)


def read(path):
    data = open(path, "rb").read()
    if data[:2] == b"\x78\x9c" or data[:16] != b"-Furnace module-":
        data = zlib.decompress(data)
    if data[:16] != b"-Furnace module-":
        stop("not a Furnace song")
    version, _, info = struct.unpack("<HHI", data[16:24])
    s = {}
    if version < 200:
        stop("format version %d; save it again with a newer Furnace" % version)
    if data[info : info + 4] != b"INFO":
        stop(
            "format version %d has a new layout ('%s'); this reads the one with INFO"
            % (version, data[info : info + 4].decode("latin1"))
        )
    r = block(data, info, b"INFO")
    base, _, _, s["arp"], s["hz"], s["rows"], length, _, _, ins, waves, samples, pats = r("BBBBfHHBBHHHI")
    s["timebase"] = base + 1
    chips = [c for c in r.take(32) if c]
    r.take(64)
    flagptr = r("32I")
    first = 2 if chips[:2] == [0x83, 0x03] else 1
    s["drums"] = len(chips) - first
    s["rate"] = []
    if first == 1 and chips[:1] != [0x02] or chips[first:] != [0xC0] * s["drums"] or s["drums"] > 4:
        stop(
            "chips %s; the player knows YM2612 + PSG, 10 channels, and after them up to four Generic PCM DACs"
            % " ".join("%02x" % c for c in chips)
        )
    chans = 10 + s["drums"]
    for p in flagptr[first : len(chips)]:
        f = dict(l.split("=") for l in block(data, p, b"FLAG").text().split("\n") if "=" in l) if p else {}
        s["rate"].append(int(f.get("rate", 44100)))
    for p in flagptr[:first]:
        if p:
            for line in block(data, p, b"FLAG").text().split("\n"):
                k, _, v = line.partition("=")
                if k in ("clockSel", "customClock", "noPhaseReset", "noEasyNoise") and v not in (
                    "0",
                    "false",
                    "0.0",
                    "0.000000",
                ):
                    problem("chip setting %s" % line)
    s["name"], _ = r.text(), r.text()
    s["tuning"] = r("f")
    flags(r, FLAGS1, s)
    point = lambda n: [r("I") for _ in range(n)]
    s["ins at"] = r.at
    pins, _, psam = point(ins), point(waves), point(samples)
    s["at"] = r.at
    ppat = point(pats)
    s["orders"] = [list(r.take(length)) for _ in range(chans)]
    s["columns at"] = r.at
    columns = r.take(chans)
    r.take(2 * chans)
    for _ in range(2 * chans):
        r.text()
    r.text()
    r("f")
    flags(r, FLAGS2, s)
    s["tempo"] = r("HH")
    r.text()
    r.text()
    if r("B"):
        problem("more than one subsong")
    r.take(3)
    for _ in range(6):
        r.text()
    s["loud"] = [r("fff")[0] for _ in chips][first:]
    n = r("I")
    r.take(4 * n + 1)
    flags(r, FLAGS3, s)
    n = r("B")
    s["speeds"] = list(r.take(16)[:n])
    s["grooves"] = r("B")
    if not 1 <= n <= 16:
        stop("a speed pattern of %d" % n)
    s["patterns"] = {}
    for p in ppat:
        b = block(data, p, b"PATN")
        sub, ch, index = b("BBH")
        b.text()
        if sub:
            continue
        rows = [None] * s["rows"]
        row = 0
        while row < 256:
            m = b("B")
            if m == 255:
                break
            if m & 128:
                row += (m & 127) + 2
                continue
            few = b("B") if m & 32 else m >> 3 & 3
            many = b("B") if m & 64 else 0
            note = b("B") if m & 1 else None
            i = b("B") if m & 2 else None
            v = b("B") if m & 4 else None
            mask = few | many << 8
            fx = []
            for c in range(8):
                e = b("B") if mask >> 2 * c & 1 else None
                x = b("B") if mask >> 2 * c + 1 & 1 else None
                if e is not None and c < columns[ch]:
                    fx.append((e, x or 0))
            if row < s["rows"] and (note is not None or i is not None or v is not None or fx):
                rows[row] = (note, i, v, fx)
            row += 1
        s["patterns"][ch, index] = rows
    s["ins"] = [instrument(data, p) for p in pins]
    s["samples"] = [sample(data, p) for p in psam] if s["drums"] else []
    return s


def sample(data, at):
    b = block(data, at, b"SMP2")
    o = {"name": b.text()}
    n, _, o["rate"] = b("III")
    depth = b("B")
    b.take(3)
    loop = b("ii")
    b.take(16)
    speech = o["name"].startswith(("voice:", "stand:")) and o["rate"] == 3 * voice.RATE
    o["bad"] = (
        "is not in 8 bits" if depth != 8 and not (speech and depth == 16) else "has a loop" if loop[0] >= 0 else None
    )
    d = o["data"] = b.take(n * depth // 8) if depth in (8, 16) else b""
    if (
        speech and not o["bad"]
    ):  # to 7350 Hz and 4 bits; `data` is then what the SH-2 makes of it. Only for a voice that is heard: it takes seconds

        def speak():
            o["packed"] = voice.pack(
                struct.unpack("<%dh" % n, d)[::3] if depth == 16 else voice.third([(x ^ 128) - 128 << 8 for x in d])
            )
            o["data"] = bytes(x ^ 128 for x in voice.unpack(*o["packed"]))
            del o["speak"]

        o["speak"] = speak  # 16 bits: voices_to_fur.py made them from 7350 Hz
    return o


def instrument(data, at):
    r = block(data, at, b"INS2")
    _, kind = r("HH")
    o = {"name": "", "type": kind, "macros": [], "fm": None}
    while r.at < len(r.d):
        code = r.take(2)
        if code == b"EN":
            break
        f = Reader(r.d, r.at + 2)
        n = r("H")
        f.d = r.d[: r.at + n]
        r.take(n)
        if code == b"NA":
            o["name"] = f.text()
        elif code == b"FM":
            o["fm"] = f
        elif code == b"SM":
            o["sample"] = f("H")
        elif code in (b"MA", b"O1", b"O2", b"O3", b"O4"):
            head = f("H")
            while f.at < len(f.d):
                at = f.at
                kind = f("B")
                if kind == 255:
                    break
                count, loop, rel, mode, open_, delay, speed = f("7B")
                f.at = at + head
                form = "Bbhi"[open_ >> 6]
                o["macros"].append(
                    (
                        kind if code == b"MA" else code.decode(),
                        loop,
                        rel,
                        mode,
                        open_ & 63,
                        delay,
                        speed,
                        [f(form) for _ in range(count)],
                    )
                )
    return o


def registers(ops, alg, fb, fms, ams, enable):  # ops: in the file's order: mult dt tl rs ar am dr kvs d2r sl rr ssg
    regs = [[] for _ in range(7)]
    scale = 0
    for i, (mult, dt, tl, rs, ar, am, dr, kvs, d2r, sl, rr, ssg) in enumerate(ops):
        on = enable >> i & 1
        for r, v in enumerate(
            (DETUNE[dt] << 4 | mult, tl if on else 127, rs << 6 | ar, am << 7 | dr, d2r, sl << 4 | rr, ssg)
        ):
            regs[r].append(v)
        if on and (kvs == 1 or kvs == 2 and i in SCALED[alg]):
            scale |= 1 << i
    mask = (enable & 1) | (enable >> 2 & 1) << 1 | (enable >> 1 & 1) << 2 | (enable & 8)
    return bytes(sum(regs, []) + [fb << 3 | alg, 0xC0 | ams << 4 | fms, mask << 4, scale])


# Furnace's sound for notes without an instrument
DEFAULT = registers(
    [
        (5, 5, 42, 0, 31, 0, 8, 2, 0, 15, 3, 0),
        (1, 5, 48, 0, 31, 0, 4, 2, 0, 11, 1, 0),
        (1, 0, 18, 0, 31, 0, 10, 2, 0, 15, 4, 0),
        (1, 0, 2, 0, 31, 0, 9, 2, 0, 15, 9, 0),
    ],
    0,
    4,
    0,
    0,
    15,
)


def macros(ins, n):  # an instrument's macros as song.h has them
    out = b""
    what = "instrument %02X '%s'" % (n, ins["name"])
    used = [m for m in ins["macros"] if m[7]]
    if len(used) > 4:
        problem(what + " has more than 4 macros")
    for kind, loop, rel, mode, kindof, delay, speed, vals in sorted(used, key=lambda m: str(m[0])):
        if kind not in (0, 1, 2, 4):
            problem(what + " has a macro the player does not know: %s" % kind)
            continue
        if kindof & 6:
            problem(what + ": only macros that are lists of values")
            continue
        if not speed:
            problem(what + ": a macro with speed 0")
            continue
        if kind == 1:
            vals = [0x4000 | v & 0xFF if (v >> 30 & 1) != (v < 0) else v for v in vals]  # a fixed note
        if (
            min(vals) < -0x4000
            or max(vals) > 0x7FFF
            or kind == 0
            and min(vals) < 0
            or kind == 2
            and not 0 <= min(vals) <= max(vals) <= 3
        ):
            problem(what + ": a macro goes too far")
            continue
        out += struct.pack(
            "8B",
            kind,
            len(vals),
            loop,
            rel,
            (mode == 1) * (kind == 4) | 2 * (kind == 0 and LINGER[0]) | 4 * (kindof >> 3 & 1),
            delay,
            speed,
            0,
        ) + b"".join(struct.pack(END[0] + "h", v) for v in vals)
    return struct.pack(END[0] + "h", len(used)) + out if used else b""


END, LINGER = [">"], [0]


def patch(ins, n):
    what = "instrument %02X '%s'" % (n, ins["name"])
    if not ins["fm"]:
        print("song.py: note: " + what + " has no FM sound: an FM channel plays Furnace's default one with it")
        return DEFAULT
    if ins["type"] != 1:
        problem(what + " is not an FM (OPN) one")
        return DEFAULT
    f = ins["fm"]
    count, a, b, c, d = f("5B")
    ops = []
    if count & 15 != 4:
        problem(what + " has %d operators" % (count & 15))
        return DEFAULT
    if d & 15:
        problem(what + " has a fixed block")
    for _ in range(4):
        x = f("8B")
        ops.append(
            (
                x[0] & 15,
                x[0] >> 4 & 7,
                x[1] & 127,
                x[2] >> 6,
                x[2] & 31,
                x[3] >> 7,
                x[3] & 31,
                x[4] >> 5 & 3,
                x[4] & 31,
                x[5] >> 4,
                x[5] & 15,
                x[6] & 15,
            )
        )
    return registers(ops, a >> 4 & 7, a & 7, b & 7, b >> 3 & 3, count >> 4)


EFFECTS = (
    0x00,
    0x01,
    0x02,
    0x03,
    0x04,
    0x09,
    0x0A,
    0x0B,
    0x0D,
    0x0F,
    0x10,
    0x11,
    0x12,
    0x13,
    0x14,
    0x15,
    0x16,
    0x20,
    0xE5,
    0xEC,
    0xED,
)


def convert(s, end):
    used, index, orders = [], {}, []
    for ch in range(10):
        if any(any(s["patterns"].get((ch, o), ())) for o in s["orders"][ch]):
            used.append(ch)
    if not used:
        stop("the song is empty")
    ins = [DEFAULT]
    patched = {}
    moved = {}
    END[0] = end
    LINGER[0] = s["volume macro lingers"]
    for o in range(len(s["orders"][0])):
        for ch in used:
            n = s["orders"][ch][o]
            rows = s["patterns"].get((ch, n), [None] * s["rows"])
            out = bytearray()
            empty = 0

            def blank():
                nonlocal empty
                while empty:
                    k = min(empty, 128)
                    out.append(127 + k)
                    empty -= k

            for at, row in enumerate(rows):
                where = "order %02X, channel %d, row %d: " % (o, ch + 1, at)
                if row:
                    note, i, v, fx = row
                    if note is not None and note > 182:
                        problem(where + "note %d" % note)
                        note = None
                    if i is not None:
                        if i >= len(s["ins"]):
                            problem(where + "no instrument %02X" % i)
                            i = None
                        elif ch < 6:
                            patched[i] = patched.get(i) or patch(s["ins"][i], i)
                        if ch == 5 and "sample" in s["ins"][i]:
                            problem(
                                where
                                + "instrument %02X '%s' would play a sample through the YM2612"
                                % (i, s["ins"][i]["name"])
                            )
                    if i is not None:
                        moved[i] = moved.get(i) or macros(s["ins"][i], i)
                    late = [x for e, x in fx if e == 0xED and x]
                    fx = [(0xED, x) for x in late[-1:]] + [q for q in fx if q[0] != 0xED]
                    if v is not None and v > (127 if ch < 6 else 15):
                        problem(where + "volume %02X" % v)
                        v = 0
                    for e, x in fx:
                        if e not in EFFECTS or e == 0x20 and ch < 6 or e == 0x10 and ch > 5:
                            problem(where + "effect %02X%02X" % (e, x))
                        if e in (9, 15) and s["grooves"]:
                            problem(where + "effect %02X%02X with grooves" % (e, x))
                        if e == 13 and x >= s["rows"]:
                            problem(where + "effect 0D%02X goes past the end of the pattern" % x)
                    if note is None and i is None and v is None and not fx:
                        row = None
                if not row:
                    empty += 1
                    continue
                blank()
                out.append((note is not None) | (i is not None) << 1 | (v is not None) << 2 | len(fx) << 3)
                if note is not None:
                    out.append({180: 254, 181: 255, 182: 253}.get(note, None) or max(note - 60, 0))
                if note is not None and note < 60:
                    problem(where + "a note below C-0")
                if i is not None:
                    out.append(i)
                if v is not None:
                    out.append(v)
                for e in fx:
                    out += bytes(e)
            blank()
            out = bytes(out)
            orders.append(index.setdefault(out, len(index)))
    if len(index) > 255:
        problem("%d different patterns, 255 at most" % len(index))
    if not 1 <= s["hz"] <= 1000:
        stop("%g Hz" % s["hz"])
    if not 1 <= s["tempo"][0] <= 1023 or not 1 <= s["tempo"][1] <= 1023:
        problem("virtual tempo %d/%d" % s["tempo"])
    drums, sounds = drumtrack(s)
    if PROBLEMS:
        stop(
            "not supported yet:\n  "
            + "\n  ".join(PROBLEMS[:20])
            + ("\n  and %d more" % (len(PROBLEMS) - 20) if len(PROBLEMS) > 20 else "")
        )
    for i in range(max(patched, default=-1) + 1):
        ins.append(patched.get(i, DEFAULT))
    # timer A counts steps of 144 clocks, 1024 at most
    period = YM / 144 / s["hz"]
    steps = math.ceil(period / 1023)
    period = round(period / steps * 65536)
    tuning = min(max(s["tuning"], 400), 500)
    tone = lambda x: s["tuning"] * 2 ** ((x + 384) / 1536) * 9440540 / YM
    if tuning != s["tuning"]:
        stop("a tuning of %g" % s["tuning"])
    fm = [round(tone(x) * 65536) for x in range(1536)]
    div = CLOCK / 64 / (s["tuning"] / 16)
    psg = [round(div / 2 ** ((x + 384) / 1536) * 65536) for x in range(1536)] if used[-1] > 5 else []
    easy = int(math.floor(128 * 12 * math.log2(CLOCK / 1024 / (s["tuning"] / 16)) + 0.5)) - 384 + 64
    verify(tone, fm, div, psg, easy)
    chunks = [
        bytes(orders),
        None,
        b"".join(ins),
        struct.pack(end + "%dI" % len(fm), *fm),
        struct.pack(end + "%dI" % len(psg), *psg),
    ]
    at = 144
    offset = []
    data = list(index)
    for i, c in enumerate(chunks):
        at = at + 3 & ~3
        offset.append(at)
        if i == 1:
            at += 4 * len(data)
        else:
            at += len(c)
    places = []
    for p in data:
        places.append(at)
        at += len(p)
    chunks[1] = struct.pack(end + "%dI" % len(places), *places)
    vib = [int(127 * math.sin(i / 64 * 2 * math.pi)) for i in range(64)]
    drumat = at
    out_ = bytearray()
    places = []
    for p in drums:
        places.append(drumat + 4 * len(drums) + 4 + len(out_))
        out_ += p
    pad = -at % 4
    places = [p + pad for p in places]
    tail = bytes(pad) + struct.pack(end + "%dI" % len(places), *places) + bytes(4) + out_
    drumplace = at + pad
    tail += bytes(-(at + len(tail)) % 4)
    macat = at + len(tail)
    known = {}
    names = [0] + [0] * (max(moved, default=-1) + 1)
    blob = bytearray()
    for i, m in sorted(moved.items()):
        if m:
            known.setdefault(m, macat + 4 * len(names) + len(blob))
            names[i + 1] = known[m]
            blob += m if names[i + 1] == macat + 4 * len(names) + len(blob) else b""
    tail += struct.pack(end + "%dI" % len(names), *names) + blob
    head = struct.pack(
        end + "8IiHHHH6B10B16B64b2B",
        period,
        *offset,
        drumplace,
        macat,
        easy,
        s["rows"],
        len(s["orders"][0]),
        *s["tempo"],
        steps,
        len(s["speeds"]),
        s["timebase"],
        s["arp"],
        s["slide"],
        len(used),
        *(used + [0] * (10 - len(used))),
        *(s["speeds"] + [0] * (16 - len(s["speeds"]))),
        *vib,
        s["drums"],
        0,
    )
    out = bytearray(head)
    for o, c in zip(offset, chunks):
        out += bytes(o - len(out)) + c
    out += b"".join(data) + tail
    return bytes(out), used, len(data), sounds


# The drums. For every order and voice the rows as bytes: 128 and up: so many + 1 are empty; else the ticks it comes late, the sound (0: stop), the volume.
# The SH-2 adds sample times volume without looking for an overflow: drumtrack() makes sure that there is none.
BLOCK, HERTZ = 32, 22050
LOUD = 166  # what a sample is multiplied by at full volume: as loud beside the FM as in Furnace, in ares; a real 32X may be different


def blocks(d):
    return [[b - 256 if b > 127 else b for b in d[i : i + BLOCK]] for i in range(0, len(d), BLOCK)]


def drumtrack(s):
    n = s["drums"]
    last = [(None, 255)] * n
    ids = {}
    order = []
    tracks = []
    for o in range(len(s["orders"][0]) if n else 0):
        table = [[0.0] * s["rows"] for _ in range(n)]
        rows_ = []
        for v in range(n):
            ins, vol = last[v]
            rows = s["patterns"].get((10 + v, s["orders"][10 + v][o]), [None] * s["rows"])
            out = []
            for at, row in enumerate(rows):
                where = "order %02X, drum voice %d, row %d: " % (o, v + 1, at)
                if not row:
                    out.append(None)
                    continue
                note, i, x, fx = row
                late = 0
                ins = ins if i is None else i
                vol = vol if x is None else x
                for e, y in fx:
                    if e == 0xED:
                        late = y
                    else:
                        problem(where + "effect %02X%02X" % (e, y))
                if late >= min(s["speeds"]) * s["timebase"] or late > 127:
                    problem(where + "a delay of %d ticks is longer than a row" % late)
                    late = 0
                if note is None or note == 182:
                    if x is not None and note is None:
                        print("song.py: %sa volume without a note counts from the next note on" % where)
                    out.append(None)
                    continue
                if note in (180, 181):
                    out.append((late, 0, 0))
                    continue
                if ins is None or ins >= len(s["ins"]) or s["ins"][ins].get("sample", 65535) >= len(s["samples"]):
                    problem(where + "no sample")
                    out.append(None)
                    continue
                k = s["ins"][ins]["sample"]
                q = s["samples"][k]
                if "speak" in q:
                    q["speak"]()
                if q["bad"]:
                    problem("sample '%s' %s" % (q["name"], q["bad"]))
                if s["ins"][ins]["macros"]:
                    problem("instrument %02X '%s' has macros" % (ins, s["ins"][ins]["name"]))
                if note != 108 or q["rate"] != HERTZ or s["rate"][v] != HERTZ:
                    problem(
                        where + "only C-4 with a sample and a chip at %d Hz: the SH-2 does not change the pitch" % HERTZ
                    )
                if k not in ids:
                    ids[k] = len(ids) + 1
                    order.append(k)
                out.append((late, ids[k], vol / 255 * s["loud"][v]))
            last[v] = ins, vol
            rows_.append(out)
        tracks.append(rows_)
    if len(ids) > 31:
        problem("%d drum sounds, 31 at most" % len(ids))
    # how high and low each sound goes, block by block; then the whole song: the sum has to stay within 16 bits (mix.s). Two blocks early or late make no difference
    high = [[max(max(b), 0) for b in blocks(s["samples"][k]["data"])] for k in order]
    low = [[min(min(b), 0) for b in blocks(s["samples"][k]["data"])] for k in order]
    reach = lambda a, k: max(a[max(k - 2, 0) : k + 3], default=0)
    t = 0.0
    done = 0
    up = down = 0
    step = HERTZ / BLOCK / s["hz"]
    events = []
    for rows_ in tracks:
        for r in range(s["rows"]):
            events += [((t + rows_[v][r][0]) * step, v, rows_[v][r]) for v in range(n) if rows_[v][r]]
            t += s["speeds"][r % len(s["speeds"])] * s["timebase"] * s["tempo"][1] / s["tempo"][0]
    events.sort(key=lambda e: e[:2])
    events.append((t * step, 0, (0, 0, 0)))
    wide = [
        ([reach(h, k) for k in range(len(h) + 2)], [-reach([-x for x in l], k) for k in range(len(l) + 2)])
        for h, l in zip(high, low)
    ]
    now = [(0.0, [], [], 0, 0)] * n
    cut = {
        k + 1: blocks(s["samples"][j]["data"] + bytes(-len(s["samples"][j]["data"]) % BLOCK))
        for k, j in enumerate(order)
    }
    known = {}

    def exact(on):  # sample by sample, every voice up to a block early or late
        if on not in known:
            sums = [[0] * BLOCK]
            for i, w, k in on:
                sums = [
                    [a + b * w for a, b in zip(q, c)]
                    for q in sums
                    for c in cut[k][max(i - 1, 0) : i + 2] or [[0] * BLOCK]
                ]
            known[on] = max(map(max, sums)), min(map(min, sums))
        return known[on]

    for at, v, (_, k, vol) in events:
        while done <= at:
            on = [(int(done - a), h, l, w, k) for a, h, l, w, k in now if done - a < len(h)]
            hi, lo = sum(h[i] * w for i, h, l, w, k in on), sum(l[i] * w for i, h, l, w, k in on)
            done += 1
            if hi > 30000 or lo < -30000:
                hi, lo = exact(tuple((i, w, k) for i, h, l, w, k in on))
            up = max(up, hi)
            down = min(down, lo)
        if n:
            now[v] = (at, *(wide[k - 1] if k else ([], [])), round(vol * LOUD / 2) * 2, k)
    if n and (up > 32000 or down < -33000):
        problem(
            "the drums are too loud together: %d and %d, 32000 is the most; turn the chips of the drums down to %.0f%% of what they are now"
            % (up, down, 100 * min(32000 / max(up, 1), 33000 / max(-down, 1)))
        )
    data = []
    for rows_ in tracks:
        for rows in rows_:
            out = bytearray()
            empty = 0
            for row in rows + ["end"]:
                if row is None:
                    empty += 1
                    continue
                while empty:
                    k = min(empty, 128)
                    out.append(127 + k)
                    empty -= k
                if row != "end":
                    if row[2] * LOUD > 511:
                        problem("a drum of more than volume %d" % (511 / LOUD * 255))
                    out += bytes((row[0], row[1], min(round(row[2] * LOUD / 2), 255)))
            data.append(bytes(out))
    if n:
        print("drums: the sum goes from %d to %d of -33440 to 32095" % (down, up))
    places = []
    sound = bytearray()  # drums.bin: how many; for every sound, from number 1, where it begins and how many blocks; then the samples, unsigned, in the order mix.s wants them
    for k in order:  # speech stays packed (voice.py): bit 31 of its number of blocks is set, bits 16 to 22 are its first place in the table of steps
        if "packed" in s["samples"][k]:
            first, d = s["samples"][k]["packed"]
            places.append((len(sound), 1 << 31 | first << 16 | len(d) * 6 // BLOCK))
            sound += d
            continue
        d = s["samples"][k]["data"]
        d = bytes(b ^ 128 for b in d + bytes(-len(d) % BLOCK))
        places.append((len(sound), len(d) // BLOCK))
        for i in range(0, len(d), 4):
            sound += bytes((d[i + 2], d[i], d[i + 3], d[i + 1]))
    base = 4 + 8 * len(order)
    base += -base % 16
    head = struct.pack(">I", len(order)) + b"".join(struct.pack(">II", base + a, b) for a, b in places)
    head += bytes(base - len(head))
    return data, head + sound if n else bytes(4)


def verify(
    tone, fm, div, psg, easy
):  # every pitch, against Furnace's formula and the steps of play.c; now and then a table's last bit has to give
    low, high = int(tone(0)), int(2 * tone(0))
    while high > 2047:
        high >>= 1
        low >>= 1
    for p in range(-1536, 10 * 1536):
        f = math.floor(tone(p) + 0.5)
        b = min(max(p >> 7, 0) // 12, 7)
        f >>= b
        while f and f < low and b:
            f <<= 1
            b -= 1
        while b < 7 and f > high:
            f >>= 1
            b += 1
        want = b << 11 | min(f, 2047)
        o, x = divmod(p, 1536)
        b = min(max(o, 0), 7)
        got = (
            2047
            if o > 8
            else (fm[x] * 2 + 0x100) >> 16
            if o == 8
            else (fm[x] + (0x8000 >> o)) >> 16
            if o >= 0
            else (fm[x] + (0x8000 << -o)) >> 16 - o
        )
        if want != b << 11 | min(got, 2047):
            stop("pitch %d: %04x, Furnace has %04x" % (p, b << 11 | got, want))
    for x in range(len(psg)):
        want = [
            (o, min(math.floor(div / 2 ** ((x + 384) / 1536 + o) + 0.5), 1023))
            for o in range(easy // 1536 + 1)
            if o * 1536 + x <= easy
        ]
        psg[x] = next(
            (
                v
                for v in (psg[x], psg[x] - 1, psg[x] + 1)
                if all(min((v + (0x8000 << o)) >> 16 + o, 1023) == w for o, w in want)
            ),
            None,
        )
        if psg[x] is None:
            stop("PSG pitch %d" % x)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        stop("SONG.fur OUT.bin [little]   or   SONG.fur hz")
    s = read(sys.argv[1])
    if sys.argv[2] == "hz":
        print(s["hz"])
        sys.exit()
    out, used, pats, sounds = convert(s, "<" if "little" in sys.argv[3:] else ">")
    open(sys.argv[2], "wb").write(out)
    open(os.path.join(os.path.dirname(sys.argv[2]) or ".", "drums.bin"), "wb").write(sounds)
    print(
        "song: %d orders of %d rows, channels %s, %d patterns, %g ticks a second, %d bytes; %d drum voices, %d bytes of samples"
        % (
            len(s["orders"][0]),
            s["rows"],
            " ".join(str(c + 1) for c in used),
            pats,
            s["hz"],
            len(out),
            s["drums"],
            len(sounds),
        )
    )
