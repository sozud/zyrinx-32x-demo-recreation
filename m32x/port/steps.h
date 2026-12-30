/* The last thing each processor began, for the screen that crash68.c shows when the demo has stopped. REACHED counts
   too, so that a loop can be told from a standstill. Add a step at the end of its list: the numbers appear only here */
/* clang-format off */
#define SH_STEPS(X) X(NOT_STARTED, "NOT STARTED") X(START, "START") X(COPY_SOUND, "COPY DRUM CODE") X(WAKE_SECOND, "WAKE SECOND SH-2") X(WAKE_68000, "WAKE 68000") X(CLEAR_SCREEN, "CLEAR SCREEN") \
    X(LOAD_SCENE, "LOAD SCENE") X(WAIT_TV, "WAIT FOR TV") X(TURN_POINTS, "TURN POINTS") X(SORT_FACES, "SORT FACES") X(WAIT_OTHER, "WAIT OTHER SH-2") X(CUT_FACES, "CUT FACES") \
    X(FILL_SKY, "FILL SKY") X(DRAW_FACES, "DRAW FACES") X(DRAW_LIGHTS, "DRAW LIGHTS") X(FLIP_PICTURE, "FLIP PICTURE") X(WAIT_FLIP, "WAIT FOR FLIP") X(DRAW_CARD, "DRAW CARD") \
    X(DRAW_LAND, "DRAW LANDSCAPE") X(DRAW_SWIRL, "DRAW SWIRL") X(IDLE, "IDLE") X(START_DRUMS, "START DRUMS")
#define M68_STEPS(X) X(AT_BOOT, "BOOT") X(WAIT_MAIN, "WAIT MAIN SH-2") X(WAIT_SECOND, "WAIT SECOND SH-2") X(COPY_PLAYER, "COPY PLAYER") X(START_SOUND, "START SOUND") X(WAIT_BOTH, "WAIT SH-2 PROGRAM") X(PLAYING, "PLAYING")
/* clang-format on */
#define STEPNUMBER(a, b) S_##a,
enum { SH_STEPS(STEPNUMBER) };
enum { M68_STEPS(STEPNUMBER) };
/* in the 68000's RAM: how many steps (4 bytes), the last one (2), crash68.c's own variables (8). player.ld keeps it
 * free */
#define PLACE68 0xfffbe0
/* the last four of those: TESTS while the self-test runs; SKIP: it has stopped, so this time without it */
#define TESTS 0x54455354
#define SKIP 0x534B4950
#define TIMING 0x54494D45 /* not the demo but ../timing.c */
#define MEASURE 11        /* in the low bits of COMM8, as AGAIN: the show and its report are over, now that */
#define DEAD 0xDEAD       /* in COMM8: an SH-2 has had an exception */
/* the low four bits of COMM8: the show starts again, for the 68000: the song too. The second SH-2 has nothing to do */
#define AGAIN 10
/* in COMM12, with 64 for the second SH-2 and the number of a word: that SH-2 puts the word into COMM14, then the
 * question into COMM10 */
#define ASK 0x5200
#define GO68 0x474F3638                       /* in COMM0: the 68000 is ready */
#define BRINGUP68 0x880884                    /* and its other one: the list while everything starts */
#define CRASH68 0x880880                      /* boot68.s: crash68.c's way in once the 32X is on */
enum { BY_SH2, NO_BEAT, BY_68000, NO_START }; /* why it is called */
enum {
    UP_68000,
    UP_MAIN,
    UP_SECOND,
    UP_MUSIC,
    UP_ALL,
    UP_TESTS,
    UP_DRUMS,
    UP_SHOW,
    UP_TIMING
}; /* bringup: what has just been done. In COMM6: 1: the show begins; UP_TESTS, UP_DRUMS: the main SH-2 is there */
enum { V_HANG = 68 }; /* what `tell` was called for: an exception's vector; 68: the 68000 has asked */
enum {
    T_CPU,
    T_VECTOR,
    T_PC,
    T_SR,
    T_PR,
    T_SP,
    T_COUNT,
    T_STEP,
    T_SCENE,
    T_TIME,
    T_COUNT2,
    T_STEP2,
    T_R0,
    T_FROM = T_R0 + 15,
    TELL = T_FROM + 4
}; /* T_FROM: return addresses found on the stack. TELL is 32 at most, see ASK */
#define STEPNAME(a, b) b "\0"
