#include "trace.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#define FILE_ "review/trace.txt"
#define MOST 2048
#define CORNERS 24
#define THINGS 9 /* leaves 1 to 8, and the trunk */
typedef struct {
    int time, thing, n; /* time: hundredths of a second on the tape */
    float x[CORNERS], y[CORNERS];
} Outline;
static Outline all[MOST];
static int nall, thing = 1, held = -1, pan;
static float zoom = 1, left, up, mx, my;
int traceOpen, traceOurs;
static const u8 color[THINGS + 1][3] = {{0},           {255, 90, 90},   {255, 170, 40},  {250, 240, 70},  {110, 240, 90},
                                        {70, 230, 230}, {110, 150, 255}, {200, 120, 255}, {255, 130, 210}, {255, 255, 255}};
static int hundredths(float t) {
    return lroundf(t * 100);
}
static Outline *find(int time, int which) {
    for (int i = 0; i < nall; i++)
        if (all[i].time == time && all[i].thing == which)
            return &all[i];
    return 0;
}
static void save(void) {
    SDL_CreateDirectory("review");
    FILE *f = fopen(FILE_ ".new", "w");
    if (!f) {
        perror(FILE_);
        return;
    }
    fprintf(f, "# Outlines traced on the tape (build/demo --trace): time, thing (1 to 8 a leaf, 9 the trunk), then x y of "
               "each corner in points of the 320 x 200 picture\n");
    for (int i = 0; i < nall; i++) {
        if (!all[i].n)
            continue;
        fprintf(f, "%.2f %d", all[i].time / 100., all[i].thing);
        for (int k = 0; k < all[i].n; k++)
            fprintf(f, "  %.1f %.1f", all[i].x[k], all[i].y[k]);
        fputc('\n', f);
    }
    if (fclose(f) || rename(FILE_ ".new", FILE_))
        perror(FILE_);
}
void traceStart(void) {
    traceOpen = 1;
    traceOurs = 0;
    zoom = 1;
    left = up = 0;
    held = -1;
    pan = nall = 0;
    FILE *f = fopen(FILE_, "r");
    if (!f)
        return;
    char line[1024];
    while (nall < MOST && fgets(line, sizeof line, f)) {
        Outline o = {0};
        float t;
        int used, more;
        if (sscanf(line, "%f %d%n", &t, &o.thing, &used) != 2 || o.thing < 1 || o.thing > THINGS)
            continue;
        o.time = hundredths(t);
        while (o.n < CORNERS && sscanf(line + used, "%f %f%n", &o.x[o.n], &o.y[o.n], &more) == 2)
            used += more, o.n++;
        all[nall++] = o;
    }
    fclose(f);
}
SDL_FRect tracePart(void) {
    return (SDL_FRect){left, up, W / zoom, H / zoom};
}
static void keepInside(void) {
    left = SDL_clamp(left, 0, W - W / zoom);
    up = SDL_clamp(up, 0, H - H / zoom);
}
int traceEvent(const SDL_Event *e, const SDL_FRect *to, float t, int *way) {
    const int time = hundredths(t);
    Outline *o = find(time, thing);
    if (e->type == SDL_EVENT_MOUSE_MOTION)
        mx = e->motion.x, my = e->motion.y;
    if (e->type == SDL_EVENT_MOUSE_BUTTON_DOWN || e->type == SDL_EVENT_MOUSE_BUTTON_UP)
        mx = e->button.x, my = e->button.y;
    if (to->w <= 0)
        return 0;
    const float per = W / zoom / to->w, down = H / zoom / to->h;
    const float x = left + (mx - to->x) * per, y = up + (my - to->y) * down;
    const int inside = mx >= to->x && mx < to->x + to->w && my >= to->y && my < to->y + to->h;
    if (e->type == SDL_EVENT_MOUSE_BUTTON_UP) {
        if (held >= 0)
            save();
        held = -1;
        pan = 0;
        return 0;
    }
    if (e->type == SDL_EVENT_MOUSE_BUTTON_DOWN && inside) {
        if (e->button.button != 1) {
            pan = 1;
            return 1;
        }
        held = -1;
        float near = 8;
        for (int k = 0; o && k < o->n; k++) { /* a corner under the mouse is taken along */
            float d = hypotf((o->x[k] - x) / per, (o->y[k] - y) / down);
            if (d < near)
                near = d, held = k;
        }
        if (held >= 0)
            return 1;
        if (!o) {
            if (nall == MOST)
                return 1;
            o = &all[nall++];
            *o = (Outline){.time = time, .thing = thing};
        }
        if (o->n < CORNERS) {
            held = o->n++;
            o->x[held] = x;
            o->y[held] = y;
        }
        return 1;
    }
    if (e->type == SDL_EVENT_MOUSE_MOTION) {
        if (held >= 0 && o && held < o->n)
            o->x[held] = x, o->y[held] = y;
        if (pan) {
            left -= e->motion.xrel * per;
            up -= e->motion.yrel * down;
            keepInside();
        }
        return held >= 0 || pan;
    }
    if (e->type == SDL_EVENT_MOUSE_WHEEL) { /* what is under the mouse stays there */
        zoom = SDL_clamp(zoom * powf(1.15f, e->wheel.y), 1, 16);
        left = x - (mx - to->x) * W / zoom / to->w;
        up = y - (my - to->y) * H / zoom / to->h;
        keepInside();
        return 1;
    }
    if (e->type != SDL_EVENT_KEY_DOWN)
        return 0;
    const SDL_Keycode k = e->key.key;
    if (k >= SDLK_1 && k <= SDLK_9)
        thing = k - SDLK_0;
    else if (k == SDLK_BACKSPACE || k == SDLK_DELETE) { /* the last corner; with shift, or delete, the outline */
        if (o && o->n)
            o->n = k == SDLK_DELETE || e->key.mod & SDL_KMOD_SHIFT ? 0 : o->n - 1, save();
    } else if (k == SDLK_LEFT || k == SDLK_COMMA)
        *way = -1;
    else if (k == SDLK_RIGHT || k == SDLK_PERIOD)
        *way = 1;
    else if (k == SDLK_O)
        traceOurs ^= 1;
    else if (k == SDLK_ESCAPE || k == SDLK_T)
        traceOpen = 0;
    else
        return 0;
    held = -1;
    return 1;
}
void traceDraw(SDL_Renderer *r, const SDL_FRect *to, float t) {
    const int time = hundredths(t);
    const float sx = to->w * zoom / W, sy = to->h * zoom / H;
    SDL_Rect clip = {to->x, to->y, to->w, to->h};
    SDL_SetRenderClipRect(r, &clip);
    for (int i = 0; i < nall; i++) {
        const Outline *o = &all[i];
        if (o->time != time || !o->n)
            continue;
        SDL_SetRenderDrawColor(r, color[o->thing][0], color[o->thing][1], color[o->thing][2], 255);
        for (int k = 0; k < o->n; k++) {
            const int j = (k + 1) % o->n;
            const float x = to->x + (o->x[k] - left) * sx, y = to->y + (o->y[k] - up) * sy;
            SDL_RenderLine(r, x, y, to->x + (o->x[j] - left) * sx, to->y + (o->y[j] - up) * sy);
            const float s = o->thing == thing ? 4 : 2;
            SDL_RenderRect(r, &(SDL_FRect){x - s, y - s, 2 * s, 2 * s});
            if (!k) {
                char b[2] = {'0' + o->thing};
                SDL_RenderDebugText(r, x + 7, y - 4, b);
            }
        }
    }
    SDL_SetRenderClipRect(r, 0);
}
void traceText(SDL_Renderer *r, float x, float y, float t) {
    const int time = hundredths(t);
    int pictures = 0;
    for (int i = 0; i < nall; i++)
        pictures += all[i].thing == thing && all[i].n;
    char b[200];
    SDL_SetRenderDrawColor(r, color[thing][0], color[thing][1], color[thing][2], 255);
    snprintf(b, sizeof b, "tracing %s %d at %.2f s on %s   traced in %d pictures   zoom %.1f",
             thing == THINGS ? "the trunk," : "leaf", thing, time / 100., traceOurs ? "OURS" : "the tape", pictures, zoom);
    SDL_RenderDebugText(r, x, y, b);
    SDL_SetRenderDrawColor(r, 200, 200, 205, 255);
    SDL_RenderDebugText(r, x, y + 12, "click: a corner   drag a corner: move it   backspace: last corner away   delete: outline away");
    SDL_RenderDebugText(r, x, y + 24, "1-8: which leaf (keep its number in every picture)   9: trunk   left right: a picture back, on");
    SDL_RenderDebugText(r, x, y + 36, "wheel: zoom   right drag: move the view   o: tape or ours   t: done   saved by itself");
}
