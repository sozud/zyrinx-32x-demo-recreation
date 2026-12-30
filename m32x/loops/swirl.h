/* The swirl for the SH-2 (swirl.s, swirl.c here): the same numbers as src/swirl.c. The screen is in the 32X's
   256-colour mode: a byte is the brightness, the palette is the ramp. The last two pictures stay in SDRAM (128,000
   bytes); the new one goes there and to the frame buffer. */
#ifndef SWIRL_H
#define SWIRL_H
#include "loops.h"
typedef struct {
    s16 step, x, y, r, a;
} SSpark;
typedef struct {
    s32 step, v[4];
} SKnot;
typedef struct {
    const SSpark *spark;
    s32 nspark;
    const SKnot *zooms, *turns, *row;
    s32 nzoom, nturn, nrow, rowdots, rowr, rowa, shades, loss;
} Swirl;
typedef struct {
    const u8 *from;
    s32 uf, us;
    u8 *to, *screen;
    s32 wf, ws, down, pairs;
    const u8 *half;
} Line;                         /* swirl.s knows the offsets */
void swirlinit(const Swirl *s); /* once, before both */
/* rows b0 to b1 - 1 of step n. from: the picture on the screen, to: the one before it, which becomes the new one;
   screen: the frame buffer, 320 bytes a row. Both SH-2s have to be done with step n - 1, and each has to empty its
   cache first: `from` was written by both. first: 0 at the start, one for each SH-2 */
void swirlstep(const Swirl *s, s32 n, const u8 *from, u8 *to, u8 *screen, s32 b0, s32 b1, s32 *first);
void swirlline(const Line *l);
#endif
