/* The swirl, as the tape shows it: two pictures take turns. A new one is half of what was in it two steps ago, and half
   of the picture on the screen, turned and made larger around the middle: next = next / 2 + turned(shown) / 2. The
   halves are cut to whole numbers, so everything fades by about half a shade in each step. Then the points of light are
   added, each in two steps: where it is, and in the next step where the turning would have fetched it from. Its
   brightness goes up to 31, white. */
#include "r3d.h"
#include <stdio.h>
#include <string.h>
/* Where a point's light is fetched from: across x + 1 + floor(zoom * (x - CX) + turn * (y - CY)), down y + floor(zoom *
   (y - CY) - turn * (x - CX)): that way of rounding is the tape's, the steps in the picture show it. CY is 112, the
   middle of 224 lines, less the 9 the tape's picture lacks */
#define CX 160
#define CY 103
#define MAXSPARK 1600
#define MAXKEY 48
typedef struct {
    s16 step, x, y, r, a;
} Spark; /* x, y, r: 1/16 points; a: shades */
typedef struct {
    s32 step, v[4];
} Knot; /* a straight line from each to the next */
static Spark spark[MAXSPARK];
static Knot zooms[MAXKEY], turns[MAXKEY], row[MAXKEY];
static s32 nspark, nzoom, nturn, nrow, first;
static s32 clock0, period = 50050, rowdots, rowr,
                   rowa; /* the time of the first step in ms, a step in microseconds: three pictures of a television */
static u8 buf[2][H][W];
static s32 cur;
static u16 ramp[256];
static s32 shades = 255, loss = 8; /* the brightest, and what is taken away before halving */

void swirlReset(void) {
    memset(buf, 0, sizeof buf);
    cur = first = 0;
    for (s32 i = 0; i <= shades; i++)
        ramp[i] = RGB((sky[0] * (shades - i) + 255 * i) / shades >> 3, (sky[1] * (shades - i) + 252 * i) / shades >> 3,
                      (sky[2] * (shades - i) + 255 * i) / shades >> 3);
}
static void at(const Knot *k, s32 count, s32 n, s32 *v) {
    s32 i = 0;
    while (i < count - 1 && k[i + 1].step <= n)
        i++;
    for (s32 j = 0; j < 4; j++)
        v[j] = i == count - 1 || n < k[i].step
                   ? k[i].v[j]
                   : k[i].v[j] + (k[i + 1].v[j] - k[i].v[j]) * (n - k[i].step) / (k[i + 1].step - k[i].step);
}
static void light(u8 (*to)[W], s32 x, s32 y, s32 r, s32 a) { /* round, a at the middle, 0 at the edge */
    s32 r2 = r * r, k = (a << 16) / r2;
    for (s32 j = (y - r) >> 4; j <= (y + r) >> 4; j++)
        for (s32 i = (x - r) >> 4; i <= (x + r) >> 4; i++) {
            s32 dx = i * 16 - x, dy = j * 16 - y, d = r2 - dx * dx - dy * dy;
            if (d <= 0 || i < 0 || i >= W || j < 0 || j >= H)
                continue;
            s32 v = to[j][i] + ((d * k + 0x8000) >> 16);
            to[j][i] = v > shades ? shades : v;
        }
}
static void second(u8 (*to)[W], s32 x, s32 y, s32 r, s32 a, s32 zoom, s32 turn) {
    s32 dx = x - CX * 16, dy = y - CY * 16;
    light(to, x + 8 + ((zoom * dx + turn * dy) >> 16), y - 8 + ((zoom * dy - turn * dx) >> 16), r, a);
}
static void drawRow(u8 (*to)[W], s32 n, s32 again, s32 zoom, s32 turn) {
    s32 v[4];
    if (!nrow || n < row[0].step || n > row[nrow - 1].step)
        return;
    at(row, nrow, n, v);
    for (s32 i = 0; i < rowdots; i++) {
        s32 x = v[0] + (v[2] - v[0]) * i / (rowdots - 1), y = v[1] + (v[3] - v[1]) * i / (rowdots - 1);
        if (again)
            second(to, x, y, rowr, rowa, zoom, turn);
        else
            light(to, x, y, rowr, rowa);
    }
}
void swirlStep(s32 n) { /* one after the other, from 0 */
    s32 v[4] = {0}, x, y, i, zoom = 0, turn = 0;
    if (nzoom)
        at(zooms, nzoom, n, v), zoom = v[0];
    if (nturn)
        at(turns, nturn, n, v), turn = v[0];
    u8(*from)[W] = buf[cur], (*to)[W] = buf[cur ^ 1];
    for (y = 0; y < H; y++) { /* u, v: the point to fetch, 16.16 */
        s32 u = -CX * zoom + (y - CY) * turn + (1 << 16), w = CX * turn + (y - CY) * zoom + (y << 16);
        for (x = 0; x < W; x++, u += 65536 + zoom, w -= turn) {
            s32 l = (u32)u >> 16 < W && (u32)w >> 16 < H ? from[w >> 16][u >> 16] : 0;
            l += to[y][x] - loss;
            to[y][x] = l < 0 ? 0 : l >> 1;
        }
    }
    cost.pixels += W * H;
    while (first < nspark && spark[first].step < n - 1)
        first++;
    for (i = first; i < nspark && spark[i].step <= n; i++)
        if (spark[i].step == n)
            light(to, spark[i].x, spark[i].y, spark[i].r, spark[i].a);
        else
            second(to, spark[i].x, spark[i].y, spark[i].r, spark[i].a, zoom, turn);
    drawRow(to, n, 0, 0, 0);
    drawRow(to, n - 1, 1, zoom, turn);
    cur ^= 1;
}
u8 *swirlNow(void) {
    return buf[cur][0];
} /* for looking at the effect alone */
u8 *swirlBefore(void) {
    return buf[cur ^ 1][0];
}
void swirlDraw(void) {
    for (s32 y = 0; y < H; y++)
        for (s32 x = 0; x < W; x++)
            fb[y][x] = ramp[buf[cur][y][x]];
}
s32 swirlAt(s32 ms) {
    return ms < clock0 ? 0 : (s32)((s64)(ms - clock0) * 1000 / period) + 1;
} /* how many steps are done */

/* the scene file's lines (this is for the loader, not for the 32X). 1: understood */
s32 swirlLine(const char *w, const char *p) {
    float v[6];
    int n = sscanf(p, "%f%f%f%f%f%f", v, v + 1, v + 2, v + 3, v + 4, v + 5);
    if (!strcmp(w, "clock") && n >= 2) {
        clock0 = v[0] * 1000 + .5f;
        period = v[1] * 1000 + .5f;
        nspark = nzoom = nturn = nrow = 0;
    } else if (!strcmp(w, "fade") && n >= 2 && v[0] < 256) {
        shades = v[0];
        loss = v[1];
    } else if (!strcmp(w, "zoom") && n >= 2 && nzoom < MAXKEY)
        zooms[nzoom++] = (Knot){v[0], {v[1] * 65536}};
    else if (!strcmp(w, "turn") && n >= 2 && nturn < MAXKEY)
        turns[nturn++] = (Knot){v[0], {v[1] * 65536}};
    else if (!strcmp(w, "row") && n >= 5 && nrow < MAXKEY)
        row[nrow++] = (Knot){v[0], {v[1] * 16, v[2] * 16, v[3] * 16, v[4] * 16}};
    else if (!strcmp(w, "dots") && n >= 3 && v[0] > 1 && v[1] > 0) {
        rowdots = v[0];
        rowr = v[1] * 16;
        rowa = v[2];
    } else if (!strcmp(w, "spark") && n >= 5 && nspark < MAXSPARK && v[3] > 0)
        spark[nspark++] = (Spark){v[0], v[1] * 16, v[2] * 16, v[3] * 16, v[4]};
    else
        return 0;
    return 1;
}
