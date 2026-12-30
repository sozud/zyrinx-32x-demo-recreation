// What the 68000 does all the time, from its own RAM: the television's pictures and the joypad for the SH-2s, and the
// music. The registers it shares with the SH-2s: see NOTES.md in ../port.
#include "song.h"
#include "../port/steps.h"
#define B(at) (*(volatile u8 *)(at))
#define W(at) (*(volatile u16 *)(at))
#define L(at) (*(volatile u32 *)(at))
#define YM ((volatile u8 *)0xa04000)
#define COMM 0xa15120
#define PAD (COMM + 12)
#define PICTURES (COMM + 14)

static void wait(void) {
    while (YM[0] & 128)
        ;
}
void ym(int port, int reg, int value) {
    volatile u8 *p = YM + port * 2;
    wait();
    p[0] = reg;
    wait();
    p[1] = value;
}
void psg(int value) {
    B(0xc00011) = value;
}
void drum(int voice, int value) {
    W(COMM + voice * 2) = value;
}

static void step68(int s) {
    L(PLACE68)++;
    W(PLACE68 + 4) = s;
}
#define crash ((void (*)(u32 why, u32 number, const u16 *stack))CRASH68)
#define bringup ((void (*)(u32 done))BRINGUP68)
static u8 invisible, held, toggles, again;
static u16 pictures, beat, quiet;
static u16 lines;
static u8 buttons(void) {  // Start A C B right left down up, 1: pressed
    u8 a = B(0xa10003), b; // . . C B right left down up, 0: pressed
    B(0xa10003) = 0;
    asm volatile("nop\n\tnop\n\tnop\n\tnop");
    b = B(0xa10003);
    B(0xa10003) = 0x40; // . . Start A
    return ~((a & 0x3f) | (b & 0x30) << 2);
}
static u32 wanted;
static u8 beats;
static u16 late = START; // so many ticks of the song pass before it starts
#ifdef NOTICE
static u8 waits = 1; // a card comes first: the first scene after it starts the song, by AGAIN
#else
enum { waits = 0 };
#endif
static void
nextperiod(void) { // timer A takes it when it runs out: the fraction is carried over, so that nothing adds up
    int n;
    wanted += ((const Song *)song)->period;
    n = 1024 - (wanted >> 16);
    wanted &= 0xffff;
    ym(0, 0x24, n >> 2);
    ym(0, 0x25, n & 3);
}
static void overflow(void) { // also counted while the player works: should a tick ever take longer than the timer, no
                             // beat is lost (none has, so far)
    if (YM[0] & 1)
        ym(0, 0x27, 0x15), nextperiod(), beats++;
}
// The picture's end must not be missed: it lasts 18,000 cycles.
void look(void) {
    u8 now = W(0xc00004) & 8, p;
    overflow();
    if (now == invisible)
        return;
    invisible = now;
    if (!now)
        return;
    p = W(COMM + 8) >> 8;
    if (p == DEAD >> 8 && W(COMM + 8) == DEAD)
        crash(BY_SH2, 0, 0);
    if (W(COMM + 8) != beat)
        beat = W(COMM + 8), quiet = 0, again |= (beat & 15) == AGAIN;
    else if (++quiet > 300)
        crash(NO_BEAT, 0, 0); /* the main SH-2 changes it for every picture */
    if ((beat & 15) == MEASURE)
        bringup(UP_TIMING); // which doesn't come back
#if TESTCRASH == 6
    if (pictures >= 400)
        asm volatile("move.w %%d0, (%0)" : : "a"(0xff0001));
#elif TESTCRASH == 7
    if (pictures >= 400)
        asm volatile("illegal");
#endif
    L(PLACE68)++;
    // PAL has 313 lines to a picture, not 262: counted so, the pictures keep to the song
    if (W(0xc00004) & 1 && (lines += 313 - 262) >= 262)
        lines -= 262, pictures++;
    W(PICTURES) = ++pictures;
    p = buttons();
    toggles ^= p & ~held;
    held = p;
    W(PAD) = toggles << 8 | p;
}

void main68(void) {
    int i, step = 0;
    u32 hold;
    step68(S_START_SOUND);
    W(0xa11200) = 0x100;
    W(0xa11100) = 0x100;
    while (B(0xa11100) & 1)
        ; // the Z80 stands still, the YM2612 is ours
    for (i = 0; i < 16; i++)
        if ((i & 3) < 3)
            ym(0, 0x80 + i, 255), ym(1, 0x80 + i, 255);
    for (i = 0; i < 7; i++)
        if (i != 3)
            ym(0, 0x28, i);
    ym(0, 0x2b, 0);
    ym(0, 0x22, 8);
    psg(0x9f);
    psg(0xbf);
    psg(0xdf);
    psg(0xff);
    psg(0xe7);
    play_init();
    for (i = 4; i < 16; i += 4)
        L(COMM + i) = 0;
    W(0xa15100) |= 0x8000; // the SH-2s get the 32X's picture hardware
    B(0xa10009) = 0x40;
    B(0xa10003) = 0x40; // one line of the joypad's is ours: it chooses which buttons we see
    bringup(UP_MUSIC);  // it has switched the Mega Drive's picture on: without it look() always finds the picture ended
    for (hold = 0; hold < 200000; hold++)
        asm volatile("nop"); // about a second, to read it. The SH-2s wait, so pictures and music still start together
    held = buttons();
    step68(S_WAIT_BOTH);
    W(COMM + 4) = L(PLACE68 + 10) == SKIP ? UP_SHOW : 0; // for the main SH-2: no self-test this time
    L(COMM) = GO68;
    while (W(COMM + 6) != 1) { // both SH-2s are up: from here on COMM0 to COMM6 are the drums'
        look();
        if (W(COMM + 6) == UP_TESTS)
            bringup(UP_ALL);
        if (W(COMM + 6) ==
            UP_DRUMS) { // the self-test, main.c: the first sounds of the song's, each on a voice of its own
            for (i = 0; i < 3; i++) {
                drum(i, 1 << 13 | (i + 2) << 8 | 100);
                for (hold = pictures; (u16)(pictures - hold) < 40;) // on PAL it sometimes goes on by two
                    look();
                drum(i, 0);
            }
            W(COMM + 6) = 0;
        }
    }
    bringup(UP_ALL);
    W(COMM + 6) = 0;
    step68(S_PLAYING);
    nextperiod();
    ym(0, 0x27, 0x15);
    for (i = 0; i < 50; i++)
        look();
    nextperiod();
    for (;;) {
        if (again) {
            play_stop();
            play_init();
            late = START;
            step = beats = again = 0; // the pictures begin again, and the song with them
#ifdef NOTICE
            waits = 0;
#endif
        }
        if (!step) {
            if (waits)
                ;
            else if (late)
                late--;
            else
                play_tick();
#ifdef MARK /* so that a log of the chip's registers shows every tick: a register that isn't there */
            ym(0, 0x20, 0);
#endif
        }
        if (++step == ((const Song *)song)->steps)
            step = 0;
        while (!beats)
            look();
        beats--;
    }
}
