/* The landscape of voxels in the ROM: how it lies in SDRAM, and one SH-2's part of a picture. The code is
 * m32x/loops/voxel.* */
#include "../loops/voxel.h"
#include "rom.h"
#include "part.h"
static Land land;
static Vox *vox;
static u8 *high; /* high: one for each frame buffer, 160 bytes */
u8 *landbegin(const RomScene *s, const u16 *map, const s16 *sine, u16 back,
              u8 *at) { /* from `at` on. The first byte that is free then */
    const u8 *base = (const u8 *)s;
    const RomKind *k = (const RomKind *)(base + s->kinds);
    s32 i;
#define ROOM(p, bytes)                                                                                                 \
    do {                                                                                                               \
        p = (void *)at;                                                                                                \
        at += ((bytes) + 15) & ~15;                                                                                    \
    } while (0)
#define PLACE(p, from, bytes)                                                                                          \
    do {                                                                                                               \
        u32 *to_;                                                                                                      \
        ROOM(to_, bytes);                                                                                              \
        p = (const void *)to_;                                                                                         \
        for (i = 0; i < (s32)((bytes) + 3) >> 2; i++)                                                                  \
            to_[i] = ((const u32 *)(base + (from)))[i];                                                                \
    } while (0)
    land = (Land){.shiftx = s->shiftx,
                  .shiftz = s->shiftz,
                  .seen = s->seen,
                  .map = (const u8 *)((u32)map | RAW),
                  .blocks = (const u16 *)(base + s->blocks),
                  .nthing = s->nthing,
                  .sine = sine,
                  .back = back};
    PLACE(land.rows, s->rows, s->seen * 128 * 2);
    PLACE(land.over, s->over, s->seen * 4);
    PLACE(land.thing, s->things, s->nthing * sizeof(VThing));
    ROOM(land.window, 256 * 128 * 2);
    ROOM(land.cells, 512 * 2);
    for (i = 0; i < 512; i++)
        land.cells[i] = 0xffff; /* nothing there yet */
    VKind *q;
    ROOM(q, s->nkind * sizeof *q);
    for (i = 0; i < s->nkind; i++)
        q[i] = (VKind){k[i].w, k[i].h, k[i].wide, k[i].high,
                       (const signed char *)((u32)(base + s->points + k[i].at) | RAW)};
    land.kind = q;
    ROOM(land.marks, (s->seen + 1) * (W / 2));
    ROOM(vox, 2 * sizeof *vox);
    ROOM(high, 2 * (W / 2));
    for (i = 0; i < W; i++)
        high[i] = 0; /* what the frame buffers hold is no landscape yet */
    voxelinit();
    return at;
}
void landload(const void *c) {
    voxelload(&land, c);
}
/* a: which frame buffer, the camera */
void landpart(s32 cpu, const s32 *a) {
    static Land own[2];
    own[cpu] = land;
    own[cpu].high = high + a[0] * (W / 2);
    voxeldraw(&own[cpu], (const View *)a[1], (u16 *)SCREEN, cpu, 2, &vox[cpu]);
}
