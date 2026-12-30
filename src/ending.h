/* How the show ends: it begins again (loop), or the last picture stays and goes dark with the music (fade; the tape's
   picture is cut off at 299 s). The song has no fade: the player turns the music down. Measured on the tape by its
   melody, bar by bar (16 rows, 2.82 s), but twice as fast: the tape's 34 s are long to sit through. */
#ifndef ENDING_H
#define ENDING_H
#include <math.h>
enum { LOOP, FADE };
#define FADE_FROM 281.93f            /* seconds on the tape: row 0 of order 19 */
#define FADE_BAR (16 * 6 / 34.f / 2) /* half a bar: on the tape it takes twice as long */
#define FADE_BARS 12
#define FADE_END (FADE_FROM + FADE_BARS * FADE_BAR) /* 298.9 s */
static const float fadedb[FADE_BARS + 1] = {0,   -1.8f,  -3.2f, -5.2f, -8,  -11, -14.5f,
                                            -19, -23.5f, -29,   -36,   -45, -60}; /* at the start of each FADE_BAR */
/* brightness of the last picture, 0 to 128: even in dB, black when the music is gone */
static inline int fadelight(double t) {
    double b = (t - FADE_FROM) / FADE_BAR;
    if (b <= 0)
        return 128;
    if (b >= FADE_BARS)
        return 0;
    int i = (int)b;
    return (int)(128 * (1 + (fadedb[i] + (fadedb[i + 1] - fadedb[i]) * (b - i)) / 60) + .5);
}
static inline float fadegain(double t) { /* what the music is multiplied by */
    double b = (t - FADE_FROM) / FADE_BAR;
    if (b <= 0)
        return 1;
    if (b >= FADE_BARS)
        return 0;
    int i = (int)b;
    double end = b > FADE_BARS - 1 ? FADE_BARS - b : 1; /* the last bar goes to 0 */
    return (float)(pow(10, (fadedb[i] + (fadedb[i + 1] - fadedb[i]) * (b - i)) / 20) * end);
}
#endif
