/* The drums: the second SH-2 mixes up to four voices of 8 bits at 22050 Hz for the PWM. DMA channel 1 feeds it, with an
   interrupt every 32 samples (1.45 ms), which starts the other buffer at once and then fills this one anew. The 68000
   writes COMM0, 2, 4, 6, one register for a voice (song.h, `drum`). Code and buffers live in SOUNDROOM, port.ld. The
   handler must not use the divider: what it interrupts may be dividing. */
#define M32X
#include "../../src/r3d.h"
#define SOUND_ __attribute__((section(".sound")))
#define BLOCK 32 /* also in mix.s, ../sound/song.py and drums.py */
#define PWM(o) IO16(0x20004030 + (o))
#define CYCLE 1045          /* 23011361 / 22050, and 1 more */
extern const u32 drumset[]; /* drums.bin: how many; for each sound where, how many blocks; the samples */
typedef struct {
    const u32 *at;
    s32 volume;
} Voice;
#define DATA_ __attribute__((section(".sound.data")))
void mix(u16 *to, const Voice *v, s32 n, u32 middle);
extern u16 drumbuf[2][BLOCK];
__attribute__((section(".sound.data"))) static struct {
    u16 seen, left;
    Voice v;
} voice[4];
__attribute__((section(".sound.data"))) static s32 half;
#ifdef DRUMTIME
__attribute__((section(".sound.data"))) volatile u32 drumgap, drumtime, drumcount, drummost, drumlong, drumvoices[5];
#endif
/* Speech comes packed: 4 bits a sample at 7350 Hz (../sound/voice.py). Every sample gives three for the PWM, on the
 * line from the one before, so 32 of them, 16 bytes, are three blocks: every third time all three are made */
DATA_ static u16 steps[89] = {7,     8,     9,     10,    11,    12,    13,    14,    16,    17,    19,   21,    23,
                              25,    28,    31,    34,    37,    41,    45,    50,    55,    60,    66,   73,    80,
                              88,    97,    107,   118,   130,   143,   157,   173,   190,   209,   230,  253,   279,
                              307,   337,   371,   408,   449,   494,   544,   598,   658,   724,   796,  876,   963,
                              1060,  1166,  1282,  1411,  1552,  1707,  1878,  2066,  2272,  2499,  2749, 3024,  3327,
                              3660,  4026,  4428,  4871,  5358,  5894,  6484,  7132,  7845,  8630,  9493, 10442, 11487,
                              12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767};
DATA_ static struct Speech {
    const u32 *at;
    s16 step, value, last;
    u8 on, more;
} speech[4];
DATA_ static u32 spoken[4][3 * BLOCK / 4];
SOUND_ static void unpack(struct Speech *p, u32 *to) {
    s32 value = p->value, step = p->step, a = p->last, b, d;
    const u32 *at = p->at;
    const u16 *size = steps;
#define NEXT                                                                                                           \
    {                                                                                                                  \
        u32 n = bits >> 28;                                                                                            \
        bits <<= 4;                                                                                                    \
        d = size[step] * (s32)(2 * (n & 7) + 1) >> 3;                                                                  \
        value += n & 8 ? -d : d; /* voice.py sees to it that this stays within 16 bits */                              \
        if (n & 4) {                                                                                                   \
            step += 2 * (n & 3) + 2;                                                                                   \
            if (step > 88)                                                                                             \
                step = 88;                                                                                             \
        } else if (step)                                                                                               \
            step--;                                                                                                    \
        b = (value >> 8) + 128;                                                                                        \
        d = (b - a) * 85 >> 8;                                                                                         \
    } /* a, a + d, b - d; then b is the next a */
    for (s32 i = 0; i < 4; i++) {
        u32 bits = *at++;
        for (s32 k = 0; k < 2; k++) { /* four samples: three longs in mix.s's order, 2 0 3 1 */
            u32 l;
            NEXT l = (u32)(b - d) << 24 | a << 16 | (a + d);
            a = b;
            NEXT *to++ = l | a << 8;
            l = (u32)(a + d) << 16 | (b - d);
            a = b;
            NEXT *to++ = l | (u32)a << 24 | (a + d) << 8;
            l = (u32)(b - d) << 16;
            a = b;
            NEXT *to++ = l | (u32)(a + d) << 24 | (b - d) << 8 | a;
            a = b;
        }
    }
    p->value = value;
    p->step = step;
    p->last = a;
    p->at = at;
}
SOUND_ static void next(void) {
    IO32(0xffffff9c);
    IO32(0xffffff9c) = 0; /* the last one is over */
    IO32(0xffffff90) = (u32)drumbuf[half] | RAW;
    IO32(0xffffff98) = BLOCK;
    IO32(0xffffff9c) = 0x14e5;
    half ^= 1; /* words from SDRAM, whenever the PWM asks */
    Voice on[4];
    s32 i, n = 0, all = 0;
    u16 now[4];
    for (i = 0; i < 4; i++)
        now[i] = ((volatile u16 *)
                      COMM)[i]; /* all four at once: the 68000 writes notes that belong together one after the other */
    for (i = 0; i < 4; i++) {
        volatile u16 *reg = (volatile u16 *)COMM + i;
        u16 a = now[i];
        if (a != voice[i].seen && a == *reg) { /* the 68000 may be writing right now: then the next time */
            s32 s = a >> 8 & 31;
            voice[i].seen = a;
            voice[i].left = 0;
            if (s) {
                const u32 *d = (const u32 *)((u32)drumset | RAW);
                voice[i].v.at = (const u32 *)((const u8 *)d + d[s * 2 - 1]);
                voice[i].left = d[s * 2];
                voice[i].v.volume = (a & 255) * 2;
                u32 how = d[s * 2];
                speech[i].on = how >> 31;
                speech[i].at = voice[i].v.at;
                speech[i].step = how >> 16 & 127;
                speech[i].value = speech[i].more = 0;
                speech[i].last = 128;
            }
        }
        if (voice[i].left) {
            voice[i].left--;
            all += voice[i].v.volume;
            if (speech[i].on) {
                if (speech[i].more)
                    speech[i].more--;
                else {
                    unpack(&speech[i], spoken[i]);
                    speech[i].more = 2;
                    voice[i].v.at = spoken[i];
                }
            }
            on[n++] = voice[i].v;
            voice[i].v.at += BLOCK / 4;
        }
    }
    s32 middle = 32768 + (CYCLE - 1024) * 32 - all * 128;
    mix(drumbuf[half], on, n, (u32)middle * 65537); /* so that the sum is right whatever overflows on the way */
#ifdef DRUMTIME
    drumvoices[n]++;
#endif
}
SOUND_ __attribute__((interrupt_handler)) void drums_(void) {
#ifdef DRUMTIME /* for measuring only: it disturbs TIMER() of what it interrupts now and then */
    static u16 before;
    u16 t = TIMER();
    drumgap = (u16)(t - before);
    before = t;
    next();
    t = TIMER() - t;
    drumtime += t;
    drumcount++;
    if (t > drummost)
        drummost = t;
    if (t > 40)
        drumlong++;
#else
    next();
#endif
}
extern u32 vectors2[];
void drumsbegin(void) { /* on the second SH-2 */
    if (!drumset[0])
        return; /* a song without drums */
    for (s32 k = 0; k < 2; k++)
        for (s32 i = 0; i < BLOCK; i++)
            drumbuf[k][i] = CYCLE / 2;
    IO16(0x20004032) = CYCLE;
    IO16(0x20004030) = 0x0185;
    for (s32 i = 0; i < 3; i++)
        PWM(8) = CYCLE / 2;
    vectors2[66] = (u32)drums_;
    IO32(0xffffffa8) = 66;
    IO16(0xfffffee2) = (IO16(0xfffffee2) & 0xf0ff) | 0x0f00;
    IO8(0xfffffe72) = 0;
    IO32(0xffffff94) = 0x20004038;
    IO32(0xffffffb0);
    IO32(0xffffffb0) = 1;
    s32 sr;
    __asm__ volatile("stc sr,%0" : "=r"(sr));
    sr = (sr & ~0xf0) | 0x70;
    next();
    __asm__ volatile("ldc %0,sr" : : "r"(sr));
}
