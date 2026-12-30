// The player on the PC, for check.py: prints each tick's writes.  pc SONG.bin (little-endian) TICKS
#include <stdio.h>
#include <stdlib.h>
#include "song.h"
static int tick;
void ym(int port, int reg, int value) {
    printf("%d %d %d %d\n", tick, port, reg, value);
}
void psg(int value) {
    printf("%d 2 %d 0\n", tick, value);
}
void drum(int voice, int value) {
    printf("%d 3 %d %d\n", tick, voice, value);
}
void look(void) {}
int main(int n, char **a) {
    int ticks = atoi(a[1]);
    (void)n;
    play_init();
    for (tick = 0; tick < ticks; tick++)
        play_tick();
    return 0;
}
