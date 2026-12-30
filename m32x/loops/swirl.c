/* A step of the swirl: which points of a row come from inside the old picture, and the lights. The rows are swirl.s's
 */
#include "swirl.h"
#define CX 160
#define CY 103
static u8 half[512], none[4]; /* (sum - loss) / 2, not below 0 */
void swirlinit(const Swirl *s) {
    for (s32 i = 0; i < 512; i++)
        half[i] = i < s->loss ? 0 : (i - s->loss) >> 1;
}
static void at(const SKnot *k, s32 count, s32 n, s32 *v, s32 parts) {
    s32 i = 0;
    while (i < count - 1 && k[i + 1].step <= n)
        i++;
    for (s32 j = 0; j < parts; j++)
        v[j] = i == count - 1 || n < k[i].step
                   ? k[i].v[j]
                   : k[i].v[j] + (k[i + 1].v[j] - k[i].v[j]) * (n - k[i].step) / (k[i + 1].step - k[i].step);
}
HOT static void light(u8 *to, u8 *screen, s32 b0, s32 b1, s32 x, s32 y, s32 r, s32 a, s32 top) {
    s32 r2 = r * r, k = (a << 16) / r2, j = (y - r) >> 4, j1 = (y + r) >> 4, i0 = (x - r) >> 4, i1 = (x + r) >> 4;
    if (j < b0)
        j = b0;
    if (j1 >= b1)
        j1 = b1 - 1;
    if (i0 < 0)
        i0 = 0;
    if (i1 >= W)
        i1 = W - 1;
    for (; j <= j1; j++) {
        s32 dx = i0 * 16 - x, dy = j * 16 - y, d = r2 - dy * dy - dx * dx, e = -32 * dx - 256;
        u8 *p = to + j * W + i0, *q = screen + j * W + i0;
        for (s32 i = i1 - i0; i >= 0; i--, p++, q++) {
            if (d > 0) {
                s32 v = *p + ((d * k + 0x8000) >> 16);
                if (v > top)
                    v = top;
                *p = v;
                *q = v;
            }
            d += e;
            e -= 512;
        }
    } /* a byte 0 isn't written to a frame buffer, but then there is one already */
}
HOT static void second(u8 *to, u8 *screen, s32 b0, s32 b1, s32 x, s32 y, s32 r, s32 a, s32 top, s32 zoom, s32 turn) {
    s32 dx = x - CX * 16, dy = y - CY * 16;
    light(to, screen, b0, b1, x + 8 + ((zoom * dx + turn * dy) >> 16), y - 8 + ((zoom * dy - turn * dx) >> 16), r, a,
          top);
}
static void dots(const Swirl *s, s32 n, s32 again, u8 *to, u8 *screen, s32 b0, s32 b1, s32 zoom, s32 turn) {
    s32 v[4], d = s->rowdots - 1;
    if (!s->nrow || n < s->row[0].step || n > s->row[s->nrow - 1].step)
        return;
    at(s->row, s->nrow, n, v, 4);
    for (s32 i = 0; i <= d; i++) {
        s32 x = v[0] + (v[2] - v[0]) * i / d, y = v[1] + (v[3] - v[1]) * i / d;
        if (again)
            second(to, screen, b0, b1, x, y, s->rowr, s->rowa, s->shades, zoom, turn);
        else
            light(to, screen, b0, b1, x, y, s->rowr, s->rowa, s->shades);
    }
}
static s32 up(s32 a, s32 b) {
    return a <= 0 ? 0 : (a + b - 1) / b;
} /* a / b rounded up, not below 0; b > 0 */
HOT static void pairs(Line *l, const u8 *from, u8 *to, u8 *screen, s32 x0, s32 x1, s32 y, s32 u, s32 w, s32 us,
                      s32 ts) {
    if (x0 >= x1)
        return;
    u += us * x0;
    w -= ts * x0;
    l->to = to + x0;
    l->screen = screen + x0;
    l->pairs = (x1 - x0) >> 1;
    l->half = half;
    if (!from)
        l->from = none, l->uf = l->us = l->wf = l->ws = l->down = 0;
    else {
        l->from = from + (w >> 16) * W + (u >> 16);
        l->uf = u << 16;
        l->us = us;
        if (ts >= 0)
            l->wf = ~(w << 16), l->ws = ts << 16, l->down = -W;
        else
            l->wf = w << 16, l->ws = -ts << 16, l->down = W;
    }
    swirlline(l);
}
HOT static void one(const u8 *from, u8 *to, u8 *screen, s32 x, s32 u, s32 w, s32 us,
                    s32 ts) { /* two points, one of them inside */
    s32 v[2];
    for (s32 i = 0; i < 2; i++) {
        s32 a = u + us * (x + i), b = w - ts * (x + i);
        v[i] = to[x + i] =
            half[to[x + i] + ((u32)a >> 16 < W && (u32)b >> 16 < H ? from[(b >> 16) * W + (a >> 16)] : 0)];
    }
    *(u16 *)(screen + x) = v[0] << 8 | v[1];
}
HOT void swirlstep(const Swirl *s, s32 n, const u8 *from, u8 *to, u8 *screen, s32 b0, s32 b1, s32 *first) {
    s32 zoom = 0, turn = 0, y, i;
    Line l;
    if (s->nzoom)
        at(s->zooms, s->nzoom, n, &zoom, 1);
    if (s->nturn)
        at(s->turns, s->nturn, n, &turn, 1);
    s32 us = 65536 + zoom, u = -CX * zoom + (b0 - CY) * turn + (1 << 16), w = CX * turn + (b0 - CY) * zoom + (b0 << 16);
    for (y = b0; y < b1; y++, u += turn, w += us) {
        u8 *t = to + y * W, *q = screen + y * W;
        s32 x0 = 0, x1 = W, e = u + us * (W - 1), f = w - turn * (W - 1);
        if (us <= 0 || us >= 1 << 18 || turn >= 1 << 16 || turn <= -1 << 16) {
            for (i = 0; i < W; i += 2)
                one(from, t, q, i, u, w, us, turn);
            continue;
        } /* no such steps on the tape */
        if (u < 0 || e >= W << 16) {
            x0 = up(-u, us);
            x1 = up((W << 16) - u, us);
            if (x1 > W)
                x1 = W;
        }
        if ((u32)w >= H << 16 || (u32)f >= H << 16) {
            s32 a, b; /* the points where w is from 0 to the height */
            if (!turn)
                a = W, b = W;
            else if (turn > 0)
                a = up(w - (H << 16) + 1, turn), b = up(w + 1, turn);
            else
                a = up(-w, -turn), b = up((H << 16) - w, -turn);
            if (a > x0)
                x0 = a;
            if (b < x1)
                x1 = b;
        }
        if (x0 >= x1) {
            pairs(&l, 0, t, q, 0, W, y, 0, 0, 0, 0);
            continue;
        }
        s32 a = (x0 + 1) & ~1, b = x1 & ~1;
        pairs(&l, 0, t, q, 0, x0 & ~1, y, 0, 0, 0, 0);
        if (x0 & 1)
            one(from, t, q, x0 - 1, u, w, us, turn);
        pairs(&l, from, t, q, a, b, y, u, w, us, turn);
        if (x1 & 1 && x1 >= a)
            one(from, t, q, b, u, w, us, turn);
        pairs(&l, 0, t, q, (x1 + 1) & ~1, W, y, 0, 0, 0, 0);
    }
    while (*first < s->nspark && s->spark[*first].step < n - 1)
        ++*first;
    for (i = *first; i < s->nspark && s->spark[i].step <= n; i++) {
        const SSpark *p = &s->spark[i];
        if (p->step == n)
            light(to, screen, b0, b1, p->x, p->y, p->r, p->a, s->shades);
        else
            second(to, screen, b0, b1, p->x, p->y, p->r, p->a, s->shades, zoom, turn);
    }
    dots(s, n, 0, to, screen, b0, b1, 0, 0);
    dots(s, n - 1, 1, to, screen, b0, b1, zoom, turn);
}
