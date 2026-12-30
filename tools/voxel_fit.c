/* The landscape's drawing turned round: which heights and colours of the map give the tape's pictures. For
   tools/voxel_map.py, which builds it as a library. The way over the map is that of src/voxel.c: 160 columns, STEPS
   steps of 17/16 of a map point, the first at 17. */
#include <math.h>
#include <stdlib.h>
#include <string.h>
#define MW 1024
#define MH 1024
#define COLS 160
#define ROWS 200
#define STEPS 140
#define FOCAL 212.f
typedef unsigned char u8;
static int N;
static const u8 *img, *mask;
static const float *cam; /* x z height angle horizon, in map points */
static float *H, *C, *fog;
static float sky[3];
void setup(int n, const u8 *i, const u8 *m, const float *c, float *h, float *col, float *f, const float *s) {
    N = n;
    img = i;
    mask = m;
    cam = c;
    H = h;
    C = col;
    fog = f;
    memcpy(sky, s, 12);
}
static const u8 *pix(int n, int c) {
    return img + ((size_t)n * COLS + c) * ROWS * 3;
}
static const u8 *msk(int n, int c) {
    return mask + ((size_t)n * COLS + c) * ROWS;
}
static float dist(int k) {
    return 17 + 1.0625f * k;
}
static void way(int n, int c, int *idx, int *top) { /* the cells a column goes over, and the row each one's top is at */
    const float *q = cam + n * 5;
    float off = (c * 2 + 1 - 160) / FOCAL, s = sinf(q[3]), k = cosf(q[3]), dx = s + off * k, dz = k - off * s;
    for (int i = 0; i < STEPS; i++) {
        float d = dist(i);
        int x = (int)floorf(q[0] + dx * d) & (MW - 1), z = (int)floorf(q[1] + dz * d) & (MH - 1);
        idx[i] = z * MW + x;
        float t = q[4] - FOCAL * (H[idx[i]] - q[2]) / d;
        top[i] = t < -1000 ? -1000 : t > 1000 ? 1000 : (int)ceilf(t - .5f);
    }
}
static float diff(const u8 *p, const float *c, float f) {
    float e = 0;
    for (int j = 0; j < 3; j++)
        e += fabsf(p[j] - (c[j] + (sky[j] - c[j]) * f));
    return e > 110 ? 110 : e;
}
/* the pictures as they come out, and which cell each point shows (-1: sky) */
double render(int n, u8 *out, int *cell) {
    double sum = 0;
    int idx[STEPS], top[STEPS];
    for (int c = 0; c < COLS; c++) {
        way(n, c, idx, top);
        int y = ROWS;
        const u8 *p = pix(n, c), *m = msk(n, c);
        for (int i = 0; i < STEPS && y > 0; i++)
            for (; y > top[i] && y > 0;) {
                y--;
                float *q = C + idx[i] * 3;
                if (cell)
                    cell[c * ROWS + y] = idx[i];
                if (out)
                    for (int j = 0; j < 3; j++)
                        out[(c * ROWS + y) * 3 + j] = q[j] + (sky[j] - q[j]) * fog[i];
                if (!m[y])
                    sum += diff(p + y * 3, q, fog[i]);
            }
        for (; y > 0;) {
            y--;
            if (cell)
                cell[c * ROWS + y] = -1;
            if (out)
                for (int j = 0; j < 3; j++)
                    out[(c * ROWS + y) * 3 + j] = sky[j];
            if (!m[y])
                sum += diff(p + y * 3, sky, 0);
        }
    }
    return sum / (COLS * ROWS);
}
/* colours: the mean of all points a cell is seen in; those that are far off count little. seen: how much each was seen
 */
void colours(const int *use, int nu, float *num, float *seen, float soft, float keep) {
    memset(num, 0, MW * MH * 12);
    memset(seen, 0, MW * MH * 4);
    int idx[STEPS], top[STEPS];
    for (int a = 0; a < nu; a++)
        for (int c = 0; c < COLS; c++) {
            int n = use[a], y = ROWS;
            way(n, c, idx, top);
            const u8 *p = pix(n, c), *m = msk(n, c);
            for (int i = 0; i < STEPS && y > 0; i++) {
                float g = 1 - fog[i];
                float *q = C + idx[i] * 3;
                int from = y;
                if (g < .08f) {
                    if (top[i] < y)
                        y = top[i];
                    continue;
                }
                for (; y > top[i] && y > 0;) {
                    y--;
                    if (m[y])
                        continue;
                    float e = diff(p + y * 3, q, fog[i]), w = g * g / (1 + e * e / (soft * soft)) /
                                                              (1 + .3f * (from - y)) * ((c == 0 || c == 159) ? .3f : 1);
                    for (int j = 0; j < 3; j++)
                        num[idx[i] * 3 + j] += w * (p[y * 3 + j] - sky[j] * fog[i]) / g;
                    seen[idx[i]] += w;
                }
            }
        }
    for (int i = 0; i < MW * MH; i++)
        if (seen[i] > .02f)
            for (int j = 0; j < 3; j++) {
                float v = (num[i * 3 + j] + keep * C[i * 3 + j]) / (seen[i] + keep);
                C[i * 3 + j] = v < 0 ? 0 : v > 255 ? 255 : v;
            }
}
/* how the error changes when one cell goes up or down by each of nd ways, all others as they are */
void change(const int *use, int nu, const float *delta, int nd, float *dE) {
    int idx[STEPS], top[STEPS], own[ROWS];
    float err[ROWS];
    memset(dE, 0, sizeof(float) * MW * MH * nd);
    for (int a = 0; a < nu; a++)
        for (int c = 0; c < COLS; c++) {
            int n = use[a], y = ROWS;
            way(n, c, idx, top);
            const u8 *p = pix(n, c), *m = msk(n, c);
            int before[STEPS];
            float hor = cam[n * 5 + 4], ch = cam[n * 5 + 2];
            for (int i = 0; i < STEPS; i++) {
                before[i] = y;
                for (; y > top[i] && y > 0;) {
                    y--;
                    own[y] = i;
                    err[y] = m[y] ? 0 : diff(p + y * 3, C + idx[i] * 3, fog[i]);
                }
            }
            int skyrow = y;
            for (; y > 0;) {
                y--;
                own[y] = STEPS;
                err[y] = m[y] ? 0 : diff(p + y * 3, sky, 0);
            }
            (void)skyrow;
            for (int i = 0; i < STEPS && before[i] > 0; i++) {
                const float *q = C + idx[i] * 3;
                int t = top[i] < before[i] ? top[i] : before[i];
                if (t < 0)
                    t = 0;
                float s = FOCAL / dist(i);
                for (int d = 0; d < nd; d++) {
                    float z = hor - s * (H[idx[i]] + delta[d] - ch);
                    int nt = z < 0 ? 0 : z > ROWS ? ROWS : (int)ceilf(z - .5f);
                    float e = 0;
                    if (nt < t)
                        for (int r = nt; r < t; r++) {
                            if (!m[r])
                                e += diff(p + r * 3, q, fog[i]) - err[r];
                        }
                    else if (nt > t) { /* what is behind comes out */
                        int end = nt < before[i] ? nt : before[i], j = i + 1, r = end - 1;
                        for (; r >= t; r--) {
                            while (j < STEPS && top[j] > r)
                                j++;
                            if (!m[r])
                                e += (j < STEPS ? diff(p + r * 3, C + idx[j] * 3, fog[j]) : diff(p + r * 3, sky, 0)) -
                                     err[r];
                        }
                    }
                    dE[idx[i] * nd + d] += e;
                }
            }
        }
}
/* the first guess: for each cell and each height, how much the points where the pictures should show it differ */
void sweep(const int *use, int nu, float lo, float step, int nh, float *cost, float near, float far) {
    float *q = malloc(nu * 4 * sizeof(float));
    for (int z = 0; z < MH; z++)
        for (int x = 0; x < MW; x++) {
            int m = 0;
            float *o = cost + ((size_t)z * MW + x) * nh;
            struct {
                int n;
                float u, d;
            } v[64];
            for (int a = 0; a < nu && m < 64; a++) {
                const float *k = cam + use[a] * 5;
                float dx = x + .5f - k[0], dz = z + .5f - k[1];
                if (dx * dx + dz * dz > far * far * 1.5f)
                    continue;
                float s = sinf(k[3]), co = cosf(k[3]), d = dx * s + dz * co;
                if (d < near || d > far)
                    continue;
                float u = 160 + FOCAL * (dx * co - dz * s) / d;
                if (u < 4 || u > 315)
                    continue;
                v[m].n = use[a];
                v[m].u = u;
                v[m++].d = d;
            }
            for (int h = 0; h < nh; h++) {
                float hh = lo + step * h;
                int g = 0;
                float me[3] = {0};
                for (int a = 0; a < m; a++) {
                    const float *k = cam + v[a].n * 5;
                    int r = (int)(k[4] - FOCAL * (hh - k[2]) / v[a].d + 1.f);
                    if (r < 1 || r > 197)
                        continue;
                    int c = v[a].u / 2;
                    if (msk(v[a].n, c)[r])
                        continue;
                    const u8 *p = pix(v[a].n, c) + r * 3;
                    for (int j = 0; j < 3; j++)
                        q[g * 3 + j] = p[j];
                    g++;
                }
                if (g < 4) {
                    o[h] = 200;
                    continue;
                }
                for (int it = 0; it < 3; it++) {
                    float w = 0, s[3] = {0};
                    for (int a = 0; a < g; a++) {
                        float e = it ? fabsf(q[a * 3] - me[0]) + fabsf(q[a * 3 + 1] - me[1]) +
                                           fabsf(q[a * 3 + 2] - me[2])
                                     : 0,
                              ww = 1 / (1 + e * e / 900);
                        w += ww;
                        for (int j = 0; j < 3; j++)
                            s[j] += ww * q[a * 3 + j];
                    }
                    for (int j = 0; j < 3; j++)
                        me[j] = s[j] / w;
                }
                float e = 0;
                for (int a = 0; a < g; a++) {
                    float b = 0;
                    for (int j = 0; j < 3; j++)
                        b += fabsf(q[a * 3 + j] - me[j]);
                    e += b > 90 ? 90 : b;
                }
                float bs = fabsf(me[0] - sky[0]) + fabsf(me[1] - sky[1]) + fabsf(me[2] - sky[2]);
                o[h] = e / g + (bs < 30 ? 30 - bs : 0) + 20.f / g;
            }
        }
    free(q);
}
/* nothing may stand in front of the sky: the highest each cell can be. low: for each picture and column the row the sky
 * reaches down to */
void hull(const int *use, int nu, const short *low, float *most, int steps) {
    int idx[STEPS], top[STEPS];
    for (int a = 0; a < nu; a++)
        for (int c = 0; c < COLS; c++) {
            int n = use[a], r = low[n * COLS + c];
            if (r < 0)
                continue;
            way(n, c, idx, top);
            for (int i = 0; i < steps; i++) {
                float h = cam[n * 5 + 2] + (cam[n * 5 + 4] - (r - .5f)) * dist(i) / FOCAL;
                if (h < most[idx[i]])
                    most[idx[i]] = h;
            }
        }
}
/* a camera a little better: tries each number a bit up and down, with smaller and smaller steps. Gives back the error
 */
double aim(int n, float *q, const float *step, int rounds) {
    const float *old = cam;
    float *all = (float *)cam + n * 5;
    (void)old;
    float s[5];
    memcpy(s, step, 20);
    double best = render(n, 0, 0);
    for (int r = 0; r < rounds; r++) {
        int got = 0;
        for (int j = 0; j < 5; j++)
            for (int d = -1; d <= 1; d += 2) {
                float k = all[j];
                all[j] = k + d * s[j];
                double e = render(n, 0, 0);
                if (e < best - 1e-4) {
                    best = e;
                    got = 1;
                    break;
                }
                all[j] = k;
            }
        if (!got)
            for (int j = 0; j < 5; j++)
                s[j] *= .5f;
    }
    memcpy(q, all, 20);
    return best;
}
/* how much haze each distance has: compares what is seen there with the cells' own colors */
void haze(const int *use, int nu, double *num, double *den) {
    int idx[STEPS], top[STEPS];
    for (int a = 0; a < nu; a++)
        for (int c = 0; c < COLS; c++) {
            int n = use[a], y = ROWS;
            way(n, c, idx, top);
            const u8 *p = pix(n, c), *m = msk(n, c);
            for (int i = 0; i < STEPS && y > 0; i++)
                for (; y > top[i] && y > 0;) {
                    y--;
                    if (m[y])
                        continue;
                    float *q = C + idx[i] * 3;
                    if (diff(p + y * 3, q, fog[i]) > 60)
                        continue;
                    for (int j = 0; j < 3; j++) {
                        float s = sky[j] - q[j];
                        num[i] += (p[y * 3 + j] - q[j]) * s;
                        den[i] += s * s;
                    }
                }
        }
}
/* how far away the thing at each point is, by the map as it stands: for sweepSeen */
void depths(int n, float *d) {
    int idx[STEPS], top[STEPS];
    for (int c = 0; c < COLS; c++) {
        int y = ROWS;
        way(n, c, idx, top);
        for (int i = 0; i < STEPS && y > 0; i++)
            while (y > top[i] && y > 0)
                d[c * ROWS + --y] = dist(i);
        while (y > 0)
            d[c * ROWS + --y] = 1e6;
    }
}
/* like sweep, but leaves out what the map as it stands hides, takes the haze off, and prefers near views. deep: from
 * depths, for each picture */
void sweepSeen(const int *use, int nu, const float *deep, float lo, float step, int nh, float *cost, float far) {
    typedef struct {
        int n, a;
        float u, d;
    } V;
    V v[512];
    for (int z = 0; z < MH; z++)
        for (int x = 0; x < MW; x++) {
            int m = 0;
            float *o = cost + ((size_t)z * MW + x) * nh;
            for (int a = 0; a < nu && m < 512; a++) {
                const float *k = cam + use[a] * 5;
                float dx = x + .5f - k[0], dz = z + .5f - k[1];
                if (dx * dx + dz * dz > far * far * 1.6f)
                    continue;
                float s = sinf(k[3]), co = cosf(k[3]), d = dx * s + dz * co;
                if (d < 17 || d > far)
                    continue;
                float u = 160 + FOCAL * (dx * co - dz * s) / d;
                if (u < 4 || u > 315)
                    continue;
                v[m].n = use[a];
                v[m].a = a;
                v[m].u = u;
                v[m++].d = d;
            }
            for (int h = 0; h < nh; h++)
                o[h] = 0;
            if (!m)
                continue;
            while (m > 40) {
                int w = 0;
                for (int i = 1; i < m; i++)
                    if (v[i].d > v[w].d)
                        w = i;
                v[w] = v[--m];
            }
            for (int h = 0; h < nh; h++) {
                float hh = lo + step * h, q[40][3], w8[40];
                int g = 0, hid = 0;
                float me[3] = {0};
                for (int a = 0; a < m; a++) {
                    const float *k = cam + v[a].n * 5;
                    int r = (int)floorf(k[4] - FOCAL * (hh - k[2]) / v[a].d + 1.f);
                    if (r < 2 || r > 197)
                        continue;
                    int c = v[a].u / 2;
                    if (msk(v[a].n, c)[r])
                        continue;
                    if (deep[((size_t)v[a].a * COLS + c) * ROWS + r] < v[a].d - 3.25f) {
                        hid++;
                        continue;
                    }
                    int i = (v[a].d - 17) / 1.0625f;
                    float f = 1 - fog[i > 139 ? 139 : i];
                    if (f < .2f)
                        continue;
                    const u8 *p = pix(v[a].n, c) + r * 3;
                    for (int j = 0; j < 3; j++)
                        q[g][j] = (p[j] - sky[j] * (1 - f)) / f;
                    w8[g++] = f * f * (v[a].d < 39 ? 1 : 39 / v[a].d);
                }
                if (g < 3) {
                    o[h] = 30;
                    continue;
                }
                for (int it = 0; it < 3; it++) {
                    float w = 0, s[3] = {0};
                    for (int a = 0; a < g; a++) {
                        float e = it ? fabsf(q[a][0] - me[0]) + fabsf(q[a][1] - me[1]) + fabsf(q[a][2] - me[2]) : 0,
                              ww = w8[a] / (1 + e * e / 900);
                        w += ww;
                        for (int j = 0; j < 3; j++)
                            s[j] += ww * q[a][j];
                    }
                    for (int j = 0; j < 3; j++)
                        me[j] = s[j] / w;
                }
                float e = 0, w = 0;
                for (int a = 0; a < g; a++) {
                    float b = 0;
                    for (int j = 0; j < 3; j++)
                        b += fabsf(q[a][j] - me[j]);
                    e += w8[a] * (b > 90 ? 90 : b);
                    w += w8[a];
                }
                float bs = fabsf(me[0] - sky[0]) + fabsf(me[1] - sky[1]) + fabsf(me[2] - sky[2]);
                o[h] = e / w + (bs < 24 ? 24 - bs : 0) + 12.f / g + 8.f * hid / (g + hid);
            }
        }
}
/* the heights that go together best: each cell's cost, one for a step of the height to the next cell, two at most for a
 * jump. Eight ways over the map */
void smooth(const float *cost, int nh, float one, float two, float *sum) {
    memset(sum, 0, sizeof(float) * MW * MH * nh);
    float *prev = malloc(sizeof(float) * MW * (nh + 1) * 2);
    static const int way8[8][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {-1, -1}, {1, -1}, {-1, 1}};
    for (int k = 0; k < 8; k++) {
        int dx = way8[k][0], dz = way8[k][1], back = dz < 0 || (dz == 0 && dx < 0);
        float *a = prev, *b = prev + MW * (nh + 1);
        for (int zz = 0; zz < MH; zz++) {
            int z = back ? MH - 1 - zz : zz;
            for (int xx = 0; xx < MW; xx++) {
                int x = back ? MW - 1 - xx : xx, px = x - dx, pz = z - dz;
                const float *c = cost + ((size_t)z * MW + x) * nh;
                float *o = b + x * (nh + 1), *s = sum + ((size_t)z * MW + x) * nh, least = 1e9;
                const float *p = px < 0 || px >= MW || pz < 0 || pz >= MH ? 0 : (dz ? a : b) + px * (nh + 1);
                for (int h = 0; h < nh; h++) {
                    float t = 0;
                    if (p) {
                        t = p[h];
                        if (h && p[h - 1] + one < t)
                            t = p[h - 1] + one;
                        if (h < nh - 1 && p[h + 1] + one < t)
                            t = p[h + 1] + one;
                        if (h > 1 && p[h - 2] + 1.8f * one < t)
                            t = p[h - 2] + 1.8f * one;
                        if (h < nh - 2 && p[h + 2] + 1.8f * one < t)
                            t = p[h + 2] + 1.8f * one;
                        if (p[nh] + two < t)
                            t = p[nh] + two;
                        t -= p[nh];
                    }
                    o[h] = c[h] + t;
                    if (o[h] < least)
                        least = o[h];
                    s[h] += o[h];
                }
                o[nh] = least;
            }
            if (dz) {
                float *t = a;
                a = b;
                b = t;
            }
        }
    }
    free(prev);
}
/* as change, but every cell has its own candidates: want[cell * nd + d] is a height */
void changeTo(const int *use, int nu, const float *want, int nd, float *dE) {
    int idx[STEPS], top[STEPS];
    float err[ROWS];
    memset(dE, 0, sizeof(float) * MW * MH * nd);
    for (int a = 0; a < nu; a++)
        for (int c = 0; c < COLS; c++) {
            int n = use[a], y = ROWS;
            way(n, c, idx, top);
            const u8 *p = pix(n, c), *m = msk(n, c);
            int before[STEPS];
            float hor = cam[n * 5 + 4], ch = cam[n * 5 + 2];
            for (int i = 0; i < STEPS; i++) {
                before[i] = y;
                for (; y > top[i] && y > 0;) {
                    y--;
                    err[y] = m[y] ? 0 : diff(p + y * 3, C + idx[i] * 3, fog[i]);
                }
            }
            for (; y > 0;) {
                y--;
                err[y] = m[y] ? 0 : diff(p + y * 3, sky, 0);
            }
            for (int i = 0; i < STEPS && before[i] > 0; i++) {
                const float *q = C + idx[i] * 3;
                int t = top[i] < before[i] ? top[i] : before[i];
                if (t < 0)
                    t = 0;
                float s = FOCAL / dist(i);
                for (int d = 0; d < nd; d++) {
                    float z = hor - s * (want[idx[i] * nd + d] - ch);
                    int nt = z < 0 ? 0 : z > ROWS ? ROWS : (int)ceilf(z - .5f);
                    float e = 0;
                    if (nt < t)
                        for (int r = nt; r < t; r++) {
                            if (!m[r])
                                e += diff(p + r * 3, q, fog[i]) - err[r];
                        }
                    else if (nt > t) {
                        int end = nt < before[i] ? nt : before[i], j = i + 1, r = end - 1;
                        for (; r >= t; r--) {
                            while (j < STEPS && top[j] > r)
                                j++;
                            if (!m[r])
                                e += (j < STEPS ? diff(p + r * 3, C + idx[j] * 3, fog[j]) : diff(p + r * 3, sky, 0)) -
                                     err[r];
                        }
                    }
                    dE[idx[i] * nd + d] += e;
                }
            }
        }
}
