/* Polygons: turn, clip, sort by depth in buckets, draw from the back. 15-bit colour (red in the low bits, as on the
 * 32X). */
#include "r3d.h"
#include <string.h>
#include "titlefont.h"

#ifndef M32X
u16 fb[H][W];
Vec vtx[MAXV];
Face face[MAXF];
u16 tex[MAXTEX][64 * 64];
Sheet sheet[MAXSHEET];
u16 sheettex[SHEETTEXELS];
u8 cloudlight[CLOUDMAX];
u16 tilepal[PALETTES][128];
s16 sine[4096 + 1024];
#endif
s32 nvtx, nface;
s32 nflat, firstface;
s32 nsheet;
s32 rows0, rows1 = H, cols0, cols1 = W;
s32 pairs;
s32 cloudwide, cloudrows, cloudatx, cloudatz;
Cost cost;
u8 sky[3];
s32 fognear, fogfar, sunOn, dropnear, splitnear, sunAt;
Vec sun;
Vec litlamp[MAXLIT];
s32 nlit;

s32 lens = 160; /* the picture is 90 degrees across: x * 160 / z, square points. Measured on the tape */
#define FX lens
#define FY FLATTEN(lens)
#define NEAR (ONE / 2)
#define BUCKETS 2048
s32 tinted;
typedef struct {
    s32 x, y, z, a[4];
} Point; /* a: red, green, blue, or u, v, light, fog; 8.8 */
#ifndef M32X
static Vec cam3[MAXV];
static s16 bucket[BUCKETS], nextf[MAXF];
#endif
#ifdef OWNERS
s32 owners[H][W], owner, faceline[MAXF], layerson;
s32 layers[H][W][LAYERS];
u8 nlayers[H][W];
static void own(s32 y, s32 x, s32 n) {
    for (; n > 0; n--, x++) {
        owners[y][x] = owner;
        if (layerson) {
            u8 *k = &nlayers[y][x];
            s32 *l = layers[y][x];
            if (*k && l[*k - 1] == owner)
                continue;
            if (*k == LAYERS)
                memmove(l, l + 1, (LAYERS - 1) * sizeof *l), --*k;
            l[(*k)++] = owner;
        }
    }
}
#define SPAN(y, x, n) own(y, x, n)
#endif
#ifndef SPAN
#define SPAN(y, x, n) /* the converter for the 32X notes here who drew a point */
#endif

void clearTo(u16 c) {
    u16 *p = &fb[BAND0][0];
    for (s32 i = 0; i < W * (BAND1 - BAND0); i++)
        p[i] = c;
}

static s32 fogAt(s32 z) { /* 0 clear .. 256 only sky */
    if (z <= fognear)
        return 0;
    if (z >= fogfar)
        return 256;
    return ((z - fognear) << 8) / (fogfar - fognear);
}

typedef struct {
    s32 x, a[4];
} Edge;
#ifndef EDGES
#define EDGES static
#endif
EDGES Edge eL[H], eR[H];
static u8 seen[H]; /* the 32X's processors share them: each only touches rows of its own band */

static void putEdge(s32 y, const Edge *e) {
    if (!seen[y]) {
        eL[y] = eR[y] = *e;
        seen[y] = 1;
        return;
    }
    if (e->x < eL[y].x)
        eL[y] = *e;
    if (e->x > eR[y].x)
        eR[y] = *e;
}

u16 tintpal[8 * 2048];       /* TINTS */
void tintPal(const u16 *c) { /* eight times sixteen colours, dark to light */
    for (s32 t = 0; t < 8; t++)
        for (s32 h = 0; h < 8; h++)
            for (s32 l = 0; l < 16; l++)
                for (s32 i = 0; i < 16; i++) {
                    s32 q = c[t * 16 + i], a = l * (7 - h), b = 15 * h;
                    tintpal[t * 2048 + h * 256 + l * 16 + i] = RGB(((q & 31) * a + (sky[0] >> 3) * b + 52) / 105,
                                                                   ((q >> 5 & 31) * a + (sky[1] >> 3) * b + 52) / 105,
                                                                   ((q >> 10 & 31) * a + (sky[2] >> 3) * b + 52) / 105);
                }
}
void lightPal(const u16 *c, s32 n, s32 hazy) {
    if (hazy) {
        for (s32 h = 0; h < 8; h++)
            for (s32 l = 0; l < 16 - 2 * h; l++)
                for (s32 i = 0; i < n; i++) {
                    s32 q = c[i], b = h ? 4 * h + 2 : 0, a = l == 15 ? 32 : 2 * l + 1;
                    if (a + b > 32)
                        a = 32 - b;
                    if (h == 7 && !l)
                        a = 0,
                        b = 31; /* nothing but haze: as with 16 bits, for the ROM draws such faces in one colour */
                    tilepal[h * (17 - h) + l][i] = RGB(((q & 31) * a + (sky[0] >> 3) * b + 16) >> 5,
                                                       ((q >> 5 & 31) * a + (sky[1] >> 3) * b + 16) >> 5,
                                                       ((q >> 10 & 31) * a + (sky[2] >> 3) * b + 16) >> 5);
                }
        return;
    }
    for (s32 l = 0; l < 32; l++)
        for (s32 i = 0; i < n; i++) {
            s32 q = c[i], a = l + (l >> 4), b = l ? 32 - a : 31;
            tilepal[l][i] =
                RGB(((q & 31) * a + (sky[0] >> 3) * b + 16) >> 5, ((q >> 5 & 31) * a + (sky[1] >> 3) * b + 16) >> 5,
                    ((q >> 10 & 31) * a + (sky[2] >> 3) * b + 16) >> 5);
        }
}
static void fillPoly(Point *p, s32 n, s32 na, const Sheet *sh) {
    const u16 *t = sh ? sh->at : 0;
    s32 low = sh ? sh->wide & LOW : 0, wide = sh ? sh->wide & 15 : 0, um = (1 << wide) - 1, vm = sh ? sh->rows : 0;
    s32 top = 0x7FFFFFFF, bot = -0x7FFFFFFF, i, k, y;
    for (i = 0; i < n; i++) {
        if (p[i].y < top)
            top = p[i].y;
        if (p[i].y > bot)
            bot = p[i].y;
    }
    s32 y0 = (top + 15) >> 4, y1 = ((bot + 15) >> 4) - 1;
    if (y0 < BAND0)
        y0 = BAND0;
    if (y1 >= BAND1)
        y1 = BAND1 - 1;
    if (y0 > y1)
        return;
    for (y = y0; y <= y1; y++)
        seen[y] = 0;
    for (i = 0; i < n; i++) {
        Point *a = &p[i], *b = &p[(i + 1) % n];
        if (a->y > b->y) {
            Point *q = a;
            a = b;
            b = q;
        }
        s32 ya = (a->y + 15) >> 4, yb = ((b->y + 15) >> 4) - 1, dy = b->y - a->y;
        if (ya < y0)
            ya = y0;
        if (yb > y1)
            yb = y1;
        if (ya > yb)
            continue;
        s32 inv = (1 << 20) / dy, off = ya * 16 - a->y; /* 16.16 for a whole line */
        s64 sx = (s64)(b->x - a->x) * inv;
        s32 sa[4];
        Edge e;
        cost.divs++;
        s64 x = (s64)a->x * 65536 + sx * off / 16;
        for (k = 0; k < na; k++) {
            s64 s = (s64)(b->a[k] - a->a[k]) * inv >> 4; /* 8.8 with 12 more bits */
            sa[k] = s > 0xFFFFFFF ? 0xFFFFFFF : s < -0xFFFFFFF ? -0xFFFFFFF : (s32)s;
            e.a[k] = a->a[k] * 4096 + (s32)((s64)sa[k] * off / 16);
        }
        for (y = ya; y <= yb; y++) {
            s64 xx = x >> 4; /* 16.16 of points, from 12.4 */
            e.x = xx > 0x3FFFFFF ? 0x3FFFFFF : xx < -0x3FFFFFF ? -0x3FFFFFF : (s32)xx;
            putEdge(y, &e);
            x += sx;
            for (k = 0; k < na; k++)
                e.a[k] = (s32)((u32)e.a[k] + (u32)sa[k]);
        }
    }
    cost.polys++;
    for (y = y0; y <= y1; y++) {
        if (!seen[y])
            continue;
        s32 xa = (eL[y].x + 0xFFFF) >> 16, xb = ((eR[y].x + 0xFFFF) >> 16) - 1, w = eR[y].x - eL[y].x;
        if (xa < 0)
            xa = 0;
        if (xb >= W)
            xb = W - 1;
        if (xa > xb)
            continue;
        s32 s[4], v[4], len = (w + 0xFFFF) >> 16;
        s32 skip = xa - (eL[y].x >> 16);
        cost.divs++;
        for (k = 0; k < na; k++) {
            s[k] = (eR[y].a[k] - eL[y].a[k]) / len;
            v[k] = eL[y].a[k] + s[k] * skip;
        }
        u16 *to = &fb[y][xa];
        s32 c = xb - xa + 1;
        cost.pixels += c;
        SPAN(y, xa, c);
        /* values are 8.8 with 12 more bits */
        if (!t) {
            if (!(s[0] | s[1] | s[2])) {
                u16 q = RGB(v[0] >> 23 & 31, v[1] >> 23 & 31, v[2] >> 23 & 31);
                while (c--)
                    *to++ = q;
            } else
                while (c--) {
                    *to++ = RGB(v[0] >> 23 & 31, v[1] >> 23 & 31, v[2] >> 23 & 31);
                    v[0] += s[0];
                    v[1] += s[1];
                    v[2] += s[2];
                }
        } else {
            s32 fr = sky[0] >> 3, fg = sky[1] >> 3, fb_ = sky[2] >> 3;
            cost.texels += c;
            if (low) {
                /* the row's number and the column's side by side, both wrap by a mask. m32x/loops/fill.s does the same
                 * sums */
                s32 l = ((eL[y].a[2] >> 1) + (eR[y].a[2] >> 1)) >> 23;
                if (l < 0)
                    l = 0;
                const u8 *q = (const u8 *)tilepal[l] + 128;
                u32 uu = (u32)v[0] >> 4, su = (u32)s[0] >> 4, vv = (u32)v[1] << (wide - 4),
                    sv = (u32)s[1] << (wide - 4), uk = (u32)um << 16, vk = (u32)vm << (16 + wide);
                if (sh->wide & (LOWER | UPPER)) {
                    u32 m = MIST(v[3], v[2]), sm = MISTSTEP(s[3], s[2]);
                    const u16 *q4 = tilepal[MISTPAL(m)] + sh->set * 16;
                    s32 up = sh->wide & UPPER ? 4 : 0;
                    m -= sm * (-c & 7);
                    sm *= 8;
                    while (c--) {
                        *to++ = q4[((const u8 *)t)[((vv & vk) | (uu & uk)) >> 16] >> up & 15];
                        uu += su;
                        vv += sv;
                        if (!(c & 7) && c) {
                            m += sm;
                            q4 = tilepal[MISTPAL(m)] + sh->set * 16;
                        }
                    }
                    continue;
                }
                if (sh->wide & FOGGY) {
                    u32 m = MIST(v[3], v[2]), sm = MISTSTEP(s[3], s[2]);
                    q = (const u8 *)tilepal[MISTPAL(m)] + 128;
                    m -= sm * (-c & 7);
                    sm *= 8;
                    while (c--) {
                        *to++ = *(const u16 *)(q + ((const signed char *)t)[((vv & vk) | (uu & uk)) >> 16]);
                        uu += su;
                        vv += sv;
                        if (!(c & 7) && c) {
                            m += sm;
                            q = (const u8 *)tilepal[MISTPAL(m)] + 128;
                        }
                    }
                    continue;
                }
                while (c--) {
                    *to++ = *(const u16 *)(q + ((const signed char *)t)[((vv & vk) | (uu & uk)) >> 16]);
                    uu += su;
                    vv += sv;
                }
                continue;
            }
            while (c--) {
                u16 q = t[(v[1] >> 20 & vm) << wide | (v[0] >> 20 & um)];
                s32 l = v[2] >> 23 & 31, f = v[3] >> 23 & 31;
                l += l >> 4; /* full light, 31, leaves the colour as it is */
                *to++ = RGB(((q & 31) * l + fr * f + 16) >> 5, ((q >> 5 & 31) * l + fg * f + 16) >> 5,
                            ((q >> 10 & 31) * l + fb_ * f + 16) >> 5);
                v[0] += s[0];
                v[1] += s[1];
                v[2] += s[2];
                v[3] += s[3];
            }
        }
    }
}

static s32 clipZ(const Point *in, s32 n, Point *out, s32 z, s32 beyond,
                 s32 na) { /* keeps what lies beyond z, or before it */
    s32 i, k, m = 0;
    for (i = 0; i < n; i++) {
        const Point *a = &in[i], *b = &in[(i + 1) % n];
        s32 ka = beyond ? a->z >= z : a->z <= z, kb = beyond ? b->z >= z : b->z <= z;
        if (ka)
            out[m++] = *a;
        if (ka != kb && a->z != z && b->z != z) {
            s32 t = (s32)((s64)(z - a->z) * 4096 / (b->z - a->z));
            out[m].x = a->x + MUL(b->x - a->x, t, 12);
            out[m].y = a->y + MUL(b->y - a->y, t, 12);
            out[m].z = z;
            for (k = 0; k < na; k++)
                out[m].a[k] = a->a[k] + MUL(b->a[k] - a->a[k], t, 12);
            m++;
            cost.divs++;
        }
    }
    return m;
}

#include "tint.h"
static void drawPart(const Face *f, Point *out, s32 n, s32 na) {
#ifndef M32X
    if (tinted && f->kind == TEXTURED && f->tex >= MAXTEX &&
        sheet[f->tex - MAXTEX].wide & FOGGY) { /* a[3] is the colouring */
        Corn c[10];
        s32 lo = out[0].z, hi = lo, all = 15;
        for (s32 i = 1; i < n; i++) {
            if (out[i].z < lo)
                lo = out[i].z;
            if (out[i].z > hi)
                hi = out[i].z;
        }
        for (s32 i = 0; i < n; i++) {
            Point *o = &out[i];
            s32 q = (FX << 16) / o->z, x = W / 2 * 16 + MUL(o->x, q, 12), y = VH / 2 * 16 - MUL(o->y, FLATTEN(q), 12);
            c[i] =
                (Corn){x, y, o->a[0], o->a[1], (lo << 14) / o->z, fogAt(o->z) * 224, o->a[2] * 241 >> 8, o->a[3] >> 1};
            all &= (x < 0) | (x > W * 16) << 1 | (y < 0) << 2 | (y > VH * 16) << 3;
            cost.divs++;
        }
        if (all)
            return;
        {
            s32 x0 = W * 16, x1 = 0, y0 = VH * 16, y1 = 0;
            for (s32 i = 0; i < n; i++) {
                TINTSPAN(x0, x1, c[i].x, W * 16) TINTSPAN(y0, y1, c[i].y, VH * 16)
            }
            if (!tintdeep(x0, x1, y0, y1, lo, hi))
                for (s32 i = 0; i < n; i++)
                    c[i].near = 0;
        }
        if (fogAt(lo) == 256) {
            for (s32 i = 0; i < n; i++) {
                out[i].x = c[i].x;
                out[i].y = c[i].y;
                for (s32 k = 0; k < 3; k++)
                    out[i].a[k] = sky[k] >> 3 << 11;
            }
            fillPoly(out, n, 3, 0);
            return;
        } /* nothing but haze */
        cost.polys++;
        tintPoly(c, n, &sheet[f->tex - MAXTEX], 0, tintpal, 0);
        return;
    }
#endif
    s32 i, k, l = 1, r = 1, u = 1, d = 1;
    for (i = 0; i < n; i++) {
        s32 q = (FX << 16) / out[i].z, qy = (FY << 16) / out[i].z, fog = fogAt(out[i].z);
        if (f->kind == TEXTURED) {
            out[i].a[2] = out[i].a[2] * (256 - fog) >> 8;
            out[i].a[3] = fog * 255;
        } else
            for (k = 0; k < 3; k++)
                out[i].a[k] = (out[i].a[k] * (256 - fog) >> 8) + sky[k] * fog;
        out[i].x = W / 2 * 16 + MUL(out[i].x, q, 12);
        out[i].y = VH / 2 * 16 - MUL(out[i].y, qy, 12);
        cost.divs++;
        l &= out[i].x < 0;
        r &= out[i].x > W * 16;
        u &= out[i].y < 0;
        d &= out[i].y > VH * 16;
    }
    if (l | r | u | d)
        return;
    Sheet own = {tex[f->tex < MAXTEX ? f->tex : 0], 6, 63};
    fillPoly(out, n, na, f->kind != TEXTURED ? 0 : f->tex < MAXTEX ? &own : &sheet[f->tex - MAXTEX]);
}

static void drawPiece(const Face *f, const Point *in, s32 count, s32 na) {
    Point out[10];
    s32 k, n;
    n = clipZ(in, count, out, NEAR, 1, na);
    /* the haze is reckoned at the corners, so a face is cut where the haze begins and where it is full */
    static const s32 none = 0x7FFFFFFF;
    s32 from = 0, to[3] = {fognear, fogfar, none};
    for (k = 0; k < 3; k++) {
        Point near_[10], part[10];
        s32 m = clipZ(out, n, near_, from, 1, na);
        m = clipZ(near_, m, part, to[k], 0, na);
        from = to[k];
        if (m >= 3)
            drawPart(f, part, m, na);
    }
}

s32 cloudAt(s32 x, s32 z) {
    x -= cloudatx;
    z -= cloudatz;
    if (x < 0)
        x = 0;
    if (z < 0)
        z = 0;
    if (x > (cloudwide - 1) * 2048 - 1)
        x = (cloudwide - 1) * 2048 - 1;
    if (z > (cloudrows - 1) * 2048 - 1)
        z = (cloudrows - 1) * 2048 - 1;
    const u8 *q = &cloudlight[(z >> 11) * cloudwide + (x >> 11)];
    s32 u = x >> 3 & 255, v = z >> 3 & 255, a = q[0] * (256 - u) + q[1] * u;
    q += cloudwide;
    return (a * (256 - v) + (q[0] * (256 - u) + q[1] * u) * v) >> 16;
}
#include "wall.h"
#ifndef M32X
static s32 drawWall(const Face *f) { /* 1: done, 0: not such a wall */
    const Sheet *sh = &sheet[f->tex - MAXTEX];
    if (f->tex < MAXTEX || !(sh->wide & LOW) || sh->wide & FOGGY || f->n != 4)
        return 0;
    const Vec *a = &cam3[f->v[0]], *b = &cam3[f->v[1]], *d = &cam3[f->v[3]];
    if (!isWall(a, b, &cam3[f->v[2]], d, f->uv))
        return 0;
    if (a->z < NEAR && b->z < NEAR)
        return 1;
    Post p[2] = {{a->x, 0, 0, a->z, f->uv[0][0] << 8, f->c[0][0] + f->c[3][0]},
                 {b->x, 0, 0, b->z, f->uv[1][0] << 8, f->c[1][0] + f->c[2][0]}};
    cutWall(p);
    for (s32 i = 0; i < 2; i++) {
        s32 q = (FX << 16) / p[i].z;
        p[i].x = W / 2 * 16 + MUL(p[i].x, q, 12);
        p[i].y0 = H / 2 * 16 - MUL(a->y, q, 12);
        p[i].y1 = H / 2 * 16 - MUL(d->y, q, 12);
    }
    Wall w;
    if (!setWall(&w, &p[0], &p[1], f->uv[0][1], f->uv[3][1], a->y - d->y))
        return 1;
    s32 wide = sh->wide & 15, um = (1 << wide) - 1, vm = sh->rows;
    const signed char *t = (const signed char *)sh->at;
    cost.polys++;
    for (s32 x = w.x0; x < w.x1; x++, w.iz += w.di, w.pz += w.dp, w.kz += w.dk, w.yt += w.dyt, w.yb += w.dyb) {
        s32 z = (1 << 28) / w.iz, step = mul16(w.dv, z), y0 = (w.yt + 0xFFFF) >> 16, y1 = (w.yb + 0xFFFF) >> 16;
        cost.divs++;
        if (y0 < BAND0)
            y0 = BAND0;
        if (y1 > BAND1)
            y1 = BAND1;
        if (y0 >= y1)
            continue;
        s32 v = w.v0 + mul16((y0 << 16) - w.yt, step);
        const signed char *k = t + (mul29(w.pz, z) & um);
        const u16 *q = tilepal[wallLevel(&w, w.kz, z)] + 64;
        cost.pixels += y1 - y0;
#ifdef OWNERS
        for (s32 y = y0; y < y1; y++)
            own(y, x, 1);
#endif
        for (s32 y = y0; y < y1; y++, v += step)
            fb[y][x] = q[k[(v >> 16 & vm) << wide] / 2];
    }
    return 1;
}
#endif
#ifndef M32X
static s32 eye[3][3];
static s32 straight(void) {
    return eye[0][0] == 16384 && eye[1][1] == 16384 && eye[2][2] == 16384;
}
static void drawFloor(const Face *f) {
    const Sheet *sh = &sheet[f->tex - MAXTEX];
    const Vec *a = &cam3[f->v[0]], *c = &cam3[f->v[2]];
    Floor w;
    if (!setFloor(&w, a->y, a->x, c->x, a->z, c->z, f->uv[0], f->c[0][0]))
        return;
    s32 wide = sh->wide & 15;
    const signed char *at = (const signed char *)sh->at;
    cost.polys++;
    for (s32 y = w.y0 < BAND0 ? BAND0 : w.y0; y < w.y1 && y < BAND1; y++) {
        const s32 t = w.down ? y - H / 2 : H / 2 - y, zq = w.fp / t;
        FLOORROW(w, t, zq);
        cost.divs++;
        if (xa >= xb)
            continue;
        const signed char *k = at + ((v & sh->rows) << wide);
        const u16 *q = tilepal[level] + 64;
        cost.pixels += xb - xa;
        SPAN(y, xa, xb - xa);
        u32 n = u;
        for (s32 x = xb - 1; x >= xa; x--, n -= du)
            fb[y][x] = q[k[n >> 16 & ((1 << wide) - 1)] / 2];
    }
}
/* only for the viewer's free camera, which turns: long faces in pieces short enough for polygons */
static void drawPieces(const Face *f) {
    const Vec *p[4];
    s32 i, k, u[4], v[4], l[4], nu, nv, m, n;
    for (i = 0; i < 4; i++)
        p[i] = &cam3[f->v[i]];
    if (f->kind == LEVEL) {
        const u8 *q = f->uv[0];
        u[0] = u[3] = q[0] << 8 | q[1];
        u[1] = u[2] = q[2] << 8 | q[3];
        v[0] = v[1] = q[4] << 8 | q[5];
        v[2] = v[3] = q[6] << 8 | q[7];
        for (i = 0; i < 4; i++)
            l[i] = f->c[0][0];
    } else
        for (i = 0; i < 4; i++)
            u[i] = f->uv[i][0], v[i] = f->uv[i][1], l[i] = f->c[i][0];
    const Vec *a = &vtx[f->v[0]], *b = &vtx[f->v[1]], *d = &vtx[f->v[3]];
    nu = 1 + ((b->x > a->x ? b->x - a->x : a->x - b->x) + (b->z > a->z ? b->z - a->z : a->z - b->z)) / (3 * ONE);
    nv = f->kind == LEVEL ? 1 + (d->z - a->z) / (2 * ONE) : 1;
    for (n = 0; n < nv; n++)
        for (m = 0; m < nu; m++) {
            Point in[4];
            s32 bu = 0, bv = 0;
            static const u8 mu[4] = {0, 1, 1, 0}, mv[4] = {0, 0, 1, 1};
            for (k = 0; k < 4; k++) {
                double s = (double)(m + mu[k]) / nu, t = (double)(n + mv[k]) / nv,
                       g[4] = {(1 - s) * (1 - t), s * (1 - t), s * t, (1 - s) * t}, o[6] = {0};
                for (i = 0; i < 4; i++) {
                    o[0] += g[i] * p[i]->x;
                    o[1] += g[i] * p[i]->y;
                    o[2] += g[i] * p[i]->z;
                    o[3] += g[i] * u[i] * 256;
                    o[4] += g[i] * v[i] * 256;
                    o[5] += g[i] * l[i] * 256;
                }
                in[k].x = o[0];
                in[k].y = o[1];
                in[k].z = o[2];
                if (!k)
                    bu = (s32)o[3] >> 16 << 16, bv = (s32)o[4] >> 16 << 16;
                in[k].a[0] = (s32)o[3] - bu;
                in[k].a[1] = (s32)o[4] - bv;
                in[k].a[2] = o[5];
                in[k].a[3] = 0;
            }
            Face g = *f;
            g.kind = TEXTURED;
            drawPiece(&g, in, 4, 4);
        }
}
#endif
static void drawFace(const Face *f) {
    Point in[8];
    s32 i, k, na = f->kind == TEXTURED ? 4 : 3;
#ifdef OWNERS
    owner = f - face;
#endif
    if (f->kind == GLOW) {
        const Vec *c = &cam3[f->v[0]];
        if (c->z < NEAR)
            return;
        s32 r = f->uv[0][0] * 64 * FX / c->z, fog = 256 - fogAt(c->z) / 2;
        addGlow(W / 2 + MUL(c->x, FX, 0) / c->z, VH / 2 - MUL(c->y, FY, 0) / c->z, r > 60 ? 60 : r,
                f->c[0][0] * fog >> 8, f->c[0][1] * fog >> 8, f->c[0][2] * fog >> 8, 0);
        return;
    }
#ifndef M32X
    if (f->kind == TEXTURED && drawWall(f))
        return;
    if (f->kind == LEVEL && straight()) {
        drawFloor(f);
        return;
    }
    if (f->kind == LEVEL || (f->kind == TEXTURED && face[0].kind == LEVEL && f->n == 4 && !straight())) {
        drawPieces(f);
        return;
    }
#endif
    for (i = 0; i < f->n; i++) {
        const Vec *c = &cam3[f->v[i]];
        in[i].x = c->x;
        in[i].y = c->y;
        in[i].z = c->z;
        if (f->kind == TEXTURED) {
            in[i].a[0] = f->uv[i][0] << 8;
            in[i].a[1] = f->uv[i][1] << 8;
            in[i].a[2] = f->c[i][0] << 8;
            in[i].a[3] = tinted ? f->c[i][1] << 8 : 0;
        }
#ifndef M32X /* there these faces have their own way: fast.h */
        else if (f->kind == LAND) {
            const Vec *w = &vtx[f->v[i]];
            s32 l = f->uv[i][0] * cloudAt(w->x, w->z) >> 8;
            for (k = 0; k < 3; k++)
                in[i].a[k] = f->c[0][k] * l;
        }
#endif
        else
            for (k = 0; k < 3; k++)
                in[i].a[k] = f->c[i][k] << 8;
    }
    if (dropnear)
        for (i = 0; i < f->n; i++)
            if (in[i].z < NEAR)
                return;
    if (splitnear && na == 4 && f->n == 4) { /* the nearer a pane, the more pieces it is drawn in: 2, 4 or 8 each way.
                                                The pane is bent along the line from corner 0 to corner 2 */
        s32 lo = 0x7FFFFFFF, u, v, j, cut = 0;
        for (i = 0; i < 4; i++)
            if (in[i].z < lo)
                lo = in[i].z;
        while (cut < 3 && lo < splitnear >> cut)
            cut++;
        if (cut) {
            static Point g[9][9];
            s32 m = 1 << cut;
            for (v = 0; v <= m; v++)
                for (u = 0; u <= m; u++) { /* no multiplication by more than 8, no division */
                    Point *o = &g[v][u];
                    const Point *w = &in[v >= u ? 3 : 1];
                    s32 *to = &o->x;
                    const s32 *a = &in[0].x, *b = &w->x, *c = &in[2].x;
                    s32 hi_ = v >= u ? v : u, lo_ = v >= u ? u : v;
                    for (k = 0; k < 7; k++)
                        to[k] = (a[k] * (m - hi_) + b[k] * (hi_ - lo_) + c[k] * lo_) >> cut;
                }
            for (v = 0; v < m; v++)
                for (u = 0; u < m; u++) {
                    Point q[4] = {g[v][u], g[v][u + 1], g[v + 1][u + 1], g[v + 1][u]};
                    for (j = 0, k = 1; j < 4; j++)
                        k &= q[j].z < NEAR;
                    if (!k)
                        drawPiece(f, q, 4, na);
                }
            return;
        }
    }
    drawPiece(f, in, f->n, na);
}
void addGlow(s32 x, s32 y, s32 rad, s32 r, s32 g, s32 b, s32 ring) {
    if (rad < 2)
        rad = 2;
    s32 r2 = rad * rad, inv = (256 << 8) / r2;
    for (s32 j = -rad; j <= rad; j++) {
        if (y + j < BAND0 || y + j >= BAND1)
            continue;
        for (s32 i = -rad; i <= rad; i++) {
            if (x + i < 0 || x + i >= W)
                continue;
            s32 d = (i * i + j * j) * inv >> 8, l;
            if (d >= 256)
                continue;
            if (ring)
                l = d > 190 ? 110 : 45;
            else {
                l = 256 - d;
                l = l * l >> 8;
                l = l * l >> 8;
                if (d < 22)
                    l = 400;
            }
            u16 *p = &fb[y + j][x + i];
            s32 cr = (*p & 31) + (r * l >> 11), cg = (*p >> 5 & 31) + (g * l >> 11),
                cb = (*p >> 10 & 31) + (b * l >> 11);
            *p = RGB(cr > 31 ? 31 : cr, cg > 31 ? 31 : cg, cb > 31 ? 31 : cb);
        }
    }
}

/* light added in a disc: even, with a rim two points wide, or soft, fading to the outside. Colours 0..255. Only where
 * it adds anything: a faint disc is often just its rim */
/* the three parts apart, with room for a carry above each */
#define SPREAD(q) (((q) | (q) << 16) & 0x3E07C1F)
static void addRun(u16 *p, s32 n, u32 a) {
    while (n-- > 0) {
        u32 q = *p, o;
        q = SPREAD(q) + a;
        o = q & 0x4008020;
        q = (q | (o - (o >> 5))) & 0x3E07C1F;
        *p++ = q | q >> 16;
    }
}
static u32 amount(const u8 *c, s32 l) {
    s32 k, v[3];
    for (k = 0; k < 3; k++) {
        v[k] = (c[k] * l + 1024) >> 11;
        if (v[k] > 31)
            v[k] = 31;
    }
    return RGB(v[0], v[1], v[2]);
}
static void addFlare(s32 x, s32 y, s32 rad, const u8 *c, const u8 *rim, s32 soft) {
    static u16 fade[8][64];
    static u8 used[8];
    const u16 *f = 0; /* used: how many of a soft disc's 64 steps add anything */
    s32 r2 = rad * rad, in = (rad - 2) * (rad - 2), inv = 65536 / r2, j, k, side, xo = rad, xi = rad;
    u32 a = 0, b = 0;
    if (soft) {
        k = soft - 1;
        f = fade[k];
        if (!used[k])
            for (j = 0; j < 64; j++) {
                s32 l = 256 - j * 4;
                l = l * l >> 8;
                l = l * l >> 8;
                if ((fade[k][j] = amount(c, l)))
                    used[k] = j + 1;
            }
        if (!used[k])
            return;
        if (used[k] < 64) {
            k = (used[k] << 10) / inv + 1;
            if (k < r2)
                r2 = k;
        }
    } else {
        a = amount(c, 256);
        a = SPREAD(a);
        b = amount(rim, 256);
        b = SPREAD(b);
    }
    for (j = 0; j <= rad; j += pairs ? 2 : 1) {
        const s32 down = pairs ? j >> 1 : j;
        while (xo >= 0 && xo * xo + j * j >= r2)
            xo--;
        while (xi >= 0 && xi * xi + j * j >= in)
            xi--;
        if (xo < 0)
            return;
        for (side = 0; side < 2; side++) {
            s32 v = side ? y - down : y + down, x0 = x - xo < 0 ? 0 : x - xo, x1 = x + xo >= W ? W - 1 : x + xo;
            if ((side && !j) || v < BAND0 || v >= BAND1 || x0 > x1)
                continue;
            u16 *p = &fb[v][0];
            if (soft) {
                s32 i = x0 - x, t = (i * i + j * j) * inv, dt = (2 * i + 1) * inv, ddt = 2 * inv, n = x1 - x0 + 1;
                p += x0;
                while (n--) {
                    u32 e = f[t >> 10], q = *p, o;
                    q = SPREAD(q) + SPREAD(e);
                    o = q & 0x4008020;
                    q = (q | (o - (o >> 5))) & 0x3E07C1F;
                    *p++ = q | q >> 16;
                    t += dt;
                    dt += ddt;
                }
            } else {
                s32 l = x - xi, r = x + xi;
                if (xi < 0)
                    l = x1 + 1, r = x1;
                if (l < x0)
                    l = x0;
                if (r > x1)
                    r = x1;
                if (l > x1 + 1)
                    l = x1 + 1;
                if (r < x0 - 1)
                    r = x0 - 1;
                addRun(p + x0, l - x0, b);
                if (a)
                    addRun(p + l, r - l + 1, a);
                addRun(p + (r + 1 > l ? r + 1 : l), x1 - (r + 1 > l ? r + 1 : l) + 1, b);
            }
        }
    }
}

/* a street lamp's light and its reflections, measured on the tape, 185 to 194 s. All sizes are the same at any
   distance; only the haze makes them weaker. x, y: the lamp's place, from the middle of the picture; f: 0..256 */
static const struct {
    s16 at;
    u16 c[3][16];
} lampspot[] = {/* place on the line from the middle of the picture (0) to the lamp (256); red, green, blue added at
                   each distance in points */
                {-232,
                 {{0, 0, 0, 0, 0, 0, 0, 0, 4, 5, 5, 4},
                  {0, 0, 0, 0, 0, 0, 0, 3, 5, 6, 6, 5, 3},
                  {0, 0, 0, 0, 0, 0, 0, 0, 4, 5, 5, 4}}},
                {-97,
                 {{6, 6, 6, 7, 9, 13, 20, 26, 24, 14, 7},
                  {0, 0, 0, 0, 0, 5, 13, 19, 18, 9, 2},
                  {0, 0, 0, 0, 0, 3, 12, 18, 17, 8, 2}}},
                {-56, {{120, 60, 12}, {125, 64, 14}, {120, 62, 12}}},
                {14, {{90, 34, 4}, {96, 38, 5}, {92, 36, 4}}},
                {108, {{4, 4, 4, 4, 4, 4, 3, 2}, {8, 8, 8, 8, 8, 7, 7, 6, 4}, {14, 14, 14, 13, 12, 12, 11, 10, 8, 4}}},
                {328, {{0, 0, 0, 0, 0, 4, 9, 9, 6}, {2, 2, 3, 3, 4, 7, 12, 12, 9, 4}, {0, 0, 0, 0, 0, 4, 8, 8, 5}}},
                {256,
                 {{330, 330, 320, 310, 270, 220, 170, 131, 103, 79, 62, 52, 43, 32, 18, 8},
                  {330, 330, 320, 300, 250, 190, 135, 99, 74, 53, 41, 34, 28, 20, 10, 3},
                  {310, 310, 305, 290, 240, 176, 118, 84, 60, 41, 29, 25, 20, 12, 5, 0}}}};
static void addLamp(s32 x, s32 y, s32 f) {
    static u8 root[256];
    s32 i, j, k, n;
    if (!root[255])
        for (i = j = 0; i < 256; i++) {
            while (j * j + j < i)
                j++;
            root[i] = j;
        }
    for (n = 0; n < (s32)(sizeof lampspot / sizeof *lampspot); n++) {
        s32 cx = W / 2 + (x * lampspot[n].at >> 8), cy = VH / 2 + (y * lampspot[n].at >> 8);
        for (j = -15; j <= 15; j++)
            for (i = -15; i <= 15; i++) {
                s32 d = i * i + j * j, v[3];
                if (d > 239 || cx + i < 0 || cx + i >= W || cy + j < BAND0 || cy + j >= BAND1)
                    continue;
                u16 *p = &fb[cy + j][cx + i];
                d = root[d];
                for (k = 0; k < 3; k++) {
                    v[k] = (*p >> 5 * k & 31) + ((lampspot[n].c[k][d] * f + 1024) >> 11);
                    if (v[k] > 31)
                        v[k] = 31;
                }
                *p = RGB(v[0], v[1], v[2]);
            }
    }
}

static s32 eye[3][3]; /* right, up, forward; 14 bits */
static void aim(const Cam *c) {
    s32 i, a = c->yaw >> 4, p = c->pitch >> 4, r = c->roll >> 4;
    s32 sa = SIN(a), ca = COS(a), sp = SIN(p), cp = COS(p), sr = SIN(r), cr = COS(r);
    s32 R[3] = {ca, 0, -sa}, U[3] = {-sa * sp >> 14, cp, -ca * sp >> 14}, F[3] = {sa * cp >> 14, sp, ca * cp >> 14};
    for (i = 0; i < 3; i++) {
        eye[0][i] = (R[i] * cr + U[i] * sr) >> 14;
        eye[1][i] = (U[i] * cr - R[i] * sr) >> 14;
        eye[2][i] = F[i];
    }
}
#define TURN(v, o)                                                                                                     \
    do {                                                                                                               \
        s32 x = (v).x - c->x, y = (v).y - c->y, z = (v).z - c->z; /* three mac.l each */                               \
        (o).x = (s32)(((s64)x * eye[0][0] + (s64)y * eye[0][1] + (s64)z * eye[0][2]) >> 14);                           \
        (o).y = (s32)(((s64)x * eye[1][0] + (s64)y * eye[1][1] + (s64)z * eye[1][2]) >> 14);                           \
        (o).z = (s32)(((s64)x * eye[2][0] + (s64)y * eye[2][1] + (s64)z * eye[2][2]) >> 14);                           \
    } while (0)
static void turnCorners(const Cam *c, s32 from, s32 to) {
    for (s32 i = from; i < to; i++)
        TURN(vtx[i], cam3[i]);
}
static void sortFaces(void) {
    s32 i;
    memset(bucket, 0xFF, sizeof bucket);
    s32 far_ = fogfar + 8 * ONE;
    for (i = nflat > firstface ? nflat : firstface; i < nface;
         i++) { /* by the middle of the nearest and the farthest corner */
        const Face *f = &face[i];
        s32 lo = 0x7FFFFFFF, hi = -0x7FFFFFFF;
        for (s32 k = 0; k < f->n; k++) {
            s32 z = cam3[f->v[k]].z;
            if (z < lo)
                lo = z;
            if (z > hi)
                hi = z;
        }
        if (hi < NEAR || lo > far_)
            continue;
        s32 key = ((lo + hi) / 2 - f->bias * 64 + 64 * ONE) >>
                  5; /* 64: the largest bias, so that near faces keep their order */
        key = key < 0 ? 0 : key >= BUCKETS ? BUCKETS - 1 : key;
        nextf[i] = bucket[key];
        bucket[key] = i;
    }
}
static void drawGround(void) {
    s32 i, far_ = fogfar + 8 * ONE;
    for (i = 0; i < nflat; i++) {
        const Face *f = &face[i];
        s32 k, in = 0, near_ = 0;
        for (k = 0; k < f->n; k++) {
            in |= cam3[f->v[k]].z >= NEAR;
            near_ |= cam3[f->v[k]].z <= far_;
        }
        if (in && near_)
            drawFace(f);
    }
}
static void drawSorted(void) {
    for (s32 i = BUCKETS - 1; i >= 0; i--)
        for (s32 k = bucket[i]; k >= 0; k = nextf[k])
            drawFace(&face[k]);
}
static void drawLights(const Cam *c) { /* and the black edges */
    s32 i;
    for (i = BAND0; i < BAND1; i++) {
        s32 k;
        if (i < rows0 || i >= rows1)
            for (k = 0; k < W; k++)
                fb[i][k] = 0;
        else {
            for (k = 0; k < cols0; k++)
                fb[i][k] = 0;
            for (k = cols1; k < W; k++)
                fb[i][k] = 0;
        }
    }
    for (i = 0; i < nlit; i++) { /* last of all: they shine through everything */
        Vec s;
        TURN(litlamp[i], s);
        if (s.z < NEAR)
            continue;
        s32 x = MUL(s.x, FX, 0) / s.z, y = -MUL(s.y, FY, 0) / s.z, l = 256 - fogAt(s.z - 3 * ONE / 2);
        if (l > 0 && x > -W / 2 - 4 && x < W / 2 + 4 && y > -VH / 2 - 4 && y < VH / 2 + 4)
            addLamp(x, y, l);
    }
    if (sunOn) { /* the sun and its reflections in the lens */
        Vec s;
        Vec far = {sunAt ? sun.x : c->x + sun.x, sunAt ? sun.y : c->y + sun.y, sunAt ? sun.z : c->z + sun.z};
        TURN(far, s);
        if (s.z > NEAR) {
            s32 x = MUL(s.x, FX, 0) / s.z, y = -MUL(s.y, FY, 0) / s.z;
            /* measured on the tape, 146.6 to 155 s: place on the line from the middle of the picture (0) to the sun
             * (256), radius, colour, colour of the rim, soft */
            static const struct {
                s16 at, rad;
                u8 c[3], rim[3], soft;
            } f[] = {{-246, 27, {2, 2, 2}, {9, 9, 9}, 0}, {-102, 19, {27, 1, 2}, {32, 15, 15}, 0},
                     {-102, 30, {12, 1, 1}, {0}, 1},      {61, 8, {10, 1, 1}, {10, 3, 5}, 0},
                     {113, 40, {0, 0, 22}, {0}, 2},       {325, 16, {2, 2, 2}, {24, 24, 22}, 0},
                     {256, 44, {97, 0, 2}, {0}, 3},       {256, 22, {230, 200, 200}, {0}, 4},
                     {-56, 5, {170, 170, 170}, {0}, 5},   {40, 4, {150, 150, 150}, {0}, 6}};
            if (x > -W / 2 - 8 && x < W / 2 + 8 && y > -VH / 2 - 8 &&
                y < VH / 2 + 8) /* a little beyond the edge still counts */
                for (i = 0; i < (s32)(sizeof f / sizeof *f); i++)
                    addFlare(W / 2 + (x * f[i].at >> 8), VH / 2 + (y * f[i].at >> 8), f[i].rad, f[i].c, f[i].rim,
                             f[i].soft);
        }
    }
}

void render3d(const Cam *c) {
    aim(c);
    clearTo(RGB(sky[0] >> 3, sky[1] >> 3, sky[2] >> 3));
    turnCorners(c, 0, nvtx);
    sortFaces();
    drawGround();
    drawSorted();
    drawLights(c);
}

/* 5 x 7, for the signs in the scenes; bit 4 is the left column */
const u8 font[96][7] = {
    ['!' - 32] = {4, 4, 4, 4, 4, 0, 4},
    ['*' - 32] = {0, 0, 0, 4, 0, 0, 0},
    ['.' - 32] = {0, 0, 0, 0, 0, 12, 12},
    [',' - 32] = {0, 0, 0, 0, 4, 4, 8},
    ['-' - 32] = {0, 0, 0, 31, 0, 0, 0},
    ['%' - 32] = {24, 25, 2, 4, 8, 19, 3},
    ['0' - 32] = {14, 17, 19, 21, 25, 17, 14},
    {4, 12, 4, 4, 4, 4, 14},
    {14, 17, 1, 2, 4, 8, 31},
    {31, 2, 4, 2, 1, 17, 14},
    {2, 6, 10, 18, 31, 2, 2},
    {31, 16, 30, 1, 1, 17, 14},
    {6, 8, 16, 30, 17, 17, 14},
    {31, 1, 2, 4, 8, 8, 8},
    {14, 17, 17, 14, 17, 17, 14},
    {14, 17, 17, 15, 1, 2, 12},
    ['<' - 32] = {3, 6, 12, 24, 12, 6, 3},
    ['A' - 32] = {14, 17, 17, 31, 17, 17, 17},
    {30, 17, 17, 30, 17, 17, 30},
    {14, 17, 16, 16, 16, 17, 14},
    {28, 18, 17, 17, 17, 18, 28},
    {31, 16, 16, 30, 16, 16, 31},
    {31, 16, 16, 30, 16, 16, 16},
    {14, 17, 16, 23, 17, 17, 15},
    {17, 17, 17, 31, 17, 17, 17},
    {14, 4, 4, 4, 4, 4, 14},
    {7, 2, 2, 2, 2, 18, 12},
    {17, 18, 20, 24, 20, 18, 17},
    {16, 16, 16, 16, 16, 16, 31},
    {17, 27, 21, 21, 17, 17, 17},
    {17, 17, 25, 21, 19, 17, 17},
    {14, 17, 17, 17, 17, 17, 14},
    {30, 17, 17, 30, 16, 16, 16},
    {14, 17, 17, 17, 21, 18, 13},
    {30, 17, 17, 30, 20, 18, 17},
    {15, 16, 16, 14, 1, 1, 30},
    {31, 4, 4, 4, 4, 4, 4},
    {17, 17, 17, 17, 17, 17, 14},
    {17, 17, 17, 17, 17, 10, 4},
    {17, 17, 17, 21, 21, 21, 10},
    {17, 17, 10, 4, 10, 17, 17},
    {17, 17, 17, 10, 4, 4, 4},
    {31, 1, 2, 4, 8, 16, 31},
    ['a' - 32] = {0, 0, 14, 1, 15, 17, 15},
    {16, 16, 22, 25, 17, 17, 30},
    {0, 0, 14, 16, 16, 17, 14},
    {1, 1, 13, 19, 17, 17, 15},
    {0, 0, 14, 17, 31, 16, 14},
    {6, 9, 8, 28, 8, 8, 8},
    {0, 15, 17, 17, 15, 1, 14},
    {16, 16, 22, 25, 17, 17, 17},
    {4, 0, 12, 4, 4, 4, 14},
    {2, 0, 6, 2, 2, 18, 12},
    {16, 16, 18, 20, 24, 20, 18},
    {12, 4, 4, 4, 4, 4, 14},
    {0, 0, 26, 21, 21, 17, 17},
    {0, 0, 22, 25, 17, 17, 17},
    {0, 0, 14, 17, 17, 17, 14},
    {0, 0, 30, 17, 30, 16, 16},
    {0, 0, 13, 19, 15, 1, 1},
    {0, 0, 22, 25, 16, 16, 16},
    {0, 0, 14, 16, 14, 1, 30},
    {8, 8, 28, 8, 8, 9, 6},
    {0, 0, 17, 17, 17, 19, 13},
    {0, 0, 17, 17, 17, 10, 4},
    {0, 0, 17, 17, 21, 21, 10},
    {0, 0, 17, 10, 4, 10, 17},
    {0, 0, 17, 17, 15, 1, 14},
    {0, 0, 31, 2, 4, 8, 31},
};
s32 textWidth(const char *s) {
    s32 n = 0;
    while (*s)
        n += titlewide[*s++ - 32];
    return n >> 4;
}
/* y: the line that the letters stand on */
void drawText(s32 x, s32 y, const char *s, s32 count, u16 color) {
    s32 at = x * 16, r = color & 31, g = color >> 5 & 31, b = color >> 10;
    for (; *s && count > 0; at += titlewide[*s++ - 32], count--)
        for (s32 j = 0; j < TALL; j++)
            for (s32 i = 0; i < 18; i++) {
                s32 l = title[*s - 32][j][i >> 1] >> (i & 1 ? 0 : 4) & 15, px = (at >> 4) + i - 1, py = y + j - BASE;
                if (!l || px < 0 || px >= W || py < 0 || py >= H)
                    continue;
                u16 *p = &fb[py][px];
                l += l >> 3;
                *p = RGB(((*p & 31) * (16 - l) + r * l) >> 4, ((*p >> 5 & 31) * (16 - l) + g * l) >> 4,
                         ((*p >> 10 & 31) * (16 - l) + b * l) >> 4);
            }
}
