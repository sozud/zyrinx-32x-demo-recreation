/* One processor's part of a picture. Compiled twice, with CPU 0 and 1, so that each has its own variables.
   1. TURN_: each takes every second cell of the world, sees whether it is in sight and turns its corners.
   2. SORT: the second one puts the faces in order.
   3. PREPARE: each cuts and projects half of them into a list of Polys. Meanwhile the main one has the 32X clear the
      frame buffer.
   4. DRAW: each draws all Polys from the back to the front, but only the rows of its own band. */
#define M32X
#include "../../src/r3d.h"
#include "rom.h"
extern Sheet sheet[MOSTSHEETS];
extern s16 *nextf, bucket[2048];
s32 band0, band1;
#ifdef NOSKY /* only to measure what the sky costs: the pictures are wrong */
#define SKYFROM 0x100
#else
#define SKYFROM (0x100 + W * VH)
#endif
#if CPU
#define EDGES extern
#else
#define EDGES
#endif
#if MOSTSHEETS > 1 && !defined CTINT
#define TINTFAST
#define TINTROOM __attribute__((section(".sbss.tint")))
#endif
#include "../../src/r3d.c"
#if MOSTSHEETS > 1
#define TINTS
#define TINTSHEET(s) ((s)->wide & (LOWER | UPPER))
#define TINTUP(s) ((s)->wide & UPPER ? 4 : 0)
#define TINTPAL ((const u16 *)tilepal)
#endif

/* The sky is filled by the 32X itself, 256 words at a time, once the last picture is off this frame buffer. The main
   processor starts the fillings between its other work, from the bottom up, so the rows above the highest Poly need
   none. 1: all done. Nobody may touch the frame buffer while it fills (Sega's 32X Hardware Manual p. 51: 7 + 3 clocks a
   word) */
static s32 skyat, skyend;
static s32 feed(void) {
    u32 s = IO16(0x2000410a);
    if ((s & 1) != (u32)job.shown || s & 2)
        return 0;
    if (skyat <= skyend)
        return 1;
    skyat -= 256;
    IO16(0x20004104) = 255;
    IO16(0x20004106) = skyat;
    IO16(0x20004108) = job.back;
    return 0;
}
#if !CPU
#define FEED() feed() /* fast.h does this between its steps */
#endif
/* m32x/loops/loops.h, whose types are partly those of r3d.h again */
typedef struct {
    s32 room[51];
} Fill;
#if MOSTSHEETS > 1
void fillinit(Fill *f, u16 *line, u32 picture, const u8 *sky, s32 band0, s32 band1, u32 rawtex);
s32 fillfast(Point *p, s32 n, const Sheet *sheet, Fill *f);
static Fill tiles;
static u16 line_[336] __attribute__((aligned(16))); /* textures are read past the cache */
#ifdef SLOWTILES
#define FILLTILE(p, n, sh) 1
#else
#define FILLTILE(p, n, sh) fillfast(p, n, sh, &tiles)
#endif
#endif
#include "fast.h"
void polyinit(Fill *f, u32 picture, s32 band0, s32 band1, void (*other)(const Poly *, s32, s32));
void polylist(const void *at, const void *end, Fill *f);
static void setup(const RomScene *s) {
    IO8(0xfffffe16) = 2; /* the timer: clock / 128 */
    lens = s->lens;
    fognear = s->fognear;
    fogfar = s->fogfar;
    dropnear = s->dropnear;
    splitnear = s->splitnear;
    nflat = s->nflat;
    pairs = s->pairs;
    rows0 = s->rows0;
    rows1 = s->rows1;
    cols0 = s->cols0;
    cols1 = s->cols1;
    for (s32 i = 0; i < 3; i++)
        sky[i] = s->sky[i];
    cloudwide = s->cloudwide;
    cloudrows = s->cloudrows;
    nlit = s->nlit;
    const Vec *l = (const Vec *)((const u8 *)s + s->lamps);
    for (s32 i = 0; i < nlit; i++)
        litlamp[i] = l[i];
    sunAt = s->sunat;
    sun = (Vec){s->sunx, s->suny, s->sunz};
}
void RENDER(s32 what) {
    IO8(0xfffffe92) = 0x11; /* empty the cache: the other one has written since */
    const Cam *c = &job.cam;
    sunOn = job.sunon;
    cloudatx = job.cloudx;
    cloudatz = job.cloudz;
    ncell = job.cells;
    firstcell = job.firstcell;
    if (what == SETUP)
        setup(job.scene);
#if !CPU
    if (what == FLY) { /* the free camera */
        s32 to[3];
        aim(c);
        for (s32 i = 0; i < 3; i++)
            to[i] = (job.move[0] * eye[0][i] + job.move[1] * eye[1][i] + job.move[2] * eye[2][i]) >> 14;
        JOB.cam.x += to[0];
        JOB.cam.y += to[1];
        JOB.cam.z += to[2];
    }
    if (what == WRITE) {
        char s[2] = {job.move[0], 0};
        drawText(job.move[1], job.move[2], s, 1, RGB(24, 24, 24));
    }
#endif
    if (what == TURN_) {
        REACHED(CPU, S_TURN_POINTS);
        skyend = 0x100;
        skyat = job.level ? 0x100 : SKYFROM;
        aim(c);
        turnCells(c, CPU);
    }
    if (what == SORT) {
        REACHED(CPU, S_SORT_FACES);
        norder = sortCells();
    }
    if (what == WAIT) {
        REACHED(CPU, S_WAIT_OTHER);
        while (IO16(COMM + 10) != IO16(COMM + 8))
            FEED();
    } /* for the other one */
    if (what == PREPARE) {
        REACHED(CPU, S_CUT_FACES);
        u16 began = TIMER();
        s32 mid = norder * job.share >> 8, i = CPU ? mid : 0, to = CPU ? norder : mid;
        Poly *h = (Poly *)polys[CPU];
        const u8 *last = (u8 *)polys[CPU] + polyroom - 600;
        opentop = 0;
        openfoot = H;
        highest = freerows();
        skycolor = (u16)job.back;
        for (; i < to; i++) {
            if ((u8 *)h > last) {
                full = 1;
                break;
            }
            h = makePoly(h, order[i]);
            FEED();
        }
        JOB.end[CPU] = (u8 *)h;
        {
            static s32 most;
            extern s32 polymost[2];
            if ((u8 *)h - (u8 *)polys[CPU] > most)
                *(volatile s32 *)((u32)&polymost[CPU] | RAW) = most = (u8 *)h - (u8 *)polys[CPU];
        }
        JOB.top[CPU] = highest;
        JOB.open[CPU][0] = opentop;
        JOB.open[CPU][1] = openfoot;
        JOB.made[CPU] = (u16)(TIMER() - began);
    }
    if (what == DRAW) {
        REACHED(CPU, S_DRAW_FACES);
        band0 = CPU ? job.cut : 0;
        band1 = CPU ? VH : job.cut;
        u16 began = TIMER();
        aim(c);
#ifdef CFILLS
        for (s32 i = 0; i < 2; i++)
            drawPolys((u8 *)polys[i], job.end[i]);
#else
        static Fill f;
        polyinit(&f, (u32)fb, band0, band1, drawOther);
#if MOSTSHEETS > 1
        fillinit(&tiles, line_, (u32)fb, sky, band0, band1, RAW);
#endif
        for (s32 i = 0; i < 2; i++)
            polylist(polys[i], job.end[i], &f);
#endif
        REACHED(CPU, S_DRAW_LIGHTS);
        quickLights(c);
        JOB.time[CPU] = (u16)(TIMER() - began);
    }
}
#if !CPU
void skyfrom(s32 foot) {
    skyat = (0x100 + foot * W + 255) & ~255;
} /* before the first fillsky: the rows from there on need none. A filling stays within 256 words from a multiple of
     256, and below 0x100 is the table of lines */
s32 fillsky(s32 top) {
    skyend = 0x100 + top * W;
    return feed();
}
#endif
