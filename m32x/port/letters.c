/* The renderer's small letters, 5 x 7, for crash68.c: 95 of 8 bytes, a bit for a point */
#include <stdio.h>
#include "../../src/r3d.h"
extern const u8 font[96][7];
int main(void) {
    static const u8 plus[8] = {0, 4, 4, 31, 4, 4}, colon[8] = {0, 4, 4, 0, 4, 4}; /* the demo needs neither */
    for (int c = 32; c < 127; c++)
        for (int j = 0; j < 8; j++)
            putchar((c == '+' ? plus[j] : c == ':' ? colon[j] : j < 7 ? font[c - 32][j] : 0) << 2);
    return 0;
}
