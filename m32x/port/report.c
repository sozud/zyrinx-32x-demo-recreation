/* The page after the last scene: how many pictures a second each scene had on this machine, beside what our ares says,
   and where on the tape its slowest picture is. It runs from the cartridge (the section is crash.c's): there is time,
   and SDRAM is short. For the tape's time: build/demo --mark --time SECONDS */
#include "../../src/r3d.h"
#include "rom.h"
#include "report.h"
#define IO16(a) (*(volatile u16 *)(a))
#define HERE __attribute__((section(".crash"), noinline))
extern const u8 smallfont[95][8];
extern const RomScene *const scenes[];
typedef struct {
    char name[12];
    u16 ares; /* pictures a second * 10, 0: not known */
    s32 from; /* where it begins on the tape, hundredths of a second */
} Known;
static const Known known[] = {KNOWN}; /* rates.py */
static const char build[] = BUILD;
#define WHITE 0x7fff
#define YELLOW 0x03ff
static HERE volatile u16 *say(volatile u16 *at, const char *s, u32 color) {
    for (; *s; s++, at += 8)
        for (s32 y = 0; y < 8; y++)
            for (s32 x = 0; x < 8; x++)
                if (smallfont[*s - 32][y] >> (7 - x) & 1)
                    at[y * W + x] = color;
    return at;
}
static HERE void number(volatile u16 *at, u32 v, s32 digits, s32 point,
                        u32 color) { /* right-aligned; point: so many digits behind it */
    char s[12];
    s32 i = digits;
    s[i] = 0;
    for (s32 k = 0; i > 0; k++) {
        if (point && k == point) {
            s[--i] = '.';
            if (!i)
                break;
        }
        s[--i] = v || k <= point ? '0' + v % 10 : ' ';
        v /= 10;
    }
    say(at, s, color);
}
#define AT(column, row) (to + (row) * 8 * W + (column) * 8)
HERE void testpage(volatile u16 *to, const Test *test, s32 sound) {
    s32 any = 0;
    for (s32 i = 0; i < W * H; i++)
        to[i] = 0;
    say(say(AT(1, 0), "SELF-TEST. BUILD ", YELLOW), build, YELLOW);
    say(AT(1, 2), "ONE PICTURE OF EACH SCENE      MS", YELLOW);
    for (s32 i = 0; scenes[i]; i++) {
        say(AT(1, 3 + i), known[i].name, WHITE);
        if (test[i].bad) { /* which bands, from the top */
            any = 1;
            volatile u16 *at = say(AT(12, 3 + i), "BAD ", YELLOW);
            for (s32 b = 0; b < 8; b++)
                at = say(at, test[i].bad >> b & 1 ? "X" : "-", YELLOW);
        } else
            say(AT(12, 3 + i), "OK", WHITE);
        number(AT(29, 3 + i), test[i].ticks * 128 / 23011, 5, 0, WHITE);
    }
    say(AT(1, 22), any ? "SOME PICTURES ARE WRONG" : "ALL PICTURES ARE RIGHT", any ? YELLOW : WHITE);
    say(AT(1, 23), sound ? "YOU SHOULD HEAR THREE DRUMS NOW" : "NO ANSWER FROM THE DRUMS", YELLOW);
}
HERE void report(volatile u16 *to, const Run *run, const Test *test) {
    /* the television's pictures in 100 seconds, PAL's as ../sound/main68.c counts them */
    const s32 ntsc = IO16(0x20004100) >> 15, second = ntsc ? 5994 : 5938;
    s32 row = 5, any = 0;
    for (s32 i = 0; i < W * H; i++)
        to[i] = 0;
    say(AT(1, 0), "32X DEMO REPORT. PLEASE SEND A PHOTO", YELLOW);
    say(say(say(AT(1, 1), "BUILD ", WHITE), build, WHITE), ntsc ? "  NTSC" : "  PAL", WHITE);
    say(AT(1, 3), "SCENE       FPS  ARES  SLOWEST  TAPE S", YELLOW);
    for (s32 i = 0; scenes[i]; i++) {
        const Run *r = &run[i];
        if (!scenes[i]->kind)
            continue; /* a card */
        say(AT(1, row), known[i].name, WHITE);
        if (r->hit)
            any = 1, say(AT(10, row), "+", YELLOW);
        if (r->n && r->ticks) {
            number(AT(12, row), (second * r->n / r->ticks + 5) / 10, 4, 1, WHITE);
            number(AT(24, row), (r->worst * 100000 + second / 2) / second, 4, 0, WHITE);
            say(AT(29, row), "MS", WHITE);
            number(AT(32, row), known[i].from + r->worstat * 5000 / 2997, 6, 2, WHITE);
        } else
            say(AT(24, row), "NOT SHOWN", WHITE);
        if (known[i].ares)
            number(AT(18, row), known[i].ares, 4, 1, WHITE);
        row += 2;
    }
    if (any)
        say(AT(1, 23), "+ JOYPAD USED THERE", YELLOW);
#ifdef SELFTEST
    s32 bad = 0;
    for (s32 i = 0; scenes[i]; i++)
        bad += !!test[i].bad;
    if (bad)
        number(say(AT(24, 24), "SELF-TEST BAD", YELLOW), bad, 2, 0, YELLOW);
    else
        say(AT(24, 24), "SELF-TEST OK", WHITE);
#endif
    say(AT(1, 24), "START: PLAY IT AGAIN", WHITE);
#ifdef SELFTEST
    if (!any)
        say(AT(1, 23), "IN 30 SECONDS: A SPEED TEST", WHITE);
#endif
}
