/* Lemon's landscape, drawn the way Amok does it (terrain.c and sprite.c there; the code here is new). Each column, two
   points wide, goes from the front to the back in steps of 17/16 of a map point and adds a piece wherever the ground is
   higher than what is drawn. Looking up and down moves the horizon. The row that each step ends at is kept: it hides
   the things on the map, flat pictures that always face the camera, except where the ground is just in front of them
   (1/16 of the way). On a 32X the map would stay in the cartridge; the rest, tables and all, is 70 KB. */
#include "r3d.h"
#include <stdio.h>
#include <string.h>
#define STEPS 140 /* as many as Amok has */
#define FIRST 272 /* the first step is at 17 map points; all distances in 1/16 */
#define STEP 17
/* points on the screen for a slope of 1. Measured on the tape; Amok's numbers give 213 */
#define LENS 212
#define MAXTHING 96
#define MAXKIND 16
#define KINDPOINTS 0x10000
u16 vblock[VMH * VMW / (VB * VB) + 1][VB][VB]; /* height (1/4 of a map point) << 8 | color */
u16 vindex[VMH / VB][VMW / VB];
s32 vshiftx, vshiftz;
#ifdef OWNERS
#define OWN(y, x, w) owners[y][x] = (w)
#else
#define OWN(y, x, w) (void)0
#endif
typedef struct {
    char name[12];
    s16 w, h, wide, high;
    const u8 *at;
} Kind; /* wide, high: 1/16 of a map point */
typedef struct {
    s32 x, z;
    s16 kind, lift;
} Thing;
static u16 rows[STEPS][128]; /* the colors at each distance */
static u8 ends[W / 2][STEPS], kindpoints[KINDPOINTS];
static s32 over[STEPS]; /* LENS / distance, 16.16 */
static Kind kind[MAXKIND];
static Thing thing[MAXTHING];
static s32 nkind, nthing, used, loaded;
static s32 seen; /* so many steps can be seen: from there on the haze hides every colour */

/* The things fade earlier than the land: on the tape half of a plant's colour is gone at 74 map points, all of it at
 * about 104. Which step of the land they look like */
static s32 faded(s32 at) {
    s32 more = (at - 40) * 43 >> 5;
    return at <= 40 ? at : at + (more < 16 ? more : 16);
}
static void drawThings(const Cam *c, s32 sa, s32 ca, s32 horizon) {
    s16 order[MAXTHING];
    s32 far[MAXTHING], n = 0, i, j;
    for (i = 0; i < nthing; i++) { /* the ones ahead, sorted: the farthest first */
        s32 x = thing[i].x - c->x, z = thing[i].z - c->z, d = MUL(x, sa, 14) + MUL(z, ca, 14); /* 1/256 */
        if (d < 5 * 256 || (d >> 4) - FIRST >= STEPS * STEP)
            continue;
        for (j = n++; j > 0 && far[order[j - 1]] < d; j--)
            order[j] = order[j - 1];
        order[j] = i;
        far[i] = d;
    }
    for (i = 0; i < n; i++) {
        const Thing *t = &thing[order[i]];
        const Kind *k = &kind[t->kind];
        s32 d = far[order[i]], at = ((d >> 4) - FIRST) / STEP, near = ((d * 15 >> 8) - FIRST) / STEP;
        if (at < 0)
            at = 0;
        if (near < 0)
            near = 0;
        if ((at = faded(at)) >= seen)
            continue;
        s32 side = MUL(t->x - c->x, ca, 14) - MUL(t->z - c->z, sa, 14), scale = (LENS << 16) / (d >> 4);
        cost.divs += 3; /* points on the screen for 1/16, 12 bits */
        s32 y = ((landAt(t->z >> 8, t->x >> 8) >> 8) + t->lift) * 64 - c->y;
        s32 w = k->wide * scale >> 12, h = k->high * scale >> 12,
            x0 = (W / 2 << 4) + ((side >> 4) * scale >> 12) - (w >> 1),
            y1 = (horizon >> 4) - (((y >> 2) * (scale >> 2)) >> 12); /* 1/16 points */
        if (w < 16 || h < 16)
            continue;
        s32 du = (k->w << 20) / w, dv = (k->h << 20) / h, left = (x0 + 15) >> 4, right = (x0 + w + 15) >> 4,
            top = (y1 - h + 15) >> 4, bottom = (y1 + 15) >> 4;
        s32 u = (left * 16 - x0) * (du >> 4), v0 = (top * 16 - (y1 - h)) * (dv >> 4);
        const u16 *q = rows[at];
        if (left < 0)
            u -= left * du, left = 0;
        if (right > W)
            right = W;
        if (top < 0)
            v0 -= top * dv, top = 0;
        for (; left < right; left++, u += du) {
            s32 last = ends[left >> 1][near] < bottom ? ends[left >> 1][near] : bottom, v = v0, a = u >> 16;
            if (a >= k->w)
                break;
            for (j = top; j < last && v >> 16 < k->h; j++, v += dv) {
                u8 p = k->at[(v >> 16) * k->w + a];
                if (p < 128) {
                    fb[j][left] = q[p];
                    OWN(j, left, THING + order[i]);
                }
            }
            if (last > top)
                cost.texels += last - top;
        }
    }
}
void renderVoxel(const Cam *c) {
    s32 a = c->yaw >> 4, f = c->yaw & 15, sa = SIN(a) + (((SIN(a + 1) - SIN(a)) * f) >> 4),
        ca = COS(a) + (((COS(a + 1) - COS(a)) * f) >> 4);
    s32 horizon = (H / 2 << 8) + (c->pitch * 5327 >> 10), col, i; /* 24.8 */
    u16 back = RGB(sky[0] >> 3, sky[1] >> 3, sky[2] >> 3);
    for (col = 0; col < W / 2; col++) {
        s32 off = (col * 2 + 1 - W / 2) * 16384 /
                  LENS; /* how far to the side for each step ahead, 14 bits; a table on the 32X */
        s32 dx = sa + MUL(off, ca, 14), dz = ca - MUL(off, sa, 14);
        s32 x = (c->x << 8) + dx * 4 * STEP, z = (c->z << 8) + dz * 4 * STEP, y = H;
        dx = dx * STEP >> 2;
        dz = dz * STEP >> 2; /* 16.16 */
        for (i = 0; i < seen; i++, x += dx, z += dz) {
            u16 m = landAt(z >> 16, x >> 16);
            s32 top = (horizon - MUL((m >> 8) * 64 - c->y, over[i], 16) + 127) >> 8;
            ends[col][i] = y;
            if (top < y) {
                u16 q = rows[i][m & 127];
                if (top < 0)
                    top = 0;
                cost.pixels += (y - top) * 2;
                while (y > top) {
                    y--;
                    fb[y][col * 2] = fb[y][col * 2 + 1] = q;
                    OWN(y, col * 2, CELL + ((z >> 16) & (VMH - 1)) * VMW + ((x >> 16) & (VMW - 1)));
                    OWN(y, col * 2 + 1, owners[y][col * 2]);
                }
            }
        }
        while (y > 0)
            y--, fb[y][col * 2] = fb[y][col * 2 + 1] = back;
    }
    drawThings(c, sa, ca, horizon);
}

/* what follows is for the loader, not for the 32X */
static void hazed(const u8 (*pal)[3], const u8 *fog) {
    seen = 0;
    for (int i = 0; i < STEPS; i++) {
        over[i] = (LENS << 20) / (FIRST + STEP * i);
        for (int k = 0; k < 128; k++) {
            int o[3];
            for (int j = 0; j < 3; j++)
                o[j] = (pal[k][j] * (255 - fog[i]) + sky[j] * fog[i] + 127) / 255;
            rows[i][k] = RGB(o[0] >> 3, o[1] >> 3, o[2] >> 3);
            if (rows[i][k] != RGB(sky[0] >> 3, sky[1] >> 3, sky[2] >> 3))
                seen = i + 1;
        }
    }
}
/* More than SIGHT steps cost the 32X time and show next to nothing: a haze that ends later is
 * drawn in, from step 60 on, until it does */
#define SIGHT 82
static void fades(const u8 (*pal)[3], const u8 *fog) {
    u8 more[STEPS];
    hazed(pal, fog);
    for (int end = SIGHT + 12; seen > SIGHT; end--) {
        for (int i = 0; i < STEPS; i++) {
            int a = i < 60 ? 0 : i < end ? i - 60 : end - 60;
            more[i] = fog[i] + (255 - fog[i]) * a * a / ((end - 60) * (end - 60));
        }
        hazed(pal, more);
    }
}
#ifdef OWNERS
const char *voxelThing(s32 i, float *x, float *z) {
    if (i < 0 || i >= nthing)
        return "";
    *x = thing[i].x / 256.f;
    *z = thing[i].z / 256.f;
    return kind[thing[i].kind].name;
}
#endif
void voxelReset(void) {
    nkind = nthing = used = loaded = 0;
}
static void apart(void) { /* every block its own */
    vshiftx = vshiftz = 0;
    for (int i = 0; i < VMH * VMW / (VB * VB); i++)
        vindex[i / (VMW / VB)][i % (VMW / VB)] = i + 1;
}
void voxelPlain(void) { /* no map from the tape: hills, and nothing on them */
    u8 pal[128][3], fog[STEPS];
    if (loaded)
        return;
    for (int k = 0; k < 128; k++)
        pal[k][0] = 80 + k, pal[k][1] = 40 + k * 3 / 4, pal[k][2] = 20 + k / 2;
    for (int i = 0; i < STEPS; i++)
        fog[i] = i < 30 ? 0 : i > 129 ? 255 : (i - 30) * 255 / 100;
    apart();
    for (int z = 0; z < VMH; z++)
        for (int x = 0; x < VMW; x++) {
            int h = (SIN(x * 32) + SIN(z * 24 + 900) + SIN((x + z) * 56)) >> 11;
            vblock[vindex[z / VB][x / VB]][z % VB][x % VB] =
                (52 + h) << 8 | ((64 + h + ((x * 31 ^ z * 17) * 7 >> 3 & 15)) & 127);
        }
    fades(pal, fog);
}
/* landscape FILE: "VOXL", 128 colors, the haze at each step (0..255), the map; written by tools/voxel_map.py from the
   tape. Or "VOXT", the same up to the haze, then the shift in x and z, how many blocks, which one is where, the blocks
   picture NAME FILE WIDE HIGH: "VOXP", width, height (2 bytes each), points (255: nothing); its size on the map
   thing NAME X Z [LIFT]: stands on the map at that place, or so many map points above it */
s32 voxelLine(const char *w, const char *p) {
    char a[256], n[12];
    float v[3] = {0};
    u8 head[4];
    if (!strcmp(w, "landscape") && sscanf(p, "%255s", a) == 1) {
        u8 pal[128][3], fog[STEPS];
        FILE *f = fopen(a, "rb");
        if (!f) {
            fprintf(stderr, "%s is missing: a plain landscape instead. tools/voxel_map.py makes it\n", a);
            return 1;
        }
        u16 s[3];
        loaded = fread(head, 4, 1, f) == 1 && (!memcmp(head, "VOXL", 4) || !memcmp(head, "VOXT", 4)) &&
                 fread(pal, sizeof pal, 1, f) == 1 && fread(fog, sizeof fog, 1, f) == 1;
        if (loaded && head[3] == 'T') {
            loaded = fread(s, sizeof s, 1, f) == 1 && s[2] && s[2] <= sizeof vblock / sizeof vblock[0] &&
                     fread(vindex, sizeof vindex, 1, f) == 1 && fread(vblock, sizeof vblock[0], s[2], f) == s[2];
            for (int i = 0; loaded && i < VMH * VMW / (VB * VB); i++)
                loaded = vindex[i / (VMW / VB)][i % (VMW / VB)] < s[2];
            if (loaded)
                vshiftx = s[0], vshiftz = s[1];
        } else if (loaded) { /* a plain map, row after row */
            apart();
            for (int z = 0; loaded && z < VMH; z++)
                for (int x = 0; loaded && x < VMW; x += VB)
                    loaded = fread(vblock[vindex[z / VB][x / VB]][z % VB], VB * sizeof(u16), 1, f) == 1;
        }
        fclose(f);
        if (loaded)
            fades(pal, fog);
        return loaded;
    }
    if (!strcmp(w, "picture") && sscanf(p, "%11s%255s%f%f", n, a, v, v + 1) == 4) {
        FILE *f = fopen(a, "rb");
        u16 s[2];
        if (!f)
            return 1; /* its things are left out */
        int ok = nkind < MAXKIND && fread(head, 4, 1, f) == 1 && !memcmp(head, "VOXP", 4) && fread(s, 4, 1, f) == 1 &&
                 s[0] && s[1] && s[0] <= 256 && s[1] <= 256 && used + s[0] * s[1] <= KINDPOINTS &&
                 fread(kindpoints + used, s[0] * s[1], 1, f) == 1;
        fclose(f);
        if (!ok)
            return 0;
        Kind *k = &kind[nkind++];
        *k = (Kind){.w = s[0], .h = s[1], .wide = v[0] * 16, .high = v[1] * 16, .at = kindpoints + used};
        strcpy(k->name, n);
        used += s[0] * s[1];
        return 1;
    }
    if (!strcmp(w, "thing") && sscanf(p, "%11s%f%f%f", n, v, v + 1, v + 2) >= 3) {
        for (int i = 0; i < nkind; i++)
            if (!strcmp(kind[i].name, n) && nthing < MAXTHING) {
                thing[nthing++] = (Thing){v[0] * 256, v[1] * 256, i, v[2] * 4};
                return 1;
            }
        return nthing < MAXTHING;
    }
    return 0;
}
