/* Polygons whose texture is a grey pattern of 16 levels; colouring, light and haze come from the corners. Integers
   only, and the same points on the PC and the 32X, where the row's loop is m32x/loops/tint.s. A corner: x, y 12.4; u,
   v 8.8; near: 16384 at the nearest corner and less in proportion further away, or 0 in all: no perspective; haze 0..7
   << 13; light 0..15 << 12; tint 0..7 << 12. Along a row the texture is put right at every 16th point and goes evenly
   between; haze, light and tint change every 8 points. So that no bands show, each row chooses between two levels
   (BIAS) and where its eights begin. tintpal: [colouring][haze][light][level], 4096 bytes for each colouring */
#ifndef TINT_H
#define TINT_H
typedef struct {
    s32 x, y;
    u16 u, v, near, haze, light, tint;
} Corn;
typedef struct {
    s32 x, a[5];
} Brim; /* x 16.16; near << 14, u * near, v * near (or u, v << 14 without perspective); haze | light; tint << 16 */
#define SHARE(d, inv) ((s32)((s64)(d) * (inv) >> 32) * 2) /* d / n, with inv = 2^31 / n */
#ifdef __sh__                                             /* the divider */
static inline s32 tintdiv(s32 a, s32 b) {
    *(volatile s32 *)0xffffff00 = b;
    *(volatile s32 *)0xffffff04 = a;
    return *(volatile s32 *)0xffffff04;
}
static inline s32 tintfar(s32 a) {
    *(volatile s32 *)0xffffff00 = a >> 12 > 256 ? a >> 12 : 256;
    *(volatile s32 *)0xffffff10 = 127;
    *(volatile s32 *)0xffffff14 = -1;
    return *(volatile s32 *)0xffffff14;
}
static inline s32 tintinv(s32 dy) {
    *(volatile s32 *)0xffffff00 = dy;
    *(volatile s32 *)0xffffff10 = 7;
    *(volatile s32 *)0xffffff14 = -1;
    return *(volatile s32 *)0xffffff14;
}
#else
#define tintdiv(a, b) ((a) / (b))
#define tintfar(a) ((s32)(0x7FFFFFFFFFLL / ((a) >> 12 > 256 ? (a) >> 12 : 256))) /* 2^39 / it */
#define tintinv(dy) ((s32)(0x7FFFFFFFFLL / (dy)))
#endif
static const u16 tintpart[16] = {0,    65535, 32768, 21845, 16384, 13107, 10922, 9362,
                                 8192, 7281,  6553,  5957,  5461,  5041,  4681,  4369}; /* 65536 / k */
#define PAIR(h, l) ((s32)(((u32)(h) << 16) + (u32)(l)))
static const u8 tintphase[8] = {0, 5, 2, 7, 4, 1, 6, 3};
static const u16 tintbias[4] = {1, 5, 3, 7}; /* eighths of a step */
#ifndef TINTROOM
#define TINTROOM
#endif
/* u isn't masked, which saves two instructions a point: past the pattern's right edge it goes on one row further down,
   one point askew. So a pattern's first rows are there again behind it, TINTMORE bytes, enough for four repeats of 64
   points. Rounding can leave u below 0: so u begins TINTOFF higher, 64 points, and the pattern's last TINTOFF >> 8
   bytes are there again before it */
#define TINTMORE 256
#define TINTOFF 16384 /* 8.8 */
static u8 tintseen[H];
EDGES Brim tintL[H] TINTROOM, tintR[H] TINTROOM;
/* 1: the texture has to be put right on the way. Without it, it is off by the polygon's size on the screen times
   (z1 - z0) / z0; nobody sees up to 16 points of that, and it saves a third of the row's work. x, y: a corner's
   place, 12.4; z0 z1 the nearest and the furthest */
#define TINTSPAN(lo, hi, v, most)                                                                                      \
    {                                                                                                                  \
        const s32 v_ = (v) < 0 ? 0 : (v) > (most) ? (most) : (v);                                                      \
        if (v_ < lo)                                                                                                   \
            lo = v_;                                                                                                   \
        if (v_ > hi)                                                                                                   \
            hi = v_;                                                                                                   \
    }
#ifndef TINTFLATTER
#define TINTFLATTER 16
#endif
static s32 tintdeep(s32 x0, s32 x1, s32 y0, s32 y1, s32 z0, s32 z1) {
    const s32 w = x1 - x0 > y1 - y0 ? x1 - x0 : y1 - y0;
    return z1 * 16 > z0 * 17 && (w >> 4) * (z1 - z0) > z0 * TINTFLATTER;
}
#ifdef TINTFAST /* m32x/loops/tint.s; the order is its order */
typedef struct {
    s32 persp, wide, a[3], s[3], s38, s48, u, v, n;
    const u16 *pal;
    s32 eight, s3;
    u16 *to;
    s32 c;
    u32 m, t;
    const u8 *texels;
    u32 um, vm;
    s32 s4, k;
    u16 *line;
    s32 y;
    void *draw;
} TintRow;
typedef struct {
    s32 now[6], step[6], from, to;
} TintEdge; /* rows from to `to` */
void tintrows(TintRow *w, TintEdge *a, TintEdge *b, s32 rows);
void tintlow(TintRow *w);
void tinthigh(TintRow *w);
#else
/* c points from `to` on: g the five values at the first one, s their change from point to point */
static void tintRow(u16 *to, s32 c, const s32 *g, const s32 *s, s32 phase, s32 bias, s32 persp, const u8 *texels,
                    s32 up, s32 wide, s32 rows, const u16 *pal) {
    s32 a0 = g[0], a1 = g[1], a2 = g[2], k = 16 - phase, left, U, V, dU = 0, dV = 0, eight = 8 - (phase & 7);
    u32 m = (u32)g[3] + (u32)PAIR(bias << 10, bias << 9), t = (u32)g[4] + ((u32)bias << 25);
    const u32 vm = (u32)rows << (16 + wide);
    if (persp) {
        s32 r = tintfar(a0);
        U = (s32)((s64)a1 * r >> 32) * 8;
        V = (s32)((s64)a2 * r >> 32) * 8;
    } else {
        U = a1 >> 6;
        V = a2 >> 6;
        dU = s[1] >> 6;
        dV = s[2] >> 6;
    }
    u32 uu = U, vv = (u32)V << wide;
    left = 0;
    const u16 *q = 0;
    for (;;) {
        if (!left) { /* the next sixteen, or what the row's phase leaves of the first, or what is left of the row */
            if (persp) {
                const s32 n = k < c ? k : c - 1; /* the row's last point and not beyond: a polygon seen from the edge
                                                    has a hundred of the pattern's points in one of ours */
                a0 += s[0] * n;
                a1 += s[1] * n;
                a2 += s[2] * n;
                s32 r = tintfar(a0), u1 = (s32)((s64)a1 * r >> 32) * 8, v1 = (s32)((s64)a2 * r >> 32) * 8;
                dU = n == 16 ? (u1 - U) >> 4 : (s32)((s64)(u1 - U) * tintpart[n] >> 16);
                dV = n == 16 ? (v1 - V) >> 4 : (s32)((s64)(v1 - V) * tintpart[n] >> 16);
                uu = U;
                vv = (u32)V << wide;
                U = u1;
                V = v1;
            }
            left = k;
            k = 16;
        }
        q = pal + (t >> 28 & 7) * 2048 + (m >> 29) * 256 + (m >> 12 & 15) * 16;
        m += (u32)s[3] * eight;
        t += (u32)s[4] * eight;
        for (s32 i = eight; i; i--) {
            *to++ = q[texels[((vv & vm) + uu) >> 16] >> up & 15];
            uu += dU;
            vv += (u32)dV << wide;
            if (!--c)
                return;
        }
        left -= eight;
        eight = 8;
    }
}
#endif
static void tintPoly(const Corn *p, s32 n, const Sheet *sh, s32 up, const u16 *pal,
                     s32 once_) { /* once_: the shape goes down on one side and up on the other, once: every row lies
                                     between two sides */
#ifdef TINTFAST
    static TintEdge edge[10];
    TintEdge *e = edge;
#else
    (void)once_;
#endif
    Brim *const L = tintL, *const R = tintR;
    const s32 persp = p[0].near;
    s32 i, k, y, lo = p[0].y, hi = lo;
    for (i = 1; i < n; i++) {
        if (p[i].y < lo)
            lo = p[i].y;
        if (p[i].y > hi)
            hi = p[i].y;
    }
    lo = (lo + 15) >> 4;
    hi = ((hi + 15) >> 4) - 1;
    if (lo < BAND0)
        lo = BAND0;
    if (hi >= BAND1)
        hi = BAND1 - 1;
#ifdef TINTFAST
    if (!once_)
#endif
        for (y = lo; y <= hi; y++)
            tintseen[y] = 0;
    for (i = 0; i < n; i++) {
        const Corn *a = &p[i], *b = &p[i + 1 < n ? i + 1 : 0];
        if (a->y > b->y) {
            const Corn *q = a;
            a = b;
            b = q;
        }
        s32 ya = (a->y + 15) >> 4, yb = ((b->y + 15) >> 4) - 1, dy = b->y - a->y, off = ya * 16 - a->y;
        if (ya > yb || yb < lo || ya > hi)
            continue;
        const s32 inv = dy > 16 ? tintinv(dy) : 0x7FFFFFFF; /* 2^31 for a whole row */
        if (ya < lo)
            ya = lo;
        if (yb > hi)
            yb = hi;
        const s32 down = ya * 16 - a->y - off; /* rows above the first one that is wanted, in sixteenths */
#ifdef TINTFAST
        s32 room[12], *const from = once_ ? e->now : room, *const step = from + 6; /* as in TintEdge */
#else
        s32 room[12], *const from = room, *const step = room + 6;
#endif
#define SIDE(k, A, B)                                                                                                  \
    {                                                                                                                  \
        const s32 a_ = (A), d_ = SHARE((B) - a_, inv);                                                                 \
        step[k] = d_;                                                                                                  \
        from[k] = (s32)((u32)a_ + (u32)(d_ >> 4) * off + (u32)d_ * skip_);                                             \
    }
        const s32 skip_ = down >> 4;
        SIDE(0, a->x << 12, b->x << 12)
        if (persp) {
            SIDE(1, a->near << 14, b->near << 14)
            SIDE(2, (a->u + TINTOFF) * a->near, (b->u + TINTOFF) * b->near) SIDE(3, a->v * a->near, b->v * b->near)
        } else {
            from[1] = step[1] = 0;
            SIDE(2, (a->u + TINTOFF) << 14, (b->u + TINTOFF) << 14) SIDE(3, a->v << 14, b->v << 14)
        }
        SIDE(5, a->tint << 16, b->tint << 16) {
            const s32 i_ = inv >> 16, sh_ = ((b->haze - a->haze) * i_ + 16384) >> 15,
                      sl_ = ((b->light - a->light) * i_ + 16384) >> 15; /* two in one number */
            step[4] = PAIR(sh_, sl_);
            from[4] =
                (s32)((u32)PAIR(a->haze, a->light) + (u32)PAIR(sh_ * off >> 4, sl_ * off >> 4) + (u32)step[4] * skip_);
        }
#ifdef TINTFAST
        if (once_) {
            e->from = ya;
            e->to = yb;
            e++;
            continue;
        }
#endif
        for (y = ya; y <= yb; y++) {
            if (!tintseen[y]) {
                tintseen[y] = 1;
                L[y] = *(Brim *)from;
                R[y] = L[y];
            } else if (from[0] < L[y].x)
                L[y] = *(Brim *)from;
            else if (from[0] > R[y].x)
                R[y] = *(Brim *)from;
            for (k = 0; k < 6; k++)
                from[k] = (s32)((u32)from[k] + (u32)step[k]);
        }
    }
#ifdef TINTFAST
    static TintRow row;
    row.persp = persp;
    row.wide = 1 << (sh->wide & 15);
    row.pal = pal;
    row.texels = (const u8 *)sh->at - (TINTOFF >> 8);
    row.um = (row.wide - 1) << 16;
    row.vm = (u32)sh->rows << (16 + (sh->wide & 15));
#endif
#ifdef TINTFAST
    row.draw = up ? tinthigh : tintlow;
    if (once_) {
        TintEdge *a = 0, *b = 0, *q;
        for (y = lo; y <= hi;) { /* down to where the next corner is */
            for (q = edge; q < e; q++)
                if (q->from == y) {
                    if (!a)
                        a = q;
                    else
                        b = q;
                }
            if (!a || !b)
                return;
            s32 to = a->to < b->to ? a->to : b->to;
            row.line = &fb[y][0];
            row.y = y;
            tintrows(&row, a, b, to + 1 - y);
            y = to + 1;
            if (b->to < y)
                b = 0;
            if (a->to < y)
                a = b, b = 0;
        }
        return;
    }
#endif
    for (y = lo; y <= hi; y++) {
        if (!tintseen[y])
            continue;
        const Brim *l = &L[y], *r = &R[y];
        s32 xa = (l->x + 0xFFFF) >> 16, xb = (r->x + 0xFFFF) >> 16, len = (r->x - l->x + 0xFFFF) >> 16, g[5], s[5],
            skip;
        if (xa < 0)
            xa = 0;
        if (xb > W)
            xb = W;
        if (xa >= xb)
            continue;
        const s32 inv = tintdiv(0x7FFFFFFF, len);
        skip = xa - (l->x >> 16);
        s32 lh = (u32)l->a[3] >> 16, ll = l->a[3] & 0xFFFF, rh = (u32)r->a[3] >> 16, rl = r->a[3] & 0xFFFF;
        for (k = 0; k < 5; k++)
            if (k != 3) {
                s[k] = SHARE(r->a[k] - l->a[k], inv);
                g[k] = (s32)((u32)l->a[k] + (u32)s[k] * skip);
            }
        s[3] = PAIR(((rh - lh) * (inv >> 16) + 16384) >> 15, ((rl - ll) * (inv >> 16) + 16384) >> 15);
        if (xb - xa < 8)
            s[3] = s[4] = 0; /* a short row has one colouring */
        g[3] = (s32)((u32)l->a[3] + (u32)s[3] * skip);
        g[4] = (s32)((u32)l->a[4] + (u32)s[4] * skip);
        cost.pixels += xb - xa;
        cost.texels += xb - xa;
        SPAN(y, xa, xb - xa);
#ifdef TINTFAST
        row.a[0] = g[0];
        row.a[1] = g[1];
        row.a[2] = g[2];
        row.s[0] = s[0];
        row.s[1] = s[1];
        row.s[2] = s[2];
        row.s3 = s[3];
        row.s4 = s[4];
        row.s38 = (u32)s[3] << 3;
        row.s48 = (u32)s[4] << 3;
        row.to = &fb[y][xa];
        row.c = xb - xa;
        {
            const s32 b_ = tintbias[y & 3], f_ = tintphase[y & 7];
            row.m = (u32)g[3] + (u32)PAIR(b_ << 10, b_ << 9);
            row.t = (u32)g[4] + ((u32)b_ << 25);
            row.eight = 8 - f_;
            row.k = 16 - f_;
        }
        if (up)
            tinthigh(&row);
        else
            tintlow(&row);
#else
        tintRow(&fb[y][xa], xb - xa, g, s, tintphase[y & 7], tintbias[y & 3], persp,
                (const u8 *)sh->at - (TINTOFF >> 8), up, sh->wide & 15, sh->rows, pal);
#endif
    }
}
#endif
