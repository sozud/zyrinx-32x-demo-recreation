/* What the loops for the SH-2 need (poly.s, fill.s, column.s, swirl.s). The types are those of src/r3d.h and
 * m32x/port/fast.h */
#ifndef LOOPS_H
#define LOOPS_H
#include <stdint.h>
#include <stddef.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int16_t s16;
typedef int32_t s32;
typedef int64_t s64;
#define W 320
#define H 200
#define RAW 0x20000000 /* past the cache */
#define IO8(a) (*(volatile u8 *)(a))
#define IO16(a) (*(volatile u16 *)(a))
#define IO32(a) (*(volatile u32 *)(a))
#define COMM 0x20004020
#define RGB(r, g, b) ((u16)((r) | (g) << 5 | (b) << 10))
#define HOT __attribute__((section(".ram")))
typedef struct {
    s32 x, y, z, a[4];
} Point; /* x, y: 1/16 points; a: 8.8 */
typedef struct {
    const u16 *at;
    u8 wide;
    u16 rows;
} Sheet;
typedef struct {
    s32 x, a[4], sx, sa[4], rem, cur;
} Edge;
typedef struct { /* the offsets are in fill.i; each SH-2 needs its own */
    s32 lines, wm, wide, half, uout, vout;
    const s32 *recip;
    u32 color, haze, sky;
    u16 *line;
    void *walk;
    s32 lv, ls, hv, hs;
    s32 band0, band1;
    u32 fb, rawtex;
    s32 ynow, yend;
    Point *first, *last;
    s32 na, kind;
    const Sheet *sheet;
    Edge edge[2];
} Fill;
extern s32 recip[513]; /* made by recipinit, for both */
void recipinit(void);
void fillinit(Fill *f, u16 *line, u32 picture, const u8 *sky, s32 band0, s32 band1,
              u32 rawtex);                                  /* textures. line: 336 points, best in fast memory */
s32 fillfast(Point *p, s32 n, const Sheet *sheet, Fill *f); /* 1: refused, use the C version. p[].z is overwritten */
typedef struct {
    u16 size, color;
    s16 y0, y1;
    u8 n, kind, first, none;
} Poly;
typedef void Other(const Poly *h, s32 y, s32 y1);
void polyinit(Fill *f, u32 picture, s32 band0, s32 band1,
              Other *other); /* one colour and shaded; another Fill than the one for textures */
void polylist(const void *at, const void *end,
              Fill *f); /* draws PLAIN and HAZE; `other` is called for what else there is */
/* as in src/r3d.h */
#define MIST(haze, light) (((u32)((haze) + 0x40000) >> 12 << 16) | ((u32)((light) + 0x40000) >> 12))
#define MISTSTEP(haze, light) (((u32)((haze) >> 12) << 16) + (u32)((light) >> 12))
#define MISTPAL(m) (((m) >> 29) * (17 - ((m) >> 29)) + ((m) >> 12 & 15))
#endif
