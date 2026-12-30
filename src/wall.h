/* An upright wall seen by a camera that looks straight ahead. Every column of the picture sees it at one distance, so
   it has one light and one step through the texture, in true perspective, however long the wall is. X-Men (32X
   prototype, at 0x20248C0) draws its strips like this. r3d.c and the 32X's fast.h both use this, so they get the same
   points. */
typedef struct {
    s32 x, y0, y1, z, u, l;
} Post; /* one end of the wall: 1/16 points on the screen, distance, u 8.8, light 0..510 */
typedef struct {
    s32 x0, x1, iz, di, pz, dp, kz, dk, yt, dyt, yb, dyb, dv, v0, haze;
} Wall; /* values at column x0, and what each has more in the next */
#ifdef __sh__
static inline s32 over(s32 hi, u32 lo, s32 d) {
    *(volatile s32 *)0xffffff00 = d;
    *(volatile s32 *)0xffffff10 = hi;
    *(volatile u32 *)0xffffff14 = lo;
    return *(volatile s32 *)0xffffff14;
}
#define OVER(a, s, d) over((a) >> (32 - (s)), (u32)(a) << (s), d) /* (a << s) / d, 64 bits by 32 */
static inline s32 mul16(s32 a, s32 b) {
    s32 h, l;
    __asm__("dmuls.l %2,%3\n\tsts mach,%0\n\tsts macl,%1\n\txtrct %0,%1"
            : "=&r"(h), "=&r"(l)
            : "r"(a), "r"(b)
            : "mach", "macl");
    return l;
}
static inline s32 mul29(s32 a, s32 b) {
    s32 h;
    __asm__(
        "dmuls.l %1,%2\n\tsts macl,r0\n\tsts mach,%0\n\tshll r0\n\trotcl %0\n\tshll r0\n\trotcl %0\n\tshll r0\n\trotcl %0"
        : "=&r"(h)
        : "r"(a), "r"(b)
        : "r0", "mach", "macl", "t");
    return h;
}
#else
#define OVER(a, s, d) ((s32)(((s64)(a) << (s)) / (d)))
static inline s32 mul16(s32 a, s32 b) {
    return (s32)((s64)a * b >> 16);
}
static inline s32 mul29(s32 a, s32 b) {
    return (s32)((s64)a * b >> 29);
}
#endif
/* n * 2^16 / d, n in 64 bits */
#ifdef __sh__
#define FAR(n, d)                                                                                                      \
    ({                                                                                                                 \
        const s64 n_ = (s64)(n) << 16;                                                                                 \
        over((s32)(n_ >> 32), (u32)n_, d);                                                                             \
    })
#define PART(n, d)                                                                                                     \
    ({                                                                                                                 \
        const s64 n_ = (n);                                                                                            \
        over((s32)(n_ >> 32), (u32)n_, d);                                                                             \
    })
#else
#define FAR(n, d) ((s32)(((s64)(n) << 16) / (d)))
#define PART(n, d) ((s32)((n) / (d)))
#endif
static s32 setWall(Wall *w, const Post *a, const Post *b, s32 v0, s32 v1,
                   s32 tall) { /* 0: nothing of it is to be seen */
    if (a->x > b->x) {
        const Post *q = a;
        a = b;
        b = q;
    }
    w->x0 = (a->x + 15) >> 4;
    w->x1 = (b->x + 15) >> 4;
    if (w->x0 < 0)
        w->x0 = 0;
    if (w->x1 > W)
        w->x1 = W;
    if (w->x0 >= w->x1)
        return 0;
    s32 len = b->x - a->x, off = w->x0 * 16 - a->x, d;
    if (len < 16)
        len = 16; /* 1 / z is even along the picture, and so are u / z and light / z */
/* from far outside the step's rounding would add up */
#define ALONG(at, by, from, to)                                                                                        \
    d = OVER((to) - (from), 4, len);                                                                                   \
    w->by = d;                                                                                                         \
    w->at = (from) + (off < 512 ? (s32)((s64)d * off >> 4) : PART((s64)((to) - (from)) * off, len))
    s32 ia = OVER(1, 28, a->z), ib = OVER(1, 28, b->z);
    ALONG(iz, di, ia, ib);
    s32 pa = OVER(a->u, 21, a->z), pb = OVER(b->u, 21, b->z);
    ALONG(pz, dp, pa, pb);
    s32 ka = OVER(a->l, 22, a->z), kb = OVER(b->l, 22, b->z);
    ALONG(kz, dk, ka, kb);
    ALONG(yt, dyt, a->y0 * 4096, b->y0 * 4096);
    ALONG(yb, dyb, a->y1 * 4096, b->y1 * 4096);
    w->dv = OVER(v1 - v0, 24, FY * tall) << 8;
    w->v0 = v0 << 16;
    w->haze = (256 << 12) / (fogfar - fognear);
    return 1;
}
/* one column: in terms of its distance z = (1 << 28) / iz */
static inline s32 wallHaze(const Wall *w, s32 z) {
    return z <= fognear ? 0 : z >= fogfar ? 256 : (z - fognear) * w->haze >> 12;
}
static inline s32 wallLevel(const Wall *w, s32 kz, s32 z) {
    const s32 l = (s32)((u32)(kz * z) >> 22) * (256 - wallHaze(w, z)) >> 12;
    return l > 31 ? 31 : l;
}
/* the wall between corners a, b (above) and c, d (below them) of a face, for what sees it like that */
static inline s32 isWall(const Vec *a, const Vec *b, const Vec *c, const Vec *d, const u8 (*uv)[2]) {
    return a->x == d->x && a->z == d->z && b->x == c->x && b->z == c->z && a->y == b->y && c->y == d->y &&
           a->y - d->y >= 16 && uv[0][0] == uv[3][0] && uv[1][0] == uv[2][0] && uv[0][1] == uv[1][1] &&
           uv[2][1] == uv[3][1] && uv[3][1] > uv[0][1];
}
/* what is behind the camera goes */
static void cutWall(Post *p) {
    if (p[0].z >= NEAR && p[1].z >= NEAR)
        return;
    Post *a = p[0].z < NEAR ? &p[0] : &p[1];
    const Post *b = a == p ? &p[1] : &p[0]; /* a: behind */
    s32 t = ((NEAR - a->z) << 12) / (b->z - a->z);
    a->x += MUL(b->x - a->x, t, 12);
    a->u += MUL(b->u - a->u, t, 12);
    a->l += MUL(b->l - a->l, t, 12);
    a->z = NEAR;
}
/* A floor or a ceiling seen like that, with a texture that repeats: every row of the picture has one distance, one row
   of the texture and one step along it. t: rows from the middle of the picture, where the distance is FY * |y| / t */
typedef struct {
    s32 y0, y1, down, fp, xl, xr, cu, uc, cv, z0, v0, light, haze;
} Floor;
static s32 setFloor(Floor *w, s32 y, s32 x0, s32 x1, s32 z0, s32 z1, const u8 *uv,
                    s32 light) { /* uv: u0, u1, v0, v1 in 16 bits. 0: not to be seen */
    const s32 p = y < 0 ? -y : y, u0 = uv[0] << 8 | uv[1], u1 = uv[2] << 8 | uv[3], v0 = uv[4] << 8 | uv[5],
              v1 = uv[6] << 8 | uv[7];
    if (p < 96 || z1 <= NEAR || z1 <= z0 || x1 <= x0)
        return 0;
    const s32 fp = FY * p, far_ = OVER(fp, 16, z1), near_ = OVER(fp, 16, z0 < NEAR ? NEAR : z0);
    w->down = y < 0;
    if (w->down) {
        w->y0 = H / 2 + ((far_ + 0xFFFF) >> 16);
        w->y1 = H / 2 + ((near_ + 0xFFFF) >> 16);
    } else {
        w->y0 = H / 2 - (near_ >> 16);
        w->y1 = H / 2 - (far_ >> 16);
    }
    if (w->y0 < 0)
        w->y0 = 0;
    if (w->y1 > H)
        w->y1 = H;
    if (w->y0 >= w->y1)
        return 0;
    w->fp = fp << 8;
    w->xl = OVER(x0, 16, p);
    w->xr = OVER(x1, 16, p);
    w->cu = OVER(u1 - u0, 24, (x1 - x0) * FX);
    w->uc = (u0 << 16) + FAR(-(s64)x0 * (u1 - u0), x1 - x0);
    w->cv = OVER(v1 - v0, 24, z1 - z0);
    w->z0 = z0 << 8;
    w->v0 = v0 << 16;
    w->light = light;
    w->haze = (256 << 12) / (fogfar - fognear);
    return 1;
}
#define FLOORROW(w, t, zq) /* what is drawn of this row, xa to xb - 1, and with what */                                \
    s32 xa = W / 2 + (((w).xl * (t) + 0xFFFF) >> 16), xb = W / 2 + (((w).xr * (t) + 0xFFFF) >> 16);                    \
    if (xa < 0)                                                                                                        \
        xa = 0;                                                                                                        \
    if (xb > W)                                                                                                        \
        xb = W;                                                                                                        \
    const s32 du = mul16(zq, (w).cu), v = ((w).v0 + mul16((zq) - (w).z0, (w).cv)) >> 16, z = (zq) >> 8,                \
              level = (w).light * (256 - (z <= fognear  ? 0                                                            \
                                          : z >= fogfar ? 256                                                          \
                                                        : (z - fognear) * (w).haze >> 12)) >>                          \
                      11;                                                                                              \
    const u32 u = (u32)(w).uc + (u32)((xb - 1 - W / 2) * du) /* at xb - 1: rows are drawn from the right */
