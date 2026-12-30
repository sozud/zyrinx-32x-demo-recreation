/* Fits a scene to the tape: changes numbers of the scene file and keeps what brings the pictures closer.
   fit SCENE SECONDS [options]   reads build/tape/SCENE.raw, writes build/fit/SCENE.txt
   --split        a camera key between any two that are more than 1.2 s apart
   --cam          changes only the camera
   --sharp 0..1   how much SSIM counts against the blurred pictures
   --seed N
   --path [GAP]   shifts the solved camera (path FILE) a little, smoothly, with a knot every GAP seconds, and leaves the
                  shapes alone; writes build/fit/SCENE.path. With --shapes the corners of poly lines may move a little
   too Every fifth frame is never used for fitting: 'held back' is the score on those. */
#include "scene.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#define PW 160
#define PH 100
#define MAXFR 160
#define MAXL 400
typedef struct {
    float t, z;
    int held;
    float *px;
    double loss;
} Frame; /* px: the three levels, 3 colours */
static Frame fr[MAXFR];
static int nfr;
static char text[MAXL][256];
static int ntext;
typedef struct {
    int line, first, n, cam;
    float step[10], t0, t1, z;
    int all;
} Block;
static Block bl[MAXL];
static int nbl;
static int maxfr = 125;
static float sharp = .3f;
static char tmp[128];
#define LEN ((PW * PH + PW * PH / 4 + PW * PH / 16) * 3)

static void pyramid(const u16 *p, float *o) { /* 160x100, 80x50, 40x25 */
    for (int y = 0; y < PH; y++)
        for (int x = 0; x < PW; x++)
            for (int k = 0; k < 3; k++) {
                const u16 *q = p + y * 2 * W + x * 2;
                int s = k * 5;
                o[(y * PW + x) * 3 + k] =
                    ((q[0] >> s & 31) + (q[1] >> s & 31) + (q[W] >> s & 31) + (q[W + 1] >> s & 31)) * (8.0f / 4);
            }
    float *a = o;
    int w = PW, h = PH;
    for (int l = 0; l < 2; l++) {
        float *b = a + w * h * 3;
        for (int y = 0; y < h / 2; y++)
            for (int x = 0; x < w / 2; x++)
                for (int k = 0; k < 3; k++) {
                    float *q = a + (y * 2 * w + x * 2) * 3 + k;
                    b[(y * (w / 2) + x) * 3 + k] = (q[0] + q[3] + q[w * 3] + q[w * 3 + 3]) / 4;
                }
        a = b;
        w /= 2;
        h /= 2;
    }
}
static float ssim(const float *a, const float *b) { /* brightness, blocks of 8, every 4 points of the half size */
    float sum = 0;
    int n = 0;
    static float ya[PW * PH], yb[PW * PH];
    for (int i = 0; i < PW * PH; i++) {
        ya[i] = a[i * 3] * .3f + a[i * 3 + 1] * .59f + a[i * 3 + 2] * .11f;
        yb[i] = b[i * 3] * .3f + b[i * 3 + 1] * .59f + b[i * 3 + 2] * .11f;
    }
    for (int y = 0; y + 6 <= PH; y += 3)
        for (int x = 0; x + 6 <= PW; x += 3) {
            float ma = 0, mb = 0, aa = 0, bb = 0, ab = 0;
            for (int j = 0; j < 6; j++)
                for (int i = 0; i < 6; i++) {
                    float p = ya[(y + j) * PW + x + i], q = yb[(y + j) * PW + x + i];
                    ma += p;
                    mb += q;
                    aa += p * p;
                    bb += q * q;
                    ab += p * q;
                }
            ma /= 36;
            mb /= 36;
            aa = aa / 36 - ma * ma;
            bb = bb / 36 - mb * mb;
            ab = ab / 36 - ma * mb;
            sum += (2 * ma * mb + 6.5f) * (2 * ab + 58.5f) / ((ma * ma + mb * mb + 6.5f) * (aa + bb + 58.5f));
            n++;
        }
    return sum / n;
}
static float lastssim;
static double lossOf(Frame *f) {
    static float o[LEN];
    Cam c;
    sceneCam(f->t, &c);
    sceneDraw(f->t, &c);
    pyramid(&fb[0][0], o);
    double d[3] = {0};
    int at = 0, n = PW * PH;
    for (int l = 0; l < 3; l++, n /= 4) {
        for (int i = 0; i < n * 3; i++) {
            float e = fabsf(o[at + i] - f->px[at + i]);
            d[l] += e > 60 ? 60 : e;
        }
        d[l] /= n * 3;
        at += n * 3;
    }
    lastssim = ssim(o, f->px);
    return (1 - sharp) * (d[0] + d[1] + d[2]) / 60 + sharp * (1 - lastssim);
}
static void save(const char *path) {
    FILE *f = fopen(path, "w");
    for (int i = 0; i < ntext; i++)
        fprintf(f, "%s\n", text[i]);
    fclose(f);
}
static int reload(void) {
    save(tmp);
    return loadScene(tmp);
}
static float rnd(void) {
    return rand() / (float)RAND_MAX;
}
static float gauss(void) {
    return sqrtf(-2 * logf(rnd() + 1e-9f)) * cosf(6.2832f * rnd());
}

static void addBlock(int line) {
    static const struct {
        const char *w;
        int first, n, zi;
        float s[10];
    } kinds[] = {/* zi: which number is z; -1: seen from everywhere */
                 {"cam", 1, 6, -2, {1, .5f, 3, 3, 2, 2}},
                 {"st", 1, 6, 0, {1, .4f, 3, 3, 1, 1}},
                 {"mat", 1, 3, -1, {8, 8, 8}},
                 {"sky", 0, 3, -1, {4, 4, 4}},
                 {"fog", 0, 2, -1, {6, 12}},
                 {"light", 0, 4, -1, {.1f, .1f, .1f, .05f}},
                 {"steep", 0, 1, -1, {.06f}},
                 {"rough", 0, 1, -1, {.2f}},
                 {"box", 1, 7, 2, {1, .4f, 2, .5f, .5f, .5f, 6}},
                 {"lamp", 1, 3, 2, {.7f, .3f, 3}},
                 {"stop", 0, 4, 2, {.7f, .3f, 3, 6}},
                 {"chevron", 0, 5, 2, {1, .3f, 3, .6f, 8}},
                 {"text", 1, 5, 2, {.7f, .3f, 2, .2f, 6}},
                 {"hill", 0, 4, 1, {4, 4, 4, 3}},
                 {"palm", 2, 5, 2, {1, .4f, 3, .7f, .5f}},
                 {"temple", 1, 5, 2, {2, .5f, 3, .1f, 8}},
                 {"torii", 1, 4, 2, {1, .4f, 3, .2f}},
                 {"glow", 0, 4, 2, {.5f, .3f, 3, .4f}},
                 {"roof", 0, 3, -1, {4, 4, .5f}},
                 {"sun", 0, 3, -1, {20, 20, 20}}};
    char w[32];
    if (sscanf(text[line], "%31s", w) != 1)
        return;
    for (unsigned k = 0; k < sizeof kinds / sizeof *kinds; k++)
        if (!strcmp(w, kinds[k].w)) {
            Block *b = &bl[nbl];
            memset(b, 0, sizeof *b);
            b->line = line;
            b->first = kinds[k].first;
            b->n = kinds[k].n;
            b->cam = kinds[k].zi == -2;
            b->all = kinds[k].zi == -1;
            memcpy(b->step, kinds[k].s, sizeof b->step);
            if (kinds[k].zi >= 0) {
                char *p = text[line] + strlen(w);
                int skip = kinds[k].zi + (strcmp(w, "st") && strcmp(w, "stop") && strcmp(w, "chevron") &&
                                                  strcmp(w, "hill") && strcmp(w, "glow")
                                              ? !strcmp(w, "palm") ? 2 : 1
                                              : 0);
                char q[64];
                int n;
                for (int i = 0; i <= skip; i++) {
                    if (sscanf(p, "%63s%n", q, &n) != 1)
                        return;
                    p += n;
                }
                b->z = atof(q);
            }
            nbl++;
            return;
        }
}
static void change(char *line, const Block *b, const float *d) { /* adds d to the numbers first .. first + n */
    char out[256] = "", q[64];
    const char *p = line;
    int n, i = -1;
    while (sscanf(p, "%63s%n", q, &n) == 1) {
        p += n;
        int k = i - b->first;
        if (i >= b->first && k < b->n) {
            char *e;
            float v = strtof(q, &e);
            if (!*e)
                snprintf(q, 64, "%.3g", 0.0), snprintf(q, 64, fabsf(v + d[k]) < 10 ? "%.3f" : "%.2f", v + d[k]);
        }
        if (*out)
            strcat(out, " ");
        strcat(out, q);
        i++;
    }
    strcpy(line, out);
}
static void report(const char *w) {
    double a = 0, h = 0, la = 0;
    int na = 0, nh = 0;
    for (int i = 0; i < nfr; i++) {
        double l = lossOf(&fr[i]);
        if (fr[i].held) {
            h += lastssim;
            nh++;
        } else {
            a += lastssim;
            la += l;
            na++;
        }
    }
    printf("%-7s loss %.4f  ssim (small) %.3f  held back %.3f\n", w, la / na, a / na, h / nh);
    fflush(stdout);
}

/* the solved camera, moved by small shifts at knots; straying costs */
static Key orig[1024];
static float knot[256][6];
static int nknot;
static float gap;
static void shift(int from, int to) {
    for (int i = 0; i < scene.npath; i++) {
        float u = (orig[i].t - scene.t0) / gap;
        int k = u < 0 ? 0 : (int)u;
        if (k > nknot - 2)
            k = nknot - 2;
        if (k < from - 1 || k > to)
            continue;
        u -= k;
        u = u < 0 ? 0 : u > 1 ? 1 : u;
        u = u * u * (3 - 2 * u);
        for (int j = 0; j < 6; j++)
            (&scene.path[i].x)[j] = (&orig[i].x)[j] + knot[k][j] * (1 - u) + knot[k + 1][j] * u;
    }
}
static double stray(int k) {
    double e = 0;
    static const float w[6] = {1, 1, 1, 2, 2, 2};
    for (int j = 0; j < 6; j++) {
        e += knot[k][j] * knot[k][j] / (w[j] * w[j]);
        if (k) {
            float d = knot[k][j] - knot[k - 1][j];
            e += d * d / (w[j] * w[j]);
        }
        if (k < nknot - 1) {
            float d = knot[k][j] - knot[k + 1][j];
            e += d * d / (w[j] * w[j]);
        }
    }
    return e * .004;
}
/* the corners of 'poly' lines: those at the same place move together, and straying from where they were measured costs
 */
typedef struct {
    float at[3], by[3], st;
    int n;
    struct {
        short line, word;
    } use[24];
} Corner;
static Corner corner[600];
static int ncorner, shapes;
static void word(char *line, int k, float v) {
    char out[256] = "", q[64];
    const char *p = line;
    int n;
    for (int i = 0; sscanf(p, "%63s%n", q, &n) == 1; i++) {
        p += n;
        if (i == k)
            snprintf(q, 64, "%.3f", v);
        if (*out)
            strcat(out, " ");
        strcat(out, q);
    }
    strcpy(line, out);
}
static void findCorners(void) {
    for (int l = 0; l < ntext; l++) {
        float c[12];
        int n = sscanf(text[l], "poly %*s %*d%f%f%f%f%f%f%f%f%f%f%f%f", c, c + 1, c + 2, c + 3, c + 4, c + 5, c + 6,
                       c + 7, c + 8, c + 9, c + 10, c + 11) /
                3;
        for (int k = 0; k < n; k++) {
            int i = 0;
            while (i < ncorner &&
                   (fabsf(corner[i].at[0] - c[k * 3]) > .02f || fabsf(corner[i].at[1] - c[k * 3 + 1]) > .02f ||
                    fabsf(corner[i].at[2] - c[k * 3 + 2]) > .02f))
                i++;
            if (i == 600)
                continue;
            if (i == ncorner) {
                memset(&corner[i], 0, sizeof *corner);
                memcpy(corner[i].at, c + k * 3, 12);
                corner[i].st = .12f;
                ncorner++;
            }
            if (corner[i].n < 24) {
                corner[i].use[corner[i].n].line = l;
                corner[i].use[corner[i].n++].word = 3 + k * 3;
            }
        }
    }
}
static void putCorner(const Corner *c) {
    for (int i = 0; i < c->n; i++)
        for (int j = 0; j < 3; j++)
            word(text[c->use[i].line], c->use[i].word + j, c->at[j] + c->by[j]);
}
static double away(const Corner *c) {
    return (c->by[0] * c->by[0] + c->by[1] * c->by[1] + c->by[2] * c->by[2]) * .02;
}
static int tryCorner(void) {
    static double nl[MAXFR];
    static Key keep[1024];
    Corner *c = &corner[rand() % ncorner], old = *c;
    int ground = fabsf(c->at[1]) < .001f;
    for (int j = 0; j < 3; j++)
        if (!(ground && j == 1) && rnd() < .7f)
            c->by[j] += gauss() * c->st;
    memcpy(keep, scene.path, sizeof keep);
    putCorner(c);
    reload();
    memcpy(scene.path, keep, sizeof keep);
    double was = away(&old), is = away(c);
    for (int i = 0; i < nfr; i++) {
        nl[i] = -1;
        if (fr[i].held)
            continue;
        nl[i] = lossOf(&fr[i]);
        is += nl[i];
        was += fr[i].loss;
        if (is > was + .15)
            break;
    }
    if (is < was - 1e-6) {
        for (int i = 0; i < nfr; i++)
            if (nl[i] >= 0)
                fr[i].loss = nl[i];
        c->st *= 1.25f;
        return 1;
    }
    float st = old.st * .92f;
    *c = old;
    c->st = st < .015f ? .1f : st;
    putCorner(c);
    reload();
    memcpy(scene.path, keep, sizeof keep);
    return 0;
}
static void fitpath(int seconds, const char *name) {
    memcpy(orig, scene.path, sizeof orig);
    nknot = (int)((scene.t1 - scene.t0) / gap) + 2;
    if (nknot > 256)
        nknot = 256;
    static float st[256][6];
    for (int k = 0; k < nknot; k++)
        for (int j = 0; j < 6; j++)
            st[k][j] = j < 3 ? .15f : .4f;
    time_t end = time(0) + seconds;
    long tries = 0, good = 0;
    static double nl[MAXFR];
    while (time(0) < end) {
        if (shapes && ncorner && rnd() < .35f) {
            tries++;
            good += tryCorner();
            continue;
        }
        int k = rand() % nknot;
        float old[6], d[6] = {0};
        memcpy(old, knot[k], sizeof old);
        int any = 0;
        for (int j = 0; j < 6; j++)
            if (rnd() < .4f) {
                d[j] = gauss() * st[k][j];
                any = 1;
            }
        if (!any)
            continue;
        double was = stray(k), is;
        for (int j = 0; j < 6; j++)
            knot[k][j] += d[j];
        is = stray(k);
        shift(k, k);
        int used = 0;
        float a = scene.t0 + (k - 1) * gap, z = a + 2 * gap;
        for (int i = 0; i < nfr; i++) {
            nl[i] = -1;
            if (fr[i].held || fr[i].t < a || fr[i].t > z)
                continue;
            nl[i] = lossOf(&fr[i]);
            is += nl[i];
            was += fr[i].loss;
            used++;
        }
        tries++;
        if (used && is < was - 1e-6) {
            good++;
            for (int i = 0; i < nfr; i++)
                if (nl[i] >= 0)
                    fr[i].loss = nl[i];
            for (int j = 0; j < 6; j++)
                if (d[j] != 0)
                    st[k][j] *= 1.3f;
        } else {
            memcpy(knot[k], old, sizeof old);
            shift(k, k);
            for (int j = 0; j < 6; j++)
                if (d[j] != 0) {
                    st[k][j] *= .93f;
                    if (st[k][j] < .01f)
                        st[k][j] = .1f;
                }
        }
    }
    char q[128];
    snprintf(q, 128, "build/fit/%s.path", name);
    FILE *f = fopen(q, "w");
    for (int i = 0; i < scene.npath; i++) {
        Key *c = &scene.path[i];
        fprintf(f, "%.3f %.3f %.3f %.3f %.3f %.3f %.3f\n", c->t, c->x, c->y, c->z, c->yaw, c->pitch, c->roll);
    }
    fclose(f);
    if (shapes) {
        float far_ = 0;
        int w = 0;
        for (int i = 0; i < ncorner; i++) {
            float e = sqrtf(away(&corner[i]) / .02f);
            if (e > far_) {
                far_ = e;
                w = i;
            }
        }
        printf("%d corners, the farthest moved %.2f: %s\n", ncorner, far_, text[corner[w].use[0].line]);
        snprintf(q, 128, "build/fit/%s.txt", name);
        save(q);
    }
    float m[6] = {0};
    for (int k = 0; k < nknot; k++)
        for (int j = 0; j < 6; j++)
            if (fabsf(knot[k][j]) > m[j])
                m[j] = fabsf(knot[k][j]);
    printf("%ld tries, %ld kept; largest shifts: x %.2f y %.2f z %.2f, yaw %.2f pitch %.2f roll %.2f degrees\n", tries,
           good, m[0], m[1], m[2], m[3], m[4], m[5]);
    report("after");
}

int main(int argc, char **argv) {
    if (argc < 3)
        return 1;
    int split = 0, camonly = 0, seed = 1;
    for (int i = 3; i < argc; i++) {
        if (!strcmp(argv[i], "--frames"))
            maxfr = atoi(argv[++i]);
        if (!strcmp(argv[i], "--split"))
            split = 1;
        if (!strcmp(argv[i], "--cam"))
            camonly = 1;
        if (!strcmp(argv[i], "--shapes"))
            shapes = 1;
        if (!strcmp(argv[i], "--path"))
            gap = i + 1 < argc && argv[i + 1][0] != '-' ? atof(argv[++i]) : .5f;
        if (!strcmp(argv[i], "--sharp"))
            sharp = atof(argv[++i]);
        if (!strcmp(argv[i], "--seed"))
            seed = atoi(argv[++i]);
    }
    char p[128], b[256];
    snprintf(p, 128, "scenes/%s.txt", argv[1]);
    snprintf(tmp, 128, "build/fit/%s.%d.tmp", argv[1], getpid());
    srand(seed);
    FILE *f = fopen(p, "r");
    if (!f)
        return 1;
    float ck[7], last[7];
    int have = 0;
    while (fgets(b, 256, f)) {
        b[strcspn(b, "\n")] = 0;
        char *h = strchr(b, '#');
        if (h && h != b)
            *h = 0;
        if (split && sscanf(b, "cam %f%f%f%f%f%f%f", ck, ck + 1, ck + 2, ck + 3, ck + 4, ck + 5, ck + 6) == 7) {
            if (have && ck[0] - last[0] > 1.2f) {
                loadScene(p);
                Cam c;
                sceneCam((ck[0] + last[0]) / 2, &c);
                snprintf(text[ntext++], 256, "cam %.2f %.3f %.3f %.3f %.3f %.3f %.3f", (ck[0] + last[0]) / 2,
                         c.x / 256., c.y / 256., c.z / 256., c.yaw * 360 / 65536., c.pitch * 360 / 65536.,
                         c.roll * 360 / 65536.);
            }
            memcpy(last, ck, sizeof ck);
            have = 1;
        }
        snprintf(text[ntext++], 256, "%s", b);
    }
    fclose(f);
    if (!reload())
        return 1;
    snprintf(p, 128, "build/tape/%s.raw", argv[1]);
    f = fopen(p, "rb");
    if (!f) {
        fprintf(stderr, "first tools/tape.py %s\n", argv[1]);
        return 1;
    }
    FILE *u = fopen("video/unique_frames.tsv", "r");
    static u16 raw[W * H];
    int n, cnt = 0, total = 0;
    float t, d;
    char kind[16];
    static int list_[8000];
    fgets(b, 256, u);
    while (fscanf(u, "%d%f%f%15s", &n, &t, &d, kind) == 4)
        if (t > scene.t0 + .1f && t < scene.t1 - .1f && strcmp(kind, "repeat") && total < 8000)
            list_[total++] = n;
    int want = total < maxfr ? total : maxfr;
    for (int i = 0; i < want; i++) {
        int k = list_[(int)((i + .5f) * total / want)];
        long at = lrintf((k / 25.f - scene.t0) * 25);
        if (fseek(f, at * W * H * 2, SEEK_SET) || fread(raw, 2, W * H, f) != W * H)
            continue;
        Frame *q = &fr[nfr++];
        q->t = k / 25.f;
        q->held = cnt++ % 5 == 2;
        q->px = malloc(LEN * sizeof(float));
        pyramid(raw, q->px);
    }
    for (int i = 0; i < ntext; i++)
        addBlock(i);
    report("before");
    for (int i = 0; i < nfr; i++)
        fr[i].loss = lossOf(&fr[i]);
    if (shapes)
        findCorners();
    if (gap > 0) {
        if (scene.npath < 2) {
            fprintf(stderr, "no solved path\n");
            return 1;
        }
        fitpath(atoi(argv[2]), argv[1]);
        unlink(tmp);
        return 0;
    }
    int ncam = 0, cams[MAXL];
    for (int i = 0; i < nbl; i++)
        if (bl[i].cam)
            cams[ncam++] = i;
    time_t end = time(0) + atoi(argv[2]);
    long tries = 0, good = 0;
    static double nl[MAXFR];
    static char old[256];
    while (time(0) < end) {
        int i = ncam && (camonly || rnd() < .6f) ? cams[rand() % ncam] : rand() % nbl;
        Block *q = &bl[i];
        if (camonly && !q->cam)
            continue;
        float dl[10] = {0};
        int any = 0;
        for (int k = 0; k < q->n; k++)
            if (rnd() < (q->n > 3 ? .45f : .7f)) {
                dl[k] = gauss() * q->step[k];
                any = 1;
            }
        if (!any)
            continue;
        int ki = 0;
        float a = -1e9f, z = 1e9f;
        if (q->cam) {
            while (cams[ki] != i)
                ki++;
            a = ki > 1 ? scene.key[ki - 2].t : -1e9f;
            z = ki + 2 < scene.nkeys ? scene.key[ki + 2].t : 1e9f;
        }
        strcpy(old, text[q->line]);
        change(text[q->line], q, dl);
        if (q->cam)
            sscanf(text[q->line], "cam %f%f%f%f%f%f%f", &scene.key[ki].t, &scene.key[ki].x, &scene.key[ki].y,
                   &scene.key[ki].z, &scene.key[ki].yaw, &scene.key[ki].pitch, &scene.key[ki].roll);
        else
            reload();
        double was = 0, is = 0;
        int used = 0;
        for (int k = 0; k < nfr; k++) {
            nl[k] = -1;
            if (fr[k].held || (q->cam && (fr[k].t < a || fr[k].t > z)))
                continue;
            if (!q->cam && !q->all) {
                Cam c;
                sceneCam(fr[k].t, &c);
                float dz = q->z - c.z / 256.f;
                if (dz < -60 || dz > 200)
                    continue;
            }
            nl[k] = lossOf(&fr[k]);
            is += nl[k];
            was += fr[k].loss;
            used++;
            if (is > was + .02f * used + .3f)
                break;
        }
        tries++;
        if (used && is < was - 1e-6) {
            good++;
            for (int k = 0; k < nfr; k++)
                if (nl[k] >= 0)
                    fr[k].loss = nl[k];
            for (int k = 0; k < q->n; k++)
                if (dl[k] != 0)
                    q->step[k] *= 1.35f;
        } else {
            strcpy(text[q->line], old);
            for (int k = 0; k < q->n; k++)
                if (dl[k] != 0)
                    q->step[k] *= .95f;
            for (int k = 0; k < q->n; k++)
                if (q->step[k] < .004f)
                    q->step[k] = .3f;
            if (q->cam)
                sscanf(old, "cam %f%f%f%f%f%f%f", &scene.key[ki].t, &scene.key[ki].x, &scene.key[ki].y,
                       &scene.key[ki].z, &scene.key[ki].yaw, &scene.key[ki].pitch, &scene.key[ki].roll);
            else
                reload();
        }
    }
    reload();
    snprintf(p, 128, "build/fit/%s.txt", argv[1]);
    save(p);
    unlink(tmp);
    printf("%ld tries, %ld kept\n", tries, good);
    report("after");
    return 0;
}
