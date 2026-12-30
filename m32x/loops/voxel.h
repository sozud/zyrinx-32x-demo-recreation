/* The landscape of voxels for the SH-2 (voxel.s, voxel.c here): the same points as src/voxel.c. Each SH-2 draws every
   second column, ground and things, and needs nothing from the other: no waiting in between. */
#ifndef VOXEL_H
#define VOXEL_H
#include "loops.h"
#define STEPS 140
#define FIRST 272
#define STEP 17
#define LENS 212
#define MAXTHING 96
#define SCREEN 0x24000200
#ifndef VIEW /* const s32: x, y, z, yaw, pitch, as in Cam */
#define VIEW
typedef struct {
    s32 x, y, z, yaw, pitch, roll;
} View;
#endif
/* cell x, z of the map: its 64 points */
static inline const u16 *voxelcell(const u8 *map, const u16 *blocks, s32 x, s32 z) {
    x &= 127, z &= 127;
    return (const u16 *)(map + blocks[(z >> 2) * 32 + (x >> 2)] * 2048 + ((z & 3) * 4 + (x & 3)) * 128);
}
typedef struct {
    s16 w, h, wide, high;
    const signed char *at;
} VKind; /* at: its points column after column, 0..127 or below 0 for nothing */
typedef struct {
    s32 x, z;
    s16 kind, lift;
} VThing;
typedef struct {
    const u16
        *window;   /* the points of the map around the view, 256 x 128, color << 8 | height; voxel.s has their order */
    const u8 *map; /* blocks of 32 x 32 points: 4 x 4 cells of 8 x 8, row after row. Past the cache */
    const u16 *blocks;  /* 32 rows of 32: which block is there */
    s32 shiftx, shiftz; /* how far the blocks lie off the map's own edge */
    s32 seen;           /* so many steps can be seen before the haze hides all */
    u16 *cells;         /* which cell of the map is at each of the window's 16 x 32 places */
    const u16 *rows;    /* 128 colors for each step */
    const s32 *over;    /* LENS / distance, 16.16 */
    const VKind *kind;
    const VThing *thing;
    s32 nthing;
    const s16 *sine;
    u16 back;
    u8 (*marks)[W /
                2]; /* STEPS + 1 rows: where the columns end at the steps that things stand at. One for both SH-2s */
    u8 *high; /* for each column the highest row in this frame buffer that isn't sky, from the last picture drawn there;
                 all 0 if that isn't known. One for each buffer */
} Land;
typedef struct {
    s32 n;
    const s16 *off;
    s32 offstep, sa, ca, x, z;
    const u16 *window;
    const s32 *steps, *truth;
    u8 *mark;
    u16 *at;
    s32 free, free1, rows, free2;
} Columns; /* voxel.s knows the offsets */
typedef struct {
    s32 far, scale, left, right, u, du;
    const VThing *t;
    u8 step, near;
} Seen; /* a thing in the picture */
typedef struct {
    s32 steps[STEPS + 1][2], truth[STEPS + 1];
    Columns c;
    Seen seen[MAXTHING];
    Seen *order[MAXTHING];
    u8 slot[STEPS];
} Vox;                /* one for each SH-2 */
void voxelinit(void); /* once, before both */
void voxelload(const Land *l,
               const View *c); /* what comes into view, before both draw. The cache must be emptied then */
void voxeldraw(const Land *l, const View *c, u16 *picture, s32 part, s32 parts, Vox *v); /* parts: 1 or 2 */
void voxelsky(const u8 *reach, u8 *high, u16 *top, u32 back, s32 n, s32 step);
void voxelcolumns(const Columns *c);
void voxeltexels(u16 *to, const signed char *from, s32 v, s32 dv, s32 n, const u16 *colors); /* n > 0 */
#endif
