/* The viewer (SDL3), and pictures for the tests:  demo --dump SCENE.txt OUT.raw t t t ...  writes 320x200 RGB24 for
 * each time */
#include "mark.h"
#include "trace.h"
#include <SDL3/SDL.h>
#include <fcntl.h>
#include <math.h>
#include "ending.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

/* the free camera: metres to the right, up (the world's up) and ahead, as it looks; turned by degrees to the right and
 * up in the picture, also when it is tilted */
/* the edges of the polygons that are seen: a line wherever one point belongs to another polygon than the next. bare: on
 * black, without the picture */
static int wire;
static void wires(SDL_Renderer *r, const SDL_FRect *to, float kx, float ky, int bare) {
    static SDL_FRect q[W * H * 2];
    int n = 0;
    float d = SDL_max(1, SDL_floorf(kx / 3));
    if (bare) {
        SDL_SetRenderDrawColor(r, 0, 0, 0, 255);
        SDL_RenderFillRect(r, &(SDL_FRect){to->x, to->y, W * kx, H * ky});
    }
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++) {
            if (x + 1 < W && owners[y][x] != owners[y][x + 1])
                q[n++] = (SDL_FRect){SDL_floorf(to->x + (x + 1) * kx - d / 2), SDL_floorf(to->y + y * ky), d,
                                     SDL_ceilf(ky) + d};
            if (y + 1 < H && owners[y][x] != owners[y + 1][x])
                q[n++] = (SDL_FRect){SDL_floorf(to->x + x * kx), SDL_floorf(to->y + (y + 1) * ky - d / 2),
                                     SDL_ceilf(kx) + d, d};
        }
    SDL_SetRenderDrawColor(r, 90, 255, 120, 255);
    SDL_RenderFillRects(r, q, n);
    SDL_SetRenderDrawColor(r, 0, 0, 0, 255);
}
#define ANG(a) ((a) * M_PI / 32768)
static void step(Cam *c, double right, double up, double ahead) {
    static double rest[3];
    double y = ANG(c->yaw), p = ANG(c->pitch), r = ANG(c->roll);
    double m[3] = {right * (cos(y) * cos(r) - sin(y) * sin(p) * sin(r)) + ahead * sin(y) * cos(p),
                   right * cos(p) * sin(r) + up + ahead * sin(p),
                   right * (-sin(y) * cos(r) - cos(y) * sin(p) * sin(r)) + ahead * cos(y) * cos(p)};
    s32 *to[3] = {&c->x, &c->y, &c->z};
    for (int i = 0; i < 3; i++) {
        double v = m[i] * ONE + rest[i], w = floor(v);
        *to[i] += (s32)w;
        rest[i] = v - w;
    }
}
static void look(Cam *c, double right, double up) {
    double r = ANG(c->roll), k = cos(ANG(c->pitch));
    if (k < .2)
        k = .2;
    double p = c->pitch + (right * sin(r) + up * cos(r)) * 65536 / 360, top = 85 * 65536 / 360.;
    c->yaw += lrint((right * cos(r) - up * sin(r)) / k * 65536 / 360);
    c->pitch = lrint(p > top ? top : p < -top ? -top : p);
}
static char list[32][64];
static int nlist, at;
static time_t stamp;
static u16 *tape;
static size_t tapesize;
static float tapefrom;
static float from[33], till[33]; /* from, till: the scenes' times on the tape */
static u16 out[H][W * 2];
static char *pathOf(int i) {
    static char p[128];
    snprintf(p, 128, "scenes/%s.txt", list[i]);
    return p;
}
static void open_(int i) {
    char p[128];
    struct stat s;
    at = (i + nlist) % nlist;
    loadScene(pathOf(at));
    markScene(list[at]);
    if (!stat(pathOf(at), &s))
        stamp = s.st_mtime;
    if (tape)
        munmap(tape, tapesize);
    tape = 0;
    snprintf(p, 128, "build/tape/%s.raw", list[at]);
    int f = open(p, O_RDONLY);
    tapefrom = scene.t0;
    for (int k = 0; f < 0 && k < nlist; k++)
        if (k != at && scene.t0 >= from[k] && scene.t0 < till[k]) {
            snprintf(p, 128, "build/tape/%s.raw", list[k]);
            f = open(p, O_RDONLY);
            tapefrom = from[k];
        } /* a trial: the tape of the scene it stands for */
    if (f >= 0) {
        fstat(f, &s);
        tapesize = s.st_size;
        tape = mmap(0, tapesize, PROT_READ, MAP_PRIVATE, f, 0);
        if (tape == MAP_FAILED)
            tape = 0;
        close(f);
    }
}
/* The sound: two files along the tape (tools/fm/show_sound.py), the song and the tape's own. While it plays, its clock
 * is the picture's. */
#define RATE 44100
static struct {
    s16 *at;
    u8 *map;
    size_t frames, size;
    time_t stamp;
} snd[2];
static const char *sndname[] = {"song", "tape"};
static int ending = FADE;
static SDL_AudioStream *stream;
static int which, on, delay;
static double head, late;
static Uint64 when; /* under the stream's lock: the next frame to hand out, and when that was asked for */
static void sound(int i) {
    char p[64];
    struct stat s;
    snprintf(p, 64, "build/sound/%s.wav", sndname[i]);
    if (stat(p, &s) || s.st_mtime == snd[i].stamp || s.st_size < 64)
        return;
    int f = open(p, O_RDONLY);
    u8 *m = mmap(0, s.st_size, PROT_READ, MAP_PRIVATE, f, 0);
    close(f);
    if (m == MAP_FAILED)
        return;
    size_t o = 12;
    while (o + 8 < (size_t)s.st_size && memcmp(m + o, "data", 4))
        o += 8 + (*(u32 *)(m + o + 4) + 1 & ~1u);
    if (o + 8 >= (size_t)s.st_size) {
        munmap(m, s.st_size);
        return;
    }
    SDL_LockAudioStream(stream);
    if (snd[i].map)
        munmap(snd[i].map, snd[i].size);
    snd[i].map = m;
    snd[i].at = (s16 *)(m + o + 8);
    snd[i].frames = (s.st_size - o - 8) / 4;
    snd[i].size = s.st_size;
    snd[i].stamp = s.st_mtime;
    SDL_UnlockAudioStream(stream);
}
static void SDLCALL more(void *u, SDL_AudioStream *st, int need, int total) {
    static s16 b[2048][2];
    if (need <= 0)
        return;
    when = SDL_GetTicksNS();
    for (int n = (need + 3) / 4; n > 0;) {
        int k = SDL_min(n, 2048);
        long p = (long)head;
        int c = which;
        const s16 *a = c < 2 ? snd[c].at : 0;
        memset(b, 0, sizeof b);
        if (on && a)
            for (int i = 0; i < k; i++)
                if (p + i >= 0 && p + i < (long)snd[c].frames)
                    b[i][0] = a[(p + i) * 2], b[i][1] = a[(p + i) * 2 + 1];
        if (on && c == 0 && ending == FADE && (p + k) / (double)RATE > FADE_FROM)
            for (int i = 0; i < k; i++) {
                float g = fadegain((p + i) / (double)RATE);
                b[i][0] = lrintf(b[i][0] * g);
                b[i][1] = lrintf(b[i][1] * g);
            } /* the tape's own sound has its fade */
        if (on)
            head += k;
        SDL_PutAudioStreamData(st, b, k * 4);
        n -= k;
    }
}
static double heard(void) {
    SDL_LockAudioStream(stream);
    double t = head / RATE - late + (SDL_GetTicksNS() - when) / 1e9;
    SDL_UnlockAudioStream(stream);
    return t;
} /* what comes out of the speaker now */
static void cue(double t, int go) {
    if (!stream)
        return;
    SDL_LockAudioStream(stream);
    head = t * RATE;
    on = go;
    when = SDL_GetTicksNS();
    SDL_UnlockAudioStream(stream);
}
static void times(int i) {
    char l[256];
    FILE *f = fopen(pathOf(i), "r");
    from[i] = till[i] = 0;
    while (f && fgets(l, 256, f)) {
        sscanf(l, "time %f %f", &from[i], &till[i]);
        if (endfade && !strncmp(l, "fadeout", 7))
            till[i] = FADE_END;
    }
    if (f)
        fclose(f);
}
static void rgb(u16 c, u8 *o) {
    for (int k = 0; k < 3; k++) {
        int v = c >> (5 * k) & 31;
        o[k] = v << 3 | v >> 2;
    }
}
static float seek(float t, int show) { /* opens the scene that is on then; this one stays if it is (a scene not in the
                                          show, or a draft of one) */
    if (t >= from[at] && t < till[at])
        return t;
    t = SDL_clamp(t, from[0], till[show - 1] - .04f);
    int k = 0;
    while (k < show - 1 && t >= from[k + 1])
        k++;
    if (k != at)
        open_(k);
    return t;
}
static float top;
static int across = W; /* marking: the scenes' names on top; how many points the picture is wide */
static void tab(int i, int show, float *x0, float *x1) {
    int n = 0, a = 0;
    for (int k = 0; k < show; k++) {
        if (k == i)
            a = n;
        n += strlen(list[k]) + 2;
    }
    *x0 = (float)a / n;
    *x1 = (float)(a + strlen(list[i]) + 2) / n;
}
static int tabAt(float x, int show) {
    for (int i = 0; i < show; i++) {
        float a, b;
        tab(i, show, &a, &b);
        if (x >= a && x < b)
            return i;
    }
    return -1;
}
#ifdef SCRIPT
#include "../tools/viewer_script.h"
#endif
/* the tape's pictures: which one is on, and when it is on the tape */
static int pictureAt(float t) {
    return (int)((t - tapefrom) * 25);
}
static float pictureTime(int i) {
    return (ceilf(tapefrom * 25 - .25f) + i) / 25;
}
int main(int argc, char **argv) {
    if (argc > 4 && !strncmp(argv[1], "--dump",
                             6)) { /* --dump with the camera fitted to the tape, --dump-smooth with the release's */
        fitted = strncmp(argv[1], "--dump-smooth", 13) != 0;
        endfade = !strstr(argv[1], "-loop"); /* --dump-smooth-loop: with the ending that starts over */
        Cam c;
        u8 o[3];
        FILE *f = fopen(argv[3], "wb");
        if (!f || !loadScene(argv[2]))
            return 1;
        long poly = 0, pix = 0, divs = 0, maxp = 0;
        for (int i = 4; i < argc; i++) {
            float t = atof(argv[i]);
            sceneCam(t, &c);
            sceneDraw(t, &c);
            poly += cost.polys;
            pix += cost.pixels;
            divs += cost.divs;
            if (cost.polys > maxp)
                maxp = cost.polys;
            for (int k = 0; k < W * H; k++) {
                rgb(fb[k / W][k % W], o);
                fwrite(o, 3, 1, f);
            }
        }
        int n = argc - 4;
        printf("%s: %d corners, %d faces; a picture: %ld polygons (most %ld), %ld points, %ld divisions\n", scene.name,
               nvtx, nface, poly / n, maxp, pix / n, divs / n);
        fclose(f);
        return 0;
    }
    FILE *f = fopen("scenes/demo.txt", "r");
    if (!f) {
        fprintf(stderr, "start it in the project's folder\n");
        return 1;
    }
    const int notice = !access("scenes/notice.txt", R_OK);
    if (notice)
        strcpy(list[nlist++],
               "notice"); /* tools/notice.py: what is a stand-in in this build, shown before the first scene */
    while (nlist < 32 && fscanf(f, "%63s", list[nlist]) == 1)
        nlist++;
    fclose(f);
    int show = nlist;
    for (int k = 0; k < nlist; k++)
        times(k);
    int first = 0, only = 0, marking = 0, beside = 0, trace = 0;
    float from_ = -1;
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--list")) {
            for (int k = 0; k < nlist; k++) {
                loadScene(pathOf(k));
                printf("%-9s %6.1f to %5.1f s\n", list[k], scene.t0, scene.t1);
            }
            return 0;
        }
        if (!strcmp(argv[i], "--scene") && i + 1 < argc) {
            int k = 0;
            i++;
            while (k < nlist && strcmp(list[k], argv[i]))
                k++;
            if (k == nlist && nlist < (int)(sizeof list / sizeof *list)) {
                char q[96];
                snprintf(q, 96, "scenes/%s.txt", argv[i]);
                FILE *g = fopen(q, "r");
                if (g) {
                    fclose(g);
                    snprintf(list[nlist++], sizeof *list, "%s", argv[i]);
                    times(nlist - 1);
                }
            } /* a trial that is not in demo.txt */
            if (k == nlist) {
                fprintf(stderr, "no scene '%s'; --list shows them\n", argv[i]);
                return 1;
            }
            first = k;
            only = 1;
        } else if (!strcmp(argv[i], "--mark"))
            marking = 1;
        else if (!strcmp(argv[i], "--trace"))
            trace = 1;
        else if (!strcmp(argv[i], "--fitted"))
            fitted = 1;
        else if (!strcmp(argv[i], "--beside"))
            beside = 1;
        else if (!strcmp(argv[i], "--wire"))
            wire = 1;
        else if (!strcmp(argv[i], "--ending") && i + 1 < argc &&
                 (!strcmp(argv[i + 1], "fade") || !strcmp(argv[i + 1], "loop")))
            ending = argv[++i][0] == 'f' ? FADE : LOOP, endfade = ending == FADE;
        else if (!strcmp(argv[i], "--time") && i + 1 < argc)
            from_ = atof(argv[++i]);
        else {
            fprintf(
                stderr,
                "usage: demo [--beside] [--wire] [--fitted] [--mark] [--trace] [--ending fade|loop] [--scene NAME] [--time SECONDS_ON_THE_TAPE] [--list]\n"
                "--scene repeats that scene; --time alone picks the scene that is on then\n"
                "--beside: starts with the tape beside ours, as o does\n"
                "--fitted, or c: the camera as fitted to the tape picture by picture, instead of the smooth one; the window's title says which\n"
                "space pause  , . a picture back, on (0.04 s; with shift 1/60 s)  n p next, previous scene  l repeat the scene  o tape: off, beside, blend, difference\n"
                "left right 2 s back, on (with shift 10)  home the scene's start  mouse on the bar below: anywhere in the show\n"
                "--ending, or e: the last picture goes dark with the music and the show stops (space: again), or it starts over at once\n"
                "m sound: the song, the tape, off  - = picture 10 ms later, earlier than the sound\n"
                "tab, or --mark: marking what looks wrong, with a free camera: click polygons, Enter, write; kept in review/polys.txt. t there: all textures of the scene, to group those that are the same, kept in review/textures.txt\n"
                "t, or --trace: tracing outlines on the tape, corner by corner; kept in review/trace.txt\n"
                "x wireframe: over the picture, alone, off (or --wire)  f free camera (w a s d q e, arrows, shift)  k print the camera  esc quit\n");
            return strcmp(argv[i], "--help") != 0;
        }
    }
    if (from_ >= 0 && !only)
        for (int k = 0; k < nlist; k++) {
            loadScene(pathOf(k));
            if (from_ >= scene.t0 && from_ < scene.t1)
                first = k;
        }
    if (!SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO) && !SDL_Init(SDL_INIT_VIDEO)) {
        fprintf(stderr, "%s\n", SDL_GetError());
        return 1;
    }
    SDL_Rect room = {0, 0, 1600, 900};
    SDL_GetDisplayUsableBounds(SDL_GetPrimaryDisplay(), &room);
    const int wide_ = SDL_min(1800, room.w - 20); /* marking: ours and the tape beside each other */
    SDL_Window *w;
    SDL_Renderer *r;
    if (!SDL_CreateWindowAndRenderer(fitted ? "32X demo - camera: fitted (c)" : "32X demo - camera: smooth keys (c)",
                                     marking || beside ? wide_ : 960,
                                     marking || beside ? wide_ * 338 / 1000 + 120 : 672, SDL_WINDOW_RESIZABLE, &w,
                                     &r)) {
        fprintf(stderr, "%s\n", SDL_GetError());
        return 1;
    }
    SDL_SetRenderVSync(r, 1);
    SDL_Texture *t = SDL_CreateTexture(r, SDL_PIXELFORMAT_XBGR1555, SDL_TEXTUREACCESS_STREAMING, W * 2, H);
    SDL_SetTextureScaleMode(t, SDL_SCALEMODE_NEAREST);
    open_(first);
    float now = from_ >= scene.t0 && from_ < scene.t1 ? from_ : scene.t0;
    if (trace && !marking)
        traceStart();
    int play = !marking && !traceOpen, haze = 1, press = 0, dragged = 0, bx = 0, by = 0;
    float px = 0, py = 0, mx = -1, my = -1;
    SDL_FRect to = {0};
    View view = {0};
    const u16 *tp = 0;
    int fly = 0, mode = marking || beside, quit = 0, drag = 0, moved = 1, was = 0;
    Cam c = {0};
    sceneCam(now, &c);
    Uint64 last = SDL_GetTicksNS();
    int n = 0;
    SDL_SetHint(SDL_HINT_AUDIO_DEVICE_SAMPLE_FRAMES, "512");
    SDL_AudioSpec spec = {SDL_AUDIO_S16LE, 2, RATE}, dev;
    int frames = 512;
    if ((stream = SDL_OpenAudioDeviceStream(SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK, &spec, more, 0))) {
        if (SDL_GetAudioDeviceFormat(SDL_GetAudioStreamDevice(stream), &dev, &frames))
            late = 2. * frames / dev.freq;
        sound(0);
        sound(1);
        if (!snd[0].at) {
            which = 1;
            fprintf(stderr, "no build/sound/song.wav: tools/fm/show_sound.py makes it\n");
        }
        SDL_ResumeAudioStreamDevice(stream);
    } else
        fprintf(stderr, "no sound: %s\n", SDL_GetError());
    while (!quit) {
        SDL_Event e;
        Uint64 q = SDL_GetTicksNS();
        float dt = (q - last) / 1e9f;
        last = q;
        while (SDL_PollEvent(&e)) {
            float hit = -1;
            int ww, wh;
            SDL_GetWindowSize(w, &ww, &wh);
            if (e.type == SDL_EVENT_QUIT)
                quit = 1;
            if (e.type == SDL_EVENT_MOUSE_BUTTON_UP)
                drag = 0;
            if (e.type == SDL_EVENT_MOUSE_BUTTON_DOWN && e.button.y > wh * 27 / 28) {
                drag = 1;
                hit = e.button.x;
            }
            if (e.type == SDL_EVENT_MOUSE_MOTION && drag)
                hit = e.motion.x;
            if (marking) { /* the mouse: a click picks, dragging turns the camera, the wheel goes ahead */
                int shift = (SDL_GetModState() & (SDL_KMOD_SHIFT | SDL_KMOD_GUI | SDL_KMOD_CTRL)) != 0;
                if (e.type == SDL_EVENT_MOUSE_MOTION)
                    mx = e.motion.x, my = e.motion.y;
                if (e.type == SDL_EVENT_MOUSE_BUTTON_DOWN || e.type == SDL_EVENT_MOUSE_BUTTON_UP)
                    mx = e.button.x, my = e.button.y;
                if (to.w > 0) {
                    int x = floorf((mx - to.x) * across / to.w), y = floorf((my - to.y) * H / to.h);
                    if (x >= 0 && x < W && y >= 0 && y < H)
                        view.x = x, view.y = y;
                    else
                        view.x = view.y = -1;
                }
                if (!drag && !(e.type == SDL_EVENT_MOUSE_BUTTON_DOWN && my < top) &&
                    texKey(w, &e, mx, my, view.x >= 0 ? owners[view.y][view.x] : -1))
                    continue;
                if (e.type == SDL_EVENT_MOUSE_BUTTON_DOWN && !drag && !markTyping) {
                    if (my < top) {
                        int k = tabAt(mx * 1. / ww, show);
                        if (k >= 0 && k != at) {
                            open_(k);
                            now = scene.t0;
                            fly = 0;
                            moved = 1;
                        }
                    } else if (view.x >= 0)
                        press = e.button.button != 1 || SDL_GetModState() & SDL_KMOD_ALT ? 3
                                : shift                                                  ? 2
                                                                                         : 1,
                        dragged = 0, px = mx, py = my, bx = view.x, by = view.y;
                }
                if (press == 2 && !texOpen && view.x >= 0 && e.type == SDL_EVENT_MOUSE_MOTION &&
                    (dragged || fabsf(mx - px) + fabsf(my - py) > 5))
                    dragged = 1, markPick(view.x, view.y, 1, 1);
                if (press == 3 && !texOpen && view.x >= 0 && e.type == SDL_EVENT_MOUSE_MOTION &&
                    (dragged || fabsf(mx - px) + fabsf(my - py) > 5)) {
                    if (!dragged)
                        dragged = 1, play = 0;
                    markBox(bx, by, view.x, view.y);
                }
                if (press == 1 && e.type == SDL_EVENT_MOUSE_MOTION &&
                    (dragged || fabsf(mx - px) + fabsf(my - py) > 5)) {
                    if (!dragged)
                        dragged = fly = 1, play = 0;
                    look(&c, -e.motion.xrel * 90 / to.w, e.motion.yrel * 90 / to.w);
                }
                if (e.type == SDL_EVENT_MOUSE_BUTTON_UP) {
                    if (press && !dragged && view.x >= 0 && e.button.button == 1) {
                        if (texOpen)
                            texPick(owners[view.y][view.x]);
                        else
                            markPick(view.x, view.y, press == 2, 0);
                    }
                    press = 0;
                }
                if (e.type == SDL_EVENT_MOUSE_WHEEL && !markTyping) {
                    fly = 1;
                    play = 0;
                    step(&c, 0, 0, e.wheel.y * (shift ? 4 : 1));
                }
                view.now = now;
                view.c = c;
                if (!texOpen && markKey(w, &e, &view, tp))
                    continue;
            }
            if (traceOpen && !marking && !drag) {
                int way = 0;
                if (traceEvent(&e, &to, pictureTime(pictureAt(now)), &way)) {
                    if (way) /* the middle of the picture: rounding can't lead to the next one */
                        now = SDL_clamp(tapefrom + (pictureAt(now) + way + .5f) / 25, scene.t0, scene.t1 - .001f);
                    fly = play = 0;
                    moved = 1;
                    continue;
                }
            }
            if (hit >= 0) {
                now = seek(from[0] + (till[show - 1] - from[0]) * SDL_clamp(hit / ww, 0, .9999f), show);
                if (marking)
                    fly = play = 0;
                moved = 1;
            }
            if (e.type != SDL_EVENT_KEY_DOWN)
                continue;
            float jump = e.key.mod & SDL_KMOD_SHIFT ? 10 : 2;
            int pressed = 1;
            switch (e.key.key) {
            case SDLK_ESCAPE:
                quit = 1;
                break;
            case SDLK_C:
                fitted ^= 1;
                open_(at);
                SDL_SetWindowTitle(w, fitted ? "32X demo - camera: fitted (c)" : "32X demo - camera: smooth keys (c)");
                break;
            case SDLK_TAB:
                marking ^= 1;
                if (marking) {
                    play = 0;
                    if (!mode)
                        mode = 1;
                } else
                    markClear();
                break;
            case SDLK_T:
                if (!marking)
                    traceStart(), play = 0;
                break;
            case SDLK_H:
                haze ^= 1;
                pressed = 0;
                break;
            case SDLK_R:
                fly = 0;
                pressed = 0;
                break;
            case SDLK_SPACE:
                play ^= 1;
                if (play && !fly && !only && at == show - 1 && now >= FADE_END)
                    now = seek(from[notice], show);
                break;
            case SDLK_E:
                if (marking)
                    pressed = 0;
                else {
                    SDL_LockAudioStream(stream);
                    ending ^= 1;
                    SDL_UnlockAudioStream(stream);
                    pressed = 0;
                    endfade = ending == FADE;
                    for (int k = 0; k < nlist; k++)
                        times(k);
                    if (at == show - 1) {
                        open_(at);
                        if (now >= scene.t1)
                            now = scene.t0;
                    }
                }
                break;
            case SDLK_N:
                open_(at + 1);
                now = scene.t0;
                sceneCam(now, &c);
                break;
            case SDLK_P:
                open_(at - 1);
                now = scene.t0;
                sceneCam(now, &c);
                break;
            case SDLK_LEFT:
                if (!fly && !marking)
                    now = seek(now - jump, show);
                break;
            case SDLK_RIGHT:
                if (!fly && !marking)
                    now = seek(now + jump, show);
                break;
            case SDLK_HOME:
                now = scene.t0;
                break;
            case SDLK_M:
                which = (which + 1) % 3;
                pressed = 0;
                break;
            case SDLK_MINUS:
                delay -= 10;
                pressed = 0;
                break;
            case SDLK_EQUALS:
                delay += 10;
                pressed = 0;
                break;
            case SDLK_O:
                mode = (mode + 1) % 4;
                break; /* ours, beside, blend, difference */
            case SDLK_F:
                fly ^= 1;
                break;
            case SDLK_L:
                only ^= 1;
                break;
            case SDLK_X:
                wire = (wire + 1) % 3;
                pressed = 0;
                break;
            case SDLK_COMMA:
            case SDLK_LESS:
            case SDLK_PERIOD:
            case SDLK_GREATER: { /* a picture of the tape; with shift one of the 32X's television, the finest there is
                                  */
                const int way = e.key.key == SDLK_PERIOD || e.key.key == SDLK_GREATER ? 1 : -1;
                play = 0;
                if (marking)
                    fly = 0;
                if (e.key.mod & SDL_KMOD_SHIFT)
                    now = scene.t0 + (roundf((now - scene.t0) * 59.94f) + way) / 59.94f;
                else
                    now += way * .04f;
                break;
            }
            case SDLK_K:
                printf("cam %.2f  %.2f %.2f %.2f  %.1f %.1f %.1f\n", now, c.x / 256., c.y / 256., c.z / 256.,
                       c.yaw * 360 / 65536., c.pitch * 360 / 65536., c.roll * 360 / 65536.);
                fflush(stdout);
                pressed = 0;
                break;
            default:
                pressed = 0;
            }
            moved |= pressed && e.key.key != SDLK_O && e.key.key != SDLK_F && e.key.key != SDLK_L;
        }
        struct stat s;
        if (n++ % 20 == 0) {
            if (!stat(pathOf(at), &s) && s.st_mtime != stamp)
                open_(at);
            if (stream)
                sound(0), sound(1);
            markPoll();
        }
        if (moved || play != was) {
            cue(now, play);
            moved = 0;
            was = play;
        } else if (play) {
            now += dt;
            if (stream) {
                double h = heard() + delay / 1000.;
                if (fabs(h - now) > .1)
                    now = h;
                else
                    now += (h - now) * .1;
            }
        } /* even steps, drawn to the sound's clock */
        if (now >= scene.t1) {
            if (fly || only) {
                now = scene.t0;
                moved = 1;
            } else if (ending == FADE && at == show - 1) {
                if (now >= FADE_END)
                    now = FADE_END, play = 0;
            } /* dark: the music is gone */
            else {
                int k = (at + 1) % nlist;
                if (at >= show - 1)
                    k = notice;
                if (k == notice || now >= from[k]) {
                    open_(k);
                    if (now < scene.t0 || now >= scene.t1) {
                        now = scene.t0;
                        moved = 1;
                    }
                }
            }
        }
        if (now < scene.t0)
            now = scene.t0;
        int gap = now >= scene.t1; /* the tape is black here and there between two scenes */
        if (texTime >= 0)
            now = texTime, texTime = -1, fly = play = 0, moved = 1;
        if (marking && !fly && !markTyping && !texTyping &&
            !(SDL_GetModState() & (SDL_KMOD_GUI | SDL_KMOD_CTRL))) { /* any of these takes the camera over */
            static const SDL_Scancode by[] = {SDL_SCANCODE_W,    SDL_SCANCODE_A,    SDL_SCANCODE_S,  SDL_SCANCODE_D,
                                              SDL_SCANCODE_Q,    SDL_SCANCODE_E,    SDL_SCANCODE_UP, SDL_SCANCODE_DOWN,
                                              SDL_SCANCODE_LEFT, SDL_SCANCODE_RIGHT};
            for (int i = 0; i < 10; i++)
                if (SDL_GetKeyboardState(0)[by[i]]) {
                    sceneCam(now, &c);
                    fly = 1;
                    play = 0;
                    break;
                }
        }
        if (!fly)
            sceneCam(now, &c);
        else if (!markTyping && !texTyping && !(SDL_GetModState() & (SDL_KMOD_GUI | SDL_KMOD_CTRL))) {
            const bool *k = SDL_GetKeyboardState(0);
            double v = dt * (k[SDL_SCANCODE_LSHIFT] ? 40 : 10), d = dt * 66;
            step(&c, (k[SDL_SCANCODE_D] - k[SDL_SCANCODE_A]) * v, (k[SDL_SCANCODE_E] - k[SDL_SCANCODE_Q]) * v,
                 (k[SDL_SCANCODE_W] - k[SDL_SCANCODE_S]) * v);
            look(&c, (k[SDL_SCANCODE_RIGHT] - k[SDL_SCANCODE_LEFT]) * d,
                 (k[SDL_SCANCODE_UP] - k[SDL_SCANCODE_DOWN]) * d);
        }
        layerson = marking || wire;
        if (gap)
            memset(fb, 0, sizeof fb);
        else {
            s32 a = fognear, b = fogfar;
            if (!haze)
                fognear = 220 * ONE, fogfar = 240 * ONE;
            sceneDraw(now, &c);
            fognear = a;
            fogfar = b;
        }
        if (marking || wire)
            for (int y = 0; y < H; y++)
                for (int x = 0; x < W; x++)
                    if (gap || y < rows0 || y >= rows1 || x < cols0 || x >= cols1)
                        owners[y][x] = -1;
        size_t fr = (size_t)pictureAt(now) * W * H;
        tp = tape && (fr + W * H) * 2 <= tapesize ? tape + fr : 0;
        const int tracing = traceOpen && !marking;
        int m = tape && !tracing ? mode : 0;
        if ((m || tracing) && !tp) {
            static const u16 none[W * H];
            tp = none;
        } /* past the strip's end: black, but the window keeps its layout */
        const int two = marking && texOpen;
        if (two && m == 1)
            m = 0;
        int wide = m == 1 ? W * 2 : W;
        for (int y = 0; y < H; y++)
            for (int x = 0; x < wide; x++) {
                u16 a = tracing && !traceOurs ? tp[y * W + x] : x < W ? fb[y][x] : tp[y * W + x - W];
                if (m >= 2) {
                    u16 b = tp[y * W + x];
                    int o = 0;
                    for (int k = 0; k < 15; k += 5) {
                        int p = a >> k & 31, g = b >> k & 31;
                        o |= (m == 2 ? (p + g) / 2 : SDL_min(31, abs(p - g) * 2)) << k;
                    }
                    a = o;
                }
                out[y][x] = a;
            }
        if (marking)
            for (int y = 0; y < H; y++)
                markTint(out[y], y);
        across = wide;
        SDL_UpdateTexture(t, 0, out, sizeof out[0]);
        SDL_FRect part = tracing ? tracePart() : (SDL_FRect){0, 0, wide, H};
        int ww, wh;
        SDL_GetRenderOutputSize(r, &ww, &wh);
        float as = (wide / 320.f) * 293 / 198, bar = wh / 28.f, sc = ww / 1200.f;
        if (sc < 1)
            sc = 1;
        top = marking ? 20 * sc : 0;
        float foot = marking || tracing ? 50 * sc : 0, left = two ? ww * .5f : 0,
              k = SDL_min((ww - left) / as, wh - bar - top - foot);
        to = (SDL_FRect){left + (ww - left - k * as) / 2, top + (wh - bar - top - foot - k) / 2, k * as, k};
        SDL_RenderClear(r);
        SDL_RenderTexture(r, t, &part, &to);
        if (wire && !gap && !tracing)
            wires(r, &to, to.w / wide, to.h / H, wire == 2);
        for (int i = 0; i < show; i++) { /* the whole show: a box for each scene, and where we are */
            float u = ww / (till[show - 1] - from[0]), x0 = (from[i] - from[0]) * u, x1 = (till[i] - from[0]) * u;
            int me = i == at;
            SDL_SetRenderDrawColor(r, me ? 90 : 48, me ? 110 : 52, me ? 170 : 66, 255);
            SDL_RenderFillRect(r, &(SDL_FRect){x0 + 1, wh - bar + 3, x1 - x0 - 2, bar - 6});
        }
        SDL_SetRenderDrawColor(r, 255, 210, 90, 255);
        SDL_RenderFillRect(r, &(SDL_FRect){(now - from[0]) / (till[show - 1] - from[0]) * ww - 1.5f, wh - bar, 3, bar});
        SDL_SetRenderDrawColor(r, 0, 0, 0, 255);
        if (marking) {
            for (int i = 0; i < show; i++) {
                float x0, x1;
                tab(i, show, &x0, &x1);
                int me = i == at;
                SDL_SetRenderDrawColor(r, me ? 90 : 48, me ? 110 : 52, me ? 170 : 66, 255);
                SDL_RenderFillRect(r, &(SDL_FRect){x0 * ww + 1, 1, (x1 - x0) * ww - 2, top - 3});
            }
            SDL_SetRenderScale(r, sc, sc);
            for (int i = 0; i < show; i++) {
                float x0, x1;
                tab(i, show, &x0, &x1);
                SDL_SetRenderDrawColor(r, 235, 235, 240, 255);
                SDL_RenderDebugText(r, (x0 + x1) / 2 * ww / sc - strlen(list[i]) * 4, 5, list[i]);
            }
            if (!texOpen)
                view.now = now, view.c = c, markText(r, 8, (wh - bar) / sc - 47, ww / sc / 8 - 2, &view);
            SDL_SetRenderScale(r, 1, 1);
            if (texOpen) {
                float d = SDL_GetWindowPixelDensity(w);
                texDraw(r, top, wh - bar, ww / 2, sc, mx * d, my * d);
            }
            SDL_SetRenderDrawColor(r, 0, 0, 0, 255);
        }
        if (tracing) {
            const float t_ = pictureTime(pictureAt(now));
            traceDraw(r, &to, t_);
            SDL_SetRenderScale(r, sc, sc);
            traceText(r, 8, (wh - bar) / sc - 47, t_);
            SDL_SetRenderScale(r, 1, 1);
            SDL_SetRenderDrawColor(r, 0, 0, 0, 255);
        }
#ifdef SCRIPT
        script(w, r, &to);
#endif
        SDL_RenderPresent(r);
        if (n % 15 == 0) {
            char b[240];
            snprintf(b, 240, "%s %.*f  %s  sound: %s%s  %d polygons %dk points %d divisions%s%s", list[at],
                     play ? 2 : 3, now, ending == FADE ? "fades out" : "starts over",
                     !stream || which == 2 ? "off" : sndname[which], delay ? delay > 0 ? " +" : " -" : "", cost.polys,
                     cost.pixels / 1000, cost.divs,
                     fly    ? "  free camera"
                     : only ? "  repeats"
                            : "",
                     mode && !tp ? "  (no tape: tools/tape.py)" : "");
            SDL_SetWindowTitle(w, b);
        }
    }
    return 0;
}
