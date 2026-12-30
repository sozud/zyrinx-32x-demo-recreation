/* An SH-2 that can't go on, or that the 68000 has asked where it is, answers here until somebody presses Reset. The
 * 68000 shows it: crash68.c */
#include "../../src/r3d.h"
#include "steps.h"
#define IO16(a) (*(volatile u16 *)(a))
#define IO32(a) (*(volatile u32 *)(a))
#define RAW 0x20000000
#define COMM 0x20004020
extern volatile u32 trace[2][2];
extern s32 where, told; /* the other one's steps too: it may be past answering */
#define NOW(v) (*(volatile u32 *)((u32) & (v) | RAW))
__attribute__((section(".crash"), noreturn)) void
tell(const u32 *r, u32 which) { /* r: PR, r1 to r14, r0, PC, SR. which: the vector, + 128 on the second one */
    u32 t[TELL], cpu = which >> 7 & 1, vector = which & 127, i;
    if (cpu) {
        IO32(0xffffff9c);
        IO32(0xffffff9c) = 0;
        IO16(0x20004030) = 0;
    } /* the drums' DMA and the PWM */
    IO16(0x2000401a) = 0;
    (void)IO16(0x2000401a);
    t[T_CPU] = cpu;
    t[T_VECTOR] = vector;
    t[T_PC] = r[16];
    t[T_SR] = r[17];
    t[T_PR] = r[0];
    t[T_SP] = r[17] == ~0u ? r[16] : (u32)(r + 18);
    t[T_COUNT] = NOW(trace[cpu][0]);
    t[T_STEP] = NOW(trace[cpu][1]);
    t[T_SCENE] = NOW(where);
    t[T_TIME] = NOW(told);
    t[T_COUNT2] = NOW(trace[!cpu][0]);
    t[T_STEP2] = NOW(trace[!cpu][1]);
    t[T_R0] = r[15];
    for (i = 0; i < 14; i++)
        t[T_R0 + 1 + i] = r[1 + i];
    /* who called: what lies on the stack and has a call (jsr, bsr, bsrf) two instructions before it. Old values may be
     * among them */
    u32 sp = t[T_SP], end = cpu ? 0x06040000 : 0x0603f000, found = 0;
    for (i = 0; i < 4; i++)
        t[T_FROM + i] = 0;
    if (!(sp & 3) && sp >= end - 0x1000 && t[T_SR] != ~0u)
        for (; sp < end && found < 4; sp += 4) {
            u32 v = IO32(sp);
            if ((v & 1) || v < 0x06000004 || v >= 0x0603e000)
                continue;
            u16 op = IO16(v - 4);
            if ((op & 0xf0ff) == 0x400b || (op & 0xf000) == 0xb000 || (op & 0xf0ff) == 0x0003)
                t[T_FROM + found++] = v;
        }
    if (vector != V_HANG)
        IO16(COMM + 8) = DEAD;
    for (;;) {
        u16 q = IO16(COMM + 12);
        if ((q & 0xff00) != ASK || q != IO16(COMM + 12) || (q >> 6 & 3) != cpu || (q & 63) >= TELL * 2)
            continue;
        IO16(COMM + 14) = (q & 1) ? t[(q & 63) >> 1] : t[(q & 63) >> 1] >> 16;
        IO16(COMM + 10) = q;
    }
}
