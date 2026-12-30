/* What fill.s and poly.s don't do themselves */
#include "loops.h"
s32 recip[513];
void recipinit(void) { /* 2^(32 + shift) / length, and a bit more; the shifts 0, 2, 4, 6 as in fill.s. Up to 8 the
                          dividend is doubled, so half of it */
    for (s32 i = 2; i <= 512; i++) {
        u32 k = i <= 8     ? 31
                : i <= 32  ? 34
                : i <= 128 ? 36
                           : 38,
            r = 0, q = 0; /* a long division: no 64-bit one needed */
        for (s32 b = k; b >= 0; b--) {
            r = r << 1 | (b == (s32)k);
            q <<= 1;
            if (r >= (u32)i)
                r -= i, q |= 1;
        }
        recip[i] = q + 1;
    } /* also where it divides evenly: what is a bit too large is right for both signs, see `divide` in poly.s */
}
void polyinit(Fill *f, u32 picture, s32 band0, s32 band1, Other *other) {
    f->recip = recip;
    f->line = 0;
    f->fb = picture;
    f->na = 3;
    f->band0 = band0;
    f->band1 = band1;
    f->sheet = (const Sheet *)other;
}
void fillinit(Fill *f, u16 *line, u32 picture, const u8 *sky, s32 band0, s32 band1, u32 rawtex) {
    f->recip = recip;
    f->line = line;
    f->sky = (u32)(sky[1] >> 3) << 21 | (sky[2] >> 3) << 10 | sky[0] >> 3;
    f->band0 = band0 + 8192;
    f->band1 = band1 + 8192;
    f->fb = picture - 8192 * 640 - 2048;
    f->rawtex = rawtex;
    f->sheet = 0;
}
/* one line as the C version does it, for what the fast way can't: places outside of the sheet, colours below 0, spans
   over 512 points. The edges have been stepped already. row: the line's start less 1024 points */
HOT void slowline(Fill *f, Edge *l, Edge *r, u32 row) {
    s32 na = f->na, xl = (s32)((u32)(l->x - l->sx) >> 4) - 0x4000000, xr = (s32)((u32)(r->x - r->sx) >> 4) - 0x4000000,
        s[4], v[4], k;
    s32 xa = (xl + 0xFFFF) >> 16, xb = ((xr + 0xFFFF) >> 16) - 1, len = (xr - xl + 0xFFFF) >> 16, skip;
    if (xa < 0)
        xa = 0;
    if (xb >= W)
        xb = W - 1;
    if (xa > xb)
        return;
    skip = xa - (xl >> 16);
    for (k = 0; k < na; k++) {
        s32 a = l->a[k] - l->sa[k], b = r->a[k] - r->sa[k];
        s[k] = (b - a) / len;
        v[k] = a + s[k] * skip;
    }
    u16 *to = (u16 *)(row + 2048) + xa;
    s32 c = xb - xa + 1;
    if (!f->line) {
        while (c--) {
            *to++ = RGB(v[0] >> 23 & 31, v[1] >> 23 & 31, v[2] >> 23 & 31);
            v[0] += s[0];
            v[1] += s[1];
            v[2] += s[2];
        }
        return;
    } /* from poly.s, which keeps something else in f->kind */
    if (f->kind >= 5) { /* 8 bits: fill.s, pal_ */
        s32 g = (((l->a[2] - l->sa[2]) >> 1) + ((r->a[2] - r->sa[2]) >> 1)) >> 23;
        if (g < 0)
            g = 0;
        const u8 *q = (const u8 *)f->color + g * 256;
        const signed char *t = (const signed char *)f->half;
        u32 u = (u32)v[0] >> 4, su = (u32)s[0] >> 4, w = (u32)v[1] * f->wide, sw = (u32)s[1] * f->wide;
        if (f->kind == 6) {
            u32 m = MIST(v[3], v[2]), sm = MISTSTEP(s[3], s[2]);
            q = (const u8 *)f->color + MISTPAL(m) * 256;
            m -= sm * (-c & 7);
            sm *= 8;
            while (c--) {
                *to++ = *(const u16 *)(q + t[((w & f->vout) | (u & f->wm)) >> 16]);
                u += su;
                w += sw;
                if (!(c & 7) && c) {
                    m += sm;
                    q = (const u8 *)f->color + MISTPAL(m) * 256;
                }
            }
            return;
        }
        while (c--) {
            *to++ = *(const u16 *)(q + t[((w & f->vout) | (u & f->wm)) >> 16]);
            u += su;
            w += sw;
        }
        return;
    }
    const u16 *t = (const u16 *)(f->half * 2);
    s32 w = f->wide, um = f->wm, vm = (u32)~f->vout >> 20;
    u32 light = f->color, haze = f->haze;
    while (c--) {
        u32 q = t[(v[1] >> 20 & vm) * w | (v[0] >> 20 & um)];
        if (f->kind == 4) {
            light = v[2] >> 23 & 31;
            light += light >> 4;
            haze = f->sky * (v[3] >> 23 & 31) + 0x2004010;
            v[2] += s[2];
            v[3] += s[3];
        }
        if (f->kind > 2) {
            q = (((q | q << 16) & 0x3E07C1F) * light + haze) >> 5 & 0x3E07C1F;
            q |= q >> 16;
        }
        *to++ = q;
        v[0] += s[0];
        v[1] += s[1];
    }
}
