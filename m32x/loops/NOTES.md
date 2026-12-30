# The inner loops: how they came about

Written while they were made, in December 2026. The programs that tested and timed them one by one (`make test`, `bench`, `tiles`) fell behind the renderer and are gone;
`make rom-check` compares every picture of the whole show instead.


All clocks are SH-2 clocks from our timed ares: estimates, no real 32X was measured. Reference: src/r3d.c and m32x/port/fast.h as they were when this was measured.

## Done
- `poly.s`, flat and shaded: `polylist(at, end, f)` walks the port's `Poly` records in the band given to `polyinit(f, picture, band0, band1, other)`. `recipinit()` once first. One `Fill` for each SH-2. `other(h, y, y1)` is called for every other kind of record, and for shaded ones with corners beyond 1024 points or sides over 2048 points a line. The section `.hot` is renamed `.ram` in the Makefile.
- Compared on the PC (`make test`, own SH-2 interpreter) with fillPoly: 0 wrong. Present code, 20000 tries each: flat 13643 drawn, shaded 12947 drawn, 692 passed to `other`. Before the list entry was added, 150000 tries each: flat 102689, shaded 97098 drawn.
- Textured, plain and even light (`fill.s`), same test: 0 wrong of 18027 and 18001 drawn; 1973 and 1999 refused.

- The test ROM in ares: 512 polygons of each kind, 0 wrong (26 and 27 shapes not for the loops, 22 shaded passed on); again with a fresh build, 256 of each, 0 wrong.
- Timings repeated with the present fast.h: the same clocks. (The .SECONDARY line in the Makefile let old objects pass as new; it is gone.)

- Textures (`fill.s`), affine, all three kinds: 0 wrong in `make test` (30000 tries each), in the test ROM (192 each) and on six whole recorded pictures, on one and on both SH-2s (`tex.c`).

## Measured, flat and shaded
Whole recorded pictures, all polygons, thousands of clocks. "Both" is the slower SH-2, the picture cut into two bands. port = the C in fast.h.

| picture | port, one | asm, one | port, both | asm, both |
|---|---|---|---|---|
| road1 | 839 | 593 | 504 | 358 |
| road1+ | 1115 | 769 | 649 | 467 |
| world | 916 | 703 | 588 | 452 |
| world+ | 1059 | 940 | 744 | 669 |
| island | 4715 | 2165 | 2565 | 1279 |
| island+ | 6272 | 2830 | 3339 | 1645 |
| night | 1885 | 690 | 1037 | 411 |
| night+ | 620 | 611 | 582 | 581 |
| opening | 152 | 134 | 102 | 88 |
| opening+ | 750 | 609 | 474 | 403 |

(island, one and both, port: from bench.txt and, for island+, bench-slow.txt.) The slow end (rom=17, fbRead=14) changes these by about 1% at most: the loops read neither the cartridge nor the frame buffer.

Squares, one SH-2, clocks a line at 1, 2, 4, 8, 16, 32, 64, 128 points, then a polygon's fixed cost:
- flat: port 53 53 59 82 126 209 374 704, about 630; asm 34 42 53 67 108 191 357 687, about 575
- shaded: port 495 562 695 950 1473 2511 4597 (128 overflowed the timer), about 1200; asm 172 241 291 402 491 627 908 1453, about 900

So shaded is worth the assembly (1.5 to 3.2 times on pictures, up to 5 on wide squares). Flat gains 1 to 12% on pictures' flat polygons; wide flat spans gain almost nothing, as they wait for the frame buffer (about 5.2 clocks a point).
A picture at 20 a second has about 1.15 million clocks for each SH-2. These figures are filling only, without turning, clipping, sorting or sky.

Files: build/m32x/loops/ bench.txt, bench-slow.txt, squares.txt.

## Textures (tex.c, build/m32x/loops/tex.txt, tex-slow.txt), thousands of clocks
Best: textures read past the cache (rawtex = 0x20000000), the line for light and haze in cached SDRAM.

| picture | C, one | asm, one | C, both | asm, both | asm, both, slow end |
|---|---|---|---|---|---|
| canyon | 20246 | 4135 | 11299 | 2625 | 3145 |
| canyon+ | 26204 | 5990 | 14345 | 3615 | 4119 |
| hall | 18514 | 3923 | 9584 | 2468 | 3080 |
| hall+ | 21821 | 4467 | 11529 | 2806 | 3529 |
| corridor | 17810 | 4005 | 9415 | 2351 | 2935 |
| corridor+ | 16404 | 5357 | 8562 | 2941 | 3424 |

Through the cache 5 to 28% more on one SH-2 at the fast end; the line in half of the cache (2-way mode) is worse, too.

## CPU, DMA and fill unit for flat spans (span.c, span.txt, span3.txt with fbFull=3)
DMA never wins. The unit wins from about 16 points on one SH-2 alone; with both drawing every span needs a lock, and it wins only from about 96 points and slows narrow spans down two to three times. The lock in span.c uses TAS, which Sega's manual p. 87 forbids on the 32X.

## 8-bit tiles (tile.h, tile.c set-up, tile.s lines, tileref.c the same in C; tiles.c times and compares)
Affine triangles with a 64 x 64 tile, 128 colours to a palette, ready-lit levels. `make ../../build/m32x/loops/tiles.32x` and bench.py (3 to 5 minutes); X=-DFROM=4 for TABLED alone.
All rows equal the C's lines. Results: build/m32x/loops/tiles-all.txt and tiles-all-slow.txt, pictures in build/m32x/loops/look/.
One SH-2, one level a span: cartridge past the cache 1061 a triangle + 153 a span + 19.75 a point; SDRAM cached 772 + 250 + 8.9 (point cost depends on how much the tile is shrunk).
In the recorded hall, canyon and corridor pictures light + haze is 31 at every corner, so one row of levels holds both.

`tileplain` (tile.c): a face in one colour (all haze, all black) becomes a PLAIN record for polylist: 340 clocks for four corners, 93 to 200 for a "no". Rows 900 to 903 of tiles.32x.
The sides of a tile are now rounded like those of src/r3d.c and poly.s: over 40000 triangles 938 points are covered by only one of tile and flat fill (it was 300121), so no gaps where the two meet.

## Voxels (voxel.h, voxel.c set-up and things, voxel.s loops; voxhost.c compares on the PC, voxbench.c in the ROM; rules in voxel.mk)
`make testvoxel TRIES=12000`: 0 wrong pictures (random maps, views and things, one and both SH-2s, over older pictures). All pictures of the ROM equal the PC's.
Each SH-2 takes every second column and needs nothing from the other. The map in the cartridge: colour << 8 | height, read past the cache.
12 views of the tape's flight, thousands of clocks (the slower SH-2 when both work); "sky known": only rows that weren't sky in that frame buffer are cleared:

| | one | both | both, sky known |
|---|---|---|---|
| src/voxel.c | 2708 to 3505 | | |
| loops | 1230 to 1475 | 804 to 943 | 654 to 790 |
| loops, slow end | 1431 to 1720 | 943 to 1132 | 793 to 974 |

A step costs 28.6 clocks, 8 of them the cartridge. "Sky known" was timed by drawing the same view twice, a moving camera has a few more rows. Files: voxbench.txt, voxbench-slow.txt.
.s files are assembled with --isa=sh2: without it the assembler silently took SH-2A instructions for offsets that are too far.

## Swirl (swirl.h, swirl.c set-up and lights, swirl.s rows; swirlhost.c compares on the PC, swirlbench.c in the ROM; rules in swirl.mk)
`make testswirl TRIES=3000`: all 560 steps of the tape's swirl and 3000 random ones, 0 wrong, in SDRAM and on the screen. The 12 steps in the ROM equal the PC's.
The screen is in the 256-colour mode, a byte is the brightness and the palette the ramp. The last two pictures stay in SDRAM (128,000 bytes): the one on the screen can't be read.
Each SH-2 has its own rows; both must be done, and empty their caches, before the next step.

Thousands of clocks a step (12 steps; the slower SH-2 when both work): src/swirl.c with its copy to the screen 3925 to 4082 on one; loops 1248 to 1453 on one, 709 to 865 on both, 711 to 869 at the slow end.
Files: swirlbench.txt, swirlbench-slow.txt.

What the originals do: TECHNIQUES.md.

## Building
At the last build everything built (host test, bench, squares, focus). The `measure` target named in the Makefile doesn't exist yet. Nothing is committed.
