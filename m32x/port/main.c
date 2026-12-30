/* The main SH-2: which picture is due, the scene from the cartridge to SDRAM, and the work for both processors. */
#define M32X
#include "../../src/r3d.h"
#include "rom.h"
#include "part.h"
#include "report.h"
#include <stddef.h>
#include <string.h>
enum { CARD, WORLD, VOXEL, SWIRL }; /* as in src/scene.h */
/* only there while a scene of the world is on: the code for the others takes the same place, port.ld */
#define LIST __attribute__((section(".sbss.world")))
Vec vtx[1];
Vec *cam3;
LIST Face face[MOSTOTHERS];
LIST Sheet sheet[MOSTSHEETS];
s16 *nextf;
LIST s16 bucket[2048], groundat[MOSTGROUND + 1];
const Cell *cell;
const Corner *corner;
const Tint *tint;
const Quick *quick;
const Pane *pane;
u16 (*tilepal)[128];
s32 tilebytes; /* of tiles in SDRAM */
const u8 *cloudlight;
s32 firstcell, ncell, spanx, spany;
#ifdef CFILLS
u32 inverse[4096];
#endif
volatile u32 trace[2][2];
extern s32 told, where;
Job job;
u32 *order;
s32 mostseen, oneseen, mostinsight;
s32 norder;
typedef struct {
    s32 x, y, z;
    u32 code;
} Seen;
typedef struct {
    u16 key, index;
    u32 what;
} Find; /* as in fast.h */
Seen *seen_;
Find *found;
s32 nfound[2], full;
u32 *polys[2];
s32 polyroom;
extern u8 _bss_end[], _world_end[], _land_end[], _swirl_end[], _land_rom[], _swirl_rom[], _textured_end[],
    _tinted_code[], _tinted_end[], _textured_rom[], _tinted_rom[];
extern const u16 landscape[]; /* what is left of SDRAM: each scene lays out its world there */
#define ARENAEND ((u8 *)0x0603e000 - SOUNDROOM)
s32 fillsky(s32 top);
void skyfrom(s32 foot); /* render.c */
void recipinit(void);   /* m32x/loops/fill.c */
static u16 shown;       /* which frame buffer is on the screen */
/* Rows above everything aren't filled: the table of lines, of which each frame buffer has its own, points them to one
   shared row in the sky's colour. A row that comes back into use has been filled, since the filling goes up to `top` */
static s32 lines[2]; /* how many rows show the shared one; -1: a new scene, make it */
static s32 twice;
static void skyrows(s32 top) { /* the frame buffer must be free */
    s32 *n = &lines[shown & 1], i;
    volatile u16 *at = (volatile u16 *)0x24000000;
    if (*n < 0) {
        for (i = 0; i < W; i++)
            at[0x100 + W * H + W + i] = job.back;
        *n = 0;
        for (i = 0; i < 224; i++)
            at[i] = i < 12 || i >= 212 ? 0x100 + W * H : 0x100 + (twice ? (i - 12) >> 1 : i - 12) * W;
    }
    if (twice) { /* RomScene.pairs: every row is shown twice */
        for (i = *n; i < top; i++)
            at[12 + 2 * i] = at[13 + 2 * i] = 0x100 + W * H + W;
        for (i = top; i < *n; i++)
            at[12 + 2 * i] = at[13 + 2 * i] = 0x100 + i * W;
        *n = top;
        return;
    }
    for (i = *n; i < top; i++)
        at[12 + i] = 0x100 + W * H + W;
    for (i = top; i < *n; i++)
        at[12 + i] = 0x100 + i * W;
    *n = top;
}
static void byterows(void) { /* the same for a byte a point; the rows above and below are 255, black */
    volatile u16 *at = (volatile u16 *)0x24000000;
    s32 i;
    for (i = 0; i < 224; i++)
        at[i] = i < 12 || i >= 212 ? 0x100 + W * H + 2 * W : 0x100 + (i - 12) * (W / 2);
    for (i = 0; i < W / 2; i++)
        at[0x100 + W * H + 2 * W + i] = 0xffff;
}
#define MOSTSCENES 24
u32 fullin;
u32 spent[MOSTSCENES][4],
    longest[MOSTSCENES]; /* for compare.py. Each scene's time, clock / 128: turn and sort, cut and project, wait for the
   flip and the sky, draw. longest: the slowest picture, from the time it is made for to its being ready */
s32 polymost[2];         /* the most bytes of Polys each processor made for one picture */
s32 spare[MOSTSCENES], oncart[MOSTSCENES]; /* SDRAM that nobody uses in it, besides SOUNDROOM; 1: the faces and corners
                                              are read from the cartridge */
void render0(s32 what);
void render1(s32 what);
extern const RomScene *const scenes[]; /* ends with 0 */
#define MOSTLOG 6656
u8 shownlog[MOSTLOG];
volatile u32 nlog, finished;
static s32 logged, nolog; /* the pictures shown, for compare.py: 255 a new scene, 254 later by 253, otherwise by so many
   of the television's; none once somebody has touched the joypad */
static void put(u8 v) {
    if (!nolog && nlog < MOSTLOG)
        shownlog[nlog++] = v;
}
static void note(s32 t) {
    s32 d = t - logged;
    logged = t;
    while (d > 253)
        put(254), d -= 253;
    put(d);
}

static void part(s32 cpu) {
    IO8(0xfffffe92) = 0x11;
    u16 t = TIMER();
    job.part(cpu, job.arg);
    JOB.time[cpu] = (u16)(TIMER() - t);
} /* the cache is emptied: the other one has written since, and the code may be new */
#ifdef SOUND /* only for measuring what a load on the second SH-2 costs: 60 times a second it reads the cartridge and  \
   SDRAM and multiplies, SOUND times. soundtime: how long once takes, clock / 128 */
extern u32 vectors2[];
u32 soundtime, soundcount;
s32 soundsum;
static void noise(void) {
    const volatile s16 *p = (const volatile s16 *)0x22001000, *q = (const volatile s16 *)(ARENAEND + RAW);
    s32 a = soundsum;
    for (s32 i = 0; i < SOUND; i++)
        a += (s32)(((s64)p[i] * (q[i & 1023] << 12)) >> 16);
    soundsum = a;
    soundcount++;
}
__attribute__((interrupt_handler)) void sound_(void) {
    IO16(0x20004016) = 0;
    (void)IO16(0x20004016);
    noise();
}
#endif
#define NOW_(v) (*(volatile s32 *)((u32) & (v) | RAW))
void drumsbegin(void);
extern u8 _sound_at[], _sound_end[], _sound_rom[], _sound_zero[];
#ifdef SELFTEST
void timing_slave(void);
__attribute__((section(".crash"), noinline)) static void timing2(void) {
    while (IO32(COMM + 4) != 0x474f5f5f)
        ; /* timing.c says so when its tables are ready */
    IO8(0xfffffe92) = 0x11;
    timing_slave();
}
#endif
void slave(void) {
    u16 last = 0;
    __asm__ volatile("nop");
#ifdef SOUND
    IO8(0xfffffe16) = 2;
    u16 t = TIMER();
    noise();
    *(volatile u32 *)((u32)&soundtime | RAW) = (u16)(TIMER() - t);
    vectors2[70] = (u32)sound_;
    IO8(0x20004001) = 8;
    s32 sr;
    __asm__ volatile("stc sr,%0" : "=r"(sr));
    sr &= ~0xf0;
    __asm__ volatile("ldc %0,sr" : : "r"(sr)); /* the television's V interrupt, level 12 */
#endif
#ifdef SELFTEST
    if (IO16(COMM + 4) == UP_TIMING)
        timing2();
#endif
    REACHED(1, S_START_DRUMS);
    drumsbegin();
    REACHED(1, S_IDLE);
    IO32(COMM + 8) = 0;
    for (;;) {
        u16 n = IO16(COMM + 8);
        if (n == last) {
            for (int i = 0; i < 20; i++)
                __asm__ volatile("nop");
            continue;
        }
        last = n;
        if (!(n & 15) || (n & 15) == AGAIN)
            continue; /* only for the 68000, see `due` and `ending` */
#if TESTCRASH == 3
        if (NOW_(told) > 200)
            __asm__ volatile(".word 0xffff");
#elif TESTCRASH == 5
        if (NOW_(told) > 200)
            for (;;)
                ;
#elif TESTCRASH == 8
        if (NOW_(told) > 200)
            __asm__ volatile("mov #1,r15\n\tmov.l r0,@-r15" : : : "memory");
#endif
        if ((n & 15) == PART)
            part(1);
        else
            render1(n & 15);
        REACHED(1, S_IDLE);
        IO16(COMM + 10) = n;
    }
}
static u16 turn_;
static void start(s32 what) {
    turn_ += 16;
    IO16(COMM + 8) = turn_ | what;
}
static void wait(void) {
    REACHED(0, S_WAIT_OTHER);
    while (IO16(COMM + 10) != IO16(COMM + 8))
        for (int i = 0; i < 20; i++)
            __asm__ volatile("nop");
}
static void both(s32 what) {
    start(what);
    render0(what);
    wait();
}
static void bothparts(void) {
    start(PART);
    part(0);
    wait();
}

static void fill(u16 at, u16 words, u16 color) { /* the 32X's own filling, within 256 words */
    while (IO16(0x2000410a) & 2)
        ;
    IO16(0x20004104) = words - 1;
    IO16(0x20004106) = at;
    IO16(0x20004108) = color;
}
static void waitfill(void) {
    __asm__ volatile("nop\n\tnop\n\tnop");
    while (IO16(0x2000410a) & 2)
        ;
}
static u16 mode = 2, wanted = 2; /* 2: 15 bits a point, 1: a byte. It changes together with the frame buffer: both take
                                    effect at once while the television is between two pictures */
static void flip(void) {
    REACHED(0, S_FLIP_PICTURE);
    if (mode != wanted) {
        while (IO16(0x2000410a) >> 15)
            ;
        while (!(IO16(0x2000410a) >> 15))
            ;
        IO16(0x20004100) = mode = wanted;
    }
    shown = ~IO16(0x2000410a) & 1;
    IO16(0x2000410a) = shown;
}
static void waitflip(void) {
    REACHED(0, S_WAIT_FLIP);
    while ((IO16(0x2000410a) & 1) != shown)
        for (int i = 0; i < 20; i++)
            __asm__ volatile("nop");
}
static u16 clock_(void) {
    u16 a, b;
    do {
        a = IO16(COMM + 14);
        b = IO16(COMM + 14);
    } while (a != b);
    return a;
} /* the 68000 counts the television's pictures */

static void copy(void *to, const void *from, u32 bytes) {
    u32 *t = to;
    const u32 *f = from;
    for (bytes = (bytes + 3) >> 2; bytes; bytes--)
        *t++ = *f++;
}
/* move a cut so that both take equally long next time: the one that was slower gives up half of what it is behind. The
 * main one has `cut` of `all` */
static s32 balance(s32 cut, s32 all, s32 least, s32 t0, s32 t1) {
    t0++;
    t1++;
    cut += t0 > t1 ? -((t0 - t1) * cut / (4 * t0)) : (t1 - t0) * (all - cut) / (4 * t1);
    return cut < least ? least : cut > all - least ? all - least : cut;
}
/* The joypad: the 68000 reads it once for each picture of the television. Low byte: what is held; high byte: a bit per
   button that turns over at each press, so that none is lost however long our pictures take.
   Left and right: the scene before, the next one. Start: stop and go on. A: a free camera, and back to the path. There:
   up, down: ahead and back, faster the longer it is held; left, right: turn
   with B: rise, sink and sideways; with C: look up and down, tilt */
enum { UP = 1, DOWN = 2, LEFT_ = 4, RIGHT_ = 8, B = 16, C = 32, A = 64, START = 128 };
static u16 began, last, due_;
static Run runs[MOSTSCENES]; /* for report.c */
static Test tests[MOSTSCENES];
#ifdef SELFTEST
/* The self-test: every scene draws one picture, with all of its own code, and that must be the PC's (golden.py) */
static const struct {
    u16 tick;
    u32 sum[8];
} golden[] = {GOLDEN};
static s32 testing; /* 1: this scene's picture is still to come, 2: it is done */
/* from the cartridge: SDRAM is short */
#define SLOWLY __attribute__((section(".crash"), noinline))
SLOWLY static void look_at_it(void) { /* as the television would show it: by way of the table of lines */
    const RomScene *s = scenes[where];
    const u16 *ramp = wanted == 1 ? ((const RomSwirl *)((const u8 *)s + s->swirl))->ramp : 0;
    tests[where].ticks = TIMER() - due_;
    for (s32 b = 0; b < 8; b++) {
        u32 sum = 0;
        for (s32 y = 12 + b * 25; y < 37 + b * 25; y++) {
            const volatile u16 *p = (const volatile u16 *)0x24000000 + IO16(0x24000000 + y * 2);
            if (ramp)
                for (s32 x = 0; x < W; x += 2) {
                    const u32 two = *p++, l = two >> 8, r = two & 255;
                    sum = (sum << 1 | sum >> 31) + (l == 255 ? 0 : ramp[l] & 0x7fff);
                    sum = (sum << 1 | sum >> 31) + (r == 255 ? 0 : ramp[r] & 0x7fff);
                }
            else
                for (s32 x = 0; x < W; x++)
                    sum = (sum << 1 | sum >> 31) + (*p++ & 0x7fff);
        }
        if (sum != golden[where].sum[b])
            tests[where].bad |= 1 << b;
    }
}
#endif
s32 told, where;
static s32 apart, paused, flying, seen, speed, ontime;
static Cam fly; /* crash.c shows the first two */
static s32 pad(void) {
    u16 a, b;
    do {
        a = IO16(COMM + 12);
        b = IO16(COMM + 12);
    } while (a != b);
    return a;
}
/* waits for the television's next picture: a second one of ours before that would never be seen. told: the time in the
   scene. 1: go on with the next scene, -1: with the one before, 0: stay */
static s32 due(const RomScene *s, s32 world) {
    REACHED(0, S_WAIT_TV);
    start(0); /* the 68000 stops everything when COMM8 stays the same for 5 seconds */
#ifdef SELFTEST
    if (testing) { /* one picture of the scene, then the next scene */
        if (testing == 2)
            return 1;
        testing = 2;
        told = golden[where].tick;
        due_ = TIMER();
        return 0;
    }
#endif
#if TESTCRASH == 1
    if (told > 200)
        __asm__ volatile(".word 0xffff");
#elif TESTCRASH == 2
    if (told > 200)
        __asm__ volatile("mov.l r0,@%0" : : "r"(0x06000001)); /* in C the compiler writes four bytes */
#elif TESTCRASH == 4
    if (told > 200)
        for (;;)
            ;
#elif TESTCRASH == 9 /* what only `ares-headless --checks` notices, each once */
    {
        static s32 done;
        static volatile u32 word;
        if (told > 200 && !done) {
            done = 1;
            (void)IO32(0x0603f010); /* nobody has written there */
            (void)IO32(0x26040000); /* behind the end of SDRAM */
            IO16(0x22000000) = 0;   /* the cartridge */
            (void)word;
            IO32((u32)&word | RAW) = 0x12345678;
            (void)word; /* the cache doesn't know */
            while (IO16(0x2000410a) & 2)
                ;
            IO16(0x20004104) = 255;
            IO16(0x20004106) = 0xff00;
            IO16(0x20004108) = 0;
            IO16(0x20004108) = 0; /* a fill during a fill */
            (void)IO16(0x24000000);
            IO16(0x24000000) = IO16(0x24000000);
            waitfill();
            IO8(0x20004000) = 0;
            (void)IO16(0x24000000);
            IO16(0x24000000) = 1;
            IO8(0x20004000) = 0x80;
        }
    } /* the frame buffer is the 68000's */
#endif
    u16 now;
    while ((now = clock_()) == last)
        ;
    s32 gone = (u16)(now - last), p = pad(), hit = (p >> 8 ^ seen) & 255;
    seen = p >> 8;
    last = now;
    due_ = TIMER();
    if (gone > 10)
        gone = 10;
    if (hit)
        nolog = apart = runs[where].hit = 1;
    if (hit & START) {
        if (flying)
            flying = 0;
        else
            paused ^= 1;
    }
    if (hit & A && world) {
        flying ^= 1;
        if (flying)
            fly = JOB.cam, speed = 0;
    }
    if (!flying && hit & (LEFT_ | RIGHT_)) {
        began = now;
        return hit & LEFT_ ? -1 : 1;
    }
    if (flying || paused)
        began = now - told; /* the time stands still */
#ifdef BENCH                /* the same cameras every time, however fast it is */
    told += BENCH;
    if (told >= s->ticks)
        return 1;
#else
    told = (u16)(now - began);
    if (told >= s->ticks) {
        began += s->ticks;
        ontime = 1;
        return 1;
    } /* on the tape's clock: what a scene is late, the next one makes up */
#endif
    if (flying) {
        s32 v, turn = 200 * gone, x = !!(p & RIGHT_) - !!(p & LEFT_), y = !!(p & UP) - !!(p & DOWN);
        speed = x | y ? speed + gone : 0;
        if (speed > 150)
            speed = 150;
        v = (ONE * 8 + speed * ONE / 4) * gone / 60;
        JOB.move[0] = JOB.move[1] = JOB.move[2] = 0; /* 8 to 45 m a second */
        if (p & B) {
            JOB.move[0] = x * v;
            JOB.move[1] = y * v;
        } else if (p & C) {
            fly.pitch += y * turn;
            fly.roll += x * turn;
            if (fly.pitch > 16000)
                fly.pitch = 16000;
            if (fly.pitch < -16000)
                fly.pitch = -16000;
        } else {
            JOB.move[2] = y * v;
            fly.yaw += x * turn;
        }
        JOB.cam = fly;
        render0(FLY);
        fly = JOB.cam;
#define FAR_ (4000 * ONE) /* no further from the middle: the numbers must stay below 32 bits */
#define HOLD(a) a = a > FAR_ ? FAR_ : a < -FAR_ ? -FAR_ : a
        HOLD(fly.x);
        HOLD(fly.y);
        HOLD(fly.z);
        if (s->kind == VOXEL) {
            fly.x &= (512 << 8) - 1;
            fly.z &= (1024 << 8) - 1;
            fly.roll = 0;
            if (fly.y < 0)
                fly.y = 0;
            if (fly.y > 20000)
                fly.y = 20000;
        } /* the map repeats itself; looking up and down moves the horizon */
        JOB.cam = fly;
    }
    return 0;
}
static void path(const RomScene *s) {
    JOB.cloudx = s->cloud[0] + (told * s->cloud[2] >> 8);
    JOB.cloudz = s->cloud[1] + (told * s->cloud[3] >> 8);
    if (flying)
        return;
    const RomCam *q = (const RomCam *)((const u8 *)s + s->cams) + told;
    JOB.cam.x = q->x;
    JOB.cam.y = q->y;
    JOB.cam.z = q->z;
    JOB.cam.yaw = q->yaw;
    JOB.cam.pitch = q->pitch;
    JOB.cam.roll = q->roll;
    JOB.cells = q->cells & 0x7FFF;
    JOB.firstcell = q->cells & 0x8000 ? s->untilcells : 0;
}
static s32 before; /* when the last picture was shown, -1: there is none to count from */
static void count(void) {
    Run *r = &runs[where];
    if (flying || paused) {
        before = -1;
        return;
    }
    if (before >= 0) {
        s32 d = told - before;
        r->n++;
        r->ticks += d;
        if (d > r->worst)
            r->worst = d, r->worstat = before;
    }
    before = told;
}
static void ready(void) {
#ifdef SELFTEST
    if (testing) {
        look_at_it();
        flip();
        return;
    }
#endif
    u16 t = TIMER() - due_;
    if (t > longest[where])
        longest[where] = t;
    note(told);
    count();
    flip();
}
static u8 *load(u8 *end, const u8 *from) { /* the code for a kind of scene. The first byte behind it */
    copy(_bss_end, from, end - _bss_end);
    IO8(0xfffffe92) = 0x11;
    return end;
}
static s32 play(const RomScene *s) { /* a scene of the world */
    const u8 *base = (const u8 *)s;
    const RomSheet *sh = (const RomSheet *)(base + s->sheets);
    const s32 rows = s->pairs ? H / 2 : H;
    s32 cut = rows / 2, share = 128, go;
    u8 *at = _world_end;
    for (s32 i = 0; i < s->nsheet; i++)
        sheet[i] = (Sheet){(const u16 *)(base + sh[i].at), sh[i].wide, sh[i].wide >> 8, sh[i].rows};
    s32 kinds = 0;
    for (s32 i = 0; i < s->nsheet; i++)
        kinds |= sh[i].wide & (LOWER | UPPER) ? 2 : 1;
    if (kinds & 2) {
        copy(at, _tinted_rom, _tinted_code - at);
        at = _tinted_end;
    } else if (kinds) {
        copy(at, _textured_rom, _textured_end - at);
        at = _textured_end;
    } /* its loops */
    IO8(0xfffffe92) = 0x11;
    /* the world to SDRAM: always its cells, and its faces and corners if there is room */
#define PLACE(p, from, bytes)                                                                                          \
    do {                                                                                                               \
        p = (const void *)at;                                                                                          \
        copy(at, base + (from), bytes);                                                                                \
        at += ((bytes) + 15) & ~15;                                                                                    \
    } while (0)
    JOB.level = s->level;
    polyroom = s->polyroom ? s->polyroom
               : s->level  ? POLYROOMLEVEL
               : s->npane  ? POLYROOMTILE
               : s->ntint  ? POLYROOM
                           : POLYROOMFLAT;
    mostseen = s->mostseen;
    oneseen = s->oneseen;
    mostinsight = s->mostinsight;
#define ROOM(p, n) (p = (void *)at, at += ((n) * sizeof *p + 15) & ~15)
    ROOM(seen_, mostseen);
    ROOM(cam3, mostseen);
    ROOM(found, mostinsight);
    ROOM(order, mostinsight);
    ROOM(nextf, mostinsight);
    for (s32 i = 0; i < 2; i++, at += polyroom)
        polys[i] = (u32 *)at;
    if (at + s->ncell * sizeof *cell + 16 > ARENAEND)
        cell = (const Cell *)(base + s->cells);
    else
        PLACE(cell, s->cells, s->ncell * sizeof *cell); /* never over the drums' code: that stops the machine */
    if (s->pal) { /* tiles in 8 bits: the palettes to SDRAM, the tiles while there is room, the small ones, that come
                     back most, first */
        const s32 hazy = s->palbytes;
        tilebytes = 0;
        if (at + hazy + 16 > ARENAEND)
            tilepal = (void *)(base + s->pal);
        else
            PLACE(tilepal, s->pal, hazy);
        for (s32 most = 1024; most <= 65536; most *= 4)
            for (s32 i = 0; i < s->nsheet; i++) {
                const s32 more = sh[i].wide & (LOWER | UPPER) ? 64 : 0;
                s32 size = ((sh[i].rows + 1) << (sh[i].wide & 15)) + (sh[i].wide & (LOWER | UPPER) ? 256 + 64 : 0);
                if (!(sh[i].wide & LOW) || size > most || (const u8 *)sheet[i].at != base + sh[i].at ||
                    at + size + 16 > ARENAEND)
                    continue;
                PLACE(sheet[i].at, sh[i].at - more, size);
                sheet[i].at = (const u16 *)((const u8 *)sheet[i].at + more);
                tilebytes += size;
                for (s32 j = 0; j < s->nsheet; j++)
                    if (sh[j].at == sh[i].at)
                        sheet[j].at = sheet[i].at; /* the one in the other half of the bytes */
            }
    }
    /* what fits: first the corners and their colours, that are read most */
    oncart[where] = 0;
#define FITS(p, type, from, n)                                                                                         \
    do {                                                                                                               \
        const s32 size = (n) * sizeof *p;                                                                              \
        if (at + size + 16 > ARENAEND) {                                                                               \
            p = (const type *)(base + (from));                                                                         \
            if (size)                                                                                                  \
                oncart[where] = 1;                                                                                     \
        } else                                                                                                         \
            PLACE(p, from, size);                                                                                      \
    } while (0)
    FITS(corner, Corner, s->corners, s->ncorner);
    if (!s->npane)
        FITS(tint, Tint, s->tints, s->ntint);
    FITS(quick, Quick, s->faces, s->nface);
    if (s->npane)
        FITS(tint, Tint, s->tints, s->ntint); /* few faces there are shaded */
    if (at + s->npane * sizeof *pane > ARENAEND)
        pane = (const Pane *)(base + s->panes);
    else
        PLACE(pane, s->panes, s->npane * sizeof *pane); /* each only read once a picture, if at all */
    spare[where] = ARENAEND - at;
    if (at > ARENAEND)
        full = 1;
    memcpy(face, base + s->others, s->nother * sizeof *face);
    memset(groundat, 0xFF, sizeof groundat);
    memset(bucket, 0xFF, sizeof bucket);
    if (at + s->cloudwide * s->cloudrows + 16 > ARENAEND)
        cloudlight = base + s->clouds;
    else
        PLACE(cloudlight, s->clouds, s->cloudwide * s->cloudrows);
    spare[where] = ARENAEND - at;
    ncell = s->ncell;
    spanx = s->spanx;
    spany = s->spany;
    JOB.scene = s;
    JOB.back = RGB(s->sky[0] >> 3, s->sky[1] >> 3, s->sky[2] >> 3);
    both(SETUP);
    lines[0] = lines[1] = -1;
    while (!(go = due(s, 1))) {
        s32 t = told;
        u16 t0_ = TIMER(), t1_;
#define LAP(k)                                                                                                         \
    do {                                                                                                               \
        t1_ = TIMER();                                                                                                 \
        spent[where][k] += (u16)(t1_ - t0_);                                                                           \
        t0_ = t1_;                                                                                                     \
    } while (0)
        path(s);
        {
            const RomFall *f = (const RomFall *)(base + s->falls);
            for (s32 i = s->nfall; i > 0; i--, f++) {
                s32 u = (t + f->phase) % f->period;
                if (cell != (const Cell *)(base + s->cells))
                    ((Cell *)cell)[f->cell].y = f->y - ((f->push + f->pull * u) * u >> 8);
            }
        } /* the cache writes through, and each processor empties its own before it reads */
        JOB.sunon = t >= s->sun0 && t < s->sun1;
        JOB.cut = cut;
        JOB.share = share;
        JOB.shown = shown;
        both(TURN_);
        start(SORT);
        render0(WAIT);
        LAP(0);
        both(PREPARE);
        LAP(1);
        REACHED(0, S_FILL_SKY);
        s32 top = JOB.top[0] < JOB.top[1] ? JOB.top[0] : JOB.top[1], from = top;
        if (s->level) {
            s32 a = JOB.open[0][0], b = JOB.open[0][1];
            if (JOB.open[1][0] > a)
                a = JOB.open[1][0];
            if (JOB.open[1][1] < b)
                b = JOB.open[1][1];
            if (from < a)
                from = a;
            skyfrom(b);
        }
        while (!fillsky(from))
            ;
        skyrows(top);
        LAP(2); /* and the flip, if it isn't over yet */
        both(DRAW);
        LAP(3);
        ready();
        cut = balance(cut, rows, 8, JOB.time[0], JOB.time[1]);
        share = balance(share, 256, 32, JOB.made[0], JOB.made[1]);
    }
    return go;
}
#define POINTS ((volatile u16 *)0x24000200)
static void unpack(const u16 *p) { /* straight into the frame buffer, see rom.h */
    volatile u16 *to = POINTS, *end = to + W * H;
    while (to < end) {
        u32 a = *p++, n = a & 0x3FFF, c;
        const volatile u16 *from;
        switch (a >> 14) {
        case 0:
            while (n--)
                *to++ = *p++;
            break;
        case 1:
            c = to[-1];
            while (n--)
                *to++ = c;
            break;
        default:
            from = to - (a >> 14 == 2 ? W : *p++);
            while (n--)
                *to++ = *from++;
        }
    }
}
static void dim(const u16 *p, s32 light) { /* src/scene.h's DIMMED */
    static u16 r[32], g[32], b[32];
    volatile u16 *to = POINTS;
    const u16 *e = p + W * H;
    u32 was = 0x10000, now = 0;
    for (s32 i = 0; i < 32; i++)
        r[i] = (i * light + 64) >> 7, g[i] = r[i] << 5, b[i] = r[i] << 10;
    while (p < e) {
        const u32 c = *p++;
        if (c != was)
            was = c, now = r[c & 31] | g[c >> 5 & 31] | b[c >> 10 & 31];
        *to++ = now;
    }
}
static s32 card(const RomScene *s) { /* letters and pictures: nothing is drawn unless something happens */
    const RomEvent *e = (const RomEvent *)((const u8 *)s + s->events);
    u16 back = RGB(s->sky[0] >> 3, s->sky[1] >> 3, s->sky[2] >> 3), *whole = (u16 *)_bss_end;
    s32 done[2] = {0, 0}, saved = 0, go, i, x, y, rows = s->striprow;
    u16 *strip =
        whole + (s->dims ? rows * W : 0); /* with DIM the rest of the picture is kept too, in front of the strip */
    flying = 0;
    lines[0] = lines[1] = -1;
    spare[where] = ARENAEND - (u8 *)strip - (H - rows) * W * 2;
    while (!(go = due(s, 0))) {
        s32 t = told, n = done[shown], b = !shown;
        while (n < s->nevent && e[n].tick <= t)
            n++;
        if (n == done[shown])
            continue;
        waitflip();
        skyrows(0);
        REACHED(0, S_DRAW_CARD);
        for (i = n - 1; i > done[b]; i--)
            if (e[i].what == CLEARED || e[i].what == STILL || e[i].what == DIM)
                break; /* whatever came before is covered */
        if (i < done[b])
            i = done[b];
        for (; i < n; i++)
            switch (e[i].what) {
            case CLEARED:
                for (x = 0; x < W * H; x += 256)
                    fill(0x100 + x, 256, back);
                waitfill();
                break;
            case LETTER:
                JOB.move[0] = e[i].letter;
                JOB.move[1] = e[i].x;
                JOB.move[2] = e[i].y;
                render0(WRITE);
                break;
            case STILL:
                unpack((const u16 *)((const u8 *)s + s->still));
                if (!saved)
                    for (saved = 1, x = 0; x < (H - rows) * W; x++) {
                        strip[x] = POINTS[rows * W + x];
                        if (s->dims && !x)
                            for (y = 0; y < rows * W; y++)
                                whole[y] = POINTS[y];
                    }
                for (x = 0; x < (H - rows) * W; x++)
                    POINTS[rows * W + x] = x < s->nunder * W ? ((const u16 *)((const u8 *)s + s->under))[x] : back;
                break;
            case DIM:
                dim(whole, e[i].letter);
                break;
            case TYPED:
                for (y = rows; y < H; y++)
                    for (x = e[i].x; x < e[i].y; x++)
                        POINTS[y * W + x] = strip[(y - rows) * W + x];
            }
        done[b] = n;
        ready();
    }
    return go;
}
static s32 land(const RomScene *s) { /* the landscape of voxels */
    s32 go;
    u8 *at =
        landbegin(s, landscape, sine, RGB(s->sky[0] >> 3, s->sky[1] >> 3, s->sky[2] >> 3), load(_land_end, _land_rom));
    spare[where] = ARENAEND - at;
    lines[0] = lines[1] = -1;
    JOB.part = landpart;
    JOB.arg[1] = (s32)&job.cam;
    while (!(go = due(s, 1))) {
        path(s);
        u16 t0_ = TIMER(), t1_;
        landload((const void *)((u32)&job.cam | RAW)); /* while the last picture waits for the television */
        waitflip();
        skyrows(0);
        LAP(2);
        REACHED(0, S_DRAW_LAND);
        JOB.arg[0] = !shown;
        bothparts();
        LAP(3);
        ready();
    }
    return go;
}
static s32
whirl(const RomScene *s) { /* the swirl: every step has to be made, one after the other, and stays in SDRAM */
    s32 go, i, done = -1, cut = H / 2;
    const u16 *ramp = ((const RomSwirl *)((const u8 *)s + s->swirl))->ramp;
    u8 *pic = load(_swirl_end, _swirl_rom), *old = pic + W * H;
    flying = 0;
    spare[where] = ARENAEND - pic - 2 * W * H;
    if (spare[where] < 0)
        full = 1;
    swirlbegin(s);
    for (u32 *p = (u32 *)pic; p < (u32 *)(old + W * H); p++)
        *p = 0;
    for (i = 0; i < 256; i++)
        IO16(0x20004200 + i * 2) =
            i == 255 ? 0
                     : ramp[i]; /* nothing shows them until the first flip, unless the scene before was a swirl too */
    lines[0] = lines[1] = 0;
    JOB.part = swirlpart;
    while (!(go = due(s, 0))) {
        s32 want = told < s->firststep ? 0 : (told - s->firststep) / 3 + 1;
        if (want == done)
            continue;
        u16 t0_ = TIMER(), t1_;
        waitflip();
        if (!lines[!shown])
            byterows(), lines[!shown] = 1;
        LAP(2);
        if (done < 0) {
            for (i = 0; i < W * H / 2; i += 256)
                fill(0x100 + i, 256, 0);
            waitfill();
            done = 0;
        }
        for (; done < want; done++) {
            REACHED(0, S_DRAW_SWIRL);
            JOB.arg[0] = done;
            JOB.arg[1] = (s32)pic;
            JOB.arg[2] = (s32)old;
            JOB.arg[3] = cut;
            bothparts();
            u8 *p = pic;
            pic = old;
            old = p;
            cut = balance(cut, H, 8, JOB.time[0], JOB.time[1]);
        }
        LAP(3);
        wanted = 1;
        ready();
    }
    wanted = 2;
    return go;
}
static void screen(void) { /* both frame buffers: the table of lines, twelve black ones above and below */
    IO16(0x20004100) = 2;  /* 15 bits, 224 lines */
    for (int k = 0; k < 2; k++) {
        for (s32 i = 0; i < 224; i++)
            IO16(0x24000000 + i * 2) = i < 12 || i >= 212 ? 0x100 + W * H : 0x100 + (i - 12) * W;
        for (s32 i = 0; i < W; i++)
            IO16(0x24000200 + W * H * 2 + i * 2) = 0;
        for (s32 a = 0; a < W * H; a += 256)
            fill(0x100 + a, 256, 0);
        waitfill();
        flip();
        waitflip();
    }
}
enum {
    FIRST =
#ifdef NOTICE
        1 /* scene 0 says which pictures and voices are stand-ins, once; the song begins with the scene after it */
#endif
        + 0
};
static void songstarts(void) {
    start(AGAIN);
    u16 t = clock_();
    while ((u16)(clock_() - t) < 3)
        ; /* the 68000 looks once a picture */
    start(0);
    apart = ontime = 0;
    last = began = clock_();
}
/* After the last scene: the report, until somebody presses Start. The music fades out by its own clock, so that is only
 * waited for while the joypad hasn't put pictures and music apart */
volatile u32 over; /* for movie.py: the music is gone too, and the report was there for five seconds */
static void ending(void) {
#ifndef LOOPS
    waitflip(); /* the last picture may still wait for the television */
    skyrows(0);
    mode = wanted = 2;
    screen();
    lines[0] = lines[1] = -1;
    for (s32 left = apart ? 0 : 30, there = 0, go = 0;
         !go;) { /* the last picture has faded with the music; half a second more */
        REACHED(0, S_WAIT_TV);
        start(0);
        u16 now;
        while ((now = clock_()) == last)
            ;
        left -= (u16)(now - last);
        last = now;
        s32 p = pad(), hit = (p >> 8 ^ seen) & 255;
        seen = p >> 8;
        if (left <= 0 && !there) {
            report((volatile u16 *)0x24000200, runs, tests);
            flip();
            waitflip();
            there = 1;
        }
        if (left < -300)
            over = 0x444f4e45;
#ifdef SELFTEST
        if (left < -1800) /* half a minute, for a photo */
            for (;;)
                start(MEASURE);
#endif
        go = hit & START;
    }
#endif
    songstarts();
}
static s32 one(const RomScene *s) {
    return s->kind == WORLD ? play(s) : s->kind == VOXEL ? land(s) : s->kind == SWIRL ? whirl(s) : card(s);
}
#ifdef SELFTEST
extern u8 _timing_at[], _timing_end[], _timing_rom[], _timing_zero[];
int timing_main(void);
void timing_slave(void);
SLOWLY static void timing(void) { /* ../timing.c, for good: this SDRAM is its own now */
    copy(_timing_at, _timing_rom, _timing_zero - _timing_at);
    for (u8 *p = _timing_zero; p < _timing_end; p++)
        *p = 0;
    IO32(COMM + 8) = 0x474f5f5f; /* the second SH-2: to timing2 */
    IO8(0xfffffe92) = 0x11;
    timing_main();
}
SLOWLY static void selftest(void) {
    if (IO16(COMM + 4) == UP_SHOW) { /* it has stopped in here the last time */
        IO16(COMM + 4) = 0;
        for (s32 i = 0; i < MOSTSCENES; i++)
            tests[i].bad = 255;
        return;
    }
    IO16(COMM + 6) = UP_TESTS; /* the 68000 takes its text away */
    for (where = 0; scenes[where]; where++) {
        testing = 1;
        twice = scenes[where]->pairs;
        one(scenes[where]);
    }
    where = told = testing = twice = 0;
    waitflip();
    mode = wanted = 2;
    screen();
    lines[0] = lines[1] = -1;
    testpage(POINTS, tests, 1);
    flip();
    waitflip();
    IO16(COMM + 6) = UP_DRUMS; /* three, by the song's own player; it answers 0 */
    u16 from = clock_(), t;
    while ((t = clock_() - from) < 240)
        start(0);
    if (IO16(COMM + 6)) {
        testpage(POINTS, tests, 0);
        flip();
        waitflip();
    }
    /* nothing of this belongs to the show */
    for (s32 i = 0; i < MOSTSCENES; i++) {
        longest[i] = 0;
        for (s32 k = 0; k < 4; k++)
            spent[i][k] = 0;
    }
    polymost[0] = polymost[1] = 0;
    fullin = 0;
    *(volatile s32 *)((u32)&full | RAW) = full = 0;
    seen = pad() >> 8;
}
#endif
int main(void) {
#ifdef SELFTEST
    if (IO16(COMM + 4) == UP_TIMING)
        timing();
#endif
    IO8(0xfffffe16) = 2;
#ifdef CFILLS
    for (s32 i = 1; i < 4096; i++)
        inverse[i] = (1 << 20) / i;
#endif

    REACHED(0, S_START);
    recipinit();
    REACHED(0, S_COPY_SOUND);
    copy(_sound_at, _sound_rom, _sound_zero - _sound_at);
    for (u8 *p = _sound_zero; p < _sound_end; p++)
        *p = 0;
    REACHED(0, S_WAKE_SECOND);
    IO32(COMM + 8) = 0x474f5f5f;
    while (IO32(COMM + 8))
        ; /* the second SH-2 starts, and answers */
#ifdef SELFTEST
    screen();
    selftest();
#endif
    REACHED(0, S_WAKE_68000);
    IO16(COMM + 6) = 1; /* now the 68000 may begin: COMM0 to COMM6 are the drums' from here on */
    REACHED(0, S_CLEAR_SCREEN);
    screen();
    s32 n = 0;
    while (scenes[n])
        n++;
    for (last = began = clock_();;) {
        const RomScene *s = scenes[where];
        REACHED(0, S_LOAD_SCENE);
#ifndef BENCH
        if (ontime && s->gap) {
            skyrows(0);
            mode = wanted = 2;
            screen();
            lines[0] = lines[1] = -1;
            while ((s16)(clock_() - began) < s->gap)
                ;
            began += s->gap;
        }
#endif
        ontime = 0;
        put(255);
        logged = before = -1;
        runs[where] = (Run){0};
        told = 0;
#ifdef BENCH
        told = -BENCH;
#endif
        twice = s->pairs;
        const s32 was = where;
        volatile s32 *f_ =
            (volatile s32 *)((u32)&full | 0x20000000); /* past the cache: the other processor sets it too */
        where += one(s);
        if (*f_)
            fullin |= 1 << was, *f_ = 0; /* for compare.py: in which scenes */
        if (FIRST && was == 0 && where == 1)
            songstarts();
        if (where == n)
            where = FIRST, finished = 0x444f4e45, ending();
        if (where < 0)
            where = n - 1;
    }
}
void *memset(void *p, int v, size_t n) {
    u8 *q = p;
    while (n--)
        *q++ = v;
    return p;
}
void *memcpy(void *p, const void *f, size_t n) {
    u8 *q = p;
    const u8 *g = f;
    while (n--)
        *q++ = *g++;
    return p;
}
