/* Runs on the PC: a scene drawn by src/r3d.c and by fast.h, whole and in two bands. They must be equal: at every camera
   of the path, and at FREE others up to 10 m beside it that look anywhere, since nothing may depend on the path.  test
   NAME ... */
#include <stddef.h>
#include "../../src/r3d.h"
#undef BAND0
#undef BAND1
static s32 band0, band1 = H;
#define BAND0 band0
#define BAND1 band1
#include "../../src/r3d.c"
#include "../../src/scene.c"
#include "rom.h"
#include "cells.h"
static u32 order[MOSTINSIGHT], inverse[4096];
#define TINTS
#define TINTSHEET(s) (tinted && (s)->wide & FOGGY)
#define TINTUP(s) 0
#define TINTPAL tintpal
#include "fast.h"
#ifndef FREE
#define FREE 2000
#endif
static u32 seed = 1;
static s32 any(s32 to) {
    seed = seed * 1664525 + 1013904223;
    return (seed >> 8) % (2 * to + 1) - to;
}
int main(int argc, char **argv) {
    static u16 want[H][W];
    static Poly polys[200000];
    long bad = 0;
    char b[80];
    for (int i = 1; i < 4096; i++)
        inverse[i] = (1 << 20) / i;
    for (int a = 1; a < argc; a++) {
        snprintf(b, sizeof b, "scenes/%s.txt", argv[a]);
        if (!loadScene(b) || scene.kind != WORLD)
            return 1;
        cutCells();
        int straight = 1; /* a camera that never turns: walls drawn in columns, as convert.c marks them */
        for (int i = 0; i < (scene.t1 - scene.t0) * 59.94f; i++) {
            Cam c;
            sceneCam(scene.t0 + i / 59.94f, &c);
            straight &= !(c.yaw | c.pitch | c.roll);
        }
        for (int i = 0; straight && i < nface; i++)
            if (quick[i].kind == PANE) {
                const Face *f = &face[quick[i].index];
                const Sheet *s = &sheet[f->tex - MAXTEX];
                if (f->n == 4 && s->wide & LOW && !(s->wide & FOGGY) &&
                    isWall(&vtx[f->v[0]], &vtx[f->v[1]], &vtx[f->v[2]], &vtx[f->v[3]], f->uv))
                    quick[i].kind = UPRIGHT;
            }
        static s32 celly[MOSTFALLS];
        for (int i = 0; i < nfall; i++)
            celly[i] = cell[fallcell[i]].y;
        static Face own[MAXF];
        for (int i = 0; i < nother; i++)
            own[i] = face[isother[i]];
        static Vec v0[MAXV];
        static Face f0[MAXF];
        memcpy(f0, face, sizeof f0);
        memcpy(v0, vtx, sizeof v0);
        memset(groundat, 0xFF, sizeof groundat);
        int n = 0, both = 0, one = 0, wrong = 0, ticks = (scene.t1 - scene.t0) * 59.94f, faces = 0, corners = 0,
            wrongfree = 0;
        long most = 0, sumf = 0, sumc = 0, above = 0;
        u16 back = RGB(sky[0] >> 3, sky[1] >> 3, sky[2] >> 3);
        for (n = 0; n < ticks + FREE; n++) {
            float t = scene.t0 + (n < ticks ? n : (n - ticks) * (double)ticks / FREE) / 59.94f;
            {
                s32 n_ = lrintf((t - scene.t0) * 59.94f);
                cloudatx = scene.cloud[0] + (n_ * scene.cloud[2] >> 8);
                cloudatz = scene.cloud[1] + (n_ * scene.cloud[3] >> 8);
            }
            {
                s32 n_ = lrintf((t - scene.t0) * 59.94f);
                sceneFalls(n_);
                for (int i = 0; i < nfall; i++) {
                    s32 u = (n_ + fall[i].phase) % fall[i].period;
                    cell[fallcell[i]].y = celly[i] - ((fall[i].push + fall[i].pull * u) * u >> 8);
                }
            }
            Cam c;
            sceneCam(t, &c);
            if (n >= ticks) {
                c.x += any(10 * ONE);
                c.y += any(3 * ONE);
                c.z += any(10 * ONE);
                if (!straight) {
                    c.yaw += any(32768);
                    c.pitch += any(8000);
                    c.roll += any(8000);
                }
            }
            memcpy(face, f0, sizeof f0);
            band0 = 0;
            band1 = VH;
            {
                s32 all_ = nface;
                for (s32 k_ = scene.nlate; k_-- && t < scene.late[k_];)
                    nface = scene.nearly[k_];
                firstface = t < scene.until ? 0 : scene.nuntil;
                render3d(&c);
                nface = all_;
                firstface = 0;
            }
            memcpy(want, fb, sizeof fb);
            clearTo(back);
            memcpy(face, own, nother * sizeof *own);
            memset(bucket, 0xFF, sizeof bucket); /* render3d used it */
            aim(&c);
            full = 0;
            {
                s32 all_ = ncell;
                for (s32 k_ = scene.nlate; k_-- && t < scene.late[k_];)
                    ncell = earlycells[k_];
                firstcell = t < scene.until ? 0 : untilcells;
                turnCells(&c, 0);
                turnCells(&c, 1);
                ncell = all_;
            }
            int m = sortCells(), cut = 8 + n * 7 % (VH - 15);
            Poly *h = polys;
            highest = freerows();
            skycolor = back;
            for (int i = 0; i < m; i++)
                h = makePoly(h, order[i]);
            {
                above += highest;
                for (int i = 0; i < highest * W; i++)
                    if (want[i / W][i % W] != back) {
                        printf("%s %d: row %d isn't sky\n", argv[a], n, i / W);
                        bad++;
                        break;
                    }
            }
            if (full || (u8 *)h > (u8 *)(polys + 190000)) {
                printf("%s: full\n", argv[a]);
                return 1;
            }
            int u0 = nfound[0] >> 16, u1 = nfound[1] >> 16;
            nfound[0] &= 0xFFFF;
            nfound[1] &= 0xFFFF;
            if (n < ticks) {
                if (u0 + u1 > both)
                    both = u0 + u1;
                if (u0 > one)
                    one = u0;
                if (u1 > one)
                    one = u1;
            }
            int sc = nfound[0] > nfound[1] ? nfound[0] : nfound[1];
            if (n < ticks) {
                sumf += m;
                sumc += sc;
            }
            if ((u8 *)h - (u8 *)polys > most)
                most = (u8 *)h - (u8 *)polys;
            if (m > faces)
                faces = m;
            if (sc > corners)
                corners = sc;
            static int share;
            if (!n)
                share = 0;
            if (n < ticks && facesasked > share)
                share = facesasked;
            facesasked = 0;
            if (n == ticks - 1)
                printf("room %s %d %d %d\n", argv[a], both, one, share * 2);
            for (int half = 0; half < 2; half++) {
                band0 = half ? cut : 0;
                band1 = half ? VH : cut;
                drawPolys((u8 *)polys, (u8 *)h);
                quickLights(&c);
            }
            if (memcmp(want, fb, sizeof fb)) {
                if (n < ticks)
                    wrong++;
                else
                    wrongfree++;
                if (wrong + wrongfree == 1)
                    for (int i = 0; i < W * H; i++)
                        if (fb[i / W][i % W] != want[i / W][i % W]) {
                            printf("%s %d, %.2f s: first at %d, %d: %04x for %04x\n", argv[a], n, t, i % W, i / W,
                                   fb[i / W][i % W], want[i / W][i % W]);
                            break;
                        }
            }
        }
        printf(
            "%s: %d of %d cameras of the path equal, %d of %d others. %d cells; faces %ld in sight (%d at most), one processor's share %ld (%d), Polys up to %ld bytes; %ld rows of nothing but sky at the top\n",
            argv[a], ticks - wrong, ticks, FREE - wrongfree, FREE, ncell, sumf / ticks, faces, sumc / ticks, corners,
            most, above / (ticks + FREE));
        bad += wrong + wrongfree;
        printf("   corners in sight on the path: %d at most (room for %d), one processor %d (%d)%s\n", both, ROMSEEN,
               one, ROMONE, both > ROMSEEN || one > ROMONE ? ": TOO MANY" : "");
        bad += both > ROMSEEN || one > ROMONE;
    }
    return bad != 0;
}
