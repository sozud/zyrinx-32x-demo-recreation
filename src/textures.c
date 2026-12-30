/* The viewer's page of textures (T while marking): every piece of a texture that the scene uses, those that look alike
   beside each other. Pieces that are the same are clicked and saved as a group, in review/textures.txt */
#include "mark.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define FILE_ "review/textures.txt"
#define MOST 1024
#define LINE 400
typedef struct {
    int sheet, u0, v0, u1, v1, faces, sel;
    float at[8][8][3];
    SDL_Texture *t;
    SDL_FRect box;
} Tile;
typedef struct {
    int id, open, n;
    char scene[32], text[LINE], (*tile)[64];
} Group;
int texOpen, texTyping;
float texTime = -1;
static Tile tile[MOST];
static float best[MOST];
static int most_[MOST];
static float pane;
static int shown = -2, relook = 1;
static int ntile, stale = 1, loaded, shift_ = -1;
static Group *group;
static int ngroup, over = -1;
static float scroll, tall, zoom = 1;
static char scene_[32], typed[LINE], said[160];

static void nameOf(const Tile *t, char *b) {
    snprintf(b, 64, "%s %d %d %d %d", sheetName(t->sheet), t->u0, t->v0, t->u1, t->v1);
}
static u16 colorAt(int s, int u, int v) {
    const Sheet *h = &sheet[s];
    int w = h->wide & 15;
    u &= (1 << w) - 1;
    v &= h->rows;
    size_t i = ((size_t)v << w) + u;
    return h->wide & LOW ? tilepal[h->wide & FOGGY ? 15 : 31][((const signed char *)h->at)[i] / 2 + 64] : h->at[i];
}
static float differ(const Tile *a, const Tile *b) { /* turned over either way or not, whichever is nearest */
    float best = 1e9f;
    for (int f = 0; f < 4; f++) {
        float d = 0;
        for (int y = 0; y < 8; y++)
            for (int x = 0; x < 8; x++)
                for (int c = 0; c < 3; c++)
                    d += fabsf(a->at[y][x][c] - b->at[f & 2 ? 7 - y : y][f & 1 ? 7 - x : x][c]);
        if (d < best)
            best = d;
    }
    return best;
}
static u8 whole[MAXSHEET]; /* shown as one: a texture that repeats, or one that is cut into pieces used once each, or in
                              very many ways */
static void rect(const Face *f, int *q) {
    q[0] = q[1] = 1 << 20;
    q[2] = q[3] = 0;
    for (int i = 0; i < f->n; i++) {
        int u = f->uv[i][0], v = f->uv[i][1];
        if (u < q[0])
            q[0] = u;
        if (u > q[2])
            q[2] = u;
        if (v < q[1])
            q[1] = v;
        if (v > q[3])
            q[3] = v;
    }
    int s = f->tex - MAXTEX, w = 1 << (sheet[s].wide & 15);
    if (f->kind == LEVEL || q[2] - q[0] > w || q[3] - q[1] > sheet[s].rows + 1)
        whole[s] = 1;
    if (whole[s])
        q[0] = q[1] = 0, q[2] = w - 1, q[3] = sheet[s].rows;
}
static int tileOf(s32 o) { /* the piece on a face, or -1 */
    if (o < 0 || o >= nface || (face[o].kind != TEXTURED && face[o].kind != LEVEL) || face[o].tex < MAXTEX)
        return -1;
    int q[4], s = face[o].tex - MAXTEX;
    rect(&face[o], q);
    for (int i = 0; i < ntile; i++) {
        const Tile *t = &tile[i];
        if (t->sheet == s && t->u0 == q[0] && t->v0 == q[1] && t->u1 == q[2] && t->v1 == q[3])
            return i;
    }
    return -1;
}
static void load(void) {
    static char l[2048];
    for (int i = 0; i < ngroup; i++)
        free(group[i].tile);
    ngroup = 0;
    loaded = 1;
    FILE *f = fopen(FILE_, "r");
    if (!f)
        return;
    while (fgets(l, sizeof l, f)) {
        char w[16], s[32];
        int id, at = 0;
        l[strcspn(l, "\n")] = 0;
        if (sscanf(l, "%15s %d %31s : %n", w, &id, s, &at) == 3 && at && (!strcmp(w, "same") || !strcmp(w, "done"))) {
            group = realloc(group, (ngroup + 1) * sizeof *group);
            Group *g = &group[ngroup++];
            memset(g, 0, sizeof *g);
            g->id = id;
            g->open = *w == 's';
            snprintf(g->scene, 32, "%s", s);
            snprintf(g->text, LINE, "%s", l + at);
        } else if (ngroup && !strncmp(l, "  tile ", 7)) {
            Group *g = &group[ngroup - 1];
            g->tile = realloc(g->tile, (g->n + 1) * 64);
            snprintf(g->tile[g->n++], 64, "%s", l + 7);
        }
    }
    fclose(f);
}
static void save(void) {
    SDL_CreateDirectory("review");
    FILE *f = fopen(FILE_ ".new", "w");
    if (!f) {
        snprintf(said, sizeof said, "can't write " FILE_);
        return;
    }
    fprintf(
        f,
        "# Textures that are the same, from the viewer (build/demo --mark, T). tile: sheet, then u v from and u v to in its texels. \"done\" is not shown any more\n");
    for (int i = 0; i < ngroup; i++) {
        const Group *g = &group[i];
        fprintf(f, "%s %d %s : %s\n", g->open ? "same" : "done", g->id, g->scene, g->text);
        for (int k = 0; k < g->n; k++)
            fprintf(f, "  tile %s\n", g->tile[k]);
    }
    int bad = ferror(f) | fclose(f);
    if (bad || rename(FILE_ ".new", FILE_))
        snprintf(said, sizeof said, "can't write " FILE_);
}
static int groupOf(const Tile *t) {
    char b[64];
    nameOf(t, b);
    for (int i = 0; i < ngroup; i++)
        if (group[i].open && !strcmp(group[i].scene, scene_))
            for (int k = 0; k < group[i].n; k++)
                if (!strcmp(group[i].tile[k], b))
                    return i;
    return -1;
}
void texScene(const char *name) {
    if (strcmp(name, scene_))
        scroll = 0;
    snprintf(scene_, 32, "%s", name);
    stale = 1;
    over = -1;
}
static void gather(void) {
    for (int i = 0; i < ntile; i++)
        SDL_DestroyTexture(tile[i].t);
    memset(tile, 0, sizeof tile);
    ntile = 0;
    stale = 0;
    relook = 1;
    static int many[MAXSHEET], uses[MAXSHEET];
    memset(many, 0, sizeof many);
    memset(uses, 0, sizeof uses);
    memset(whole, 0, sizeof whole);
    for (int pass = 0; pass < 2; pass++) {
        ntile = 0;
        for (int i = 0; i < nface; i++) {
            const Face *f = &face[i];
            if ((f->kind != TEXTURED && f->kind != LEVEL) || f->tex < MAXTEX)
                continue;
            int s = f->tex - MAXTEX, q[4], k;
            rect(f, q);
            if (!pass)
                uses[s]++;
            for (k = 0; k < ntile; k++)
                if (tile[k].sheet == s && tile[k].u0 == q[0] && tile[k].v0 == q[1] && tile[k].u1 == q[2] &&
                    tile[k].v1 == q[3])
                    break;
            if (k == MOST)
                continue;
            if (k == ntile) {
                tile[ntile++] = (Tile){s, q[0], q[1], q[2], q[3]};
                if (!pass)
                    many[s]++;
            }
            tile[k].faces++;
        }
        if (!pass) {
            memset(tile, 0, sizeof tile);
            for (int s = 0; s < nsheet; s++)
                whole[s] |= many[s] > 64 || uses[s] < 2 * many[s];
        }
    }
    for (int i = 0; i < ntile; i++) {
        Tile *t = &tile[i];
        int w = t->u1 - t->u0 + 1, h = t->v1 - t->v0 + 1;
        for (int y = 0; y < 8; y++)
            for (int x = 0; x < 8; x++) {
                int xa = x * w / 8, xb = (x + 1) * w / 8, ya = y * h / 8, yb = (y + 1) * h / 8, n = 0;
                if (xb <= xa)
                    xb = xa + 1;
                if (yb <= ya)
                    yb = ya + 1;
                float c[3] = {0};
                for (int v = ya; v < yb; v++)
                    for (int u = xa; u < xb; u++, n++) {
                        u16 p = colorAt(t->sheet, t->u0 + u, t->v0 + v);
                        c[0] += p & 31;
                        c[1] += p >> 5 & 31;
                        c[2] += p >> 10 & 31;
                    }
                for (int k = 0; k < 3; k++)
                    t->at[y][x][k] = c[k] / n;
            }
    }
    for (int i = 1; i < ntile; i++) { /* next comes the one most like the last */
        int b = i;
        float d = 1e9f;
        for (int k = i; k < ntile; k++) {
            float e = differ(&tile[i - 1], &tile[k]);
            if (e < d)
                d = e, b = k;
        }
        Tile q = tile[i];
        tile[i] = tile[b];
        tile[b] = q;
    }
}
static void pixels(SDL_Renderer *r, Tile *t) {
    int w = t->u1 - t->u0 + 1, h = t->v1 - t->v0 + 1;
    u16 *b = malloc(w * h * 2);
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++)
            b[y * w + x] = colorAt(t->sheet, t->u0 + x, t->v0 + y);
    t->t = SDL_CreateTexture(r, SDL_PIXELFORMAT_XBGR1555, SDL_TEXTUREACCESS_STATIC, w, h);
    if (t->t) {
        SDL_UpdateTexture(t->t, 0, b, w * 2);
        SDL_SetTextureScaleMode(t->t, SDL_SCALEMODE_NEAREST);
        SDL_SetTextureBlendMode(t->t, SDL_BLENDMODE_NONE);
    }
    free(b);
}
/* when each is seen best: the scene is drawn at 120 times, and the points of each counted */
static void look(void) {
    static int at[MAXF], n[MOST];
    for (int i = 0; i < nface; i++)
        at[i] = tileOf(i);
    for (int i = 0; i < ntile; i++)
        best[i] = -1, most_[i] = 0;
    for (int k = 0; k < 120; k++) {
        float t = scene.t0 + (scene.t1 - scene.t0) * (k + .5f) / 120;
        Cam c;
        memset(n, 0, sizeof n);
        sceneCam(t, &c);
        sceneDraw(t, &c);
        for (int y = rows0; y < rows1; y++)
            for (int x = cols0; x < cols1; x++) {
                s32 o = owners[y][x];
                if (o >= 0 && o < nface && at[o] >= 0)
                    n[at[o]]++;
            }
        for (int i = 0; i < ntile; i++)
            if (n[i] > most_[i])
                most_[i] = n[i], best[i] = t;
    }
}
static void show(void) { /* in the scene: those that are clicked, or else the one under the mouse */
    int any = 0;
    for (int i = 0; i < ntile; i++)
        any |= tile[i].sel;
    markClear();
    for (int i = 0; i < nface; i++) {
        int k = tileOf(i);
        if (k >= 0 && (any ? tile[k].sel : k == over))
            markFace(i);
    }
}
static void toggle(s32 under) {
    texOpen ^= 1;
    *said = 0;
    shown = -2;
    if (texOpen) {
        if (stale)
            gather();
        int k = tileOf(under);
        if (k >= 0) {
            tile[k].sel = 1;
            shift_ = k;
        }
    }
}
void texPick(s32 o) {
    int k = tileOf(o);
    if (k >= 0)
        tile[k].sel ^= 1, shift_ = k;
    else if (o >= 0)
        snprintf(said, sizeof said, "no texture there: one colour, or shaded");
    shown = -2;
}
int texKey(SDL_Window *w, const SDL_Event *e, float mx, float my,
           s32 under) { /* 1: used up. mx, my in the window's own points */
    if (texTyping) {
        size_t n = strlen(typed);
        if (e->type == SDL_EVENT_TEXT_INPUT)
            for (const char *a = e->text.text; *a && n < LINE - 1; a++)
                typed[n++] = (u8)*a < 32 ? ' ' : *a, typed[n] = 0;
        if (e->type == SDL_EVENT_KEY_DOWN) {
            SDL_Keycode k = e->key.key;
            if (k == SDLK_BACKSPACE && n) {
                do
                    n--;
                while (n && (typed[n] & 0xC0) == 0x80);
                typed[n] = 0;
            }
            if (k == SDLK_ESCAPE)
                texTyping = 0, SDL_StopTextInput(w);
            if (k == SDLK_RETURN || k == SDLK_KP_ENTER) {
                texTyping = 0;
                SDL_StopTextInput(w);
                load();
                int id = 1, k = 0;
                for (int i = 0; i < ngroup; i++)
                    if (group[i].id >= id)
                        id = group[i].id + 1;
                group = realloc(group, (ngroup + 1) * sizeof *group);
                Group *g = &group[ngroup++];
                memset(g, 0, sizeof *g);
                g->id = id;
                g->open = 1;
                snprintf(g->scene, 32, "%s", scene_);
                snprintf(g->text, LINE, "%s", typed);
                g->tile = malloc(ntile * 64 + 64);
                for (k = 0; k < ntile; k++)
                    if (tile[k].sel)
                        nameOf(&tile[k], g->tile[g->n++]), tile[k].sel = 0;
                snprintf(said, sizeof said, "group %d saved: %d textures", id, g->n);
                save();
            }
        }
        return e->type == SDL_EVENT_KEY_DOWN || e->type == SDL_EVENT_TEXT_INPUT ||
               e->type == SDL_EVENT_MOUSE_BUTTON_DOWN || e->type == SDL_EVENT_MOUSE_WHEEL;
    }
    if (e->type == SDL_EVENT_KEY_DOWN && e->key.key == SDLK_T && !markTyping) {
        toggle(under);
        return 1;
    }
    if (!texOpen)
        return 0;
    if (e->type != SDL_EVENT_KEY_DOWN && mx * SDL_GetWindowPixelDensity(w) >= pane)
        return 0; /* the scene's side */
    shown = -2;
    if (e->type == SDL_EVENT_MOUSE_WHEEL) {
        if (SDL_GetModState() & (SDL_KMOD_CTRL | SDL_KMOD_GUI))
            zoom = SDL_clamp(zoom * (e->wheel.y > 0 ? 1.1f : 1 / 1.1f), .4f, 4);
        else
            scroll -= e->wheel.y * 40;
        return 1;
    }
    if (e->type == SDL_EVENT_MOUSE_BUTTON_DOWN) {
        const SDL_FPoint p = {mx * SDL_GetWindowPixelDensity(w), my * SDL_GetWindowPixelDensity(w)};
        over = -1;
        for (int i = 0; i < ntile; i++)
            if (tile[i].box.w > 0 && SDL_PointInRectFloat(&p, &tile[i].box))
                over = i;
        if (over < 0)
            return 0;
        int g = groupOf(&tile[over]), none = 1;
        for (int i = 0; i < ntile; i++)
            none &= !tile[i].sel;
        if (g >= 0 && none) {
            for (int i = 0; i < ntile; i++)
                tile[i].sel = groupOf(&tile[i]) == g;
        } else
            tile[over].sel ^= 1;
        if (tile[over].sel)
            texTime = best[over];
        *said = 0;
        return 1;
    }
    if (e->type != SDL_EVENT_KEY_DOWN)
        return 0;
    int n = 0;
    for (int i = 0; i < ntile; i++)
        n += tile[i].sel;
    switch (e->key.key) {
    case SDLK_ESCAPE:
        if (n)
            for (int i = 0; i < ntile; i++)
                tile[i].sel = 0;
        else
            texOpen = 0;
        return 1;
    case SDLK_RETURN:
    case SDLK_KP_ENTER:
        if (n < 2)
            snprintf(said, sizeof said, "click two or more first");
        else {
            *typed = 0;
            texTyping = 1;
            SDL_StartTextInput(w);
        }
        return 1;
    case SDLK_BACKSPACE:
    case SDLK_DELETE:
        for (int i = 0; i < ntile; i++)
            if (tile[i].sel) {
                int g = groupOf(&tile[i]);
                if (g >= 0) {
                    group[g].open = 0;
                    snprintf(said, sizeof said, "group %d taken away", group[g].id);
                }
                tile[i].sel = 0;
            }
        save();
        return 1;
    case SDLK_MINUS:
        zoom = SDL_max(.4f, zoom / 1.2f);
        return 1;
    case SDLK_EQUALS:
        zoom = SDL_min(4, zoom * 1.2f);
        return 1;
    }
    return 0;
}
static const u8 tint[8][3] = {{255, 200, 60},  {90, 220, 120}, {90, 170, 255},  {255, 120, 90},
                              {190, 130, 255}, {80, 220, 220}, {255, 140, 200}, {190, 200, 90}};
void texDraw(SDL_Renderer *r, float top, float foot, int ww, float sc, float mx,
             float my) { /* all in the renderer's points; the rows top to foot are the page's */
    if (!loaded)
        load();
    if (stale)
        gather();
    if (relook)
        look(), relook = 0;
    float cell = 104 * sc * zoom, line = 24 * sc, room = foot - top - 40 * sc;
    pane = ww;
    int across = SDL_max(1, (int)(ww / cell)), n = 0, uses = 0;
    tall = (ntile + across - 1) / across * (cell + line);
    if (shift_ >= 0)
        scroll = shift_ / across * (cell + line) - room / 2, shift_ = -1;
    if (scroll > tall - room)
        scroll = tall - room;
    if (scroll < 0)
        scroll = 0;
    SDL_SetRenderDrawColor(r, 14, 15, 20, 255);
    SDL_RenderFillRect(r, &(SDL_FRect){0, top, ww, foot - top});
    over = -1;
    for (int i = 0; i < ntile; i++) {
        Tile *t = &tile[i];
        float x = i % across * cell, y = top + i / across * (cell + line) - scroll;
        n += t->sel;
        uses += t->sel ? t->faces : 0;
        t->box.w = 0;
        if (y > top + room || y + cell + line < top)
            continue;
        if (!t->t)
            pixels(r, t);
        SDL_SetRenderClipRect(r, &(SDL_Rect){0, top, ww, room});
        int w = t->u1 - t->u0 + 1, h = t->v1 - t->v0 + 1, g = groupOf(t);
        float k = SDL_min((cell - 12 * sc) / w, (cell - 12 * sc) / h);
        SDL_FRect b = {x + (cell - w * k) / 2, y + (cell - h * k) / 2, w * k, h * k},
                  all = {x + 1, y + 1, cell - 2, cell + line - 3};
        if (mx >= x && mx < x + cell && my >= y && my < y + cell + line && my >= top && my < top + room)
            over = i;
        SDL_SetRenderDrawColor(r, over == i ? 52 : 28, over == i ? 56 : 30, over == i ? 72 : 38, 255);
        SDL_RenderFillRect(r, &all);
        t->box = (SDL_FRect){x, SDL_max(y, top), cell, SDL_min(y + cell + line, top + room) - SDL_max(y, top)};
        if (g >= 0) {
            const u8 *c = tint[group[g].id & 7];
            SDL_SetRenderDrawColor(r, c[0], c[1], c[2], 255);
            SDL_RenderFillRect(r, &(SDL_FRect){x + 1, y + cell, cell - 2, line - 2});
        }
        if (t->sel) {
            SDL_SetRenderDrawColor(r, 255, 0, 255, 255);
            SDL_RenderFillRect(r, &(SDL_FRect){b.x - 4 * sc, b.y - 4 * sc, b.w + 8 * sc, b.h + 8 * sc});
        }
        SDL_RenderTexture(r, t->t, 0, &b);
        SDL_SetRenderClipRect(r, 0);
        if (y + cell < top || y + cell + line > top + room)
            continue;
        SDL_SetRenderScale(r, sc, sc);
        if (g >= 0)
            SDL_SetRenderDrawColor(r, 0, 0, 0, 255);
        else
            SDL_SetRenderDrawColor(r, 170, 178, 195, 255);
        char q[80];
        const char *s = strrchr(sheetName(t->sheet), '_');
        int most = SDL_max(1, (int)(cell / sc / 8));
        snprintf(q, sizeof q, "%s", s ? s + 1 : sheetName(t->sheet));
        SDL_RenderDebugTextFormat(r, (x + 4 * sc) / sc, (y + cell) / sc + 2, "%.*s", most, q);
        if (g >= 0)
            snprintf(q, sizeof q, "%d uses  #%d", t->faces, group[g].id);
        else
            snprintf(q, sizeof q, "%d use%s", t->faces, t->faces == 1 ? "" : "s");
        SDL_RenderDebugTextFormat(r, (x + 4 * sc) / sc, (y + cell) / sc + 12, "%.*s", most, q);
        SDL_SetRenderScale(r, 1, 1);
    }
    if (over != shown)
        show(), shown = over;
    SDL_SetRenderDrawColor(r, 0, 0, 0, 255);
    SDL_RenderFillRect(r, &(SDL_FRect){0, top + room, ww, foot - top - room});
    SDL_SetRenderScale(r, sc, sc);
    const int cols = ww / sc / 8 - 2;
    float y = (foot - 38 * sc) / sc;
    char b[600];
    int open = 0;
    for (int i = 0; i < ngroup; i++)
        open += group[i].open && !strcmp(group[i].scene, scene_);
    SDL_SetRenderDrawColor(r, 150, 160, 180, 255);
    SDL_RenderDebugTextFormat(r, 8, y, "%.*s", cols,
                              "click those that are the same, Enter: save the group  Backspace: take a group away");
    SDL_SetRenderDrawColor(r, 220, 225, 235, 255);
    snprintf(b, sizeof b, "%d textures  %d clicked, on %d polygons  %d groups  %s", ntile, n, uses, open, said);
    SDL_RenderDebugTextFormat(r, 8, y + 11, "%.*s", cols, b);
    if (texTyping) {
        SDL_SetRenderDrawColor(r, 255, 255, 255, 255);
        snprintf(b, sizeof b, "note (may be empty), then Enter: %s_", typed);
        SDL_RenderDebugTextFormat(r, 8, y + 22, "%.*s", cols, b);
    } else if (over >= 0) {
        const Tile *t = &tile[over];
        int g = groupOf(t);
        snprintf(b, sizeof b, "%s, texels %d %d to %d %d, %d polygons%s%s", sheetName(t->sheet), t->u0, t->v0, t->u1,
                 t->v1, t->faces, g >= 0 ? "   group: " : "", g >= 0 ? group[g].text : "");
        SDL_RenderDebugTextFormat(r, 8, y + 22, "%.*s", cols, b);
    }
    SDL_SetRenderScale(r, 1, 1);
    SDL_SetRenderDrawColor(r, 0, 0, 0, 255);
}
