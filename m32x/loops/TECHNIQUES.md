# How three originals fill polygons and draw ground

Read for reference only; no code of theirs is in this project. "Ours" says what we took over as an idea or did another way.
Speeds of ours are estimates from the timed ares, not from a real 32X.

## X-Men, 32X prototype of 1995
Addresses are those of the SH-2s in the cartridge (0x02000000 is the start of the ROM). Read from the disassembly; the names are mine.

- **Two jobs.** One SH-2 cuts the polygons into spans and writes a display list to SDRAM. The other runs through the list and does nothing but draw.
- **The list** is made at 0x0202455A to 0x0202467E. A span is 24 bytes: where to jump into the loop and how often to repeat it (a word each), the step
  through the texture, the place on the screen, the palette, the texel, the fraction, and the distance to the next point on the screen.
  A shorter kind (0x020244AC to 0x02024540) has 20 bytes for what several spans share, step and palette included, and 8 for each: its texel and its place.
- **The reader** is at 0x02024764: it loads a record and jumps with `bsrf` (0x02024780).
- **The loop**, 0x020248C0 to 0x02024984, is 16 copies of six instructions: read a texel (a signed byte), add the fraction, read its colour from the palette,
  add the whole step with the carry, write the point, go to the next. `addc` does both steps through the texture, with one 32-bit fraction and one address.
  The list's first word skips the copies that aren't needed in the first round.
- **The last addition is a register**, not 2: the same loop draws floors along rows and walls along columns. Depth is equal along such a line, so no
  division is needed inside it.
- **Light and haze cost nothing a point.** Each span has its own palette, worked out from its distance (0x02024622 to 0x02024648). There are
  12 levels of 4304 bytes in SDRAM, 52 KB. A palette has 128 colours, as the texel is the offset itself, with its sign and not doubled.
- **Sprites** (0x0202479E to 0x0202488E) are runs of points and gaps, so transparent points aren't tested one by one.

Ours: `tile.s` has the ready-lit palettes and the signed texel, but steps both ways through a tile, for any slope: 9 instructions a point.
Both our SH-2s draw, each its own rows, so neither waits for a list.

## Scorcher
Two sources: `src/port/poly.c`, a C version of the PC game's PAMC.ASM, and `src/ASM1123`, the Saturn's SH-2 code (addresses from the comments there).

- **No division while drawing:** a table of 2^30 / n for 16384 lengths (`poly.c` lines 5, 16 and 27). The Saturn code uses such a table too, `RecipTab` (0x060072A4).
- **No multiplication for a texture's row:** a table of row times width (`multab`, lines 6 and 29).
- **Both sides of a polygon are walked down together** (`nextside`, line 111, and `drawtexture`, line 179), with x, u and v in 16.16. Nothing is stored for each line.
  u and v are divided again for every line, so a line is right at both ends.
- **Haze after the texture:** two table reads a point, one for red and one for green and blue together, 15 levels, by the farthest corner of the polygon (lines 49 to 67).
  The near ones use a loop without it.
- **One loop for each way of mixing**, with and without haze, chosen once for the polygon (line 174).
- **On the Saturn** the SH-2 prepares each face's picture in the size it has on the screen, light included, and VDP1 draws it (0x060072A4 to 0x06007C20, 0x06008134).
- **Sorting** is by 2048 depths with a linked list in each (0x0600D458 to 0x0600D5D6).

Ours: `poly.s` also walks both sides at once and multiplies by reciprocals, rounded up so that the results are exact. The 32X has no VDP1, so the Saturn's way doesn't help.

## Amok, PC
`src/engine/terrain.c`, `drawGroundAndSky`; 0x006A0396 in the original, which is assembler.

- **Columns two points wide, from front to back**, 140 steps of 13/16 of a map point. Something is drawn only where the ground is higher than what is there, so nothing twice.
- **No multiplication in a step:** the height of the line of sight is kept and two additions move it on, one for the next distance and one for the next row (lines 88 to 105).
- **A colour table for each distance** holds light and haze (`rows`, lines 84 and 93).
- **The step is written out twice**, and the row reached is kept for every second distance: that is what hides sprites and models behind hills (line 107).
- **The sides count as farther away** (line 83), which saves steps there.
- **The sky is last** and only above the ground (lines 112 to 134).

Ours: `voxel.s` has to equal `src/voxel.c` to the point, so it keeps one multiplication a step. It costs little, as other work goes on meanwhile.
The rows reached are noted only at the distances where something stands, and sky that is already in the frame buffer isn't drawn again.

## What limits each scene here
A picture has 1.15 million clocks for each SH-2 at 20 a second, 0.92 at 25. Both SH-2s at work, the slower one counted, filling only: from the
easiest recorded picture to the hardest, at both ends of the cartridge's speed. The tiles are a sum from test squares, at the fast end.

| scene | rate | clocks a picture, millions | limited by |
|---|---|---|---|
| road, evening and night | 20 | 0.36–0.58 | the frame buffer in wide spans; the turning and sorting are more |
| world | 20 | 0.45–0.67 | the same |
| island | 15–20 | 1.28–1.65 | the number of small spans, and set-up of polygons; the model has too many |
| hall, corridor, canyon with today's models | 12–20 | 2.35–4.12 | points and their light: 80,000 textured points in the hall. Too slow |
| the same as 8-bit tiles of 32 x 32 points | 20 | 0.8 for 96 triangles and 36,000 points | the cartridge: 8 clocks a texel, 17 at the slow end |
| voxels | 25 | 0.65–0.97 | 22,400 steps, each with a word from the cartridge |
| swirl | 20 | 0.71–0.87 | 64,000 points, each added to the last picture; the cartridge isn't used |
