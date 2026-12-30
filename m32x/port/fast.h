/* Faster ways for what the scenes mostly consist of: faces of one colour. Included after src/r3d.c, which stays the
   reference and draws everything else. The points must be the same: the formulas are r3d.c's without what can't matter,
   and test.c compares the two on the PC. */
#ifndef FEED
#define FEED()
#endif
typedef struct {
    s32 x, y, z;
    u32 code;
} Seen; /* a corner on the screen (1/16 points), and its depth; 16 bytes, a line of the cache */
#ifdef M32X
extern Seen *seen_;
#ifdef CFILLS
extern u32 inverse[4096];
#define INVERSE(n) inverse[n]
#else
#define INVERSE(n) ((1 << 20) / (n)) /* rarely needed: the loops in assembler have their own table */
#endif
extern Face face[MOSTOTHERS];
extern const Cell *cell;
extern const Corner *corner;
extern const Tint *tint;
extern const Quick *quick;
extern const Pane *pane; /* in SDRAM, or on the cartridge if the world is too large */
extern s32 firstcell, ncell, spanx, spany;
extern u32 *order;
extern s16 *nextf, bucket[2048], groundat[MOSTGROUND + 1];
#else
#define INVERSE(n) inverse[n]
static Seen seen_[MOSTSEEN];
static s16 groundat[MAXF];
#endif
/* code: one bit for where the corner lies in depth. ORed over a face, a single bit says that nothing has to be cut.
   Above: outside the picture, ANDed over a face */
enum {
    BEHIND = 1,
    CLEAR = 2,
    EXACT = 4,
    HAZY = 8,
    BEYOND = 16,
    OUTL = 256,
    OUTR = 512,
    OUTU = 1024,
    OUTD = 2048,
    OUT = 0xF00
};
/* A face with all corners out on the same side isn't seen. But one that will be cut (corners at different depths: more
   than one of these bits) must be cut first: r3d.c rounds the new corners, and one can land just inside */
#define DEPTHS 31

typedef struct {
    s32 hi;
    u32 lo;
} Long; /* a place in a row: whole points in hi, the rest in lo. r3d.c's 64 bits, 12 further left */
#ifdef __sh__
static inline Long times(s32 a, s32 b) {
    Long r;
    __asm__("dmuls.l %2,%3\n\tsts mach,%0\n\tsts macl,%1" : "=r"(r.hi), "=r"(r.lo) : "r"(a), "r"(b) : "mach", "macl");
    return r;
}
#define STEP(p, s)                                                                                                     \
    __asm__("clrt\n\taddc %2,%1\n\taddc %3,%0" : "+r"((p).hi), "+r"((p).lo) : "r"((s).lo), "r"((s).hi) : "t")
#else
static inline Long times(s32 a, s32 b) {
    s64 v = (s64)a * b;
    return (Long){v >> 32, v};
}
#define STEP(p, s)                                                                                                     \
    do {                                                                                                               \
        u32 o_ = (p).lo;                                                                                               \
        (p).lo += (s).lo;                                                                                              \
        (p).hi += (s).hi + ((p).lo < o_);                                                                              \
    } while (0)
#endif
static inline s32 sixteenth(Long v) {
    if (v.hi < 0) {
        u32 o = v.lo;
        v.lo += 15;
        v.hi += v.lo < o;
    }
    return (u32)v.hi << 28 | v.lo >> 4;
} /* v / 16, cut towards 0; the lower 32 bits */
static inline void span(u16 *to, s32 n, u32 qq) {
    if ((size_t)to & 2) {
        *to++ = qq;
        n--;
    }
    u32 *t = (u32 *)to;
    while ((n -= 8) >= 0) {
        t[0] = qq;
        t[1] = qq;
        t[2] = qq;
        t[3] = qq;
        t += 4;
    }
    if (n & 4) {
        t[0] = qq;
        t[1] = qq;
        t += 2;
    }
    if (n & 2)
        *t++ = qq;
    if (n & 1)
        *(u16 *)t = qq;
}

/* What is left of a face once it is cut and on the screen: each is made once, by one processor, and drawn by both, each
 * in its own rows */
enum {
    PLAIN,
    HAZE,
    SLOW,
    WHOLE,
    TILE,
    WALL,
    FLOOR,
    TINTED
}; /* one colour; changing colour; for fillPoly; for drawFace (glows); a texture, color: which */
#ifndef FILLTILE /* render.c: the loops in assembler. 1: refused */
#define FILLTILE(p, n, sh) 1
#endif
typedef struct {
    u16 size, color;
    s16 y0, y1;
    u8 n, kind, first, none;
} Poly; /* rows y0..y1-1; first: the highest corner. The corners follow */
typedef struct {
    s32 x, y;
} Dot; /* after PLAIN */
typedef struct {
    s32 x, y;
    u16 a[4];
} Hue; /* after HAZE, SLOW and TILE (there u, v, light, haze) */

typedef struct {
    s32 end;
    Long x, step;
} Side;
/* the edge from a down to b, from row y on; bias: 0xFFFF0 rounds up to whole points */
static inline s32 side(Side *s, const s32 *a, const s32 *b, s32 y, u32 bias) {
    s32 dy = b[1] - a[1], inv = dy < 4096 ? (s32)INVERSE(dy) : (1 << 20) / dy, off = y * 16 - a[1], x = a[0];
    Long v = times(b[0] - x, inv), at;
    s->step.hi = v.hi << 12 | v.lo >> 20;
    s->step.lo = v.lo << 12;
    s->end = (b[1] + 15) >> 4;
    if (v.hi == (s32)v.lo >> 31 && off < 4096) { /* the usual case */
        v = times(v.lo, off);
        s32 h = v.hi;
        if (h < 0) {
            u32 o = v.lo;
            v.lo += 15;
            h += v.lo < o;
        }
        v.lo = v.lo >> 4 | (u32)h << 28;
        v.hi = h >> 4;
    } else {
        s64 w = (s64)((uint64_t)(u32)v.hi << 32 | v.lo) * off / 16;
        v.hi = w >> 32;
        v.lo = w;
    }
    at.lo = (u32)x << 16;
    at.hi = x >> 16; /* x * 65536 */
    {
        u32 o = at.lo;
        at.lo += v.lo;
        at.hi += v.hi + (at.lo < o);
        o = at.lo;
        at.lo += bias;
        at.hi += at.lo < o;
    }
    s->x.hi = at.hi << 12 | at.lo >> 20;
    s->x.lo = at.lo << 12;
    return inv;
}
static s32 once(const s32 *y, s32 apart,
                s32 n) { /* 1: the shape goes down on one side and up on the other, once. y: of the first corner */
    if (n < 4)
        return 1;
    s32 last = y[(n - 1) * apart], was = 0, turns = 0, d0 = 0;
    for (s32 i = 0; i < n; i++, y += apart) {
        s32 d = *y - last;
        last = *y;
        if (!d)
            continue;
        d = d < 0 ? -1 : 1;
        if (!d0)
            d0 = d;
        if (was && d != was)
            turns++;
        was = d;
    }
    return turns + (was != d0) <= 2;
}
#define LEFT(T, make)                                                                                                  \
    while (l.end <= y) {                                                                                               \
        const T *a = &p[li];                                                                                           \
        li = li ? li - 1 : n - 1;                                                                                      \
        if ((p[li].y + 15) >> 4 > y)                                                                                   \
            make(&l, a, &p[li]);                                                                                       \
    }
#define RIGHT(T, make)                                                                                                 \
    while (r.end <= y) {                                                                                               \
        const T *a = &p[ri];                                                                                           \
        ri = ri == n - 1 ? 0 : ri + 1;                                                                                 \
        if ((p[ri].y + 15) >> 4 > y)                                                                                   \
            make(&r, a, &p[ri]);                                                                                       \
    }
static __attribute__((noinline)) void fillPlain(const Poly *h, s32 y, s32 y1) {
    const Dot *p = (const Dot *)(h + 1);
    s32 n = h->n, li = h->first, ri = li;
    u32 q = h->color;
    q |= q << 16;
    Side l = {-0x7FFFFFFF}, r = {-0x7FFFFFFF};
    u16 *row = fb[y];
#define MAKE(s, a, b) side(s, &(a)->x, &(b)->x, y, 0xFFFF0)
    for (;;) {
        LEFT(Dot, MAKE) RIGHT(Dot, MAKE) s32 end = l.end < r.end ? l.end : r.end;
        if (end > y1)
            end = y1;
        s32 run = end - y;
        Long xl = l.x, xr = r.x, sl = l.step, sr = r.step;
        y = end;
        do {
            s32 a = xl.hi, b = xr.hi;
            STEP(xl, sl);
            STEP(xr, sr);
            if (a > b) {
                s32 o = a;
                a = b;
                b = o;
            }
            if (a < 0)
                a = 0;
            if (b > W)
                b = W;
            b -= a;
            if (b > 0)
                span(row + a, b, q);
            row += W;
        } while (--run);
        if (y >= y1)
            return;
        l.x = xl;
        r.x = xr;
    }
}
/* a face whose colour changes: the same with red, green and blue on both sides. Where both ends of a row have the same
   colour in 15 bits, all between them has it too, since r3d.c's values never leave the range between the ends */
typedef struct {
    Side s;
    s32 a[3], by[3];
} Side3;
static inline s32 slope(s32 da, s32 inv) { /* da * inv >> 4, not beyond 0xFFFFFFF */
    Long v = times(da, inv);
    if (v.hi > 0)
        return 0xFFFFFFF;
    if (v.hi < -1 || (v.hi == -1 && v.lo < 16))
        return -0xFFFFFFF;
    return (u32)v.hi << 28 | v.lo >> 4;
}
static void side3(Side3 *s, const Hue *a, const Hue *b, s32 y) {
    s32 inv = side(&s->s, &a->x, &b->x, y, 0), off = y * 16 - a->y, k;
    for (k = 0; k < 3; k++) {
        s32 v = slope(b->a[k] - a->a[k], inv);
        s->by[k] = v;
        s->a[k] = a->a[k] * 4096 + sixteenth(times(v, off));
    }
}
static inline s32 place(Long x) {
    return x.hi > 1023 ? 0x3FFFFFF : x.hi < -1024 ? -0x3FFFFFF : (s32)((u32)x.hi << 16 | x.lo >> 16);
} /* 16.16, as r3d.c limits it */
static __attribute__((noinline)) void fillHaze(const Poly *h, s32 y, s32 y1) {
    const Hue *p = (const Hue *)(h + 1);
    s32 n = h->n, li = h->first, ri = li, k;
    u16 *row = fb[y];
    union {
        Side3 all;
        Side s;
        s32 end;
    } l, r;
    l.end = r.end = -0x7FFFFFFF;
#define MAKE3(s, a, b) side3(&(s)->all, a, b, y)
    for (;;) {
        LEFT(Hue, MAKE3) RIGHT(Hue, MAKE3) s32 end = l.end < r.end ? l.end : r.end;
        if (end > y1)
            end = y1;
        for (; y < end; y++, row += W) {
            const Side3 *e = &l.all, *g = &r.all;
            s32 x0 = place(l.s.x), x1 = place(r.s.x);
            if (x0 > x1) {
                e = &r.all;
                g = &l.all;
                s32 o = x0;
                x0 = x1;
                x1 = o;
            }
            s32 a = (x0 + 0xFFFF) >> 16, b = (x1 + 0xFFFF) >> 16;
            if (a < 0)
                a = 0;
            if (b > W)
                b = W;
            b -= a;
            if (b > 0) {
                s32 v0 = e->a[0], v1 = e->a[1], v2 = e->a[2];
                if (!(((v0 ^ g->a[0]) | (v1 ^ g->a[1]) | (v2 ^ g->a[2])) >> 23)) {
                    u32 q = RGB(v0 >> 23 & 31, v1 >> 23 & 31, v2 >> 23 & 31);
                    span(row + a, b, q | q << 16);
                } else {
                    s32 len = (x1 - x0 + 0xFFFF) >> 16, skip = a - (x0 >> 16);
                    u16 *to = row + a;
                    s32 s0 = (g->a[0] - v0) / len, s1 = (g->a[1] - v1) / len, s2 = (g->a[2] - v2) / len;
                    if (skip) {
                        v0 += s0 * skip;
                        v1 += s1 * skip;
                        v2 += s2 * skip;
                    }
                    do {
                        *to++ = RGB(v0 >> 23 & 31, v1 >> 23 & 31, v2 >> 23 & 31);
                        v0 += s0;
                        v1 += s1;
                        v2 += s2;
                    } while (--b);
                }
            }
            STEP(l.s.x, l.s.step);
            STEP(r.s.x, r.s.step);
            for (k = 0; k < 3; k++) {
                l.all.a[k] = (u32)l.all.a[k] + l.all.by[k];
                r.all.a[k] = (u32)r.all.a[k] + r.all.by[k];
            }
        }
        if (y >= y1)
            return;
    }
}
#ifdef M32X
void wallcolumn(u16 *to, s32 n, s32 v, s32 step, const u8 *texels, const u16 *pal); /* m32x/loops/fill.s */
static void
fillWall(const Poly *h, s32 y,
         s32 y_) { /* src/r3d.c's drawWall, the drawing. The divider works on the next column's distance meanwhile */
    Wall w = *(const Wall *)(h + 1);
    const Sheet *t = &sheet[h->color];
    const s32 um = (1 << (t->wide & 15)) - 1, tall = t->rows + 1;
    const u8 *at = (const u8 *)t->at;
    if (w.x0 >= w.x1)
        return;
    *(volatile s32 *)0xffffff00 = w.iz;
    *(volatile s32 *)0xffffff04 = 1 << 28;
    for (u16 *to = &fb[0][w.x0], *end = &fb[0][w.x1]; to < end; to++) {
        const s32 z = *(volatile s32 *)0xffffff04;
        w.iz += w.di;
        if (to + 1 < end) {
            *(volatile s32 *)0xffffff00 = w.iz;
            *(volatile s32 *)0xffffff04 = 1 << 28;
        }
        s32 y0 = (w.yt + 0xFFFF) >> 16, y1 = (w.yb + 0xFFFF) >> 16;
        if (y0 < y)
            y0 = y;
        if (y1 > y_)
            y1 = y_;
        if (y0 < y1) {
            const s32 step = mul16(w.dv, z);
            wallcolumn(to + y0 * W, y1 - y0, w.v0 + mul16((y0 << 16) - w.yt, step), step,
                       at + (mul29(w.pz, z) & um) * tall, tilepal[wallLevel(&w, w.kz, z)] + 64);
        }
        w.pz += w.dp;
        w.kz += w.dk;
        w.yt += w.dyt;
        w.yb += w.dyb;
    }
}
void floorrow(u16 *end, s32 n, u32 u, s32 du, const u8 *row, const u16 *pal, u32 mask);
static void fillFloor(const Poly *h, s32 y, s32 y1) {
    Floor w = *(const Floor *)(h + 1);
    const Sheet *sh = &sheet[h->color];
    const s32 wide = sh->wide & 15, vm = sh->rows;
    const u8 *at = (const u8 *)sh->at;
    s32 t = w.down ? y - H / 2 : H / 2 - y;
    const s32 dt = w.down ? 1 : -1;
    *(volatile s32 *)0xffffff00 = t;
    *(volatile s32 *)0xffffff04 = w.fp;
    for (u16 *to = &fb[y][0]; y < y1; y++, to += W) {
        const s32 zq = *(volatile s32 *)0xffffff04, now = t;
        t += dt;
        if (y + 1 < y1) {
            *(volatile s32 *)0xffffff00 = t;
            *(volatile s32 *)0xffffff04 = w.fp;
        }
        FLOORROW(w, now, zq);
        if (xa < xb)
            floorrow(to + xb, xb - xa, u, du, at + ((v & vm) << wide), tilepal[level] + 64, (1 << wide) - 1);
    }
}
#else
/* for test.c: the same, from sheets as src/r3d.c has them, row after row */
static void fillFloor(const Poly *h, s32 y, s32 y1) {
    const Floor w = *(const Floor *)(h + 1);
    const Sheet *sh = &sheet[h->color];
    const s32 wide = sh->wide & 15;
    for (; y < y1; y++) {
        const s32 t = w.down ? y - H / 2 : H / 2 - y, zq = w.fp / t;
        FLOORROW(w, t, zq);
        if (xa >= xb)
            continue;
        const signed char *k = (const signed char *)sh->at + ((v & sh->rows) << wide);
        u32 n = u;
        for (s32 x = xb - 1; x >= xa; x--, n -= du)
            fb[y][x] = tilepal[level][64 + k[n >> 16 & ((1 << wide) - 1)] / 2];
    }
}
static void fillWall(const Poly *h, s32 y, s32 y_) {
    Wall w = *(const Wall *)(h + 1);
    const Sheet *t = &sheet[h->color];
    const s32 wide = t->wide & 15;
    for (s32 x = w.x0; x < w.x1; x++, w.iz += w.di, w.pz += w.dp, w.kz += w.dk, w.yt += w.dyt, w.yb += w.dyb) {
        const s32 z = (1 << 28) / w.iz, step = mul16(w.dv, z);
        s32 y0 = (w.yt + 0xFFFF) >> 16, y1 = (w.yb + 0xFFFF) >> 16;
        if (y0 < y)
            y0 = y;
        if (y1 > y_)
            y1 = y_;
        if (y0 >= y1)
            continue;
        s32 v = w.v0 + mul16((y0 << 16) - w.yt, step);
        const signed char *k = (const signed char *)t->at + (mul29(w.pz, z) & ((1 << wide) - 1));
        const u16 *q = tilepal[wallLevel(&w, w.kz, z)] + 64;
        for (; y0 < y1; y0++, v += step)
            fb[y0][x] = q[k[(v >> 16 & t->rows) << wide] / 2];
    }
}
#endif
/* what the loops in assembler (m32x/loops/poly.s) leave to C: textures, glows, and shaded faces whose corners are far
 * outside */
static void drawOther(const Poly *h, s32 y, s32 y1) {
    if (h->kind == HAZE)
        fillHaze(h, y, y1);
#ifdef TINTS
    else if (h->kind == TINTED) {
        const Sheet *t = &sheet[h->color];
        tintPoly((const Corn *)(h + 1), h->n, t, TINTUP(t), TINTPAL, !h->none);
    }
#endif
    else if (h->kind == WALL)
        fillWall(h, y, y1);
    else if (h->kind == FLOOR)
        fillFloor(h, y, y1);
    else if (h->kind == WHOLE)
        drawFace(&face[h->color]);
    else if (h->kind == TILE) {
        Point p[10];
        const Hue *q = (const Hue *)(h + 1);
        const Sheet *t = &sheet[h->color];
        for (s32 i = 0; i < h->n; i++, q++) {
            p[i].x = q->x;
            p[i].y = q->y;
            p[i].a[0] = q->a[0];
            p[i].a[1] = q->a[1];
            p[i].a[2] = q->a[2];
            p[i].a[3] = q->a[3];
        }
        if (h->none || FILLTILE(p, h->n, t))
            fillPoly(p, h->n, 4, t);
    } else {
        Point p[10];
        const Hue *q = (const Hue *)(h + 1);
        for (s32 i = 0; i < h->n; i++, q++) {
            p[i].x = q->x;
            p[i].y = q->y;
            for (s32 j = 0; j < 3; j++)
                p[i].a[j] = q->a[j];
        }
        fillPoly(p, h->n, 3, 0);
    }
}
/* the same in C, for the PC and for comparison (make EXTRA=-DCFILLS) */
static void drawPolys(const u8 *at, const u8 *end) {
    for (; at < end; at += ((const Poly *)at)->size) {
        const Poly *h = (const Poly *)at;
        s32 y = h->y0, y1 = h->y1;
        if (y < BAND0)
            y = BAND0;
        if (y1 > BAND1)
            y1 = BAND1;
        if (y >= y1)
            continue;
        if (h->kind == PLAIN)
            fillPlain(h, y, y1);
        else
            drawOther(h, y, y1);
    }
}

typedef struct {
    s32 x, y, z, sx, sy;
} Cut; /* sx, sy: on the screen */
static inline void project(Cut *c) {
    s32 v = (FX << 16) / c->z;
    c->sx = W / 2 * 16 + MUL(c->x, v, 12);
    c->sy = VH / 2 * 16 - MUL(c->y, FLATTEN(v), 12);
}
/* clipZ without colours, both sides at once: what lies up to z, and what lies from z on; the corners in between are the
 * same for both */
static s32 splitZ(const Cut *in, s32 n, Cut *before, s32 *nbefore, Cut *beyond, s32 z) {
    s32 i, k = 0, m = 0;
    const Cut *a = in;
    FEED();
    for (i = 0; i < n; i++, a++) {
        const Cut *b = i == n - 1 ? in : a + 1;
        s32 za = a->z - z, zb = b->z - z;
        if (za <= 0 && before)
            before[k++] = *a;
        if (za >= 0)
            beyond[m++] = *a;
        if ((za ^ zb) < 0 && za && zb) {        /* one on each side */
            s32 t = -za * 4096 / (b->z - a->z); /* depths have at most 18 bits here */
            Cut *o = &beyond[m++];
            o->x = a->x + MUL(b->x - a->x, t, 12);
            o->y = a->y + MUL(b->y - a->y, t, 12);
            o->z = z;
            project(o);
            if (before)
                before[k++] = *o;
        }
    }
    if (before)
        *nbefore = k;
    return m;
}
static s32 opentop,
    openfoot; /* rows opentop to openfoot - 1 are those that no floor or ceiling covers from side to side */
static s32 highest,
    skycolor; /* the highest row with another colour than the sky's: whoever makes Polys sets both before */
static inline s32 freerows(void) {
    return nlit || sunOn || rows0 > 0 || cols0 > 0 || cols1 < W ? 0 : rows1;
} /* where highest begins: lights can be anywhere, and black edges aren't sky */
static Poly *finishPoly(Poly *h, s32 lo, s32 hi, s32 n, u32 q, s32 kind,
                        u8 *end) { /* its rows; nothing if there are none */
    s32 y0 = (lo + 15) >> 4, y1 = (hi + 15) >> 4;
    if (y0 < 0)
        y0 = 0;
    if (y1 > VH)
        y1 = VH;
    if (y0 >= y1)
        return h;
    if (y0 < highest && (kind != PLAIN || q != (u32)skycolor))
        highest = y0;
    h->y0 = y0;
    h->y1 = y1;
    h->n = n;
    h->color = q;
    h->kind = kind;
    h->size = end - (u8 *)h;
    return (Poly *)end;
}
static Poly *part(Poly *h, const u8 *f, u32 q, Cut *c, s32 n,
                  s32 depth) { /* depth: 0 before the haze, 1 in it, 2 beyond */
    s32 i, j, lo = 0x7FFFFFFF, hi = -0x7FFFFFFF, l = 1, r = 1, other = 0;
    Dot *d = (Dot *)(h + 1);
    for (i = 0; i < n; i++, c++) {
        s32 x = c->sx, y = c->sy;
        l &= x < 0;
        r &= x > W * 16;
        if (y < lo)
            lo = y, h->first = i;
        if (y > hi)
            hi = y;
    }
    FEED();
    if (l | r || hi < 0 || lo > VH * 16)
        return h;
    c -= n;
    j = once(&c->sy, sizeof *c / 4, n);
    if (depth == 2)
        q = RGB(sky[0] >> 3, sky[1] >> 3, sky[2] >> 3);
    if (depth == 1 || !j) { /* the haze is another at each corner; often it makes no difference in 15 bits */
        Hue *p = (Hue *)(h + 1);
        for (i = 0; i < n; i++) {
            s32 fog = depth == 1 ? fogAt(c[i].z) : depth * 128, k;
            p[i].x = c[i].sx;
            p[i].y = c[i].sy;
            for (k = 0; k < 3; k++) {
                p[i].a[k] = f[k] * (256 - fog) + sky[k] * fog;
                other |= (p[i].a[k] ^ p[0].a[k]) >> 11;
            }
        }
        if (other || !j)
            return finishPoly(h, lo, hi, n, 0, j ? HAZE : SLOW, (u8 *)(p + n));
        q = RGB(p[0].a[0] >> 11, p[0].a[1] >> 11, p[0].a[2] >> 11);
    }
    for (i = 0; i < n; i++)
        d[i].x = c[i].sx, d[i].y = c[i].sy;
    return finishPoly(h, lo, hi, n, q, PLAIN, (u8 *)(d + n));
}
#if !defined M32X || MOSTTINTS > 1 || MOSTSHEETS > 1
#define SHADES /* only when a scene has shaded faces */
#endif
#ifdef SHADES
/* the same for a face with a colour at each corner, 8.8. Cut in r3d.c's order, so that everything is rounded alike */
typedef struct {
    s32 x, y, z, sx, sy, a[3];
} Shade;
static s32 splitShade(const Shade *in, s32 n, Shade *before, s32 *nbefore, Shade *beyond, s32 z) {
    s32 i, j, k = 0, m = 0;
    const Shade *a = in;
    FEED();
    for (i = 0; i < n; i++, a++) {
        const Shade *b = i == n - 1 ? in : a + 1;
        s32 za = a->z - z, zb = b->z - z;
        if (za <= 0 && before)
            before[k++] = *a;
        if (za >= 0)
            beyond[m++] = *a;
        if ((za ^ zb) < 0 && za && zb) {
            s32 t = -za * 4096 / (b->z - a->z);
            Shade *o = &beyond[m++];
            o->x = a->x + MUL(b->x - a->x, t, 12);
            o->y = a->y + MUL(b->y - a->y, t, 12);
            o->z = z;
            s32 v = (FX << 16) / z;
            o->sx = W / 2 * 16 + MUL(o->x, v, 12);
            o->sy = VH / 2 * 16 - MUL(o->y, FLATTEN(v), 12);
            for (j = 0; j < 3; j++)
                o->a[j] = a->a[j] + MUL(b->a[j] - a->a[j], t, 12);
            if (before)
                before[k++] = *o;
        }
    }
    if (before)
        *nbefore = k;
    return m;
}
static Poly *partShaded(Poly *h, const Shade *c, s32 n, s32 depth) {
    s32 i, k, j, lo = 0x7FFFFFFF, hi = -0x7FFFFFFF, l = 1, r = 1, other = 0;
    Hue *p = (Hue *)(h + 1);
    for (i = 0; i < n; i++) {
        s32 x = c[i].sx, y = c[i].sy;
        l &= x < 0;
        r &= x > W * 16;
        if (y < lo)
            lo = y, h->first = i;
        if (y > hi)
            hi = y;
    }
    FEED();
    if (l | r || hi < 0 || lo > VH * 16)
        return h;
    for (i = 0; i < n; i++) {
        const s32 fog = depth == 1 ? fogAt(c[i].z) : depth * 128, clear = 256 - fog;
        p[i].x = c[i].sx;
        p[i].y = c[i].sy;
        for (k = 0; k < 3; k++) {
            p[i].a[k] = depth ? (c[i].a[k] * clear >> 8) + sky[k] * fog : c[i].a[k];
            other |= (p[i].a[k] ^ p[0].a[k]) >> 11;
        }
    }
    j = once(&c->sy, sizeof *c / 4, n);
    if (other || !j)
        return finishPoly(h, lo, hi, n, 0, j ? HAZE : SLOW, (u8 *)(p + n));
    u32 q = RGB(p[0].a[0] >> 11, p[0].a[1] >> 11, p[0].a[2] >> 11);
    Dot *d = (Dot *)p;
    for (i = 0; i < n; i++)
        d[i].x = c[i].sx, d[i].y = c[i].sy;
    return finishPoly(h, lo, hi, n, q, PLAIN, (u8 *)(d + n));
}
static __attribute__((noinline)) Poly *makeShaded(Poly *h, const Quick *k, const u8 *s0, const Vec *v0) {
    Shade c[4], a[8], b[10], e[10], g[12], *p = c;
    u32 any = 0, all = OUT;
    s32 i, j, n = k->n, m, whole, e_ = 0;
    const Seen *s[4];
    for (i = 0; i < n; i++) {
        s[i] = (const Seen *)(s0 + k->v[i]);
        any |= s[i]->code;
        all &= s[i]->code;
    }
    if (all && !(any & (any - 1) & DEPTHS))
        return h;
    for (i = 0; i < n; i++) {
        const Seen *q = s[i];
        c[i].z = q->z;
        c[i].sx = q->x;
        c[i].sy = q->y;
        if (k->kind == CLOUDED) {
            const s32 l = q->code >> 16;
            for (j = 0; j < 3; j++)
                c[i].a[j] = k->c[j] * l;
        } /* turnCells has worked out the light */
        else {
            const u8 *t = tint[q->code >> 16].c;
            for (j = 0; j < 3; j++)
                c[i].a[j] = t[j] << 8;
        }
    }
    any &= 31;
    if (any == CLEAR || any == HAZY || any == BEYOND)
        return partShaded(h, c, n, any == CLEAR ? 0 : any == HAZY ? 1 : 2); /* nothing to cut */
    for (i = 0; i < n; i++) {
        const Vec *v = &v0[k->v[i] >> 4];
        c[i].x = v->x;
        c[i].y = v->y;
    }
    if (any & BEHIND) {
        if (dropnear)
            return h;
        n = splitShade(c, n, 0, 0, a, NEAR);
        p = a;
        if (n < 3)
            return h;
    }
    if (!(any & (HAZY | BEYOND | EXACT)))
        return partShaded(h, p, n, 0);
    const Shade *w = p;
    whole = n;
    if (any & (BEHIND | CLEAR | EXACT)) {
        n = splitShade(p, n, e, &e_, b, fognear);
        p = b;
        if (e_ >= 3)
            h = partShaded(h, e, e_, 0);
    }
    if (!(any & (BEYOND | EXACT)))
        return n < 3 ? h : partShaded(h, p, n, 1);
    m = splitShade(p, n, e, &n, g, fogfar);
    if (w != p)
        m = splitShade(w, whole, 0, 0, g, fogfar);
    if (n >= 3)
        h = partShaded(h, e, n, 1);
    if (m >= 3)
        h = partShaded(h, g, m, 2);
    return h;
}
#endif
/* the same for a face with a texture: r3d.c's drawFace, drawPiece and drawPart, one after the other */
#if !defined M32X || MOSTSHEETS > 1
#define TEXTURES
typedef struct {
    s32 x, y, z, sx, sy, a[4];
} Knot; /* a: u, v, light, colouring, 8.8 */
static s32 splitKnot(const Knot *in, s32 n, Knot *before, s32 *nbefore, Knot *beyond,
                     s32 z) { /* splitShade with one value more */
    s32 i, j, k = 0, m = 0;
    const Knot *a = in;
    FEED();
    for (i = 0; i < n; i++, a++) {
        const Knot *b = i == n - 1 ? in : a + 1;
        s32 za = a->z - z, zb = b->z - z;
        if (za <= 0 && before)
            before[k++] = *a;
        if (za >= 0)
            beyond[m++] = *a;
        if ((za ^ zb) < 0 && za && zb) {
            s32 t = -za * 4096 / (b->z - a->z);
            Knot *o = &beyond[m++];
            o->x = a->x + MUL(b->x - a->x, t, 12);
            o->y = a->y + MUL(b->y - a->y, t, 12);
            o->z = z;
            s32 v = (FX << 16) / z;
            o->sx = W / 2 * 16 + MUL(o->x, v, 12);
            o->sy = VH / 2 * 16 - MUL(o->y, FLATTEN(v), 12);
            for (j = 0; j < 4; j++)
                o->a[j] = a->a[j] + MUL(b->a[j] - a->a[j], t, 12);
            if (before)
                before[k++] = *o;
        }
    }
    if (before)
        *nbefore = k;
    return m;
}
static Poly *partTile(Poly *h, s32 tile, const Knot *c, s32 n, s32 depth) {
    s32 i, lo = 0x7FFFFFFF, hi = -0x7FFFFFFF, l = 1, r = 1, j;
    Hue *p = (Hue *)(h + 1);
    for (i = 0; i < n; i++) {
        s32 x = c[i].sx, y = c[i].sy;
        l &= x < 0;
        r &= x > W * 16;
        if (y < lo)
            lo = y, h->first = i;
        if (y > hi)
            hi = y;
    }
    FEED();
    if (l | r || hi < 0 || lo > VH * 16)
        return h;
    j = once(&c->sy, sizeof *c / 4, n);
#ifdef TINTS
    if (TINTSHEET(&sheet[tile])) {
        if (depth == 2) { /* nothing but haze */
            if (!j) {
                for (i = 0; i < n; i++) {
                    p[i].x = c[i].sx;
                    p[i].y = c[i].sy;
                    for (s32 k = 0; k < 3; k++)
                        p[i].a[k] = sky[k] >> 3 << 11;
                }
                return finishPoly(h, lo, hi, n, 0, SLOW, (u8 *)(p + n));
            }
            Dot *d = (Dot *)p;
            for (i = 0; i < n; i++)
                d[i].x = c[i].sx, d[i].y = c[i].sy;
            return finishPoly(h, lo, hi, n, RGB(sky[0] >> 3, sky[1] >> 3, sky[2] >> 3), PLAIN, (u8 *)(d + n));
        }
        Corn *q = (Corn *)p;
        s32 z0 = c[0].z, z1 = z0;
        for (i = 1; i < n; i++) {
            if (c[i].z < z0)
                z0 = c[i].z;
            if (c[i].z > z1)
                z1 = c[i].z;
        }
        s32 x0 = W * 16, x1 = 0, y0 = VH * 16, y1 = 0;
        for (i = 0; i < n; i++) {
            TINTSPAN(x0, x1, c[i].sx, W * 16) TINTSPAN(y0, y1, c[i].sy, VH * 16)
        }
        const s32 persp = tintdeep(x0, x1, y0, y1, z0, z1);
        for (i = 0; i < n; i++)
            q[i] = (Corn){c[i].sx,
                          c[i].sy,
                          c[i].a[0],
                          c[i].a[1],
                          persp ? (z0 << 14) / c[i].z : 0,
                          depth ? fogAt(c[i].z) * 224 : 0,
                          c[i].a[2] * 241 >> 8,
                          c[i].a[3] >> 1};
        h->none = !j;
        return finishPoly(h, lo, hi, n, tile, TINTED, (u8 *)(q + n));
    }
#endif
    if (depth == 2 && j) { /* nothing but haze, with fillPoly's rounding */
        Dot *d = (Dot *)p;
        for (i = 0; i < n; i++)
            d[i].x = c[i].sx, d[i].y = c[i].sy;
        return finishPoly(
            h, lo, hi, n,
            RGB(((sky[0] >> 3) * 31 + 16) >> 5, ((sky[1] >> 3) * 31 + 16) >> 5, ((sky[2] >> 3) * 31 + 16) >> 5), PLAIN,
            (u8 *)(d + n));
    }
    for (i = 0; i < n; i++) {
        const s32 fog = depth == 1 ? fogAt(c[i].z) : depth * 128;
        p[i].x = c[i].sx;
        p[i].y = c[i].sy;
        p[i].a[0] = c[i].a[0];
        p[i].a[1] = c[i].a[1];
        p[i].a[2] = c[i].a[2] * (256 - fog) >> 8;
        p[i].a[3] = fog * 255;
    }
    h->none = !j;
    return finishPoly(h, lo, hi, n, tile, TILE, (u8 *)(p + n));
}
static Poly *pieceTile(Poly *h, s32 tile, const Knot *p, s32 n, u32 any) { /* any: the corners' codes. As makeShaded */
    static Knot a[8], b[10], e[10], g[12];
    s32 e_ = 0, m; /* not on the stack: each SH-2 has only 4 KB, and its own copy of this file */
    any &= DEPTHS;
    if (any == CLEAR || any == HAZY || any == BEYOND)
        return partTile(h, tile, p, n, any == CLEAR ? 0 : any == HAZY ? 1 : 2);
    if (any & BEHIND) {
        n = splitKnot(p, n, 0, 0, a, NEAR);
        p = a;
        if (n < 3)
            return h;
    }
    if (!(any & (HAZY | BEYOND | EXACT)))
        return partTile(h, tile, p, n, 0);
    const Knot *w = p;
    s32 whole = n;
    if (any & (BEHIND | CLEAR | EXACT)) {
        n = splitKnot(p, n, e, &e_, b, fognear);
        p = b;
        if (e_ >= 3)
            h = partTile(h, tile, e, e_, 0);
    }
    if (!(any & (BEYOND | EXACT)))
        return n < 3 ? h : partTile(h, tile, p, n, 1);
    m = splitKnot(p, n, e, &n, g, fogfar);
    if (w != p)
        m = splitKnot(w, whole, 0, 0, g, fogfar);
    if (n >= 3)
        h = partTile(h, tile, e, n, 1);
    if (m >= 3)
        h = partTile(h, tile, g, m, 2);
    return h;
}
static u32 seeKnot(Knot *k) { /* its place on the screen and its code */
    s32 z = k->z;
    if (z < NEAR)
        return BEHIND;
    s32 q = (FX << 16) / z;
    k->sx = W / 2 * 16 + MUL(k->x, q, 12);
    k->sy = VH / 2 * 16 - MUL(k->y, FLATTEN(q), 12);
    return z < fognear ? CLEAR : z == fognear || z == fogfar ? EXACT : z < fogfar ? HAZY : BEYOND;
}
static __attribute__((noinline)) Poly *makeWall(Poly *h, const Quick *k, const u8 *s0, const Vec *v0,
                                                const Pane *f) { /* src/r3d.c's drawWall, the preparation */
    const Seen *s[4];
    u32 any = 0, all = OUT;
    s32 i, lo = 0x7FFFFFFF, hi = -0x7FFFFFFF;
    for (i = 0; i < 4; i++) {
        s[i] = (const Seen *)(s0 + k->v[i]);
        any |= s[i]->code;
        all &= s[i]->code;
    }
    if (all && !(any & BEHIND))
        return h;
    Post p[2] = {{s[0]->x, s[0]->y, s[3]->y, s[0]->z, f->uv[0][0] << 8, f->light[0] + f->light[3]},
                 {s[1]->x, s[1]->y, s[2]->y, s[1]->z, f->uv[1][0] << 8, f->light[1] + f->light[2]}};
    const s32 top = v0[k->v[0] >> 4].y, foot = v0[k->v[3] >> 4].y;
    if (any & BEHIND) {
        if (dropnear || (p[0].z < NEAR && p[1].z < NEAR))
            return h;
        p[0].x = v0[k->v[0] >> 4].x;
        p[1].x = v0[k->v[1] >> 4].x;
        cutWall(p);
        for (i = 0; i < 2; i++) {
            const s32 q = (FX << 16) / p[i].z;
            p[i].x = W / 2 * 16 + MUL(p[i].x, q, 12);
            p[i].y0 = H / 2 * 16 - MUL(top, q, 12);
            p[i].y1 = H / 2 * 16 - MUL(foot, q, 12);
        }
    }
    for (i = 0; i < 2; i++) {
        if (p[i].y0 < lo)
            lo = p[i].y0;
        if (p[i].y1 > hi)
            hi = p[i].y1;
    }
    FEED();
    if (!setWall((Wall *)(h + 1), &p[0], &p[1], f->uv[0][1], f->uv[3][1], top - foot))
        return h;
    h->first = h->none = 0;
    return finishPoly(h, lo - 1, hi + 1, 0, f->sheet, WALL, (u8 *)(h + 1) + sizeof(Wall));
}
static __attribute__((noinline)) Poly *makeTile(Poly *h, const Quick *k, const u8 *s0, const Vec *v0, const Pane *f) {
    Knot c[4];
    u32 any = 0, all = OUT;
    s32 i, j, n = k->n, tile = f->sheet, lo = 0x7FFFFFFF;
    for (i = 0; i < n; i++) {
        const Seen *s = (const Seen *)(s0 + k->v[i]);
        any |= s->code;
        all &= s->code;
        c[i].z = s->z;
        c[i].sx = s->x;
        c[i].sy = s->y;
        if (s->z < lo)
            lo = s->z;
    }
    if (any & BEHIND && dropnear)
        return h;
    const s32 pieces = splitnear && n == 4 && lo < splitnear;
    if (!pieces && all && !(any & (any - 1) & DEPTHS))
        return h;
    for (i = 0; i < n; i++) {
        const Vec *v = &v0[k->v[i] >> 4];
        c[i].x = v->x;
        c[i].y = v->y;
        c[i].a[0] = f->uv[i][0] << 8;
        c[i].a[1] = f->uv[i][1] << 8;
        c[i].a[2] = f->light[i] << 8;
        c[i].a[3] = (f->tint >> 4 * i & 15) << 12;
    }
    if (!pieces)
        return pieceTile(h, tile, c, n, any);
    s32 cut = 1, m, u, v;
    while (cut < 3 && lo < splitnear >> cut)
        cut++;
    m = 1 << cut;
    static Knot g[2][9];
    static u32 code[2][9];
    for (v = 0; v <= m; v++) {
        Knot *row = g[v & 1], *up = g[~v & 1];
        u32 *now = code[v & 1], *was = code[~v & 1];
        for (u = 0; u <= m; u++) {
            Knot *o = &row[u];
            const Knot *w = &c[v >= u ? 3 : 1];
            const s32 hi_ = v >= u ? v : u, lo_ = v >= u ? u : v;
#define BLEND(F) o->F = (c[0].F * (m - hi_) + w->F * (hi_ - lo_) + c[2].F * lo_) >> cut
            BLEND(x);
            BLEND(y);
            BLEND(z);
            for (j = 0; j < 4; j++)
                BLEND(a[j]);
            now[u] = seeKnot(o);
        }
        if (v)
            for (u = 0; u < m; u++) {
                if (was[u] & was[u + 1] & now[u] & now[u + 1] & BEHIND)
                    continue;
                const Knot q[4] = {up[u], up[u + 1], row[u + 1], row[u]};
                h = pieceTile(h, tile, q, 4, was[u] | was[u + 1] | now[u + 1] | now[u]);
            }
    }
    return h;
}
#endif
static Poly *
makePoly(Poly *h, u32 what) { /* what a face gives: nothing, or one to three Polys at h. Returns the place after them */
    const Quick *k = &quick[what & 0xFFFF];
    s32 i, n = k->n;
    const u8 *s0 = (const u8 *)seen_ + (what >> 16);
    const Vec *v0 = &cam3[what >> 20];
#ifdef SHADES
    if (k->kind == SHADED || k->kind == CLOUDED)
        return makeShaded(h, k, s0, v0);
#endif
#ifdef TEXTURES
    if (k->kind == LEVEL) { /* r3d.c's drawFloor */
        const Pane *f = &pane[k->c[0] << 8 | k->c[1]];
        const Vec *a = &v0[k->v[0] >> 4], *c = &v0[k->v[2] >> 4];
        Floor *w = (Floor *)(h + 1);
        if (!setFloor(w, a->y, a->x, c->x, a->z, c->z, f->uv[0], f->light[0]))
            return h;
        if (w->xl < 0 && w->xr > 0) { /* from row t on it reaches both sides */
            s32 t = OVER(W / 2, 16, -w->xl) + 1, q = OVER(W / 2, 16, w->xr) + 1;
            if (q > t)
                t = q;
            if (w->down) {
                t += H / 2;
                if (t < w->y0)
                    t = w->y0;
                if (w->y1 == H && t < openfoot)
                    openfoot = t;
            } else {
                t = H / 2 - t + 1;
                if (t > w->y1)
                    t = w->y1;
                if (!w->y0 && t > opentop)
                    opentop = t;
            }
        }
        h->first = h->none = 0;
        return finishPoly(h, w->y0 * 16, w->y1 * 16, 0, f->sheet, FLOOR, (u8 *)(w + 1));
    }
    if (k->kind == UPRIGHT)
        return makeWall(h, k, s0, v0, &pane[k->c[0] << 8 | k->c[1]]);
    if (k->kind == PANE)
        return makeTile(h, k, s0, v0, &pane[k->c[0] << 8 | k->c[1]]);
#endif
    if (k->kind != ONECOLOR) {
        s32 o = k->c[0] << 8 | k->c[1];
        Face *f = &face[o];
        for (i = 0; i < n; i++)
            f->v[i] = (what >> 20) + (k->v[i] >> 4);
        h->y0 = 0;
        highest = 0;
        h->y1 = H;
        h->kind = WHOLE;
        h->color = o;
        h->size = sizeof *h;
        return h + 1;
    }
    const u8 *f = k->c;
    const u32 color = RGB(f[0] >> 3, f[1] >> 3, f[2] >> 3);
    u32 any = 0, all = OUT;
    Cut c[4], a[8], b[10], *p = c;
    s32 lo = 0x7FFFFFFF, hi = -0x7FFFFFFF;
    Dot *d = (Dot *)(h + 1);
    for (i = 0; i < n; i++) {
        const Seen *s = (const Seen *)(s0 + k->v[i]);
        any |= s->code;
        all &= s->code;
        s32 y = s->y;
        d[i].x = s->x;
        d[i].y = y;
        if (y < lo)
            lo = y, h->first = i;
        if (y > hi)
            hi = y;
    }
    any &= DEPTHS;
    if (all & OUT && !(any & (any - 1)))
        return h;
    if (any == CLEAR && once(&d[0].y, 2, n))
        return finishPoly(h, lo, hi, n, color, PLAIN, (u8 *)(d + n));
    if (any == HAZY || any == BEYOND || any == CLEAR) { /* nothing to cut */
        for (i = 0; i < n; i++) {
            const Seen *s = (const Seen *)(s0 + k->v[i]);
            c[i].z = s->z;
            c[i].sx = s->x;
            c[i].sy = s->y;
        }
        return part(h, f, color, c, n, any == CLEAR ? 0 : any == HAZY ? 1 : 2);
    }
    for (i = 0; i < n; i++) {
        const Vec *v = &v0[k->v[i] >> 4];
        const Seen *s = (const Seen *)(s0 + k->v[i]);
        c[i] = (Cut){v->x, v->y, v->z, s->x, s->y};
    }
    if (any & BEHIND) {
        if (dropnear)
            return h;
        n = splitZ(c, n, 0, 0, a, NEAR);
        p = a;
        if (n < 3)
            return h;
    }
    /* as in drawPiece: before the haze, in it, beyond; cut only where there is something on both sides */
    if (!(any & (HAZY | BEYOND | EXACT)))
        return part(h, f, color, p, n, 0);
    Cut e[10];
    s32 m, whole = n;
    const Cut *w = p;
    if (any & (BEHIND | CLEAR | EXACT)) {
        s32 k_;
        n = splitZ(p, n, e, &k_, b, fognear);
        p = b;
        if (k_ >= 3)
            h = part(h, f, color, e, k_, 0);
    }
    if (!(any & (BEYOND | EXACT)))
        return n < 3 ? h : part(h, f, 0, p, n, 1);
    Cut g[12];
    m = splitZ(p, n, e, &n, g, fogfar);
    if (w != p)
        m = splitZ(w, whole, 0, 0, g, fogfar); /* r3d.c cuts this part from the whole face */
    if (n >= 3)
        h = part(h, f, 0, e, n, 1);
    if (m >= 3)
        h = part(h, f, 0, g, m, 2);
    return h;
}

/* r3d.c's addLamp. What is added depends only on the distance, so it is worked out once for each, held at 31 and packed
   with room between the colours: one addition for a point, none where there is nothing to add */
static u8 ring[16][32]; /* the distance of point 15 + i of row j, 16: too far */
static void quickLamp(s32 x, s32 y, s32 f) {
    s32 i, j, k, n;
    if (!ring[0][31]) {
        for (j = 0; j < 16; j++)
            for (i = -15; i <= 16; i++) {
                s32 d = i * i + j * j;
                k = 0;
                while (k * k + k < d)
                    k++;
                ring[j][15 + i] = d > 239 ? 16 : k;
            }
    }
    for (n = 0; n < (s32)(sizeof lampspot / sizeof *lampspot); n++) {
        s32 cx = W / 2 + (x * lampspot[n].at >> 8), cy = VH / 2 + (y * lampspot[n].at >> 8), far_ = -1;
        u32 add[17];
        if (cx < -15 || cx >= W + 15 || cy < BAND0 - 15 || cy >= BAND1 + 15)
            continue;
        for (k = 0; k < 16; k++) {
            s32 r = (lampspot[n].c[0][k] * f + 1024) >> 11, g = (lampspot[n].c[1][k] * f + 1024) >> 11,
                b = (lampspot[n].c[2][k] * f + 1024) >> 11;
            r = r > 31 ? 31 : r;
            g = g > 31 ? 31 : g;
            b = b > 31 ? 31 : b;
            if ((add[k] = r | b << 10 | g << 21))
                far_ = k;
        }
        add[16] = 0;
        s32 j0 = cy - far_ < BAND0 ? BAND0 - cy : -far_, j1 = cy + far_ >= BAND1 ? BAND1 - 1 - cy : far_,
            i0 = cx - far_ < 0 ? -cx : -far_, i1 = cx + far_ >= W ? W - 1 - cx : far_;
        if (i0 > i1)
            continue;
        for (j = j0; j <= j1; j++) {
            const u8 *at = &ring[j < 0 ? -j : j][15 + i0];
            u16 *p = &fb[cy + j][cx + i0];
            for (i = i1 - i0 + 1; i > 0; i--, p++) {
                u32 a = add[*at++], q;
                if (!a)
                    continue;
                q = *p;
                q = ((q | q << 16) & 0x03E07C1F) + a;
                a = q & 0x04008020;
                q = (q | (a - (a >> 5))) & 0x03E07C1F;
                *p = q | q >> 16; /* too much: all five bits set */
            }
        }
    }
}
static void quickLights(const Cam *c) { /* drawLights */
    s32 n = nlit;
    if (sunOn && n) {
        drawLights(c);
        return;
    } /* r3d.c draws the lamps before the sun; no scene has both */
    if (sunOn || rows0 > 0 || rows1 < VH || cols0 > 0 || cols1 < W) {
        nlit = 0;
        drawLights(c);
        nlit = n;
    }
    for (s32 i = 0; i < n; i++) {
        Vec s;
        TURN(litlamp[i], s);
        if (s.z < NEAR)
            continue;
        s32 x = MUL(s.x, FX, 0) / s.z, y = -MUL(s.y, FY, 0) / s.z, l = 256 - fogAt(s.z - 3 * ONE / 2);
        if (l > 0 && x > -W / 2 - 4 && x < W / 2 + 4 && y > -VH / 2 - 4 && y < VH / 2 + 4)
            quickLamp(x, y, l);
    }
}

/* From the camera to the list of faces, for any camera. The world is cut into cells, squares on the ground with all
   faces whose middle is there; each has a place and a radius. */
#ifdef M32X
extern s32 full;
#else
static s32 full;
#endif
/* the divider works while the processor goes on */
#ifdef __sh__
#define DIVIDE(a, b) (*(volatile s32 *)0xffffff00 = (b), *(volatile s32 *)0xffffff04 = (a))
#define QUOTIENT() (*(volatile s32 *)0xffffff04)
#else
static s32 quotient_;
#define DIVIDE(a, b) (quotient_ = (a) / (b))
#define QUOTIENT() quotient_
#endif
/* three products and `low`: a corner times a row of the camera's matrix, >> 14. |corner| < 32000 and the row has length
 * 1, so 32 bits are enough */
#ifdef __sh__
static inline s32 along(const s16 *p, const s16 *e, s32 low) {
    s32 v;
    __asm__("lds %3,macl\n\tmac.w @%1+,@%2+\n\tmac.w @%1+,@%2+\n\tmac.w @%1+,@%2+\n\tsts macl,%0"
            : "=r"(v), "+r"(p), "+r"(e)
            : "r"(low)
            : "mach", "macl", "memory");
    return (s16)((u32)v << 2 >> 16);
}
#else
static inline s32 along(const s16 *p, const s16 *e, s32 low) {
    return (p[0] * e[0] + p[1] * e[1] + p[2] * e[2] + low) >> 14;
}
#endif
typedef struct {
    u16 key, index;
    u32 what;
} Find; /* what: base of its corners << 16 | face */
#ifdef M32X
extern Find *found;
extern s32 nfound[2];
#else
static Find found[MOSTINSIGHT];
static s32 nfound[2], facesasked; /* the longest a list had to be for a cell to be let in, see below */
#endif
/* One processor's share, every second cell. If a cell is in sight, its corners are turned and put on the screen, and
   the faces that can show go into the processor's list while the corners are still in the cache. The first fills seen_
   from the bottom, the second from the top. nfound: how many are in the list, and above that how many corners. r3d.c's
   TURN takes 64 bits. Here only the way from the camera to the cell's middle does; from there to the corner 32 are
   enough. low, the 14 bits that are cut off, is added before cutting, so the result is the same */
static void turnCells(const Cam *c, s32 who) {
    s32 used = 0, n, far_ = fogfar + 8 * ONE, j, k_;
    Find *const f0 = found + who * (MOSTINSIGHT / 2), *f = f0, *room = f + MOSTINSIGHT / 2;
    s16 e[3][3];
    for (j = 0; j < 3; j++)
        for (k_ = 0; k_ < 3; k_++)
            e[j][k_] = eye[j][k_];
    for (s32 i = firstcell + who; i < ncell; i += 2) {
        const Cell *k = &cell[i];
        s32 dx = k->x - c->x, dy = k->y - c->y, dz = k->z - c->z, r = k->r, hi[3], low[3];
#define ROW(j)                                                                                                         \
    do {                                                                                                               \
        s64 t_ = (s64)dx * eye[j][0] + (s64)dy * eye[j][1] + (s64)dz * eye[j][2];                                      \
        low[j] = (s32)t_ & 0x3FFF;                                                                                     \
        hi[j] = (s32)((u32)(t_ >> 32) << 18 | (u32)t_ >> 14);                                                          \
    } while (0)
        ROW(2);
        s32 z = hi[2];
        if (z + r < NEAR || z - r > far_)
            continue;
        ROW(0);
        s32 x = hi[0] < 0 ? -hi[0] : hi[0];
        if ((x - 64) * lens - z * (W / 2) > r * spanx)
            continue;
        ROW(1);
        s32 y = hi[1] < 0 ? -hi[1] : hi[1];
        if ((y - 64) * lens - z * (H / 2) > r * spany)
            continue;
#ifndef M32X
        if (f + k->nfaces - f0 > facesasked)
            facesasked = f + k->nfaces - f0;
#endif
        if (used + k->ncorners > ONESEEN || f + k->nfaces > room) { /* all its faces, also those that won't show */
            full = 1;
            continue;
        }
        n = who ? MOSTSEEN - used - k->ncorners : used;
        used += k->ncorners;
        const Corner *p = &corner[k->corner], *end = p + k->ncorners;
        Seen *s = &seen_[n];
        Vec *v = &cam3[n];
        const u8 *s0 = (const u8 *)s;
        const u32 base = (u32)n << 20;
#ifdef SHADES
        u32 next = (u32)k->corner << 16; /* the corner's number goes above the code, for its Tint */
#define NUMBER                                                                                                         \
    u32 number = next;                                                                                                 \
    next += 0x10000;                                                                                                   \
    if (cloudwide) {                                                                                                   \
        const u8 *t_ = tint[number >> 16].c;                                                                           \
        if (t_[3])                                                                                                     \
            number = (u32)(t_[0] * cloudAt(k->x + p->x, k->z + p->z) >> 8) << 16;                                      \
    } /* or its light */
#else
#define NUMBER enum { number = 0 };
#endif
        for (; p < end; p++, s++, v++) {
            z = hi[2] + along(&p->x, e[2], low[2]);
            s32 front = z >= NEAR;
            u32 code;
            v->z = s->z = z;
            if (front)
                DIVIDE(FX << 16, z);
            x = hi[0] + along(&p->x, e[0], low[0]);
            y = hi[1] + along(&p->x, e[1], low[1]);
            v->x = x;
            v->y = y;
            NUMBER if (!front) {
                s->code = BEHIND | number;
                continue;
            }
            code = z < fognear ? CLEAR : z == fognear || z == fogfar ? EXACT : z < fogfar ? HAZY : BEYOND;
            s32 q = QUOTIENT();
            x = W / 2 * 16 + MUL(x, q, 12);
            y = VH / 2 * 16 - MUL(y, FLATTEN(q), 12);
            if (x < 0)
                code |= OUTL;
            else if (x > W * 16)
                code |= OUTR;
            if (y < 0)
                code |= OUTU;
            else if (y > VH * 16)
                code |= OUTD;
            s->x = x;
            s->y = y;
            s->code = code | number;
        }
        const Quick *q = &quick[k->face], *qe = q + k->nfaces;
        u32 what = base | k->face;
        for (; q < qe; q++, what++) {
            s32 lo, hi_, m = q->n;
            const u16 *w = q->v;
            const Seen *a = (const Seen *)(s0 + *w++);
            u32 all = a->code & (OUT | BEHIND), any = a->code;
            lo = hi_ = a->z;
            while (--m > 0) {
                a = (const Seen *)(s0 + *w++);
                z = a->z;
                all &= a->code;
                any |= a->code;
                if (z < lo)
                    lo = z;
                else if (z > hi_)
                    hi_ = z;
            }
            if (lo > far_ || (all && !(any & (any - 1) & DEPTHS) && (q->kind != GLOW || hi_ < NEAR)))
                continue; /* a glow's middle may be outside */
            s32 key = ((lo + hi_) / 2 - q->bias * 64 + 64 * ONE) >> 5;
            f->key = key < 0 ? 0 : key >= BUCKETS ? BUCKETS - 1 : key;
            f->index = q->index;
            f->what = what;
            f++;
        }
    }
    nfound[who] = (f - f0) | used << 16;
}
/* both lists in r3d.c's order: the ground as it comes in the file, then from the back to the front; in the same bucket
 * the later face first */
static s32 sortCells(void) {
    s32 n = 0, m = 0, lowest = BUCKETS, highest = -1, i, j, w, g0 = nflat,
        g1 = -1; /* bucket and groundat are -1 before and after */
    const Find *all_ = found;
#define FOUND(n) (&all_[n])
    if ((nfound[0] >> 16) + (nfound[1] >> 16) > MOSTSEEN)
        full = 1;
    for (w = 0; w < 2; w++)
        for (n = w * (MOSTINSIGHT / 2), i = nfound[w] & 0xFFFF; i > 0; i--, n++) {
            const Find *f = FOUND(n);
            s32 id = f->index, key = f->key;
            if (id < nflat) {
                groundat[id] = n;
                if (id < g0)
                    g0 = id;
                if (id > g1)
                    g1 = id;
                continue;
            }
            s16 *to = &bucket[key];
            if (key < lowest)
                lowest = key;
            if (key > highest)
                highest = key;
            while (*to >= 0 && FOUND(*to)->index > id)
                to = &nextf[*to];
            nextf[n] = *to;
            *to = n;
        }
    for (i = g0; i <= g1; i++)
        if ((j = groundat[i]) >= 0) {
            order[m++] = FOUND(j)->what;
            groundat[i] = -1;
        }
    for (i = highest; i >= lowest; i--)
        if ((j = bucket[i]) >= 0) {
            bucket[i] = -1;
            do
                order[m++] = FOUND(j)->what;
            while ((j = nextf[j]) >= 0);
        }
    return m;
}
