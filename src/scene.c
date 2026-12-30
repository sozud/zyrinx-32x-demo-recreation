/* Reads scenes/NAME.txt and makes corners and faces of it. Only ever runs on the PC, so floats are fine. Metres,
   seconds on the tape, degrees. The commands are described in scenes/README.md. */
#include "scene.h"
#include "ending.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

Scene scene;
int fitted;
typedef struct {
    char name[16];
    float c[3];
    int tex;
    float scale;
} Mat;
static Mat mat[128];
static int nmat, smooth, errors;
static float light[3], ambient;
typedef struct {
    float x, y, z;
} F3;
static F3 pos[MAXV];
static float shade[MAXF][4][3];
static struct {
    float z, x, y, hl, hr, wl, wr;
    int ml, mr;
} st[64];
static int nst;
static struct {
    float x, z, r, h;
} hill[96];
static int nhill;
static struct {
    float y;
    int m;
} band[8];
static int nband;
static u16 still[H][W], under[H][W];
static int nunder; /* under: what lies beneath the lines that are typed, the picture file's rows beyond the last */
static struct {
    int v;
    float c[3];
} node[MAXV];
static int nnode;
static char sheetname[MAXSHEET][24];
static s32 sheetused;
const char *sheetName(int i) {
    return sheetname[i];
}
static struct {
    int v, light;
} spot[MAXV];
static int nspot, cloudused;
static float rough, steep;
static int isroad;

static float noise(int a, int b) {
    unsigned h = a * 374761393u + b * 668265263u;
    h = (h ^ h >> 13) * 1274126177u;
    return ((h ^ h >> 16) & 0xFFFF) / 32768.0f - 1;
}
static int findmat(const char *s) {
    for (int i = 0; i < nmat; i++)
        if (!strcmp(mat[i].name, s))
            return i;
    fprintf(stderr, "%s: no material %s\n", scene.name, s);
    errors++;
    return 0;
}
static int V(float x, float y, float z) {
    if (nvtx >= MAXV) {
        if (nvtx++ == MAXV)
            fprintf(stderr, "too many corners\n");
        errors++;
        nvtx = MAXV;
        return 0;
    }
    pos[nvtx] = (F3){x, y, z};
    vtx[nvtx] = (Vec){(s32)lrintf(x * ONE), (s32)lrintf(y * ONE), (s32)lrintf(z * ONE)};
    return nvtx++;
}
u16 tilecolors[128];
s32 ntilecolors, tilehazy;
static int unlit;
static Face *F(int m, int a, int b, int c, int d, int bias) {
    if (nface >= MAXF) {
        errors++;
        return &face[0];
    }
    Face *f = &face[nface];
    memset(f, 0, sizeof *f);
    f->n = d < 0 ? 3 : 4;
    f->v[0] = a;
    f->v[1] = b;
    f->v[2] = c;
    f->v[3] = d < 0 ? 0 : d;
    f->bias = bias;
    f->kind = mat[m].tex >= 0 ? TEXTURED : FLAT;
    f->tex = mat[m].tex < 0 ? 0 : mat[m].tex;
    F3 p = pos[a], q = pos[b], r = pos[c],
       n = {(q.y - p.y) * (r.z - p.z) - (q.z - p.z) * (r.y - p.y),
            (q.z - p.z) * (r.x - p.x) - (q.x - p.x) * (r.z - p.z),
            (q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x)};
    float l = sqrtf(n.x * n.x + n.y * n.y + n.z * n.z) + 1e-6f,
          k = (n.x * light[0] + n.y * light[1] + n.z * light[2]) / l;
    if (n.y < -1e-4f * l)
        k = -k; /* ground and walls: the side one sees */
    k = unlit ? 1 : ambient + (1 - ambient) * (k > 0 ? k : 0);
    for (int i = 0; i < 4; i++)
        for (int j = 0; j < 3; j++)
            shade[nface][i][j] = k;
    float ax = fabsf(n.x), ay = fabsf(n.y), az = fabsf(n.z), s = mat[m].scale;
    float u0 = 1e9f, v0 = 1e9f, u[4], v[4];
    for (int i = 0; i < f->n; i++) {
        F3 w = pos[f->v[i]];
        u[i] = (ay > ax && ay > az ? w.x : ax > az ? w.z : w.x) * s;
        v[i] = (ay > ax && ay > az ? w.z : -w.y) * s;
        if (u[i] < u0)
            u0 = u[i];
        if (v[i] < v0)
            v0 = v[i];
    }
    u0 = floorf(u0 / 64) * 64;
    v0 = floorf(v0 / 64) * 64;
    for (int i = 0; i < f->n; i++) {
        float a_ = u[i] - u0, b_ = v[i] - v0;
        f->uv[i][0] = a_ > 255 ? 255 : a_;
        f->uv[i][1] = b_ > 255 ? 255 : b_;
    }
    for (int i = 0; i < 4; i++)
        for (int j = 0; j < 3; j++)
            f->c[i][j] = j; /* finish() */
    f->uv[3][1] = f->uv[3][1];
    shade[nface][0][0] += 0;
    ((u8 *)f->c)[0] = m;
    nface++;
    return f;
}
static void Q(int m, F3 a, F3 b, F3 c, F3 d, int bias) {
    int i = V(a.x, a.y, a.z), j = V(b.x, b.y, b.z), k = V(c.x, c.y, c.z), l = V(d.x, d.y, d.z);
    F(m, i, j, k, l, bias);
}

/* more than four corners: ears are cut off, as seen from above */
static void polygon(int m, const float *c, int n, int bias) {
    int v[16], i;
    float area = 0;
    for (i = 0; i < n; i++)
        v[i] = V(c[i * 3], c[i * 3 + 1], c[i * 3 + 2]);
    if (n < 5) {
        F(m, v[0], v[1], v[2], n == 4 ? v[3] : -1, bias);
        return;
    }
#define CROSS(o, p, q) ((pos[p].x - pos[o].x) * (pos[q].z - pos[o].z) - (pos[p].z - pos[o].z) * (pos[q].x - pos[o].x))
    for (i = 1; i + 1 < n; i++)
        area += CROSS(v[0], v[i], v[i + 1]);
    float s = area < 0 ? -1 : 1;
    while (n > 3) {
        for (i = 0; i < n; i++) {
            int o = v[(i + n - 1) % n], p = v[i], q = v[(i + 1) % n], k;
            if (CROSS(o, p, q) * s <= 0)
                continue;
            for (k = 0; k < n; k++) {
                int t = v[k];
                if (t != o && t != p && t != q && CROSS(o, p, t) * s >= 0 && CROSS(p, q, t) * s >= 0 &&
                    CROSS(q, o, t) * s >= 0)
                    break;
            }
            if (k == n)
                break;
        }
        if (i == n)
            i = 0; /* a shape that crosses itself */
        F(m, v[(i + n - 1) % n], v[i], v[(i + 1) % n], -1, bias);
        for (n--; i < n; i++)
            v[i] = v[i + 1];
    }
    F(m, v[0], v[1], v[2], -1, bias);
#undef CROSS
}

/* a box that can be turned; the top can be moved and made smaller */
static void box(int m, float x, float y, float z, float w, float h, float d, float yaw, float lean, float taper) {
    float c = cosf(yaw), s = sinf(yaw);
    int v[8];
    for (int i = 0; i < 8; i++) {
        float t = i & 4 ? taper : 1, bx = (i & 1 ? w : -w) / 2 * t + (i & 4 ? lean : 0), bz = (i & 2 ? d : -d) / 2 * t;
        v[i] = V(x + bx * c + bz * s, y + (i & 4 ? h : 0), z - bx * s + bz * c);
    }
    static const u8 q[5][4] = {{0, 1, 5, 4}, {2, 3, 7, 6}, {0, 2, 6, 4}, {1, 3, 7, 5}, {4, 5, 7, 6}};
    for (int i = 0; i < 5; i++)
        F(m, v[q[i][0]], v[q[i][1]], v[q[i][2]], v[q[i][3]], 0);
}
static void glow(float x, float y, float z, float size, float r, float g, float b) {
    int v = V(x, y, z);
    if (nface >= MAXF)
        return;
    Face *f = &face[nface];
    memset(f, 0, sizeof *f);
    f->kind = GLOW;
    f->n = 1;
    f->v[0] = v;
    f->bias = 6;
    f->uv[0][0] = size * 4;
    f->c[0][0] = r;
    f->c[0][1] = g;
    f->c[0][2] = b;
    shade[nface][0][0] = -1;
    nface++;
}
static void text3(int m, float x, float y, float z, float size, float yaw, const char *s, int bias, float tall) {
    float c = cosf(yaw), n = -sinf(yaw), p = size / 7;
    for (; *s; s++, x += 6 * p * c, z += 6 * p * n)
        for (int j = 0; j < 7; j++)
            for (int i = 0; i < 5; i++) {
                if (!(font[*s - 32][j] >> (4 - i) & 1))
                    continue;
                int e = i;
                while (e < 5 && font[*s - 32][j] >> (4 - e) & 1)
                    e++;
                float a = i * p, b = e * p, t = y - j * p * tall;
                Q(m, (F3){x + a * c, t, z + a * n}, (F3){x + b * c, t, z + b * n},
                  (F3){x + b * c, t - p * tall, z + b * n}, (F3){x + a * c, t - p * tall, z + a * n}, bias);
                i = e;
            }
}
/* the smooth interpolation of a row of the track's stations */
static float cr(float a, float b, float c, float d, float t) {
    return b + 0.5f * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)));
}
static void trackAt(float z, float *o, int *ml, int *mr) {
    int i = 0;
    while (i < nst - 2 && st[i + 1].z <= z)
        i++;
    int a = i ? i - 1 : 0, d = i + 2 < nst ? i + 2 : nst - 1;
    float t = (z - st[i].z) / (st[i + 1].z - st[i].z);
    t = t < 0 ? 0 : t > 1 ? 1 : t;
    for (int k = 0; k < 6; k++)
        o[k] = cr((&st[a].x)[k], (&st[i].x)[k], (&st[i + 1].x)[k], (&st[d].x)[k], t);
    *ml = st[i].ml;
    *mr = st[i].mr;
}
static void track(float step, float tz0, float tz1, float roof, int mroad, int mline, int mverge, int mroof) {
    int prev[12], cur_[12], first = 1, row = 0;
    if (nst < 2)
        return;
    for (float z = st[0].z; z <= st[nst - 1].z + 0.01f; z += step, row++) {
        float o[6];
        int ml, mr;
        trackAt(z, o, &ml, &mr);
        float w = isroad ? 5.2f : 1.0f,
              off[12] = {
                  -o[4] - 45 * steep, -o[4] - 22 * steep, -o[4] - 9 * steep, -o[4], -w, -w + .22f, w - .22f, w, o[5],
                  o[5] + 9 * steep,   o[5] + 22 * steep,  o[5] + 45 * steep};
        float h[12] = {o[2], o[2] * .8f, o[2] * .35f,           o[2] < 0 ? -.4f : .1f, 0,          0,
                       0,    0,          o[3] < 0 ? -.4f : .1f, o[3] * .35f,           o[3] * .8f, o[3]};
        for (int i = 0; i < 12; i++) {
            float n = i < 3 || i > 8 ? rough : i == 3 || i == 8 ? rough * .1f : 0;
            cur_[i] = V(o[0] + off[i] + noise(row, i) * n * .8f, o[1] + h[i] + noise(row + 99, i) * n,
                        z + noise(row, i + 40) * n * .5f);
        }
        if (!first) {
            for (int i = 0; i < 11; i++) {
                int m = i < 3 ? ml : i > 7 ? mr : i == 3 || i == 7 ? mverge : i == 4 || i == 6 ? mline : mroad;
                if (i < 3 || i > 7) {
                    F(m, prev[i], cur_[i], cur_[i + 1], -1, 0);
                    F(m, prev[i], cur_[i + 1], prev[i + 1], -1, 0);
                } else
                    F(m, prev[i], cur_[i], cur_[i + 1], prev[i + 1], i == 4 || i == 6 ? 2 : 0);
            }
            if (isroad && row % 2 == 0) {
                F3 a = pos[prev[5]], b = pos[prev[6]], c = pos[cur_[5]], d = pos[cur_[6]];
                float ax = (a.x + b.x) / 2, cx = (c.x + d.x) / 2, bx = ax + (cx - ax) * .6f,
                      bz = a.z + (c.z - a.z) * .6f, by = a.y + (c.y - a.y) * .6f;
                Q(mline, (F3){ax - .13f, a.y + .02f, a.z}, (F3){bx - .13f, by + .02f, bz},
                  (F3){bx + .13f, by + .02f, bz}, (F3){ax + .13f, a.y + .02f, a.z}, 8);
            }
            if (z > tz0 && z <= tz1) { /* an arch over it */
                int p[5], q[5];
                for (int i = 0; i < 5; i++) {
                    float t = i / 4.0f;
                    F3 a = pos[prev[1]], b = pos[prev[10]], c = pos[cur_[1]], d = pos[cur_[10]];
                    float up = roof * sinf(t * 3.1416f);
                    p[i] = V(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t + up, a.z);
                    q[i] = V(c.x + (d.x - c.x) * t, c.y + (d.y - c.y) * t + up, c.z);
                }
                for (int i = 0; i < 4; i++)
                    F(mroof, p[i], q[i], q[i + 1], p[i + 1], 0);
            }
        }
        memcpy(prev, cur_, sizeof prev);
        first = 0;
    }
}
static float ground(float x, float z) {
    float y = 0;
    for (int i = 0; i < nhill; i++) {
        float dx = (x - hill[i].x) / hill[i].r, dz = (z - hill[i].z) / hill[i].r, d = dx * dx + dz * dz;
        if (d < 1)
            y += hill[i].h * (1 - d) * (1 - d);
    }
    return y;
}
static void field(float x0, float z0, float cell, int nx, int nz, float water) {
    int base = nvtx;
    for (int j = 0; j <= nz; j++)
        for (int i = 0; i <= nx; i++) {
            float x = x0 + i * cell + noise(i, j) * rough, z = z0 + j * cell + noise(i, j + 77) * rough,
                  y = ground(x, z);
            V(x, y < water ? water : y, z);
        }
    for (int j = 0; j < nz; j++)
        for (int i = 0; i < nx; i++) {
            int a = base + j * (nx + 1) + i, b = a + 1, c = a + nx + 1, d = c + 1;
            if (d >= MAXV)
                return;
            int t[2][3] = {{a, c, d}, {a, d, b}};
            for (int k = 0; k < 2; k++) {
                float y = -1e9f;
                for (int q = 0; q < 3; q++)
                    if (pos[t[k][q]].y > y)
                        y = pos[t[k][q]].y;
                int m = band[0].m;
                for (int q = 0; q < nband; q++)
                    if (y > band[q].y)
                        m = band[q].m;
                F(m, t[k][0], t[k][1], t[k][2], -1, 0);
            }
        }
}
static void wall(int m, F3 a, F3 b, F3 c, F3 d, float size) { /* cut in pieces: the textures have no perspective */
    float lu = sqrtf((b.x - a.x) * (b.x - a.x) + (b.y - a.y) * (b.y - a.y) + (b.z - a.z) * (b.z - a.z)),
          lv = sqrtf((d.x - a.x) * (d.x - a.x) + (d.y - a.y) * (d.y - a.y) + (d.z - a.z) * (d.z - a.z));
    int nu = ceilf(lu / size), nv = ceilf(lv / size), base = nvtx;
    for (int j = 0; j <= nv; j++)
        for (int i = 0; i <= nu; i++) {
            float u = (float)i / nu, v = (float)j / nv;
#define MIX(k) ((a.k * (1 - u) + b.k * u) * (1 - v) + (d.k * (1 - u) + c.k * u) * v)
            V(MIX(x), MIX(y), MIX(z));
        }
    for (int j = 0; j < nv; j++)
        for (int i = 0; i < nu; i++) {
            int p = base + j * (nu + 1) + i;
            if (p + nu + 2 >= MAXV)
                return;
            F(m, p, p + 1, p + nu + 2, p + nu + 1, 0);
        }
}
static void makeTextures(void) {
    for (int t = 0; t < MAXTEX; t++)
        for (int y = 0; y < 64; y++)
            for (int x = 0; x < 64; x++) {
                float n = noise(x, y + t * 100), n2 = noise((x + y / 2) / 3 & 31, y / 2 + t * 90),
                      n4 = noise(x / 6, y / 5 + t * 50), r, g, b;
                switch (t) {
                case 0:
                    r = 13 + 5 * n2 + 3 * n;
                    g = 13 + 5 * n2 + 3 * n;
                    b = 6 + 3 * n2;
                    break; /* dry grass */
                case 1: {
                    float k = 10 + 6 * noise((x + y) / 4, (y - x / 3) / 3) + 3 * n;
                    r = k;
                    g = k * .93f;
                    b = k * .7f;
                } break; /* rock */
                case 2:
                    r = 6 + 4 * n2 + 2 * n;
                    g = 13 + 6 * n2 + 4 * n;
                    b = 4 + 2 * n;
                    break; /* leaves */
                case 3:
                    r = 15 + 5 * n2 + 3 * n;
                    g = 9 + 3 * n2 + 2 * n;
                    b = 6 + 2 * n2;
                    break; /* the cave */
                case 4: {
                    int by = y < 34 ? 12 : y < 36 ? 25 : 8;
                    r = by * .8f + n;
                    g = by * .8f + n;
                    b = by * 1.15f + n;
                    if (x < 1)
                        r = g = b = 4;
                } break; /* wall with a rail */
                case 5: {
                    int k = ((x / 8 + y / 4) & 1) ? 9 : 7;
                    if (y % 8 == 0 || (x + (y / 8 & 1) * 8) % 16 == 0)
                        k -= 3;
                    r = k + n;
                    g = k + n;
                    b = k * 1.35f + n;
                } break; /* floor */
                case 6:
                    r = 5 + 2 * n2 + n;
                    g = 4 + n2 + n;
                    b = 5 + 2 * n2 + n;
                    break; /* ceiling */
                case 7: {
                    float d = fabsf(x - 32.0f) / 32,
                          l = (((x + y) / 3 % 3) && ((x - y + 64) / 3 % 3)) ? (1 - d) * 26 : 3;
                    r = l * .9f + 2;
                    g = l * .95f + 2;
                    b = l + 2;
                } break; /* light through a grid */
                case 8: {
                    float d = fabsf(x - 32.0f), l = d < 4 + y * .35f ? 22 - y * .22f : 7;
                    if (((x + y) / 4 + (x - y + 64) / 4) & 1)
                        l *= .72f;
                    r = l;
                    g = l * .85f;
                    b = l * .7f;
                    if (x < 3 || x > 60 || y < 3)
                        r = g = b = 16;
                } break; /* the door */
                case 9: {
                    float dx = fabsf(x - 32.0f + 5 * sinf(y * .14f)),
                          l = dx < 12 - 5 * fabsf(sinf(y * .1f)) ? 24 - dx + 4 * n4 : 4;
                    if (x < 3 || x > 60)
                        l = 15;
                    r = l * .92f;
                    g = l;
                    b = l * .95f;
                } break; /* the statue */
                case 10:
                    r = 12 + n;
                    g = 7 + n;
                    b = 6 + n;
                    if (y % 32 < 3)
                        r += 6, g += 3;
                    break; /* pipes */
                default:
                    r = g = b = 28 + n;
                }
                int R = r < 0 ? 0 : r > 31 ? 31 : r, G = g < 0 ? 0 : g > 31 ? 31 : g, B = b < 0 ? 0 : b > 31 ? 31 : b;
                tex[t][y * 64 + x] = RGB(R, G, B);
            }
}
static void finish(void) { /* light into the faces; smooth: the mean of all faces of the same material at a corner */
    static float sum[MAXV];
    static int cnt[MAXV];
    memset(sum, 0, sizeof sum);
    memset(cnt, 0, sizeof cnt);
    for (int i = 0; i < nface; i++)
        if (face[i].kind != GLOW && face[i].kind != LAND)
            for (int k = 0; k < face[i].n; k++) {
                sum[face[i].v[k]] += shade[i][k][0];
                cnt[face[i].v[k]]++;
            }
    for (int i = 0; i < nface; i++) {
        if (face[i].kind == GLOW || face[i].kind == LAND || face[i].kind == LEVEL)
            continue;
        int m = face[i].c[0][0];
        if (m == 254) {
            for (int k = 0; k < 4; k++)
                for (int j = 0; j < 3; j++) {
                    float c = shade[i][k][j];
                    face[i].c[k][j] = c < 0 ? 0 : c > 255 ? 255 : c;
                }
            continue;
        }
        for (int k = 0; k < 4; k++) {
            int v = face[i].v[k];
            float l = smooth && k < face[i].n ? sum[v] / cnt[v] : shade[i][0][0];
            for (int j = 0; j < 3; j++) {
                float c = (m == 255 ? 255 : mat[m].c[j]) * l;
                face[i].c[k][j] = c > 255 ? 255 : c;
            }
        }
    }
}

/* The release's camera: a few keys (tools/camera_keys.py) and the natural cubic through them, laid out as path points;
 * '-' in the file is a cut. */
static int keysIn(FILE *f) {
    static Key k[1024];
    int n = 0, more = 1;
    char l[256];
    while (more) {
        more = fgets(l, sizeof l, f) != 0;
        if (more && l[0] == '#')
            continue;
        if (more && l[0] != '-') {
            Key q;
            if (sscanf(l, "%f%f%f%f%f%f%f", &q.t, &q.x, &q.y, &q.z, &q.yaw, &q.pitch, &q.roll) == 7) {
                if (n == 1024 || (n && q.t <= k[n - 1].t))
                    return 0;
                k[n++] = q;
            }
            continue;
        }
        static double m[1024][6], u[1024];
        memset(m, 0, sizeof m);
        u[0] = 0;
        for (int i = 1; i < n; i++)
            for (int j = 3; j < 6; j++)
                (&k[i].x)[j] -= 360 * roundf(((&k[i].x)[j] - (&k[i - 1].x)[j]) / 360);
        for (int i = 1; i < n - 1; i++) { /* second derivatives, Thomas */
            double a = k[i].t - k[i - 1].t, b = k[i + 1].t - k[i].t, p = 2 * (a + b) - a * u[i - 1];
            u[i] = b / p;
            for (int j = 0; j < 6; j++) {
                double y = (&k[i].x)[j];
                m[i][j] = (6 * (((&k[i + 1].x)[j] - y) / b - (y - (&k[i - 1].x)[j]) / a) - a * m[i - 1][j]) / p;
            }
        }
        for (int i = n - 2; i > 0; i--)
            for (int j = 0; j < 6; j++)
                m[i][j] -= u[i] * m[i + 1][j];
        for (int i = 0; i < n; i++) {
            double h = i < n - 1 ? k[i + 1].t - k[i].t : 0;
            int s = h > 0 ? (int)ceil(h / .08) : 1;
            for (int z = 0; z < s; z++) {
                if (scene.npath == 1024)
                    return 0;
                Key *o = &scene.path[scene.npath++];
                double b = (double)z / s, a = 1 - b;
                *o = k[i];
                if (!z)
                    continue;
                o->t = k[i].t + h * b;
                for (int j = 0; j < 6; j++)
                    (&o->x)[j] = a * (&k[i].x)[j] + b * (&k[i + 1].x)[j] +
                                 ((a * a * a - a) * m[i][j] + (b * b * b - b) * m[i + 1][j]) * h * h / 6;
            }
        }
        n = 0;
    }
    return scene.npath > 0;
}
int loadScene(const char *path) {
    FILE *f = fopen(path, "r");
    char b[512], w[32], a[32], a2[32], a3[32], a4[32];
    float v[10];
    static int once;
    float roofz0 = 1, roofz1 = 0, roofh = 0;
    if (!f)
        return 0;
    if (!once) {
        for (int i = 0; i < 4096 + 1024; i++)
            sine[i] = lrint(sin(i * M_PI / 2048) * 16384);
        makeTextures();
        once = 1;
    }
    memset(&scene, 0, sizeof scene);
    sceneFalls(-1);
    nfall = nvtx = nface = nflat = nmat = nst = nhill = nband = errors = 0;
    voxelReset();
    smooth = 0;
    unlit = 0;
    lens = 160;
    sunOn = 0;
    rough = 0;
    steep = 1;
    isroad = 1;
    ambient = .4f;
    light[0] = .5f;
    light[1] = .75f;
    light[2] = -.43f;
    pairs = 0;
    fognear = 40 * ONE;
    fogfar = 160 * ONE;
    dropnear = 0;
    splitnear = 0;
    nnode = 0;
    nsheet = sheetused = nlit = 0;
    ntilecolors = tilehazy = tinted = 0;
    cloudwide = cloudrows = cloudused = nspot = 0;
    rows0 = cols0 = 0;
    rows1 = H;
    cols1 = W;
    const char *n = strrchr(path, '/');
    snprintf(scene.name, 32, "%s", n ? n + 1 : path);
    for (int ln = 1; fgets(b, sizeof b, f); ln++) {
        char *h = strchr(b, '#');
        if (h)
            *h = 0;
        if (sscanf(b, "%31s", w) != 1)
            continue;
        const char *p = strstr(b, w) + strlen(w);
        int ok = 1;
        s32 before = nface;
        memset(v, 0, sizeof v);
#define NUM(k)                                                                                                         \
    sscanf(p, "%f%f%f%f%f%f%f%f%f%f", v, v + 1, v + 2, v + 3, v + 4, v + 5, v + 6, v + 7, v + 8, v + 9) >= (k)
#define MATNUM(k)                                                                                                      \
    sscanf(p, "%31s%f%f%f%f%f%f%f%f%f%f", a, v, v + 1, v + 2, v + 3, v + 4, v + 5, v + 6, v + 7, v + 8, v + 9) >=      \
        (k) + 1
#define RAD(x) ((x) * (float)M_PI / 180)
        if (!strcmp(w, "kind")) {
            sscanf(p, "%31s", a);
            scene.kind = !strcmp(a, "world") ? WORLD : !strcmp(a, "voxel") ? VOXEL : !strcmp(a, "swirl") ? SWIRL : CARD;
        } else if (!strcmp(w, "time")) {
            ok = NUM(2);
            scene.t0 = v[0];
            scene.t1 = v[1];
        } else if (!strcmp(w, "sky")) {
            ok = NUM(3);
            for (int i = 0; i < 3; i++)
                sky[i] = v[i];
        } else if (!strcmp(w, "fog")) {
            ok = NUM(2);
            fognear = v[0] * ONE;
            fogfar = v[1] * ONE;
        } else if (!strcmp(w, "light")) {
            ok = NUM(4);
            float l = sqrtf(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);
            for (int i = 0; i < 3; i++)
                light[i] = v[i] / l;
            ambient = v[3];
        } else if (!strcmp(w, "smooth"))
            smooth = 1;
        else if (!strcmp(w, "lens")) {
            ok = NUM(1);
            lens = lrintf(160 / tanf(RAD(v[0]) / 2));
        } /* degrees across */
        else if (!strcmp(w, "unlit")) {
            ok = NUM(1);
            unlit = v[0];
        } else if (!strcmp(w, "sun") || !strcmp(w, "sunat")) {
            ok = NUM(3);
            sunAt = w[3] != 0;
            scene.sun0 = v[3];
            scene.sun1 = v[4] ? v[4] : 1e9f;
            sun = (Vec){v[0] * ONE, v[1] * ONE, v[2] * ONE};
        } else if (!strcmp(w, "rough")) {
            ok = NUM(1);
            rough = v[0];
        } else if (!strcmp(w, "steep")) {
            ok = NUM(1);
            steep = v[0];
        } else if (!strcmp(w, "noroad"))
            isroad = 0;
        else if (!strcmp(w, "mat")) {
            ok = MATNUM(3) && nmat < 128;
            if (ok) {
                Mat *m = &mat[nmat++];
                snprintf(m->name, 16, "%s", a);
                m->c[0] = v[0];
                m->c[1] = v[1];
                m->c[2] = v[2];
                m->tex = v[4] > 0 ? (int)v[3] : -1;
                m->scale = v[4];
            }
        } else if (!strcmp(w, "st")) {
            ok = sscanf(p, "%f%f%f%f%f%f%f%31s%31s", v, v + 1, v + 2, v + 3, v + 4, v + 5, v + 6, a, a2) == 9 &&
                 nst < 64;
            if (ok) {
                memcpy(&st[nst].z, v, 7 * sizeof(float));
                st[nst].ml = findmat(a);
                st[nst++].mr = findmat(a2);
            }
        } else if (!strcmp(w, "roof")) {
            ok = NUM(3);
            roofz0 = v[0];
            roofz1 = v[1];
            roofh = v[2];
        } else if (!strcmp(w, "track")) {
            ok = sscanf(p, "%f%31s%31s%31s%31s", v, a, a2, a3, a4) == 5;
            if (ok)
                track(v[0], roofz0, roofz1, roofh, findmat(a), findmat(a2), findmat(a3), findmat(a4));
        } else if (!strcmp(w, "hill")) {
            ok = NUM(4) && nhill < 96;
            if (ok) {
                hill[nhill].x = v[0];
                hill[nhill].z = v[1];
                hill[nhill].r = v[2];
                hill[nhill++].h = v[3];
            }
        } else if (!strcmp(w, "band")) {
            ok = MATNUM(1) && nband < 8;
            if (ok) {
                band[nband].m = findmat(a);
                band[nband++].y = v[0];
            }
        } else if (!strcmp(w, "field")) {
            ok = NUM(6);
            if (ok)
                field(v[0], v[1], v[2], v[3], v[4], v[5]);
        } else if (!strcmp(w, "poly")) { /* MATERIAL BIAS then the corners x y z: three or four, or up to 16 of a flat
                                            shape on the ground */
            float c[48];
            int b_, n_ = 0, at_ = 0, q;
            ok = sscanf(p, "%31s%d%n", a, &b_, &at_) == 2;
            p += at_;
            while (ok && n_ < 48 && sscanf(p, "%f%n", &c[n_], &q) == 1) {
                p += q;
                n_++;
            }
            ok = ok && n_ >= 9 && n_ % 3 == 0;
            if (ok)
                polygon(findmat(a), c, n_ / 3, b_);
        } else if (!strcmp(w, "shaded")) { /* BIAS, then three or four corners x y z r g b: a face with a colour of its
                                              own at every corner */
            float c[24];
            int b_, n_ = 0, at_ = 0, q;
            ok = sscanf(p, "%d%n", &b_, &at_) == 1;
            p += at_;
            while (ok && n_ < 24 && sscanf(p, "%f%n", &c[n_], &q) == 1) {
                p += q;
                n_++;
            }
            ok = ok && (n_ == 18 || n_ == 24);
            n_ /= 6;
            if (ok && nface < MAXF) {
                int k[4] = {0, 0, 0, -1};
                for (int i = 0; i < n_; i++)
                    k[i] = V(c[i * 6], c[i * 6 + 1], c[i * 6 + 2]);
                Face *g = &face[nface];
                memset(g, 0, sizeof *g);
                g->n = n_;
                g->kind = FLAT;
                g->bias = b_;
                ((u8 *)g->c)[0] = 254;
                for (int i = 0; i < n_; i++) {
                    g->v[i] = k[i];
                    for (int j = 0; j < 3; j++)
                        shade[nface][i][j] = c[i * 6 + 3 + j];
                }
                nface++;
            }
        } else if (!strcmp(w, "shine")) {
            ok = NUM(3) && nlit < MAXLIT;
            if (ok)
                litlamp[nlit++] = (Vec){v[0] * ONE, v[1] * ONE, v[2] * ONE};
        } else if (!strcmp(w, "pairs")) {
            pairs = 1;
            rows0 = 0;
            rows1 = H / 2;
        } /* after `rows` */
        else if (!strcmp(w, "rows")) {
            ok = NUM(2);
            rows0 = v[0] < 0 ? 0 : v[0];
            rows1 = v[1] > H ? H : v[1];
            cols0 = v[2] < 0 ? 0 : v[2];
            cols1 = v[3] > 0 && v[3] < W ? v[3] : W;
            ok = ok && cols0 <= W;
        } else if (!strcmp(w, "sheet")) { /* NAME W H: a texture from build/sheets/NAME.raw, 15 bits */
            int sw, sh, k = 0;
            char q[80];
            ok = sscanf(p, "%23s%d%d", a, &sw, &sh) == 3 && nsheet < MAXSHEET && sw > 0 && sh > 0 && sw <= 256 &&
                 sh <= 256 && !(sw & (sw - 1)) && !(sh & (sh - 1)) && sheetused + sw * sh <= SHEETTEXELS;
            if (ok) {
                u16 *to = sheettex + sheetused;
                snprintf(q, sizeof q, "build/sheets/%s.raw", a);
                FILE *g = fopen(q, "rb");
                int got = g && fread(to, 2, sw * sh, g) == (size_t)(sw * sh);
                if (g)
                    fclose(g);
                if (!got) {
                    fprintf(stderr, "%s: no %s, or it is too short\n", scene.name, q);
                    for (int i = 0; i < sw * sh; i++)
                        to[i] = RGB(12, 12, 12);
                    errors++;
                }
                while (1 << k < sw)
                    k++;
                snprintf(sheetname[nsheet], 24, "%s", a);
                sheet[nsheet++] = (Sheet){to, k, 0, sh - 1};
                sheetused += sw * sh;
            }
        } else if (!strcmp(
                       w,
                       "palette")) { /* NAME N: up to 128 colours from build/sheets/NAME.pal, for the scene's `tile`s */
            int n_;
            char q[80];
            char hz[8] = "";
            ok = sscanf(p, "%23s%d%7s", a, &n_, hz) >= 2 && (!hz[0] || !strcmp(hz, "haze")) && n_ > 0 && n_ <= 128;
            snprintf(q, sizeof q, "build/sheets/%s.pal", a);
            FILE *g = ok ? fopen(q, "rb") : 0;
            ok = g && fread(tilecolors, 2, n_, g) == (size_t)n_;
            if (g)
                fclose(g);
            ntilecolors = ok ? n_ : 0;
            tilehazy = hz[0] ? FOGGY : 0;
        } else if (!strcmp(w, "tile")) { /* NAME W H: like sheet, but a byte for a texel, build/sheets/NAME.t8, into the
                                            palette */
            int sw, sh, k = 0;
            char q[80];
            ok = sscanf(p, "%23s%d%d", a, &sw, &sh) == 3 && nsheet < MAXSHEET && sw >= 16 && sh > 0 && sw <= 256 &&
                 sh <= 256 && !(sw & (sw - 1)) && !(sh & (sh - 1)) && sheetused + sw * sh / 2 <= SHEETTEXELS;
            if (ok) {
                u16 *to = sheettex + sheetused;
                snprintf(q, sizeof q, "build/sheets/%s.t8", a);
                FILE *g = fopen(q, "rb");
                ok = g && fread(to, 1, sw * sh, g) == (size_t)(sw * sh);
                if (g)
                    fclose(g);
                while (1 << k < sw)
                    k++;
                snprintf(sheetname[nsheet], 24, "%s", a);
                sheet[nsheet++] = (Sheet){to, k | LOW | tilehazy, 0, sh - 1};
                sheetused += (sw * sh + 1) / 2;
            }
        } else if (!strcmp(
                       w,
                       "pane")) { /* SHEET BIAS, then four corners x y z u v, u and v in texels of the sheet, 0..255 */
            int b_, at_ = 0, q, k = 0;
            float c[20];
            ok = sscanf(p, "%23s%d%n", a, &b_, &at_) == 2;
            p += at_;
            for (int i = 0; ok && i < 20; i++) {
                ok = sscanf(p, "%f%n", &c[i], &q) == 1;
                p += q;
                if (i % 5 > 2 && (c[i] < 0 || c[i] > 255))
                    ok = 0;
            }
            while (ok && k < nsheet && strcmp(sheetname[k], a))
                k++;
            if (ok && k == nsheet) {
                fprintf(stderr, "%s: no sheet %s\n", scene.name, a);
                ok = 0;
            }
            if (ok && nface < MAXF) {
                Q(0, (F3){c[0], c[1], c[2]}, (F3){c[5], c[6], c[7]}, (F3){c[10], c[11], c[12]},
                  (F3){c[15], c[16], c[17]}, b_);
                Face *g = &face[nface - 1];
                g->kind = TEXTURED;
                g->tex = MAXTEX + k;
                ((u8 *)g->c)[0] = 255;
                for (int i = 0; i < 4; i++) {
                    g->uv[i][0] = lrintf(c[i * 5 + 3]);
                    g->uv[i][1] = lrintf(c[i * 5 + 4]);
                    shade[nface - 1][i][0] = 1;
                }
            }
        } else if (!strcmp(w, "lit")) { /* SHEET BIAS, then four corners x y z u v light: a pane with a light (0 to 255)
                                           of its own at every corner */
            int b_, at_ = 0, q, k = 0;
            float c[24];
            ok = sscanf(p, "%23s%d%n", a, &b_, &at_) == 2;
            p += at_;
            for (int i = 0; ok && i < 24; i++) {
                ok = sscanf(p, "%f%n", &c[i], &q) == 1;
                p += q;
                if (i % 6 > 2 && (c[i] < 0 || c[i] > 255))
                    ok = 0;
            }
            while (ok && k < nsheet && strcmp(sheetname[k], a))
                k++;
            if (ok && k == nsheet) {
                fprintf(stderr, "%s: no sheet %s\n", scene.name, a);
                ok = 0;
            }
            if (ok && nface < MAXF) {
                Q(0, (F3){c[0], c[1], c[2]}, (F3){c[6], c[7], c[8]}, (F3){c[12], c[13], c[14]},
                  (F3){c[18], c[19], c[20]}, b_);
                Face *g = &face[nface - 1];
                g->kind = TEXTURED;
                g->tex = MAXTEX + k;
                ((u8 *)g->c)[0] = 254;
                for (int i = 0; i < 4; i++) {
                    g->uv[i][0] = lrintf(c[i * 6 + 3]);
                    g->uv[i][1] = lrintf(c[i * 6 + 4]);
                    shade[nface - 1][i][0] = c[i * 6 + 5];
                    shade[nface - 1][i][1] = shade[nface - 1][i][2] = 0;
                }
            }
        } else if (!strcmp(w, "tinted")) { /* like lit, with a colouring (32 for each sixteen of the palette) at each
                                              corner behind its light */
            int b_, at_ = 0, q, k = 0;
            float c[28];
            ok = sscanf(p, "%23s%d%n", a, &b_, &at_) == 2;
            p += at_;
            for (int i = 0; ok && i < 28; i++) {
                ok = sscanf(p, "%f%n", &c[i], &q) == 1;
                p += q;
            }
            while (ok && k < nsheet && strcmp(sheetname[k], a))
                k++;
            if (ok && k < nsheet && nface < MAXF) {
                Q(0, (F3){c[0], c[1], c[2]}, (F3){c[7], c[8], c[9]}, (F3){c[14], c[15], c[16]},
                  (F3){c[21], c[22], c[23]}, b_);
                Face *g = &face[nface - 1];
                g->kind = TEXTURED;
                g->tex = MAXTEX + k;
                ((u8 *)g->c)[0] = 254;
                tinted = 1;
                for (int i = 0; i < 4; i++) {
                    g->uv[i][0] = lrintf(c[i * 7 + 3]);
                    g->uv[i][1] = lrintf(c[i * 7 + 4]);
                    shade[nface - 1][i][0] = c[i * 7 + 5];
                    shade[nface - 1][i][1] = lrintf(c[i * 7 + 6] / 16) * 16; /* half colourings: 4 bits in the ROM */
                    shade[nface - 1][i][2] = 0;
                }
            }
        } else if (!strcmp(w, "level")) { /* SHEET Y X0 X1 Z0 Z1 U0 U1 V0 V1 LIGHT: a level rectangle whose texture
                                             repeats, u 0..65535 along x, v along z. For a camera that never turns:
                                             src/wall.h. Tiles in 8 bits only */
            int k = 0;
            float c[10];
            ok = sscanf(p, "%23s%f%f%f%f%f%f%f%f%f%f", a, c, c + 1, c + 2, c + 3, c + 4, c + 5, c + 6, c + 7, c + 8,
                        c + 9) == 11;
            while (ok && k < nsheet && strcmp(sheetname[k], a))
                k++;
            if (ok)
                ok = k < nsheet && sheet[k].wide & LOW && c[1] < c[2] && c[3] < c[4] && c[5] >= 0 && c[6] >= 0 &&
                     c[7] >= 0 && c[8] >= 0;
            if (ok && nface < MAXF) {
                Q(0, (F3){c[1], c[0], c[3]}, (F3){c[2], c[0], c[3]}, (F3){c[2], c[0], c[4]}, (F3){c[1], c[0], c[4]}, 0);
                Face *g = &face[nface - 1];
                g->kind = LEVEL;
                g->tex = MAXTEX + k;
                memset(g->c, 0, sizeof g->c);
                g->c[0][0] = c[9];
                for (int i = 0; i < 4; i++) {
                    int n = lrintf(c[5 + i]);
                    ((u8 *)g->uv)[i * 2] = n >> 8;
                    ((u8 *)g->uv)[i * 2 + 1] = n;
                }
            }
        } else if (!strcmp(w, "node")) { /* x y z r g b: a corner with a colour, for `tri`; they are numbered from 0 */
            ok = NUM(6) && nnode < MAXV;
            if (ok) {
                node[nnode].v = V(v[0], v[1], v[2]);
                for (int j = 0; j < 3; j++)
                    node[nnode].c[j] = v[3 + j];
                nnode++;
            }
        } else if (!strcmp(w, "tri")) { /* BIAS and three nodes */
            int q[4];
            ok = sscanf(p, "%d%d%d%d", q, q + 1, q + 2, q + 3) == 4;
            for (int i = 1; ok && i < 4; i++)
                ok = q[i] >= 0 && q[i] < nnode;
            if (ok && nface < MAXF) {
                F(0, node[q[1]].v, node[q[2]].v, node[q[3]].v, -1, q[0]);
                Face *g = &face[nface - 1];
                g->kind = FLAT;
                ((u8 *)g->c)[0] = 254;
                for (int i = 0; i < 3; i++)
                    for (int j = 0; j < 3; j++)
                        shade[nface - 1][i][j] = node[q[i + 1]].c[j];
            }
        } else if (!strcmp(w, "spot")) {
            ok = NUM(4) && nspot < MAXV && v[3] >= 0 && v[3] < 256;
            if (ok) {
                spot[nspot].v = V(v[0], v[1], v[2]);
                spot[nspot++].light = v[3];
            }
        } /* x y z light: a corner of the land; numbered from 0 */
        else if (!strcmp(w, "land")) { /* BIAS r g b and three or four spots: one colour, under the clouds */
            int q[5], c[3], n = sscanf(p, "%d%d%d%d%d%d%d%d", q, c, c + 1, c + 2, q + 1, q + 2, q + 3, q + 4) - 4;
            ok = n == 3 || n == 4;
            for (int i = 1; ok && i <= n; i++)
                ok = q[i] >= 0 && q[i] < nspot;
            if (ok && nface < MAXF) {
                F(0, spot[q[1]].v, spot[q[2]].v, spot[q[3]].v, n == 4 ? spot[q[4]].v : -1, q[0]);
                Face *g = &face[nface - 1];
                g->kind = LAND;
                for (int i = 0; i < 3; i++)
                    g->c[0][i] = c[i];
                for (int i = 0; i < n; i++)
                    g->uv[i][0] = spot[q[i + 1]].light;
            }
        } else if (!strcmp(w, "clouds")) {
            ok = NUM(6) && v[0] >= 2 && v[1] >= 2 && v[0] * v[1] <= CLOUDMAX;
            if (ok) {
                cloudwide = v[0];
                cloudrows = v[1];
                for (int i = 0; i < 4; i++)
                    scene.cloud[i] = lrintf(v[2 + i] * (i < 2 ? ONE : ONE * 256 / 59.94f));
            }
        } /* WIDE ROWS x z of its corner when the scene starts, then how far it drifts in a second; the light follows in
             lines of `shadow` */
        else if (!strcmp(w, "shadow")) {
            int q, c;
            while (ok && sscanf(p, "%d%n", &c, &q) == 1) {
                p += q;
                ok = cloudused < cloudwide * cloudrows && c >= 0 && c < 256;
                if (ok)
                    cloudlight[cloudused++] = c;
            }
        } else if (!strcmp(w, "drop")) {
            ok = NUM(1);
            dropnear = v[0] != 0;
        } else if (!strcmp(w, "split")) {
            ok = NUM(1);
            splitnear = v[0] * ONE;
        } else if (!strcmp(w, "later")) {
            ok = NUM(1) && scene.nlate < MOSTLATE && (!scene.nlate || v[0] > scene.late[scene.nlate - 1]);
            if (ok) {
                scene.late[scene.nlate] = v[0];
                scene.nearly[scene.nlate++] = nface;
            }
        } /* SECONDS: all faces after this line are drawn from then on only; again with a later time for more */
        else if (!strcmp(w, "until")) {
            ok = NUM(1) && !nflat;
            scene.until = v[0];
            scene.nuntil = nface;
        } /* SECONDS: all faces before this line are drawn up to then only. Not together with `flat` */
        else if (!strcmp(w, "fall")) {
            ok = NUM(5) && v[0] >= 1 && v[0] <= nface && v[1] >= 1 && nfall < MOSTFALLS;
            if (ok)
                fall[nfall++] = (Fall){nface - (s32)v[0], v[0], v[1], v[2], v[3], v[4]};
        } /* N PERIOD PHASE PUSH PULL: the last N faces fall, see scene.h. Their corners must be their own */
        else if (!strcmp(w, "flat"))
            nflat = nface;              /* all faces before this line lie on the ground */
        else if (!strcmp(w, "tiles")) { /* MATERIAL BIAS x0 z0 x1 z1 y SIZE: tiles, since large faces sort badly */
            int b_;
            float c[6];
            ok = sscanf(p, "%31s%d%f%f%f%f%f%f", a, &b_, c, c + 1, c + 2, c + 3, c + 4, c + 5) == 8 && c[5] > .5f;
            if (ok) {
                int m = findmat(a);
                for (float x = c[0]; x < c[2] - .01f; x += c[5])
                    for (float z = c[1]; z < c[3] - .01f; z += c[5]) {
                        float x1 = fminf(x + c[5], c[2]), z1 = fminf(z + c[5], c[3]);
                        Q(m, (F3){x, c[4], z}, (F3){x, c[4], z1}, (F3){x1, c[4], z1}, (F3){x1, c[4], z}, b_);
                    }
            }
        } else if (!strcmp(w, "box")) {
            ok = MATNUM(6);
            if (ok)
                box(findmat(a), v[0], v[1], v[2], v[3], v[4], v[5], RAD(v[6]), v[7], v[8] ? v[8] : 1);
        } else if (!strcmp(w, "wall")) {
            ok = MATNUM(6);
            if (ok)
                wall(findmat(a), (F3){v[0], v[4], v[1]}, (F3){v[2], v[4], v[3]}, (F3){v[2], v[5], v[3]},
                     (F3){v[0], v[5], v[1]}, v[6] ? v[6] : 2);
        } else if (!strcmp(w, "floor")) {
            ok = MATNUM(5);
            if (ok)
                wall(findmat(a), (F3){v[0], v[4], v[1]}, (F3){v[2], v[4], v[1]}, (F3){v[2], v[4], v[3]},
                     (F3){v[0], v[4], v[3]}, v[5] ? v[5] : 2);
        } else if (!strcmp(w, "glow")) {
            ok = NUM(7);
            if (ok)
                glow(v[0], v[1], v[2], v[3], v[4], v[5], v[6]);
        } else if (!strcmp(w, "lamp")) {
            ok = MATNUM(4);
            if (ok) {
                int m = findmat(a);
                box(m, v[0], v[1], v[2], .28f, 7, .28f, 0, 0, .7f);
                box(m, v[0] + v[3] * .9f, v[1] + 6.9f, v[2], 2, .22f, .3f, 0, 0, 1);
                if (v[4])
                    glow(v[0] + v[3] * 1.7f, v[1] + 6.8f, v[2], 1.6f, 255, 190, 150);
            }
        } else if (!strcmp(w, "stop")) {
            ok = NUM(4);
            if (ok) {
                int r = findmat("red"), wh = findmat("white"), pole = findmat("pole");
                float c = cosf(RAD(v[3])), s = -sinf(RAD(v[3]));
                box(pole, v[0], v[1], v[2], .12f, 2.6f, .12f, 0, 0, 1);
                for (int k = 0; k < 2; k++) {
                    int o[8];
                    float R = k ? .72f : .82f;
                    for (int i = 0; i < 8; i++) {
                        float q = (i + .5f) * M_PI / 4;
                        o[i] = V(v[0] + cosf(q) * R * c, v[1] + 3 + sinf(q) * R, v[2] + cosf(q) * R * s);
                    }
                    for (int i = 1; i < 7; i += 2)
                        F(k ? r : wh, o[0], o[i], o[i + 1], i + 2 < 8 ? o[i + 2] : -1, 4 + k * 4);
                }
                text3(wh, v[0] - .56f * c, v[1] + 3.22f, v[2] - .56f * s, .38f, RAD(v[3]), "STOP", 12, 1);
            }
        } else if (!strcmp(w, "text")) {
            char s[32];
            int b_ = 12;
            float tall = 1;
            ok = sscanf(p, "%31s%f%f%f%f%f%31s%d%f", a, v, v + 1, v + 2, v + 3, v + 4, s, &b_, &tall) >= 7;
            if (ok)
                text3(findmat(a), v[0], v[1], v[2], v[3], RAD(v[4]), s, b_, tall);
        } else if (!strcmp(w, "chevron")) {
            ok = NUM(5);
            if (ok) {
                int y = findmat("white"), k = findmat("black");
                float c = cosf(RAD(v[4])), s = -sinf(RAD(v[4])), L = v[3], hh = L * .3f;
                /* clang-format off */
#define P(u, t) (F3){ v[0] + (u) * c, v[1] + .5f + (t), v[2] + (u) * s }
                /* clang-format on */
                Q(y, P(0, 0), P(L, 0), P(L, hh), P(0, hh), 2);
                for (int i = 0; i < 4; i++) {
                    float u = (i + .35f) * L / 4.3f, d = L / 9;
                    Q(k, P(u + d, 0), P(u + 2 * d, 0), P(u + d, hh / 2), P(u, hh / 2), 6);
                    Q(k, P(u, hh / 2), P(u + d, hh / 2), P(u + 2 * d, hh), P(u + d, hh), 6);
                }
                box(k, v[0] + L * .15f * c, v[1], v[2] + L * .15f * s, .15f, .5f, .15f, 0, 0, 1);
                box(k, v[0] + L * .85f * c, v[1], v[2] + L * .85f * s, .15f, .5f, .15f, 0, 0, 1);
            }
        } else if (!strcmp(w, "palm")) {
            ok = sscanf(p, "%31s%31s%f%f%f%f%f", a, a2, v, v + 1, v + 2, v + 3, v + 4) >= 6;
            if (ok) {
                int t = findmat(a), l = findmat(a2);
                float hh = v[3], lean = v[4];
                box(t, v[0], v[1], v[2], hh * .1f, hh * .5f, hh * .1f, 0, lean * .35f, .8f);
                box(t, v[0] + lean * .35f, v[1] + hh * .5f, v[2], hh * .08f, hh * .5f, hh * .08f, 0, lean * .65f, .7f);
                float x = v[0] + lean, y = v[1] + hh, z = v[2], r = hh * .42f;
                for (int i = 0; i < 8; i++) {
                    float q = i * M_PI / 4 + noise(i, (int)(v[0] * 9)) * .3f, d = .28f;
                    int o = V(x, y, z), e = V(x + cosf(q - d) * r * .6f, y + r * .22f, z + sinf(q - d) * r * .6f),
                        g = V(x + cosf(q + d) * r * .6f, y + r * .18f, z + sinf(q + d) * r * .6f),
                        t_ = V(x + cosf(q) * r, y - r * .35f, z + sinf(q) * r);
                    F(l, o, e, t_, g, 2);
                }
            }
        } else if (!strcmp(w, "temple")) {
            ok = MATNUM(5);
            if (ok) {
                int m = findmat(a);
                float s = v[3], y = RAD(v[4]), c = cosf(y), n_ = sinf(y);
                box(m, v[0], v[1], v[2], 13 * s, .8f * s, 9 * s, y, 0, 1);
                for (int i = 0; i < 8; i++) {
                    float lx = (i % 4 * 3.6f - 5.4f) * s, lz = (i / 4 * 6 - 3) * s;
                    box(m, v[0] + lx * c + lz * n_, v[1] + .8f * s, v[2] - lx * n_ + lz * c, 1 * s, 6 * s, 1 * s, y, 0,
                        .85f);
                }
                box(m, v[0], v[1] + 6.8f * s, v[2], 13 * s, 1 * s, 9 * s, y, 0, 1);
                int o[6];
                for (int i = 0; i < 6; i++) {
                    float lx = (i % 3 - 1) * 6.8f * s, lz = (i / 3 * 9 - 4.5f) * s,
                          ly = (7.8f + (i % 3 == 1 ? 2.2f : 0)) * s;
                    o[i] = V(v[0] + lx * c + lz * n_, v[1] + ly, v[2] - lx * n_ + lz * c);
                }
                F(m, o[0], o[1], o[2], -1, 0);
                F(m, o[3], o[4], o[5], -1, 0);
                F(m, o[0], o[1], o[4], o[3], 0);
                F(m, o[1], o[2], o[5], o[4], 0);
            }
        } else if (!strcmp(w, "torii")) {
            ok = MATNUM(4);
            if (ok) {
                int m = findmat(a);
                float s = v[3];
                for (int i = -1; i < 2; i += 2)
                    box(m, v[0] + i * 1.7f * s, v[1], v[2], .35f * s, 4 * s, .35f * s, 0, -i * .2f * s, 1);
                box(m, v[0], v[1] + 3 * s, v[2], 4 * s, .25f * s, .3f * s, 0, 0, 1);
                box(m, v[0], v[1] + 4 * s, v[2], 5 * s, .35f * s, .5f * s, 0, 0, 1.08f);
            }
        } else if (!strcmp(w, "fadeout")) {
            if (endfade)
                scene.t1 = scene.still1 = FADE_END, scene.dims = 1;
        } /* after `time` and `still`: with the ending that fades the picture stays, and goes dark with the music */
        else if (!strcmp(w, "typed")) {
            int at_ = 0, q;
            float f;
            ok = sscanf(p, "%f%f%n", &scene.typed0, &scene.typedstep, &at_) == 2 && scene.typedstep > 0;
            p += at_;
            scene.ntyped = 0;
            while (ok && scene.ntyped < 64 && sscanf(p, "%f%n", &f, &q) == 1) {
                p += q;
                ok = f >= 0 && f <= W;
                scene.typed[scene.ntyped++] = f;
            }
            ok = ok && scene.ntyped > 1 && scene.typed[0] < H;
        } else if (!strcmp(w, "still")) {
            ok = sscanf(p, "%31s%f%f", a, v, v + 1) == 3;
            char q[64];
            snprintf(q, 64, "build/stills/%s.raw", a);
            FILE *g = ok ? fopen(q, "rb") : 0;
            if (g) {
                if (fread(still, 2, W * H, g) == W * H) {
                    scene.still0 = v[0];
                    scene.still1 = v[1];
                }
                nunder = fread(under, 2 * W, H, g);
                fclose(g);
            }
        } else if (!strcmp(w, "path")) { /* a solved camera, one line for a picture: time x y z yaw pitch roll */
            char q[64];
            ok = sscanf(p, "%31s", a) == 1;
            snprintf(q, 64, "scenes/%s", a);
            FILE *g = 0;
            char *dot = strrchr(q, '.');
            Key k;
            scene.npath = 0;
            if (ok && !fitted && dot && !strcmp(dot, ".path")) {
                strcpy(dot, ".keys");
                g = fopen(q, "r");
                strcpy(dot, ".path");
                if (g) {
                    ok = keysIn(g);
                    fclose(g);
                    g = 0;
                    if (ok)
                        continue;
                }
            }
            if (ok && !g)
                g = fopen(q, "r");
            ok = g != 0;
            while (g && scene.npath < 1024 &&
                   fscanf(g, "%f%f%f%f%f%f%f", &k.t, &k.x, &k.y, &k.z, &k.yaw, &k.pitch, &k.roll) == 7)
                scene.path[scene.npath++] = k;
            if (g)
                fclose(g);
        } else if (!strcmp(w, "cam")) {
            ok = NUM(4) && scene.nkeys < 64;
            if (ok)
                memcpy(&scene.key[scene.nkeys++], v, sizeof(Key));
        } else if (!strcmp(w, "line")) {
            Line *l = &scene.line[scene.nlines];
            ok = scene.nlines < 8 && sscanf(p, "%f%d%d%d %63[^\n]", &l->t, &l->x, &l->y, &l->big, l->s) == 5;
            scene.nlines += ok;
        } else
            ok = swirlLine(w, p) || voxelLine(w, p);
#ifdef OWNERS
        while (before < nface)
            faceline[before++] = ln;
#else
        (void)before;
#endif
        if (!ok) {
            fprintf(stderr, "%s:%d: can't read '%s'\n", path, ln, w);
            errors++;
        }
    }
    fclose(f);
    if (tinted) {
        tintPal(tilecolors);
        for (int i = 0; i < nsheet; i++)
            if (sheet[i].wide & FOGGY) {
                const u8 *was = (const u8 *)sheet[i].at;
                const int all = (sheet[i].rows + 1) << (sheet[i].wide & 15);
                u8 *t = (u8 *)malloc(64 + all + 256) + 64;
                for (int j = -64; j < all + 256; j++)
                    t[j] = (was[(j + all) % all] + 128) >> 1 & 15;
                sheet[i].at = (const u16 *)t;
            } /* TINTMORE */
    } else if (ntilecolors)
        lightPal(tilecolors, ntilecolors, tilehazy);
    if (scene.kind == VOXEL)
        voxelPlain();
    finish();
    swirlReset();
    if (errors)
        fprintf(stderr, "%s: %d errors\n", scene.name, errors);
    return 1;
}

void sceneCam(float t, Cam *c) {
    int n = scene.nkeys, i = 0;
    Key *k = scene.key;
    float o[6] = {0};
    if (scene.npath > 1) {
        n = scene.npath;
        k = scene.path;
        while (i < n - 2 && k[i + 1].t <= t)
            i++;
        float u = (t - k[i].t) / (k[i + 1].t - k[i].t);
        u = u < 0 ? 0 : u > 1 ? 1 : u;
        for (int j = 0; j < 6; j++) {
            float p = (&k[i].x)[j], d = (&k[i + 1].x)[j] - p;
            if (j > 2)
                d -= 360 * roundf(d / 360);
            o[j] = p + d * u;
        }
    } else if (n) {
        while (i < n - 2 && k[i + 1].t <= t)
            i++;
        int a = i ? i - 1 : 0, b = n > 1 ? i + 1 : i, d = i + 2 < n ? i + 2 : n - 1;
        float u = b != i ? (t - k[i].t) / (k[b].t - k[i].t) : 0;
        u = u < 0 ? 0 : u > 1 ? 1 : u;
        for (int j = 0; j < 6; j++)
            o[j] = cr((&k[a].x)[j], (&k[i].x)[j], (&k[b].x)[j], (&k[d].x)[j], u);
    }
    *c = (Cam){o[0] * ONE,
               o[1] * ONE,
               o[2] * ONE,
               lrintf(o[3] * 65536 / 360),
               lrintf(o[4] * 65536 / 360),
               lrintf(o[5] * 65536 / 360)};
}
Fall fall[MOSTFALLS];
s32 nfall;
void sceneFalls(s32 tick) {
    static s32 down[MOSTFALLS];
    static u8 moved[MAXV]; /* how far each is from its place in the file */
    if (tick < 0) {
        memset(down, 0, sizeof down);
        return;
    }
    for (s32 i = 0; i < nfall; i++) {
        const Fall *f = &fall[i];
        s32 u = (tick + f->phase) % f->period, d = (f->push + f->pull * u) * u >> 8;
        for (s32 j = f->first; j < f->first + f->n; j++)
            for (s32 k = 0; k < face[j].n; k++) {
                s32 v = face[j].v[k];
                if (!moved[v])
                    moved[v] = 1, vtx[v].y += down[i] - d;
            }
        for (s32 j = f->first; j < f->first + f->n; j++)
            for (s32 k = 0; k < face[j].n; k++)
                moved[face[j].v[k]] = 0;
        down[i] = d;
    }
}
s32 endfade = 1; /* the show ends with src/ending.h's fade */
int sceneLight(float t) {
    return scene.dims && t >= scene.typed0 + scene.typedstep * scene.ntyped ? fadelight(t) : 128;
} /* not before everything is written */
static void showPairs(void) { /* what the 32X's table of lines does */
    for (int y = H - 1; y > 0; y--) {
        memcpy(fb[y], fb[y / 2], sizeof fb[0]);
#ifdef OWNERS
        memcpy(owners[y], owners[y / 2], sizeof owners[0]);
        if (layerson) {
            memcpy(layers[y], layers[y / 2], sizeof layers[0]);
            memcpy(nlayers[y], nlayers[y / 2], sizeof nlayers[0]);
        }
#endif
    }
}
void sceneDraw(float t, const Cam *c) {
    static int step;
    static char last[32];
    cost = (Cost){0};
#ifdef OWNERS
    memset(owners, 0xFF, sizeof owners);
    if (layerson)
        memset(nlayers, 0, sizeof nlayers);
#endif
    sunOn = scene.sun1 > scene.sun0 && t >= scene.sun0 && t < scene.sun1;
    s32 n_ = lrintf((t - scene.t0) * 59.94f);
    cloudatx = scene.cloud[0] + (n_ * scene.cloud[2] >> 8);
    cloudatz = scene.cloud[1] + (n_ * scene.cloud[3] >> 8);
    sceneFalls(n_ > 0 ? n_ : 0);
    if (scene.kind == WORLD) {
        s32 all = nface;
        for (s32 i = scene.nlate; i-- && t < scene.late[i];)
            nface = scene.nearly[i];
        firstface = t < scene.until ? 0 : scene.nuntil;
        render3d(c);
        nface = all;
        firstface = 0;
        if (pairs)
            showPairs();
    } else if (scene.kind == VOXEL)
        renderVoxel(c);
    else if (scene.kind == SWIRL) {
        int want = swirlAt(lrintf(t * 1000));
        if (want < step || strcmp(last, scene.name)) {
            swirlReset();
            step = 0;
            snprintf(last, 32, "%s", scene.name);
        }
        while (step < want)
            swirlStep(step++);
        swirlDraw();
    } else
        clearTo(RGB(sky[0] >> 3, sky[1] >> 3, sky[2] >> 3));
    if (t >= scene.still0 && t < scene.still1) {
        memcpy(fb, still, sizeof fb);
        if (scene.ntyped > 1) { /* the picture's last lines appear letter by letter: from row typed[0] on, up to the
                                   letter's right edge */
            int n = floorf((t - scene.typed0) / scene.typedstep) + 1;
            if (n >= scene.ntyped)
                n = scene.ntyped - 1;
            u16 c = RGB(sky[0] >> 3, sky[1] >> 3, sky[2] >> 3);
            for (int y = scene.typed[0]; y < H; y++)
                for (int x = n > 0 ? scene.typed[n] : 0; x < W && n < scene.ntyped - 1; x++)
                    fb[y][x] = y - scene.typed[0] < nunder ? under[y - scene.typed[0]][x] : c;
        }
    }
    {
        int light = sceneLight(t);
        if (light < 128)
            for (int i = 0; i < W * H; i++) {
                u16 c = fb[i / W][i % W];
                fb[i / W][i % W] = DIMMED(c, light);
            }
    }
    for (int i = 0; i < scene.nlines; i++) {
        Line *l = &scene.line[i];
        int n = (t - l->t) * 30 + 1;
        if (n > 0)
            drawText(l->x < 0 ? (W - textWidth(l->s)) / 2 : l->x, l->y, l->s, l->big ? 99 : n, RGB(24, 24, 24));
    }
}
