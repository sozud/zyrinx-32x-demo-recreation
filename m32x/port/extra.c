/* On the PC: the landscape of voxels and the swirl for the ROM. Their own files are compiled in, for their tables; the
 * layout is in rom.h */
#include <math.h>
#include <stddef.h>
#include <stdlib.h>
#include "../../src/voxel.c"
#include "../../src/swirl.c"
#include "rom.h"
#include "extra.h"
/* What is stored is the land: its map, the things on it and their pictures, the colours at each distance. map: a file
 * of its own */
void landRom(const char *dir, const char *name) {
    s32 i, x, y;
    char q[512];
    at32(offsetof(RomScene, nthing), nthing);
    at32(offsetof(RomScene, nkind), nkind);
    at32(offsetof(RomScene, over), used_());
    for (i = 0; i < seen; i++)
        full(over[i]);
    at32(offsetof(RomScene, rows), used_());
    for (i = 0; i < seen * 128; i++)
        half(rows[i / 128][i % 128]);
    at32(offsetof(RomScene, things), used_());
    for (i = 0; i < nthing; i++) {
        full(thing[i].x);
        full(thing[i].z);
        half(thing[i].kind);
        half(thing[i].lift);
    }
    at32(offsetof(RomScene, kinds), used_());
    for (i = 0; i < nkind; i++) {
        half(kind[i].w);
        half(kind[i].h);
        half(kind[i].wide);
        half(kind[i].high);
        full(kind[i].at - kindpoints);
    }
    at32(offsetof(RomScene, points), used_());
    for (i = 0; i < nkind; i++)
        for (x = 0; x < kind[i].w; x++)
            for (y = 0; y < kind[i].h; y++)
                byte(kind[i].at[y * kind[i].w + x]); /* column after column */
    /* the map's blocks, those in use: 4 x 4 cells of 8 x 8 points each */
    static u16 number[VMH * VMW / (VB * VB) + 1];
    s32 n = 0;
    at32(offsetof(RomScene, shiftx), vshiftx);
    at32(offsetof(RomScene, shiftz), vshiftz);
    at32(offsetof(RomScene, seen), seen);
    at32(offsetof(RomScene, blocks), used_());
    for (i = 0; i < VMH / VB * (VMW / VB); i++) {
        const u16 b = vindex[i / (VMW / VB)][i % (VMW / VB)];
        if (!number[b])
            number[b] = ++n;
        half(number[b] - 1);
    }
    const s32 room = n * VB * VB * 2;
    u8 *sheet = calloc(room, 1);
    for (i = 0; i <= VMH * VMW / (VB * VB); i++)
        for (y = 0; number[i] && y < VB; y++)
            for (x = 0; x < VB; x++) {
                const s32 at = ((((number[i] - 1) * 16 + y / 8 * 4 + x / 8) * 8 + y % 8) * 8 + x % 8) * 2;
                sheet[at] = vblock[i][y][x] & 127;
                sheet[at + 1] = vblock[i][y][x] >> 8;
            }
    snprintf(q, sizeof q, "%s/%s.map", dir, name);
    FILE *f = fopen(q, "wb");
    if (!f) {
        perror(q);
        exit(1);
    }
    for (i = 0; i < room; i++)
        fputc(sheet[i], f);
    if (fclose(f))
        exit(1);
}
/* What is stored is what the scene file says: where the lights are at which step. when: the time of each of the
 * television's pictures */
void swirlRom(const float *when, s32 ticks) {
    s32 i, j, from = 0, bad = 0;
    while (from < ticks && !swirlAt(lrintf(when[from] * 1000)))
        from++;
    for (i = 0; i < ticks; i++)
        if (swirlAt(lrintf(when[i] * 1000)) != (i < from ? 0 : (i - from) / 3 + 1))
            bad++;
    if (bad) {
        fprintf(stderr, "swirl: not a step every three pictures of the television\n");
        exit(1);
    }
    swirlReset();
    if (shades != 255 || loss < 2 || ramp[254] != ramp[255]) {
        fprintf(stderr, "swirl: no colour left for the black borders, see swirlpart.c\n");
        exit(1);
    }
    at32(offsetof(RomScene, firststep), from);
    at32(offsetof(RomScene, swirl), used_());
    const s32 head[] = {nspark, nzoom, nturn, nrow, rowdots, rowr, rowa, shades, loss};
    for (i = 0; i < 9; i++)
        full(head[i]);
    for (i = 0; i < 256; i++)
        half(ramp[i]);
    for (i = 0; i < nzoom; i++) {
        full(zooms[i].step);
        for (j = 0; j < 4; j++)
            full(zooms[i].v[j]);
    }
    for (i = 0; i < nturn; i++) {
        full(turns[i].step);
        for (j = 0; j < 4; j++)
            full(turns[i].v[j]);
    }
    for (i = 0; i < nrow; i++) {
        full(row[i].step);
        for (j = 0; j < 4; j++)
            full(row[i].v[j]);
    }
    for (i = 0; i < nspark; i++)
        for (j = 0; j < 5; j++)
            half(((const s16 *)&spark[i])[j]);
}
