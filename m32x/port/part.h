/* Code that is only in SDRAM while its scene is on (port.ld): landpart.c and swirlpart.c. A part is what both SH-2s do
 * for one picture */
#ifndef PART_H
#define PART_H
typedef void Part(s32 cpu, const s32 *a);
u8 *landbegin(const RomScene *s, const u16 *map, const s16 *sine, u16 back, u8 *at);
void landload(const void *cam); /* what comes into view */
Part landpart;
void swirlbegin(const RomScene *s);
Part swirlpart;
#endif
