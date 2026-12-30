/* What voxel.s needs for a picture, and the things on the ground */
#include "voxel.h"
#define MUL(a, b, s) ((s32)(((s64)(a) * (b)) >> (s)))
#define FLAG (-0x60000000) /* far below everything a step can give */
static s16 offs[W / 2 + 2];
void voxelinit(void) {
    for (s32 i = 0; i < W / 2; i++)
        offs[i] = (i * 2 + 1 - W / 2) * 16384 / LENS;
}
HOT static void things(const Land *l, const View *c, u16 *picture, s32 part, s32 parts, Vox *v, s32 n, s32 horizon) {
    for (s32 i = 0; i < n; i++) {
        const Seen *o = v->order[i];
        const VThing *t = o->t;
        const VKind *k = &l->kind[t->kind];
        s32 h = k->high * o->scale >> 12, left = o->left, right = o->right, u = o->u, du = o->du;
        s32 mx = (t->x >> 8) + l->shiftx, mz = (t->z >> 8) + l->shiftz;
        s32 y = ((voxelcell(l->map, l->blocks, mx >> 3, mz >> 3)[(mz & 7) * 8 + (mx & 7)] & 255) + t->lift) * 64 - c->y,
            y1 = (horizon >> 4) - (((y >> 2) * (o->scale >> 2)) >> 12), top = (y1 - h + 15) >> 4,
            bottom = (y1 + 15) >> 4;
        s32 dv = (k->h << 20) / h, v0 = (top * 16 - (y1 - h)) * (dv >> 4);
        const u16 *q = l->rows + o->step * 128;
        if (top < 0)
            v0 -= top * dv, top = 0;
        s32 rest = (k->h << 16) - v0, rows;
        if (rest <= 0)
            continue;
        rows = dv ? (rest + dv - 1) / dv : H;
        if (bottom > top + rows)
            bottom = top + rows;
        if (bottom <= top)
            continue;
        const u8 *mark = l->marks[v->slot[o->near]];
        u16 *to = picture + top * W;
        const signed char *from =
            dv < 0x18000 ? (const signed char *)((u32)k->at & ~RAW)
                         : k->at; /* large: through the cache, a line of 16 texels costs as much as 8 single ones */
        if (parts > 1 && (left >> 1 & 1) != part) {
            s32 on = 2 - (left & 1);
            left += on;
            u += on * du;
        }
        while (left < right) {
            if (u >> 16 >= k->w)
                break;
            s32 last = mark[left >> 1];
            if (last > bottom)
                last = bottom;
            if (last > top) {
                if (l->high[left >> 1] > top)
                    l->high[left >> 1] = top;
                voxeltexels(to + left, from + (u >> 16) * k->h, v0, dv, last - top, q);
            }
            left++;
            u += du;
            if (parts > 1 && !(left & 1))
                left += 2, u += 2 * du; /* the other SH-2's */
        }
    }
}
/* The cells that the view touches, from the first step to the last that can be seen: nothing at the camera itself or
   behind it. What a cell's middle may lie outside of each side is half a cell, seen from there. Only those that aren't
   in the window yet are read */
void voxelload(const Land *l, const View *c) {
    s32 a = c->yaw >> 4, f = c->yaw & 15, i, k;
    const s16 *s = l->sine + (a & 4095), *s1 = l->sine + ((a + 1) & 4095);
    s32 sa = *s + (((*s1 - *s) * f) >> 4), ca = s[1024] + (((s1[1024] - s[1024]) * f) >> 4);
    s32 px = c->x + l->shiftx * 256, pz = c->z + l->shiftz * 256; /* 1/256 */
    s32 deep = (FIRST + STEP * l->seen) >> 4, half = deep * (W / 2) / LENS + 1, x0 = px, x1 = px, z0 = pz, z1 = pz;
    for (i = -half; i <= half; i += 2 * half) {
        s32 x = px + ((deep * sa + i * ca) >> 6), z = pz + ((deep * ca - i * sa) >> 6);
        x0 = x < x0 ? x : x0, x1 = x > x1 ? x : x1, z0 = z < z0 ? z : z0, z1 = z > z1 ? z : z1;
    }
    x0 = x0 >> 11, x1 >>= 11, z0 >>= 11, z1 >>= 11;
    /* how far a point is ahead (14 bits and 4), and to each side of what is seen: LENS * side <= W / 2 * ahead */
    struct {
        s32 x, z, at;
    } e[4] = {{-sa, -ca, deep << 14}, {}, {}, {sa, ca, -(FIRST << 10)}};
    e[1].x = (W / 2 * sa - LENS * ca) >> 7, e[1].z = (W / 2 * ca + LENS * sa) >> 7;
    e[2].x = (W / 2 * sa + LENS * ca) >> 7, e[2].z = (W / 2 * ca - LENS * sa) >> 7;
    for (k = 0; k < 4; k++) {
        s32 ax = e[k].x < 0 ? -e[k].x : e[k].x, az = e[k].z < 0 ? -e[k].z : e[k].z;
        /* the first cell's middle, from the camera, in 1/16 points; and half a cell and a bit more */
        e[k].at += ((e[k].x * ((x0 * 2048 + 1024 - px) >> 4) + e[k].z * ((z0 * 2048 + 1024 - pz) >> 4)) >> 4) +
                   (ax + az) * 4 + ((ax + az) >> 2) + 16;
        e[k].x *= 8, e[k].z *= 8;
    }
    s32 a0 = e[0].at, a1 = e[1].at, a2 = e[2].at, a3 = e[3].at;
    for (s32 z = z0; z <= z1; z++, a0 += e[0].z, a1 += e[1].z, a2 += e[2].z, a3 += e[3].z) {
        s32 b0 = a0, b1 = a1, b2 = a2, b3 = a3;
        u16 *have = l->cells + (z & 15) * 32;
        for (s32 x = x0; x <= x1; x++, b0 += e[0].x, b1 += e[1].x, b2 += e[2].x, b3 += e[3].x) {
            u16 id = (z & 127) << 7 | (x & 127), at = (x ^ z) & 31; /* voxel.s has the reason */
            if ((b0 | b1 | b2 | b3) < 0 || have[at] == id)
                continue;
            have[at] = id;
            const u32 *from = (const u32 *)voxelcell(l->map, l->blocks, x, z);
            u32 *to = (u32 *)(l->window + at * 1024 + (z & 15) * 64);
            for (i = 0; i < 8; i++, from += 4, to += 4)
                to[0] = from[0], to[1] = from[1], to[2] = from[2], to[3] = from[3];
        }
    }
}
HOT void voxeldraw(const Land *l, const View *c, u16 *picture, s32 part, s32 parts, Vox *v) {
    s32 a = c->yaw >> 4, f = c->yaw & 15, i, j, n = 0;
    const s16 *s = l->sine + (a & 4095), *s1 = l->sine + ((a + 1) & 4095);
    s32 sa = *s + (((*s1 - *s) * f) >> 4), ca = s[1024] + (((s1[1024] - s[1024]) * f) >> 4);
    s32 horizon = (H / 2 << 8) + (c->pitch * 5327 >> 10), q = (horizon + 128) * 1024 - 1, h = 0;
    for (i = 0; i < l->seen; i++) {
        s32 o = l->over[i];
        v->steps[i][0] = o;
        v->steps[i][1] = q - MUL(-c->y, o, 6);
        v->slot[i] = 0;
    } /* a height h ends at (this - h * o) >> 18 */
    v->steps[l->seen][0] = 0;
    v->steps[l->seen][1] = FLAG;
    for (i = 0; i < l->nthing; i++) { /* the ones in the picture, sorted: the farthest first */
        const VThing *t = &l->thing[i];
        s32 x = t->x - c->x, z = t->z - c->z, d = MUL(x, sa, 14) + MUL(z, ca, 14); /* 1/256 */
        if (d < 5 * 256 || (d >> 4) - FIRST >= STEPS * STEP)
            continue;
        s32 step = ((d >> 4) - FIRST) / STEP, near = ((d * 15 >> 8) - FIRST) / STEP;
        if (step > 40) {
            s32 more = (step - 40) * 43 >> 5;
            step += more < 16 ? more : 16;
            if (step >= l->seen)
                continue;
        }
        const VKind *k = &l->kind[t->kind];
        s32 side = MUL(x, ca, 14) - MUL(z, sa, 14), scale = (LENS << 16) / (d >> 4), w = k->wide * scale >> 12;
        s32 x0 = (W / 2 << 4) + ((side >> 4) * scale >> 12) - (w >> 1), left = (x0 + 15) >> 4,
            right = (x0 + w + 15) >> 4;
        if (w < 16 || k->high * scale >> 12 < 16 || right <= 0 || left >= W)
            continue;
        Seen *o = &v->seen[n];
        o->du = (k->w << 20) / w;
        o->u = (left * 16 - x0) * (o->du >> 4);
        if (left < 0)
            o->u -= left * o->du, left = 0;
        o->far = d;
        o->scale = scale;
        o->left = left;
        o->right = right < W ? right : W;
        o->t = t;
        o->step = step < 0 ? 0 : step;
        o->near = near < 0 ? 0 : near;
        v->slot[o->near] = 1;
        for (j = n++; j > 0 && v->order[j - 1]->far < d; j--)
            v->order[j] = v->order[j - 1];
        v->order[j] = o;
    }
    for (i = 0; i < l->seen; i++)
        if (v->slot[i]) {
            v->truth[h] = v->steps[i][1] - FLAG;
            v->steps[i][1] = FLAG;
            v->slot[i] = h++;
        } /* these steps are always looked at closely */
    v->truth[h] = 0; /* the last note is the row that the column ends at */
    v->c = (Columns){W / 2 / parts,
                     offs + part,
                     parts * 2,
                     sa,
                     ca,
                     (c->x + l->shiftx * 256) << 8,
                     (c->z + l->shiftz * 256) << 8,
                     l->window,
                     v->steps[0],
                     v->truth,
                     l->marks[0] + part,
                     picture + (H - 1) * W + part * 2,
                     0,
                     0,
                     (s32)l->rows - 32 * (s32)v->steps - 256,
                     0};
    voxelcolumns(&v->c);
    voxelsky(l->marks[h] + part, l->high + part, picture + part * 2, l->back * 0x10001, W / 2 / parts, parts);
    things(l, c, picture, part, parts, v, n, horizon);
}
