/* On the PC, for convert.c and test.c: cuts the scene that is loaded (vtx, face) into cells. The camera has no part in
 * it. */
static double CELL =
    16; /* metres; twice that where a cell would have hardly any faces (the island): a cell costs 24 bytes of SDRAM */
#define MOSTCELLS 4000
#define MOSTSEEN 4000
/* MOSTSEEN and ONESEEN in m32x.h: test.c looks whether the path stays below them */
#define ROMSEEN 1704
#define ROMONE 1000
#define ONESEEN 2000
#define MOSTINSIGHT MAXF
static Cell cell[MOSTCELLS];
static Corner corner[60000];
static Tint tint[60000];
static s32 ntint;
static Quick quick[MAXF];
static Pane pane[MAXF];
static s32 npane;
static s32 firstcell, ncell, ncorner, nother, spanx, spany;
static int isother[MAXF];
static s32 fallcell[MOSTFALLS];
static s32 untilcells,
    earlycells[MOSTLATE]; /* the cells whose faces are there from the start; those of `later` follow */
static void cutCells(void) {
    static s32 where[MAXF][2];
    static int list[MAXV];
    int i, j, k, at = 0;
    ncell = ncorner = nother = npane = ntint = 0;
    memset(tint, 0, sizeof tint);
    if (MAXF > 65535)
        abort();
    CELL = 16;
    {
        static u8 full_[1 << 16];
        int n = 0;
        memset(full_, 0, sizeof full_);
        for (i = 0; i < nface; i++) {
            double x = 0, z = 0;
            for (k = 0; k < face[i].n; k++)
                x += vtx[face[i].v[k]].x, z += vtx[face[i].v[k]].z;
            u8 *q = &full_[((int)floor(x / face[i].n / (CELL * ONE)) & 255) << 8 |
                           ((int)floor(z / face[i].n / (CELL * ONE)) & 255)];
            n += !*q;
            *q = 1;
        }
        if ((n > 400 || (n > 200 && ntilecolors)) && nface < n * 4)
            CELL = nface < 2000 ? 48 : 32;
    }
    for (i = 0; i < nface; i++) {
        double x = 0, z = 0;
        for (k = 0; k < face[i].n; k++)
            x += vtx[face[i].v[k]].x, z += vtx[face[i].v[k]].z;
        where[i][0] = floor(x / face[i].n / (CELL * ONE));
        where[i][1] = floor(z / face[i].n / (CELL * ONE));
    }
    for (k = 0; k < scene.nlate; k++)
        for (i = scene.nearly[k]; i < (k + 1 < scene.nlate ? scene.nearly[k + 1] : nface); i++)
            where[i][0] += (64 + k) << 20;
    for (i = 0; i < scene.nuntil; i++)
        where[i][0] += 2 << 20;
    for (k = 0; k < nfall; k++)
        for (i = fall[k].first; i < fall[k].first + fall[k].n; i++)
            where[i][0] = (4 + k) << 20; /* what falls is a cell by itself: only its middle moves */
    static u8 done[MAXF];
    memset(done, 0, sizeof done);
    memset(earlycells, 0, sizeof earlycells);
    untilcells = 0;
    for (i = 0; i < nface; i++)
        if (!done[i]) {
            if (ncell == MOSTCELLS) {
                fprintf(stderr, "too many cells\n");
                exit(1);
            }
            Cell *c = &cell[ncell++];
            int n = 0;
            Vec lo = {1 << 30, 1 << 30, 1 << 30}, hi = {-(1 << 30), -(1 << 30), -(1 << 30)};
            double r = 0;
            int glow_ = 0;
            static u8 has[MAXV];
            for (k = 0; k < scene.nlate; k++)
                if (i < scene.nearly[k])
                    earlycells[k] = ncell;
            if (i < scene.nuntil)
                untilcells = ncell;
            c->corner = ncorner;
            c->face = at;
            for (k = 0; k < nfall; k++)
                if (fall[k].first == i)
                    fallcell[k] = ncell - 1;
            for (j = i; j < nface; j++)
                if (!done[j] && where[j][0] == where[i][0] && where[j][1] == where[i][1]) {
                    const Face *f = &face[j];
                    Quick *q = &quick[at++];
                    int plain = f->kind == FLAT, l;
                    done[j] = 1;
                    memset(q, 0, sizeof *q);
                    glow_ |= f->kind == GLOW;
                    for (k = 1; k < f->n; k++)
                        for (l = 0; l < 3; l++)
                            plain &= f->c[k][l] == f->c[0][l];
                    const int land = f->kind == LAND, shaded = land || (f->kind == FLAT && !plain);
                    u8 want[4][4];
                    memset(want, 0, sizeof want);
                    for (k = 0; k < f->n; k++) {
                        if (land)
                            want[k][0] = f->uv[k][0], want[k][3] = 1;
                        else
                            memcpy(want[k], f->c[k], 3);
                    }
                    for (k = 0; k < f->n; k++) { /* equal corners become one, unless they have different colours */
                        const Vec *p = &vtx[f->v[k]];
                        for (l = 0; l < n && (memcmp(&vtx[list[l]], p, sizeof *p) ||
                                              (shaded && has[l] && memcmp(tint[ncorner + l].c, want[k], 4)));
                             l++)
                            ;
                        if (l == n) {
                            has[n] = 0;
                            list[n++] = f->v[k];
                            if (p->x < lo.x)
                                lo.x = p->x;
                            if (p->y < lo.y)
                                lo.y = p->y;
                            if (p->z < lo.z)
                                lo.z = p->z;
                            if (p->x > hi.x)
                                hi.x = p->x;
                            if (p->y > hi.y)
                                hi.y = p->y;
                            if (p->z > hi.z)
                                hi.z = p->z;
                        }
                        q->v[k] = l * 16;
                        if (shaded)
                            has[l] = 1, memcpy(tint[ncorner + l].c, want[k], 4);
                    }
                    q->n = f->n;
                    q->kind = plain ? ONECOLOR : land ? CLOUDED : shaded ? SHADED : f->kind;
                    if (shaded)
                        ntint = 1;
                    q->bias = f->bias;
                    q->index = j;
                    memcpy(q->c, f->c[0], 3);
                    if (f->kind == LEVEL || (f->kind == TEXTURED && f->tex >= MAXTEX)) {
                        Pane *w = &pane[npane];
                        memcpy(w->uv, f->uv, 8);
                        for (k = 0; k < 4; k++)
                            w->light[k] = k < f->n ? f->c[k][0] : 0;
                        w->sheet = f->tex - MAXTEX;
                        w->tint = 0;
                        for (k = 0; k < 4; k++)
                            if (tinted && k < f->n)
                                w->tint |= (f->c[k][1] >> 4) << 4 * k;
                        q->kind = f->kind == LEVEL ? LEVEL : PANE;
                        q->c[0] = npane >> 8;
                        q->c[1] = npane;
                        npane++;
                    } else if (!plain && !shaded) {
                        isother[nother] = j;
                        q->c[0] = nother >> 8;
                        q->c[1] = nother;
                        nother++;
                    }
                }
            c->nfaces = at - c->face;
            c->ncorners = n;
            c->x = (lo.x + hi.x) / 2;
            c->y = (lo.y + hi.y) / 2;
            c->z = (lo.z + hi.z) / 2;
            for (k = 0; k < n; k++, ncorner++) {
                const Vec *p = &vtx[list[k]];
                int d[3] = {p->x - c->x, p->y - c->y, p->z - c->z};
                double q = sqrt((double)d[0] * d[0] + (double)d[1] * d[1] + (double)d[2] * d[2]);
                if (q > r)
                    r = q;
                const int most = face[0].kind == LEVEL ? 30000 : 14000;
                if (abs(d[0]) > most || abs(d[1]) > 14000 || abs(d[2]) > most || n > 4095) {
                    fprintf(stderr, "a cell is too large\n");
                    exit(1);
                } /* three products and a sum must fit in 32 bits */
                corner[ncorner] = (Corner){d[0], d[1], d[2]};
            }
            c->r = glow_ ? 1 << 20 : (s32)r + 2; /* a glow reaches further than its middle: always in sight */
        }
    if (ntint)
        ntint = ncorner;
    spanx = ceil(sqrt((double)lens * lens + W / 2 * (W / 2))) + 1;
    spany = ceil(sqrt((double)lens * lens + H / 2 * (H / 2))) +
            1; /* how far from a side of the view a ball must be: r * spanx / lens */
}
