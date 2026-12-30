#include "mark.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#define FILE_ "review/polys.txt"
#define TEXT 400
enum { SELECTED = 1, NOTED = 2, HIT = 4 };
/* What drew a point (owners in r3d.h): a face's number, CELL + z * 1024 + x, or THING + number. A part keeps its
   corners too: a changed scene has other numbers, and a face that is gone has been worked on */
typedef struct {
    s32 who, line, n, c[12];
    char name[16];
} Part;
typedef struct {
    int id, open;
    char scene[32], text[TEXT];
    float now;
    double cam[6];
    s32 x, y;
    Part *part;
    int nparts, lost;
    s32 box[4], empty;
} Note;
int markTyping, markBrush, markEdges, markHoles;
static Note *note;
static int nnote, cur = -1;
static char here[32], typed[TEXT];
static time_t stamp;
static char said[160];
static u8 facemark[MAXF], cellmark[VMW * VMH], thingmark[128];
static s32 *sel, nsel, capsel;
static s32 box[4] = {-1}, empty, lastx = -9, lasty, depth;
static Cam boxcam; /* the box marked now; clicking the same point again goes one deeper */
static u8 hole[H][W];
static u16 hbox[256][4];
static s32 harea[256], nholes; /* 1 + number of the patch nothing was drawn in */

static u8 *mark(s32 o) {
    return o < 0        ? 0
           : o >= THING ? &thingmark[o - THING & 127]
           : o >= CELL  ? &cellmark[o - CELL]
           : o < MAXF   ? &facemark[o]
                        : 0;
}
static void select_(s32 o, int on) {
    u8 *m = mark(o);
    if (!m || !(*m & SELECTED) == !on)
        return;
    *m ^= SELECTED;
    if (on) {
        if (nsel == capsel)
            sel = realloc(sel, (capsel = capsel * 2 + 64) * sizeof *sel);
        sel[nsel++] = o;
    } else
        for (int i = 0; i < nsel; i++)
            if (sel[i] == o) {
                sel[i] = sel[--nsel];
                break;
            }
}
void markFace(s32 o) {
    select_(o, 1);
}
void markClear(void) {
    while (nsel)
        select_(sel[0], 0);
    cur = -1;
    box[0] = -1;
}
static void holes(void) { /* the patches nothing was drawn in; the sky is one of them */
    static s32 q[W * H];
    memset(hole, 0, sizeof hole);
    nholes = 0;
    for (s32 i = 0; i < W * H; i++) {
        if (owners[i / W][i % W] >= 0 || hole[i / W][i % W] || i / W < rows0 || i / W >= rows1 || i % W < cols0 ||
            i % W >= cols1)
            continue;
        s32 n = 0, k = 0, id = nholes < 254 ? ++nholes : 255;
        u16 *b = hbox[id];
        q[n++] = i;
        hole[i / W][i % W] = id;
        b[0] = b[2] = i % W;
        b[1] = b[3] = i / W;
        while (k < n) {
            s32 x = q[k] % W, y = q[k++] / W;
            if (x < b[0])
                b[0] = x;
            if (x > b[2])
                b[2] = x;
            if (y < b[1])
                b[1] = y;
            if (y > b[3])
                b[3] = y;
            for (int d = 0; d < 4; d++) {
                s32 u = x + (d == 0) - (d == 1), v = y + (d == 2) - (d == 3);
                if (u >= cols0 && u < cols1 && v >= rows0 && v < rows1 && owners[v][u] < 0 && !hole[v][u])
                    hole[v][u] = id, q[n++] = v * W + u;
            }
        }
        harea[id] = n;
    }
}
static int isSky(int id) {
    return hbox[id][1] <= rows0 && harea[id] > 400;
}
void markBox(s32 x0, s32 y0, s32 x1, s32 y1) {
    markClear();
    *said = 0;
    box[0] = x0 < x1 ? x0 : x1;
    box[1] = y0 < y1 ? y0 : y1;
    box[2] = x0 + x1 - box[0];
    box[3] = y0 + y1 - box[1];
    empty = 0;
    boxcam.x = 1 << 30;
    for (s32 y = box[1]; y <= box[3]; y++)
        for (s32 x = box[0]; x <= box[2]; x++)
            if (owners[y][x] < 0)
                empty++;
            else if (owners[y][x] < CELL)
                select_(owners[y][x], 1);
}
static Part describe(s32 o) {
    Part p = {.who = o};
    if (o >= THING) {
        float x, z;
        snprintf(p.name, 16, "%s", voxelThing(o - THING, &x, &z));
        p.c[0] = x * 256;
        p.c[1] = z * 256;
    } else if (o >= CELL) {
        u16 m = landAt((o - CELL) / VMW, (o - CELL) % VMW);
        p.c[0] = (o - CELL) % VMW;
        p.c[1] = (o - CELL) / VMW;
        p.c[2] = m >> 8;
        p.c[3] = m & 127;
    } else {
        const Face *f = &face[o];
        p.line = faceline[o];
        p.n = f->n;
        for (int i = 0; i < f->n && i < 4; i++)
            p.c[i * 3] = vtx[f->v[i]].x, p.c[i * 3 + 1] = vtx[f->v[i]].y, p.c[i * 3 + 2] = vtx[f->v[i]].z;
    }
    return p;
}
static void find(void) { /* the parts of this scene's notes as the scene is now */
    memset(facemark, 0, sizeof facemark);
    memset(cellmark, 0, sizeof cellmark);
    memset(thingmark, 0, sizeof thingmark);
    nsel = 0;
    cur = -1;
    for (int k = 0; k < nnote; k++) {
        Note *n = &note[k];
        n->lost = 0;
        if (!n->open || strcmp(n->scene, here))
            continue;
        for (int i = 0; i < n->nparts; i++) {
            Part *p = &n->part[i], q;
            int ok = 0;
            if (p->who < 0)
                p->who = -1 - p->who; /* it was missing the last time */
            if (p->who >= THING) {
                for (int j = 0; j < 128 && !ok && *voxelThing(j, &(float){0}, &(float){0}); j++) {
                    q = describe(THING + j);
                    if ((ok = !strcmp(q.name, p->name) && abs(q.c[0] - p->c[0]) < 4 && abs(q.c[1] - p->c[1]) < 4))
                        p->who = THING + j;
                }
            } else if (p->who >= CELL)
                ok = scene.kind == VOXEL;
            else
                for (int j = -1; j < nface && !ok; j++) {
                    int f = j < 0 ? p->who : j;
                    if (f >= nface || face[f].kind == GLOW)
                        continue;
                    q = describe(f);
                    if ((ok = q.n == p->n && !memcmp(q.c, p->c, sizeof q.c)))
                        p->who = f, p->line = q.line;
                }
            if (ok)
                *mark(p->who) |= NOTED;
            else
                n->lost++, p->who = -1 - p->who;
        }
    }
}
static void load(void) {
    struct stat s;
    for (int i = 0; i < nnote; i++)
        free(note[i].part);
    nnote = 0;
    static char l[2048];
    FILE *f = fopen(FILE_, "r");
    if (!f) {
        stamp = 0;
        return;
    }
    if (!fstat(fileno(f), &s))
        stamp = s.st_mtime;
    while (fgets(l, sizeof l, f)) {
        int at = 0, id;
        char w[16];
        l[strcspn(l, "\n")] = 0;
        if (sscanf(l, "%15s %d %n", w, &id, &at) == 2 && (!strcmp(w, "note") || !strcmp(w, "done"))) {
            note = realloc(note, (nnote + 1) * sizeof *note);
            Note *n = &note[nnote++];
            memset(n, 0, sizeof *n);
            n->id = id;
            n->open = *w == 'n';
            int b = 0;
            double *c = n->cam;
            if (sscanf(l + at, "%31s %f cam %lf %lf %lf %lf %lf %lf at %d %d : %n", n->scene, &n->now, c, c + 1, c + 2,
                       c + 3, c + 4, c + 5, &n->x, &n->y, &b) == 10 &&
                b)
                snprintf(n->text, TEXT, "%s", l + at + b);
        } else if (nnote) {
            Note *n = &note[nnote - 1];
            Part p = {0};
            s32 *c = p.c, *b = n->box;
            if (sscanf(l, " box %d %d %d %d empty %d", b, b + 1, b + 2, b + 3, &n->empty) == 5)
                continue;
            if (sscanf(l, " face %d line %d corners %d : %d %d %d %d %d %d %d %d %d %d %d %d", &p.who, &p.line, &p.n, c,
                       c + 1, c + 2, c + 3, c + 4, c + 5, c + 6, c + 7, c + 8, c + 9, c + 10, c + 11) < 12 &&
                (sscanf(l, " point %d %d height %d color %d", c, c + 1, c + 2, c + 3) != 4 ||
                 (p.who = CELL + (c[1] & VMH - 1) * VMW + (c[0] & VMW - 1), 0)) &&
                (sscanf(l, " thing %d %15s %d %d", &p.who, p.name, c, c + 1) != 4 || (p.who += THING, 0)))
                continue;
            n->part = realloc(n->part, (n->nparts + 1) * sizeof p);
            n->part[n->nparts++] = p;
        }
    }
    fclose(f);
}
static void save(void) {
    SDL_CreateDirectory("review");
    FILE *f = fopen(FILE_ ".new", "w");
    struct stat s;
    if (!f) {
        snprintf(said, sizeof said, "can't write " FILE_);
        return;
    }
    fprintf(
        f,
        "# Notes from the viewer (build/demo --mark). \"note\" is open, \"done\" is not shown any more. Corners: 1/256 of a metre; line: in the scene's file when the note was made. review/polys/NUMBER.png: ours and the tape\n");
    for (int k = 0; k < nnote; k++) {
        const Note *n = &note[k];
        const double *q = n->cam;
        fprintf(f, "%s %d %s %.3f cam %.3f %.3f %.3f %.2f %.2f %.2f at %d %d : %s\n", n->open ? "note" : "done", n->id,
                n->scene, n->now, q[0], q[1], q[2], q[3], q[4], q[5], n->x, n->y, n->text);
        if (n->box[2])
            fprintf(f, "  box %d %d %d %d empty %d\n", n->box[0], n->box[1], n->box[2], n->box[3],
                    n->empty); /* in the picture; empty: points nothing was drawn in */
        for (int i = 0; i < n->nparts; i++) {
            const Part *p = &n->part[i];
            s32 who = p->who < 0 ? -1 - p->who : p->who;
            if (who >= THING)
                fprintf(f, "  thing %d %s %d %d\n", who - THING, p->name, p->c[0], p->c[1]);
            else if (who >= CELL)
                fprintf(f, "  point %d %d height %d color %d\n", p->c[0], p->c[1], p->c[2], p->c[3]);
            else {
                fprintf(f, "  face %d line %d corners %d :", who, p->line, p->n);
                for (int j = 0; j < p->n * 3 && j < 12; j++)
                    fprintf(f, " %d", p->c[j]);
                fputc('\n', f);
            }
        }
    }
    int bad = ferror(f) | fclose(f);
    if (bad || rename(FILE_ ".new", FILE_))
        snprintf(said, sizeof said, "can't write " FILE_);
    if (!stat(FILE_, &s))
        stamp = s.st_mtime;
}
void markScene(const char *name) {
    static int once;
    if (!once)
        load(), once = 1;
    snprintf(here, 32, "%s", name);
    find();
    texScene(name);
}
void markPoll(void) {
    struct stat s;
    if (!markTyping && !stat(FILE_, &s) && s.st_mtime != stamp)
        load(), find();
}

static int has(const Note *n, s32 o) {
    if (n->open && !strcmp(n->scene, here))
        for (int i = 0; i < n->nparts; i++)
            if (n->part[i].who == o)
                return 1;
    return 0;
}
void markPick(s32 x, s32 y, int more, int paint) {
    s32 o = owners[y][x], r = o >= CELL && o < THING ? markBrush : 0;
    *said = 0;
    if (!more && !paint && o < 0) {
        holes();
        int id = hole[y][x];
        if (id && !isSky(id)) {
            const u16 *b = hbox[id];
            s32 x0 = b[0], y0 = b[1], x1 = b[2], y1 = b[3];
            markBox(x0 > 1 ? x0 - 2 : 0, y0 > 1 ? y0 - 2 : 0, x1 < W - 2 ? x1 + 2 : W - 1, y1 < H - 2 ? y1 + 2 : H - 1);
            return;
        }
    }
    if (!more && !paint && o >= 0 && o < CELL && nlayers[y][x]) { /* again at the same point: what lies under it */
        depth = abs(x - lastx) + abs(y - lasty) < 3 && nsel == 1 ? depth + 1 : 0;
        lastx = x;
        lasty = y;
        int k = nlayers[y][x];
        if (depth) {
            markClear();
            if (depth >= k) {
                depth = -1;
                lastx = -9;
                return;
            }
            select_(layers[y][x][k - 1 - depth], 1);
            snprintf(said, sizeof said, "%d of %d here, click again for the next", depth + 1, k);
            return;
        }
    }
    if (!more && !paint) {
        int was = nsel == 1 && sel[0] == o;
        markClear();
        if (was || o < 0)
            return;
        for (int k = 0; k < nnote; k++)
            if (has(&note[k], o)) {
                cur = k;
                for (int i = 0; i < note[k].nparts; i++)
                    select_(note[k].part[i].who, 1);
                return;
            }
    } else
        cur = -1;
    int on = paint || !mark(o) || !(*mark(o) & SELECTED);
    for (s32 dz = -r; dz <= r; dz++)
        for (s32 dx = -r; dx <= r; dx++)
            if (dx * dx + dz * dz <= r * r + r / 2) {
                s32 q = o;
                if (r) {
                    s32 cx = (o - CELL) % VMW + dx & VMW - 1, cz = (o - CELL) / VMW + dz & VMH - 1;
                    q = CELL + cz * VMW + cx;
                }
                select_(q, on);
            }
}
#if SDL_VERSION_ATLEAST(3, 4, 0)
#define KIND "png"
#define SAVE SDL_SavePNG
#else /* an older SDL can't write those */
#define KIND "bmp"
#define SAVE SDL_SaveBMP
#endif
static void picture(int id, const u16 *tape) {
    static u16 b[H][W * 2];
    char p[64];
    SDL_CreateDirectory("review/polys");
    snprintf(p, 64, "review/polys/%d." KIND, id);
    for (int y = 0; y < H; y++) {
        memcpy(b[y], fb[y], sizeof fb[y]);
        markTint(b[y], y);
        if (tape)
            memcpy(b[y] + W, tape + y * W, W * 2);
        else
            memset(b[y] + W, 0, W * 2);
    }
    SDL_Surface *s = SDL_CreateSurfaceFrom(tape ? W * 2 : W, H, SDL_PIXELFORMAT_XBGR1555, b, sizeof b[0]),
                *q = s ? SDL_ConvertSurface(s, SDL_PIXELFORMAT_RGB24) : 0;
    if (!q || !SAVE(q, p))
        fprintf(stderr, "%s: %s\n", p, SDL_GetError());
    SDL_DestroySurface(q);
    SDL_DestroySurface(s);
}
int markKey(SDL_Window *w, const SDL_Event *e, const View *v, const u16 *tape) {
    if (markTyping) {
        size_t n = strlen(typed);
        const char *add = 0;
        char *clip = 0;
        if (e->type == SDL_EVENT_TEXT_INPUT)
            add = e->text.text;
        if (e->type == SDL_EVENT_KEY_DOWN) {
            SDL_Keycode k = e->key.key;
            if (k == SDLK_BACKSPACE && n) {
                do
                    n--;
                while (n && (typed[n] & 0xC0) == 0x80);
                typed[n] = 0;
            }
            if (k == SDLK_V && e->key.mod & (SDL_KMOD_GUI | SDL_KMOD_CTRL))
                add = clip = SDL_GetClipboardText();
            if (k == SDLK_ESCAPE) {
                markTyping = 0;
                SDL_StopTextInput(w);
            }
            if (k == SDLK_RETURN || k == SDLK_KP_ENTER) {
                markTyping = 0;
                SDL_StopTextInput(w);
                if (!n)
                    return 1;
                if (cur >= 0) {
                    snprintf(note[cur].text, TEXT, "%s", typed);
                    snprintf(said, sizeof said, "note %d changed", note[cur].id);
                    save();
                    return 1;
                }
                int id = 1;
                for (int i = 0; i < nnote; i++)
                    if (note[i].id >= id)
                        id = note[i].id + 1;
                note = realloc(note, (nnote + 1) * sizeof *note);
                Note *q = &note[nnote++];
                *q = (Note){.id = id, .open = 1, .now = v->now, .x = v->x, .y = v->y, .nparts = nsel};
                const Cam *c = &v->c;
                snprintf(q->scene, 32, "%s", here);
                snprintf(q->text, TEXT, "%s", typed);
                double cam[6] = {
                    c->x / 256.,           c->y / 256., c->z / 256., c->yaw * 360 / 65536., c->pitch * 360 / 65536.,
                    c->roll * 360 / 65536.};
                memcpy(q->cam, cam, sizeof cam);
                if (box[0] >= 0)
                    memcpy(q->box, box, sizeof box), q->empty = empty;
                q->part = malloc((nsel + 1) * sizeof(Part));
                for (int i = 0; i < nsel; i++) {
                    q->part[i] = describe(sel[i]);
                    *mark(sel[i]) |= NOTED;
                }
                picture(id, tape);
                save();
                markClear();
                if (!*said)
                    snprintf(said, sizeof said, "note %d saved", id);
            }
        }
        for (const char *a = add; a && *a && n < TEXT - 1; a++)
            typed[n++] = (u8)*a < 32 ? ' ' : *a, typed[n] = 0;
        SDL_free(clip);
        return e->type == SDL_EVENT_KEY_DOWN || e->type == SDL_EVENT_TEXT_INPUT;
    }
    if (e->type != SDL_EVENT_KEY_DOWN)
        return 0;
    switch (e->key.key) {
    case SDLK_RETURN:
    case SDLK_KP_ENTER:
        snprintf(typed, TEXT, "%s", cur >= 0 ? note[cur].text : "");
        *said = 0;
        markTyping = 1;
        SDL_StartTextInput(w);
        return 1;
    case SDLK_BACKSPACE:
    case SDLK_DELETE:
        if (cur >= 0) {
            snprintf(said, sizeof said, "note %d taken away", note[cur].id);
            note[cur].open = 0;
            save();
            find();
        }
        return 1;
    case SDLK_ESCAPE:
        markClear();
        *said = 0;
        return 1;
    case SDLK_X:
        markEdges ^= 1;
        return 1;
    case SDLK_G:
        markHoles ^= 1;
        return 1;
    case SDLK_LEFTBRACKET:
        if (markBrush)
            markBrush--;
        return 1;
    case SDLK_RIGHTBRACKET:
        if (markBrush < 12)
            markBrush++;
        return 1;
    }
    return 0;
}
void markTint(u16 *row, s32 y) {
    if (markHoles && !y)
        holes();
    for (s32 x = 0; x < W; x++) {
        s32 o = owners[y][x];
        const u8 *m = mark(o);
        int k = m ? *m : 0, r = row[x] & 31, g = row[x] >> 5 & 31, b = row[x] >> 10;
        int edge = (x && owners[y][x - 1] != o) || (y && owners[y - 1][x] != o);
        if (markEdges && edge)
            r = g = b = 31;
        if (k & SELECTED) {
            r = (r + 31) / 2;
            g /= 2;
            b = (b + 31) / 2;
            if (edge)
                r = b = 31, g = 0;
        } else if (k & NOTED) {
            r = (r * 3 + 31) / 4;
            g = (g * 3 + 26) / 4;
            b = b * 3 / 4;
            if (edge)
                r = 31, g = 26, b = 0;
        }
        if (markHoles && hole[y][x]) {
            if (isSky(hole[y][x]))
                r = (r + 20) / 2, g /= 2, b = (b + 20) / 2;
            else
                r = 31, g = 0, b = 31;
        }
        if (box[0] >= 0 && x >= box[0] && x <= box[2] && y >= box[1] && y <= box[3] &&
            (x == box[0] || x == box[2] || y == box[1] || y == box[3]))
            r = g = 31, b = 0;
        row[x] = RGB(r, g, b);
    }
}
static const char *what(s32 o, char *b, size_t n) {
    static const char *kinds[] = {"one colour", "textured", "glow", "land"};
    *b = 0;
    if (o < 0)
        return "";
    Part p = describe(o);
    if (o >= THING)
        snprintf(b, n, "%s at %.1f %.1f", p.name, p.c[0] / 256., p.c[1] / 256.);
    else if (o >= CELL)
        snprintf(b, n, "map point %d %d, height %.2f, colour %d", p.c[0], p.c[1], p.c[2] / 4., p.c[3]);
    else if (face[o].kind == TEXTURED || face[o].kind == LEVEL)
        snprintf(b, n, "polygon %d, line %d, texture %d", o, p.line, face[o].tex);
    else
        snprintf(b, n, "polygon %d, line %d, %s", o, p.line, kinds[face[o].kind & 3]);
    return b;
}
void markText(SDL_Renderer *r, float x, float y, int columns, const View *v) {
    if (box[0] >= 0 && !markTyping) {
        if (boxcam.x == 1 << 30)
            boxcam = v->c;
        else if (memcmp(&boxcam, &v->c, sizeof boxcam))
            markClear();
    } /* a box belongs to one view */
    char b[600], q[160];
    int open = 0, lost = 0, there = -1;
    s32 o = v->x >= 0 ? owners[v->y][v->x] : -1;
    for (int k = 0; k < nnote; k++) {
        if (note[k].open && !strcmp(note[k].scene, here))
            open++, lost += note[k].lost > 0;
        if (there < 0 && o >= 0 && has(&note[k], o))
            there = k;
    }
    SDL_SetRenderDrawColor(r, 150, 160, 180, 255);
    SDL_RenderDebugText(
        r, x, y,
        "WASD QE move  drag: look  wheel: ahead  click: pick, again: the one under  shift: more  option-drag: box  G holes  X outlines  H haze  T textures  R demo camera");
    SDL_SetRenderDrawColor(r, 220, 225, 235, 255);
    snprintf(b, sizeof b, "%s", what(o, q, sizeof q));
    if (scene.kind == VOXEL)
        snprintf(b + strlen(b), 60, "%sbrush %d ([ ])", *b ? "   " : "", markBrush);
    SDL_RenderDebugText(r, x, y + 11, b);
    snprintf(b, sizeof b, "%d selected   %d notes in this scene", nsel, open);
    if (lost)
        snprintf(b + strlen(b), 80, ", %d with polygons that have changed since", lost);
    if (*said)
        snprintf(b + strlen(b), 170, "   %s", said);
    SDL_RenderDebugText(r, x + columns * 8 - 8 * (float)strlen(b), y + 11, b);
    if (markTyping) {
        SDL_SetRenderDrawColor(r, 255, 255, 255, 255);
        int n = strlen(typed), room = 2 * columns - 8, from = n > room ? n - room : 0;
        snprintf(b, sizeof b, "note: %s_", typed + from);
    } else if (cur >= 0) {
        SDL_SetRenderDrawColor(r, 255, 215, 90, 255);
        snprintf(b, sizeof b, "note %d: %s   (Enter: change it, Backspace: take it away)", note[cur].id,
                 note[cur].text);
    } else if (there >= 0) {
        SDL_SetRenderDrawColor(r, 255, 215, 90, 255);
        snprintf(b, sizeof b, "note %d: %s", note[there].id, note[there].text);
    } else {
        SDL_SetRenderDrawColor(r, 150, 160, 180, 255);
        snprintf(b, sizeof b,
                 box[0] >= 0 ? "Enter: write a note about this box"
                 : nsel      ? "Enter: write a note about what is selected"
                             : "Enter: write a note about this view");
    }
    int n = strlen(b);
    SDL_RenderDebugTextFormat(r, x, y + 22, "%.*s", columns, b);
    if (n > columns)
        SDL_RenderDebugTextFormat(r, x, y + 33, "%.*s", columns, b + columns);
}
