/* How fast each scene ran, for the page after the last one (report.c). Pauses and the free camera don't count */
#ifndef REPORT_H
#define REPORT_H
typedef struct {
    u16 n, ticks; /* steps from one picture to the next, and how many of the television's pictures they took together */
    u16 worst, worstat; /* the longest of them, and the time in the scene of the picture that stood so long */
    u16 hit;            /* 1: a button was pressed meanwhile */
} Run;
typedef struct {
    u16 bad, ticks; /* a bit for each band of 25 rows that isn't as on the PC; clock / 128 it took */
} Test;
void testpage(volatile u16 *to, const Test *test, s32 sound); /* sound: 1: the drum is still to come */
void report(volatile u16 *to, const Run *run,
            const Test *test); /* to: the first point of the frame buffer that isn't shown */
#endif
