/* What is different when src/r3d.c is compiled for the 32X (it is included there by r3d.h) */
#ifndef M32X_H
#define M32X_H
#include "limits.h" /* made by convert: the size of the largest scene */
/* room for one picture. If more is in sight, some of it is left out and `full` is set: then compare.py fails.
   The lists have the size that the scene needs (room.txt, by way of convert.c): */
extern s32 mostseen, oneseen, mostinsight;
#define MOSTSEEN mostseen /* corners of the cells in sight, for both processors */
/* the most for one processor. The first fills from the bottom, the second from the top; sortCells looks whether they
 * met */
#define ONESEEN oneseen
#define MOSTINSIGHT mostinsight /* faces, half of them for each processor */
/* bytes for the Polys that one processor makes, where faces are shaded: those take twice the room */
#define POLYROOM 23552
#define POLYROOMTILE 20480 /* and where they have textures */
/* and where floors and walls are drawn in rows and columns, so that there are few */
#define POLYROOMLEVEL 9216
#define POLYROOMFLAT 23552 /* and where they aren't */
#define SOUNDROOM 5120     /* at the end of SDRAM, below the stacks: kept free for sound */
#define RAW 0x20000000     /* past the cache */
#define IO8(a) (*(volatile u8 *)(a))
#define IO16(a) (*(volatile u16 *)(a))
#define IO32(a) (*(volatile u32 *)(a))
#define fb ((u16(*)[W])0x24000200) /* after the table of lines */
extern Vec vtx[1], *cam3;
extern Face face[MOSTOTHERS];
extern const u16 tex[1][64 * 64]; /* no scene uses the textures that scene.c makes */
extern s32 band0, band1;          /* each processor's own */
#define BAND0 band0
#define BAND1 band1
static inline s32 MUL(s32 a, s32 b, int s) { /* s: a constant */
    s32 h;
    u32 l;
    __asm__("dmuls.l %2,%3\n\tsts mach,%0\n\tsts macl,%1" : "=r"(h), "=r"(l) : "r"(a), "r"(b) : "mach", "macl");
    return s ? (s32)((u32)h << (32 - s) | l >> s) : (s32)l;
}
/* what both processors share. The main one writes `job` past the cache, then the number of the work into COMM8; the
 * second answers in COMM10 */
enum { SETUP = 1, TURN_, SORT, WAIT, PREPARE, DRAW, FLY, WRITE, PART };
typedef struct {
    Cam cam;
    const void *scene;
    s32 cloudx, cloudz, cells, firstcell;
    s32 cut, sunon, shown, back;
    u32 time[2];
    u8 *end[2];
    s32 top[2], open[2][2], level, share;
    u32 made[2];
    s32 move[3];
    void (*part)(s32 cpu, const s32 *a);
    s32 arg[4];
} Job; /* top: the highest row any Poly of each processor reaches. share: how many of 256 faces the main one prepares;
made: how long each took. part, arg: for PART, see part.h. move: for FLY, how far to the right, up, ahead, as the camera
looks; for WRITE, letter, x, y */
extern u32 *polys[2];
extern s32 polyroom; /* in `arena` (main.c), where each scene has its own division */
extern Job job;
extern s32 norder;
#define JOB (*(volatile Job *)((u32) & job | RAW))
#define COMM 0x20004020
#include "steps.h"
extern volatile u32 trace[2][2]; /* for each processor: how many steps, the last one. The cache writes through, so SDRAM
                                    always has them */
#define REACHED(cpu, s) (trace[cpu][0]++, trace[cpu][1] = (s))
static inline u16 TIMER(void) {
    u16 t = IO8(0xfffffe12) << 8;
    return t | IO8(0xfffffe13);
} /* clock / 128 */
#endif
