/* The swirl in the ROM. The code is m32x/loops/swirl.*, with one change that the Makefile makes: on the screen a
   light's 255 is written as 254, which has the same colour (extra.c sees to that). So 255 is free, and is black: the
   rows above and below the picture */
#include "../loops/swirl.h"
#include "rom.h"
#include "part.h"
static Swirl swirl;
static s32 first[2];
void swirlbegin(const RomScene *s) {
    const RomSwirl *q = (const RomSwirl *)((const u8 *)s + s->swirl);
    const SKnot *k = (const SKnot *)(q + 1);
    swirl = (Swirl){(const SSpark *)(k + q->nzoom + q->nturn + q->nrow),
                    q->nspark,
                    k,
                    k + q->nzoom,
                    k + q->nzoom + q->nturn,
                    q->nzoom,
                    q->nturn,
                    q->nrow,
                    q->rowdots,
                    q->rowr,
                    q->rowa,
                    q->shades,
                    q->loss};
    first[0] = first[1] = 0;
    swirlinit(&swirl);
}
/* a: the step, the picture on the screen, the one before it, the row where the second SH-2 begins */
void swirlpart(s32 cpu, const s32 *a) {
    swirlstep(&swirl, a[0], (const u8 *)a[1], (u8 *)a[2], (u8 *)0x24000200, cpu ? a[3] : 0, cpu ? H : a[3],
              &first[cpu]);
}
