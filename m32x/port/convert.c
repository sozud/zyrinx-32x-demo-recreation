/* Scene to ROM tables (runs on the PC):  convert OUTDIR NAME ...  from the project's folder.
   Uses the project's own loader and camera (scene.c and r3d.c are compiled in). The path is stored as one camera for
   each picture of the television (59.94 a second); everything else is the world, in cells of 16 m (cells.h). Writes
   NAME.bin (big endian, layout in rom.h), NAME.times (the time of each camera, for build/demo --dump), sine.bin,
   limits.h */
#include <stddef.h>
#include <stdint.h>
#include "../../src/r3d.c"
#include "../../src/scene.c"
#include "rom.h"
#include "cells.h"
#include "extra.h"

static u8 *out;
static size_t used, room;
void byte(int v) {
    if (used == room)
        out = realloc(out, room = room * 2 + 65536);
    out[used++] = v;
}
void half(int v) {
    byte(v >> 8 & 255);
    byte(v & 255);
}
void full(s32 v) {
    half(v >> 16);
    half(v);
}
static void align(int n) {
    while (used % n)
        byte(0);
}
size_t used_(void) {
    return used;
}
void at32(size_t at, s32 v) {
    for (int i = 0; i < 4; i++)
        out[at + i] = (u32)v >> (24 - 8 * i);
}
static void save(const char *dir, const char *name, const char *end, const void *p, size_t n) {
    char q[512];
    snprintf(q, sizeof q, "%s/%s%s", dir, name, end);
    FILE *f = fopen(q, "wb");
    if (!f || fwrite(p, 1, n, f) != n || fclose(f)) {
        perror(q);
        exit(1);
    }
}
#define MOST(m, v)                                                                                                     \
    do {                                                                                                               \
        if ((v) > (m))                                                                                                 \
            m = v;                                                                                                     \
    } while (0)
static int ticks;
static float *when;
static int sunTick(float t) {
    int i = 0;
    while (i < ticks && when[i] < t)
        i++;
    return i;
} /* the first camera at t or later */

/* a card's letters and pictures as sceneDraw has them, looked at for every picture of the television */
static u16 still_[H][W];
static void event(int tick, int what, int letter, int x, int y) {
    half(tick);
    byte(what);
    byte(letter);
    half(x);
    half(y);
}
static void pack(void) { /* see rom.h. The longest way at each place */
    const u16 *a = still_[0];
    static int head[65536], next_[W * H];
    int n = W * H, i, j, k, lit = 0;
    size_t at = 0;
    memset(head, -1, sizeof head);
#define HASH(i) ((u16)(a[i] * 31 + a[(i) + 1] * 977))
    for (i = 0; i < n;) {
        int most = 0, way = 0;
#define TRY(d)                                                                                                         \
    do {                                                                                                               \
        for (k = 0; i + k < n && k < 16383 && a[i + k] == a[i + k - (d)]; k++)                                         \
            ;                                                                                                          \
        if (k > most)                                                                                                  \
            most = k, way = d;                                                                                         \
    } while (0)
        if (i)
            TRY(1);
        if (i >= W)
            TRY(W);
        if (i + 1 < n)
            for (j = head[HASH(i)]; j >= 0; j = next_[j])
                TRY(i - j);
        if (most < 3)
            most = 1, way = 0;
        if (way) {
            half((way == 1 ? 1 : way == W ? 2 : 3) << 14 | most);
            if (way != 1 && way != W)
                half(way);
            lit = 0;
        } else {
            if (!lit)
                at = used, half(0);
            half(a[i]);
            lit++;
            out[at] = lit >> 8;
            out[at + 1] = lit;
        }
        for (k = 0; k < most; k++, i++)
            if (i + 1 < n) {
                int h = HASH(i);
                next_[i] = head[h];
                head[h] = i;
            }
    }
}
static void cardEvents(const char *name) {
    int dimmed = 0, i, k, n = 0, on = 0, typed = 0, light = 128, count[8] = {0};
    size_t from = used;
    at32(offsetof(RomScene, events), used);
    event(0, CLEARED, 0, 0, 0);
    n++;
    for (i = 0; i < ticks; i++) {
        float t = when[i];
        int now = t >= scene.still0 && t < scene.still1;
        if (now != on) {
            if (scene.nlines) {
                fprintf(stderr, "%s: a picture and lines\n", name);
                exit(1);
            }
            event(i, now ? STILL : CLEARED, 0, 0, 0);
            n++;
            on = now;
            typed = 0;
        }
        if (on && scene.ntyped > 1) { /* the same sums as in sceneDraw */
            int m = floorf((t - scene.typed0) / scene.typedstep) + 1, x;
            if (m >= scene.ntyped)
                m = scene.ntyped - 1;
            x = m < scene.ntyped - 1 ? m > 0 ? scene.typed[m] : 0 : W;
            if (x > typed) {
                event(i, TYPED, 0, typed, x);
                n++;
                typed = x;
            }
        }
        if (on && sceneLight(t) != light) {
            light = sceneLight(t);
            event(i, DIM, light, 0, 0);
            n++;
            dimmed = 1;
        }
        for (k = 0; k < scene.nlines; k++) {
            const Line *l = &scene.line[k];
            int m = (t - l->t) * 30 + 1, len = strlen(l->s);
            if (m > 0 && l->big)
                m = 99;
            if (m > len)
                m = len;
            for (; count[k] < m; count[k]++, n++) {
                int x = (l->x < 0 ? (W - textWidth(l->s)) / 2 : l->x) * 16;
                for (int j = 0; j < count[k]; j++)
                    x += titlewide[l->s[j] - 32];
                event(i, LETTER, l->s[count[k]], x >> 4, l->y);
            }
        }
    }
    at32(offsetof(RomScene, nevent), n);
    at32(offsetof(RomScene, striprow), scene.ntyped > 1 ? scene.typed[0] : H);
    size_t bytes = used - from, before;
    align(4);
    before = used;
    at32(offsetof(RomScene, still), used);
    if (scene.still1 > scene.still0)
        memcpy(still_, still, sizeof still_), pack();
    if (scene.ntyped > 1 && scene.typed[0] + nunder <= H) {
        align(4);
        at32(offsetof(RomScene, nunder), nunder);
        at32(offsetof(RomScene, under), used);
        for (i = 0; i < nunder * W; i++)
            half(under[0][i]);
    }
    at32(offsetof(RomScene, dims), dimmed);
    printf("%s: a card, %d events in %zu bytes; picture %zu bytes, unpacked %d\n", name, n, bytes, used - before,
           scene.still1 > scene.still0 ? W * H * 2 : 0);
}

int main(int argc, char **argv) {
    static int mcells = 1, mcorners = 1, mfaces = 1, mothers = 1, mtints = 1, mground = 1, msheets = 1, bad;
    char b[512];
    int i, k;
    if (argc < 3) {
        fprintf(stderr, "convert OUTDIR NAME ...\n");
        return 2;
    }
#ifdef LOOPS
    endfade = 0;
#endif
    for (int a = 2; a < argc; a++) {
        snprintf(b, sizeof b, "scenes/%s.txt", argv[a]);
        if (!loadScene(b) || errors) {
            fprintf(stderr, "%s: errors\n", b);
            return 1;
        }
        if (a == 2) {
            used = 0;
            for (i = 0; i < 4096 + 1024; i++)
                half(sine[i]);
            save(argv[1], "sine", ".bin", out, used);
        }
        if (scene.kind != CARD && (scene.nlines || scene.still1 > scene.still0)) {
            fprintf(stderr, "%s: writing on a scene that has a camera\n", b);
            return 1;
        }
        if (scene.kind != WORLD)
            nface = 0;
        cutCells();
        ticks = (scene.t1 - scene.t0) * 59.94f;
        char *times = malloc(ticks * 20), *p = times;
        when = realloc(when, ticks * sizeof *when);
        used = 0;
        for (i = 0; i < (int)sizeof(RomScene); i++)
            byte(0);
        int straight = 1;
        static u8 tall[MAXSHEET];
        memset(tall, 0, sizeof tall);
        size_t cams = used;
        if (scene.kind != WORLD)
            pairs = 0, rows0 = 0, rows1 = H, nflat = nlit = nsheet = 0;
        for (i = 0; i < ticks; i++) { /* the time goes through text, as it does for build/demo --dump */
            char s[32];
            Cam c;
            snprintf(s, sizeof s, "%.4f", scene.t0 + i / 59.94);
            when[i] = atof(s);
            p += snprintf(p, 20, "%s\n", s);
            if (scene.kind == CARD || scene.kind == SWIRL)
                continue;
            sceneCam(when[i], &c);
            if (c.pitch != (s16)c.pitch)
                bad = 1;
            if (c.yaw | c.pitch | c.roll)
                straight = 0;
            full(c.x);
            full(c.y);
            full(c.z);
            half(c.yaw);
            half(c.pitch);
            half(c.roll);
            s32 there = ncell;
            for (s32 k_ = scene.nlate; k_-- && when[i] < scene.late[k_];)
                there = earlycells[k_];
            half(there | (when[i] < scene.until ? 0 : untilcells ? 0x8000 : 0));
        }
        save(argv[1], argv[a], ".times", times, p - times);
        for (i = 0; i < nface; i++)
            if (quick[i].kind == LEVEL) {
                at32(offsetof(RomScene, level), 1);
                tall[face[quick[i].index].tex - MAXTEX] = 2;
                if (!straight) {
                    fprintf(stderr, "%s: `level` is for a camera that never turns\n", argv[a]);
                    bad = 1;
                    break;
                }
            }
        if (straight)
            for (i = 0; i < nface; i++)
                if (quick[i].kind == PANE) { /* walls that are drawn in columns: r3d.c's drawWall */
                    const Face *f = &face[quick[i].index];
                    const Vec *q[4];
                    for (k = 0; k < 4; k++)
                        q[k] = &vtx[f->v[k & 3]];
                    int s = f->tex - MAXTEX, w = f->n == 4 && sheet[s].wide & LOW && !(sheet[s].wide & FOGGY) &&
                                                 isWall(q[0], q[1], q[2], q[3], f->uv);
                    if (w)
                        quick[i].kind = UPRIGHT;
                    tall[s] |= w ? 1 : 2;
                    if (tall[s] == 3) {
                        fprintf(stderr, "%s: sheet %d has walls and others\n", argv[a], s);
                        bad = 1;
                    }
                }
        const s32 head[] = {/* in the order of RomScene */ scene.kind,
                            ticks,
                            lens,
                            fognear,
                            fogfar,
                            dropnear,
                            splitnear,
                            pairs,
                            rows0,
                            rows1,
                            cols0,
                            cols1,
                            sky[0] << 24 | sky[1] << 16 | sky[2] << 8,
                            nsheet,
                            nlit,
                            ncell,
                            ncorner,
                            ntint,
                            nface,
                            nother,
                            npane,
                            nflat,
                            spanx,
                            spany,
                            scene.sun1 > scene.sun0 ? sunTick(scene.sun0) : 0,
                            scene.sun1 > scene.sun0 ? sunTick(scene.sun1) : 0,
                            sunAt,
                            sun.x,
                            sun.y,
                            sun.z,
                            untilcells};
        _Static_assert(sizeof head == offsetof(RomScene, lamps), "as in rom.h");
        for (i = 0; i < (int)(sizeof head / 4); i++)
            at32(i * 4, head[i]);
        at32(offsetof(RomScene, cams), cams);
        {
            int room[4] = {1704, 1000, 1100, 0};
            char l[200], w[80];
            FILE *f = fopen("m32x/port/room.txt", "r");
            if (!f) {
                fprintf(stderr, "no m32x/port/room.txt\n");
                return 1;
            }
            while (fgets(l, sizeof l, f))
                if (sscanf(l, "%79s", w) == 1 && !strcmp(w, argv[a]))
                    sscanf(l, "%*s %d %d %d %d", room, room + 1, room + 2, room + 3);
            fclose(f);
            for (i = 0; i < 4; i++)
                at32(offsetof(RomScene, mostseen) + 4 * i, room[i]);
        }
        static float ended;
        at32(offsetof(RomScene, gap),
             a > 2 && scene.t0 > ended && scene.t0 < ended + 4 ? (int)((scene.t0 - ended) * 59.94f + .5f) : 0);
        ended = scene.t1;
        at32(offsetof(RomScene, lamps), used);
        for (i = 0; i < nlit; i++) {
            full(litlamp[i].x);
            full(litlamp[i].y);
            full(litlamp[i].z);
        }
        size_t world = used;
        at32(offsetof(RomScene, cells), used);
        for (i = 0; i < ncell; i++) {
            const Cell *c = &cell[i];
            full(c->x);
            full(c->y);
            full(c->z);
            full(c->r);
            half(c->corner);
            half(c->face);
            half(c->ncorners);
            half(c->nfaces);
        }
        at32(offsetof(RomScene, nfall), nfall);
        at32(offsetof(RomScene, falls), used);
        for (i = 0; i < nfall; i++) {
            full(fallcell[i]);
            full(cell[fallcell[i]].y);
            full(fall[i].period);
            full(fall[i].phase);
            full(fall[i].push);
            full(fall[i].pull);
        }
        at32(offsetof(RomScene, faces), used);
        for (i = 0; i < nface; i++) {
            const Quick *q = &quick[i];
            for (k = 0; k < 4; k++)
                half(q->v[k]);
            for (k = 0; k < 3; k++)
                byte(q->c[k]);
            byte(q->bias);
            byte(q->n);
            byte(q->kind);
            half(q->index);
        }
        at32(offsetof(RomScene, others), used);
        for (i = 0; i < nother; i++) {
            const Face *f = &face[isother[i]];
            for (k = 0; k < 4; k++)
                half(0);
            half(f->tex);
            byte(f->n);
            byte(f->kind);
            byte(f->bias);
            for (k = 0; k < 12; k++)
                byte(f->c[k / 3][k % 3]);
            for (k = 0; k < 8; k++)
                byte(f->uv[k / 2][k % 2]);
            byte(0);
        }
        at32(offsetof(RomScene, panes), used);
        for (i = 0; i < npane; i++) {
            const Pane *q = &pane[i];
            for (k = 0; k < 8; k++)
                byte(q->uv[k / 2][k % 2]);
            for (k = 0; k < 4; k++)
                byte(q->light[k]);
            half(q->sheet);
            half(q->tint);
        }
        at32(offsetof(RomScene, cloudwide), cloudwide);
        at32(offsetof(RomScene, cloudrows), cloudrows);
        for (i = 0; i < 4; i++)
            at32(offsetof(RomScene, cloud) + i * 4, scene.cloud[i]);
        _Static_assert(sizeof(Pane) == 16, "as in rom.h");
        _Static_assert(sizeof(Face) == 34 && sizeof(Quick) == 16 && sizeof(Cell) == 24 && sizeof(RomCam) == 20,
                       "as in rom.h");
        at32(offsetof(RomScene, corners), used);
        for (i = 0; i < ncorner; i++) {
            half(corner[i].x);
            half(corner[i].y);
            half(corner[i].z);
        }
        align(4);
        at32(offsetof(RomScene, tints), used);
        for (i = 0; i < ntint; i++)
            for (k = 0; k < 4; k++)
                byte(tint[i].c[k]);
        at32(offsetof(RomScene, clouds), used);
        for (i = 0; i < cloudwide * cloudrows; i++)
            byte(cloudlight[i]);
        align(4);
        if (ncorner > 65535) {
            fprintf(stderr, "too many corners\n");
            bad = 1;
        }
        world = used - world;
        align(4);
        size_t sheets = used, before;
        at32(offsetof(RomScene, sheets), used);
        for (i = 0; i < nsheet; i++) {
            full(0);
            half(sheet[i].wide);
            half(sheet[i].rows);
        } /* wide again below, for 4 bits */
        /* grey patterns of 16 levels (src/tint.h): two of a size share their bytes */
        static int mate[MAXSHEET], four[MAXSHEET];
        for (i = 0; i < nsheet; i++)
            mate[i] = -1, four[i] = tinted && sheet[i].wide & FOGGY;
        for (i = 0; i < nsheet; i++)
            if (four[i] && mate[i] < 0)
                for (k = i + 1; k < nsheet; k++)
                    if (four[k] && mate[k] < 0 && sheet[k].wide == sheet[i].wide && sheet[k].rows == sheet[i].rows) {
                        mate[i] = k;
                        mate[k] = i;
                        break;
                    }
        before = used;
        for (i = 0; i < nsheet; i++) {
            if (four[i]) {
                int up = mate[i] >= 0 && mate[i] < i;
                out[sheets + i * 8 + 5] = sheet[i].wide | (up ? UPPER : LOWER);
                if (up)
                    continue; /* written with the other one */
                align(4);
                at32(sheets + i * 8, used + 64);
                if (mate[i] >= 0)
                    at32(sheets + mate[i] * 8, used + 64); /* TINTOFF, TINTMORE */
                for (k = -64; k < ((sheet[i].rows + 1) << (sheet[i].wide & 15)) + 256; k++)
                    byte(((const u8 *)sheet[i].at)[k] | (mate[i] >= 0 ? ((const u8 *)sheet[mate[i]].at)[k] << 4 : 0));
                continue;
            }
            align(4);
            at32(sheets + i * 8, used);
            if (tall[i] == 1)
                for (int u = 0; u < 1 << (sheet[i].wide & 15); u++)
                    for (k = 0; k <= sheet[i].rows; k++)
                        byte(((const u8 *)sheet[i].at)[k << (sheet[i].wide & 15) | u]);
            else if (sheet[i].wide & LOW)
                for (k = 0; k < (sheet[i].rows + 1) << (sheet[i].wide & 15); k++)
                    byte(((const u8 *)sheet[i].at)[k]);
            else
                for (k = 0; k < (sheet[i].rows + 1) << sheet[i].wide; k++)
                    half(sheet[i].at[k]);
        }
        align(4);
        if (ntilecolors) {
            at32(offsetof(RomScene, pal), used);
            size_t pal_ = used;
            if (tinted) {
                int most = 0;
                for (i = 0; i < npane; i++)
                    for (k = 0; k < 4; k++)
                        if ((pane[i].tint >> 4 * k & 15) > most)
                            most = pane[i].tint >> 4 * k & 15;
                for (i = 0; i < (most / 2 + 1) * 2048; i++)
                    half(tintpal[i]);
            } else
                for (i = 0; i < (tilehazy ? PALETTES : 32); i++)
                    for (k = 0; k < 128; k++)
                        half(tilepal[i][k]);
            at32(offsetof(RomScene, palbytes), used - pal_);
        }
        if (scene.kind == CARD) {
            cardEvents(argv[a]);
            align(16);
            save(argv[1], argv[a], ".bin", out, used);
            free(times);
            continue;
        }
        if (scene.kind == VOXEL || scene.kind == SWIRL) {
            before = used;
            if (scene.kind == VOXEL)
                landRom(argv[1], argv[a]);
            else
                swirlRom(when, ticks);
            printf("%s: %zu KB%s\n", argv[a], (used - before + 1023) >> 10,
                   scene.kind == VOXEL ? ", the map 1024 KB" : "");
            align(16);
            save(argv[1], argv[a], ".bin", out, used);
            free(times);
            continue;
        }
        printf(
            "%s: %d faces (%d with textures, %d glows), %d cells with %d corners: %zu KB, in SDRAM too if there is room; path %zu KB; textures %zu KB\n",
            argv[a], nface, npane, nother, ncell, ncorner, (world + 1023) >> 10, (ticks * sizeof(RomCam) + 1023) >> 10,
            (used - before + 1023) >> 10);
        MOST(mcells, ncell);
        MOST(mcorners, ncorner);
        MOST(mfaces, nface);
        MOST(mothers, nother);
        MOST(mtints, ntint);
        MOST(mground, nflat);
        MOST(msheets, nsheet);
        align(16);
        save(argv[1], argv[a], ".bin", out, used);
        free(times);
    }
    int n = snprintf(
        b, sizeof b,
        "/* made by convert */\n#define MOSTCELLS %d\n#define MOSTCORNERS %d\n#define MOSTFACES %d\n#define MOSTOTHERS %d\n#define MOSTGROUND %d\n#define MOSTTINTS %d\n#define MOSTSHEETS %d\n",
        mcells, mcorners, mfaces, mothers, mground, mtints, msheets);
    save(argv[1], "limits", ".h", b, n);
    return bad;
}
