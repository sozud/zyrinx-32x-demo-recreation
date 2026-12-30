"""Draws the night road's faces the way src/r3d.c does (cut where the haze begins and is full, colours straight across the picture), but keeps for every
point which corners made it and how much of each: with that the best colours come from one set of equations, and shapes and camera can be tried fast."""

import ctypes, os, subprocess, numpy as np
from tape import ROOT

SRC = r"""
#include <math.h>
#include <string.h>
#include <stdlib.h>
typedef struct { float x, y, z, a[4]; } P;   /* a: share of the three corners, and 1/z */
static int cut(const P *in, int n, P *out, float z, int beyond) {
    int m = 0;
    for (int i = 0; i < n; i++) {
        const P *a = &in[i], *b = &in[(i + 1) % n]; int ka = beyond ? a->z >= z : a->z <= z, kb = beyond ? b->z >= z : b->z <= z;
        if (ka) out[m++] = *a;
        if (ka != kb && a->z != z && b->z != z) { float t = (z - a->z) / (b->z - a->z); out[m].x = a->x + (b->x - a->x) * t; out[m].y = a->y + (b->y - a->y) * t; out[m].z = z; for (int k = 0; k < 3; k++) out[m].a[k] = a->a[k] + (b->a[k] - a->a[k]) * t; m++; }
    }
    return m;
}
typedef struct { float x, a[4]; } E;
static void fill(P *p, int n, int f, int W, int H, int *id, float *w, float *zb, float bias) {
    float top = 1e9f, bot = -1e9f; static E l[1024], r[1024]; static char seen[1024];
    for (int i = 0; i < n; i++) { if (p[i].y < top) top = p[i].y; if (p[i].y > bot) bot = p[i].y; }
    int y0 = top < 0 ? 0 : (int)ceilf(top), y1 = bot > H ? H - 1 : (int)ceilf(bot) - 1; if (y1 >= H) y1 = H - 1;
    for (int y = y0; y <= y1; y++) seen[y] = 0;
    for (int i = 0; i < n; i++) {
        const P *a = &p[i], *b = &p[(i + 1) % n]; if (a->y > b->y) { const P *q = a; a = b; b = q; }
        int ya = a->y < 0 ? 0 : (int)ceilf(a->y), yb = b->y > H ? H - 1 : (int)ceilf(b->y) - 1; if (yb >= H) yb = H - 1;
        float d = b->y - a->y;
        for (int y = ya; y <= yb; y++) { float t = (y - a->y) / d; E e; e.x = a->x + (b->x - a->x) * t; for (int k = 0; k < 4; k++) e.a[k] = a->a[k] + (b->a[k] - a->a[k]) * t;
            if (!seen[y]) { l[y] = r[y] = e; seen[y] = 1; } else { if (e.x < l[y].x) l[y] = e; if (e.x > r[y].x) r[y] = e; } }
    }
    for (int y = y0; y <= y1; y++) {
        if (!seen[y]) continue;
        float wd = r[y].x - l[y].x; int xa = l[y].x < 0 ? 0 : (int)ceilf(l[y].x), xb = r[y].x > W ? W - 1 : (int)ceilf(r[y].x) - 1; if (xb >= W) xb = W - 1;
        for (int x = xa; x <= xb; x++) { float t = (x - l[y].x) / wd, iz = l[y].a[3] + (r[y].a[3] - l[y].a[3]) * t; int i = y * W + x; iz *= bias; if (iz <= zb[i]) continue; zb[i] = iz; id[i] = f; for (int k = 0; k < 3; k++) w[i * 3 + k] = l[y].a[k] + (r[y].a[k] - l[y].a[k]) * t; }
    }
}
void draw(const float *V, int nv, const int *T, const float *B, int nt, const float *M, const float *C, float fn, float ff, float so, float sc, int W, int H, int *id, float *w, float *zb) {
    static float c[20000][3]; memset(zb, 0, sizeof(float) * W * H); for (int i = 0; i < W * H; i++) id[i] = -1;
    for (int i = 0; i < nv; i++) { float d[3] = { V[i * 3] - C[0], V[i * 3 + 1] - C[1], V[i * 3 + 2] - C[2] }; for (int k = 0; k < 3; k++) c[i][k] = M[k * 3] * d[0] + M[k * 3 + 1] * d[1] + M[k * 3 + 2] * d[2]; }
    for (int f = 0; f < nt; f++) {
        P in[4], a[12], b[12], d[12]; float lo = 1e9f, hi = -1e9f;
        for (int k = 0; k < 3; k++) { float *q = c[T[f * 3 + k]]; in[k].x = q[0]; in[k].y = q[1]; in[k].z = q[2]; for (int j = 0; j < 3; j++) in[k].a[j] = j == k; if (q[2] < lo) lo = q[2]; if (q[2] > hi) hi = q[2]; }
        if (hi < .5f || lo > ff) continue;
        int n = cut(in, 3, a, .5f, 1);
        for (int part = 0; part < 2; part++) {
            int m = cut(a, n, b, part ? fn : 0, 1); m = cut(b, m, d, part ? ff : fn, 0); if (m < 3) continue; int l = 1, r = 1, u = 1, o = 1;
            for (int k = 0; k < m; k++) { float fog = d[k].z <= fn ? 0 : d[k].z >= ff ? 1 : (d[k].z - fn) / (ff - fn), iz = 1 / d[k].z; for (int j = 0; j < 3; j++) d[k].a[j] *= 1 - fog; d[k].a[3] = iz; d[k].x = (160 + 160 * d[k].x * iz - so) / sc; d[k].y = (100 - 160 * d[k].y * iz - so) / sc; l &= d[k].x < 0; r &= d[k].x > W; u &= d[k].y < 0; o &= d[k].y > H; }
            if (!(l | r | u | o)) fill(d, m, f, W, H, id, w, zb, B[f]);
        }
    }
}
/* equations for the colours: picture I (three colours, sky taken off), k: weight of each point, G: which colour each corner of a face has */
void gather(const int *id, const float *w, const int *G, const float *I, const float *k, int n, int nc, const float *sky, double *A, double *b) {
    for (int i = 0; i < n; i++) {
        if (id[i] < 0 || k[i] <= 0) continue;
        const int *g = G + id[i] * 3; const float *u = w + i * 3; float s = 1 - u[0] - u[1] - u[2];
        for (int p = 0; p < 3; p++) { for (int q = 0; q < 3; q++) A[g[p] * nc + g[q]] += k[i] * u[p] * u[q]; for (int c = 0; c < 3; c++) b[g[p] * 3 + c] += k[i] * u[p] * (I[i * 3 + c] - s * sky[c]); }
    }
}
void paint(const int *id, const float *w, const int *G, const float *col, int n, const float *sky, float *out) {
    for (int i = 0; i < n; i++) for (int c = 0; c < 3; c++) {
        if (id[i] < 0) { out[i * 3 + c] = sky[c]; continue; }
        const int *g = G + id[i] * 3; const float *u = w + i * 3; float s = 1 - u[0] - u[1] - u[2]; out[i * 3 + c] = u[0] * col[g[0] * 3 + c] + u[1] * col[g[1] * 3 + c] + u[2] * col[g[2] * 3 + c] + s * sky[c];
    }
}
double miss(const float *a, const float *b, const float *k, int n, float cap) { double s = 0; for (int i = 0; i < n; i++) { float d = 0; for (int c = 0; c < 3; c++) d += (a[i * 3 + c] - b[i * 3 + c]) * (a[i * 3 + c] - b[i * 3 + c]); s += k[i] * (d < cap ? d : cap); } return s; }
"""
os.makedirs(ROOT + "/build/night", exist_ok=True)
so = ROOT + "/build/night/draw.dylib"
src = ROOT + "/build/night/draw.c"
if not os.path.exists(so) or not os.path.exists(src) or open(src).read() != SRC:
    open(src, "w").write(SRC)
    subprocess.run(["cc", "-O3", "-ffast-math", "-shared", "-o", so, src], check=True)
L = ctypes.CDLL(so)
L.miss.restype = ctypes.c_double
P = lambda a: a.ctypes.data_as(ctypes.c_void_p)
F = ctypes.c_float
SKY = np.float32([43.5, 43.5, 72.5])
FOG = (24.3, 48.2)


class Canvas:
    def __init__(s, half):
        s.W, s.H, s.so, s.sc = (160, 100, 0.5, 2.0) if half else (320, 200, 0.0, 1.0)
        n = s.W * s.H
        s.id = np.zeros(n, np.int32)
        s.w = np.zeros((n, 3), np.float32)
        s.zb = np.zeros(n, np.float32)
        s.out = np.zeros((n, 3), np.float32)

    def draw(s, V, T, B, M, C):
        V, M, C = (np.ascontiguousarray(a, np.float32) for a in (V, M, C))
        L.draw(
            P(V),
            len(V),
            P(T),
            P(B),
            len(T),
            P(M),
            P(C),
            F(FOG[0]),
            F(FOG[1]),
            F(s.so),
            F(s.sc),
            s.W,
            s.H,
            P(s.id),
            P(s.w),
            P(s.zb),
        )
        return s

    def paint(s, G, col):
        L.paint(P(s.id), P(s.w), P(G), P(col), len(s.id), P(SKY), P(s.out))
        return s.out

    def gather(s, G, I, k, A, b):
        L.gather(P(s.id), P(s.w), P(G), P(I), P(k), len(s.id), len(A), P(SKY), P(A), P(b))

    def miss(s, I, k, cap=2500.0):
        return L.miss(P(s.out), P(I), P(k), len(s.id), F(cap))


def turn(j):  # x y z yaw pitch roll (radians) -> rows right, up, ahead
    y, p, r = j[3:]
    X = np.array([np.cos(y), 0, -np.sin(y)])
    U = np.array([-np.sin(y) * np.sin(p), np.cos(p), -np.cos(y) * np.sin(p)])
    Z = np.array([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)])
    c, s = np.cos(r), np.sin(r)
    return np.stack([X * c + U * s, U * c - X * s, Z])
