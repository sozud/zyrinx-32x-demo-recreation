# Where the 32X port stands

All speeds are our emulator's with the manuals' clocks (`--timed`): estimates, not measured on a 32X. "Stock" is ares's own counting, which is too fast.


## How a picture is made
1. The world is a fixed grid of 16 m cells (`cells.h`). Nothing stored depends on the camera, except the camera path itself.
2. Both SH-2s: each takes every second cell, sees whether it is in sight and turns its corners. The second one sorts.
3. Both cut and project a share of the faces into a list of `Poly` records. Meanwhile the 32X's own fill unit clears to the sky.
4. Both draw all records from the back to the front, each only its band of rows, with the loops in `../loops/poly.s`.
The share in 3 and the bands in 4 move by themselves so that both SH-2s take equally long.

## Several scenes, cards, joypad
- `SCENES` in the Makefile is the order, the tape's. Scenes keep the tape's clock: what one is late, the next one makes up. Gaps on the tape are left out.
- Each scene lays out its world in what is left of SDRAM (`play` in `main.c`). Faces and corners stay on the cartridge if they don't fit: only the island.
- A card is a list of events (letter, picture, columns of a picture) made by `convert.c`. Each frame buffer catches up with it by itself. Pictures are packed word by word (`rom.h`) and unpacked straight into the frame buffer.
- Joypad: left, right: scene before, next. Start: pause. A: free camera and back. In the free camera: up, down: ahead, back, faster the longer it is held; left, right: turn; with B: rise, sink, sideways; with C: look up, down, tilt. Start also goes back to the path.
- The 68000 reads the pad once for each picture of the television. COMM12, low byte: what is held (Start A C B right left down up); high byte: a bit for each button that turns over at every press. main.c compares it with what it saw last, so a tap shorter than one of our pictures isn't lost.

## Landscape and swirl
- Their loops are `../loops/voxel.*` and `swirl.*`; `landpart.c` and `swirlpart.c` tie them in, `extra.c` writes their data (nothing in it depends on the camera).
- The renderer's lists, the landscape's code and the swirl's code share one place in SDRAM (`port.ld`). `load` in `main.c` copies the code when the scene begins, and every scene lays out afresh what is behind.
- The landscape's map is in the cartridge as blocks of 32 x 32 points, each 4 x 4 cells of 8 x 8, a block kept once however often it is used. Ground that is never seen is one empty block.
- What is drawn from is a window of 256 x 128 points in SDRAM (64 KB) that wraps around, as in Amok, whose window is 256 x 256. `voxelload` (`../loops/voxel.c`) copies the cells that come into view, about seven a picture, while the last picture waits for the television. Only what the camera sees is there: nothing behind it, nothing beyond the haze.
- Looking up the block in every step instead was a tenth slower than a flat map. The window is a third faster than that, most of it because the steps end where the haze hides everything (`seen`, 82 of 140).
- The window lies over the map like bricks: a cell's place is z & 15 and (x ^ z) & 31, so every other row of windows is half of one to the side. Two points share a place only if they are 181 or more apart in whatever direction. As plain rows it would be 128, and the view is up to 140 wide at its far end.
- Steps cost time: src/voxel.c draws a haze that ends later than step 82 in until it ends there (`SIGHT`).
- The swirl is in the 256-colour mode with its own line table. `flip` changes mode and frame buffer together, while the television is between two pictures; the frame buffer behind already has the new kind of table and picture.
- Colour 255 is black in the swirl, for the rows above and below. The Makefile changes one line of a copy of `../loops/swirl.c` for that: on the screen 255 is written as 254, which looks the same.
- The free camera works over the landscape, without tilting; the map repeats itself.

## Room for sound
- `SOUNDROOM`: 5 KB of SDRAM below the stacks that nothing uses.
- `EXTRA=-DSOUND=700` puts a stand-in for it on the second SH-2: 60 interrupts a second that read and multiply for 5% of both SH-2s' time together. Pictures stay equal.
- An interrupt on either SH-2 must save what it uses, MACH, MACL and T included: the loops keep sums there between instructions. r15 is always a real stack.
- The 68000's loop takes less than 200 bytes at 0xff1000. The rest of its RAM is free.

## Building
- `make -C m32x/port` builds the whole tape, `SCENES="world"` one scene; `check` compares every picture with `build/demo`, `test` compares `fast.h` with `src/r3d.c` on the PC for the scenes in `WORLDS`.
- `EXTRA=-DCFILLS` uses the fills in C.
- `MOSTSEEN`, `MOSTINSIGHT` and `POLYROOM`, `POLYROOMFLAT` (`m32x.h`) are set by hand. If more is in sight, some is left out and `compare.py` says so.

## Things to know
- The emulator looks at the frame buffer once a frame: two swaps between two looks show as none. `compare.py` counts such pairs as not caught.
- A face with all corners out on one side may only be dropped if it isn't cut: r3d.c's rounded new corners can land just inside.
- Rows above the highest polygon show one shared row through the line table (`skyrows` in `main.c`). Off when there are lamps, the sun or black edges.
- Sega's manual p. 87: no TAS on the 32X. P. 51: a fill takes 7 + 3 x length, and the SH-2s must keep off the frame buffer meanwhile.

## Textured faces and clouds
- A textured face is a `Pane` (16 bytes) on the cartridge or in SDRAM, drawn as a TILE by `../loops/fill.s`, exactly as r3d.c's fillPoly does. The textures stay on the cartridge. Canyon 1024 KB, hall 538, corridor 496: with them all 16 scenes fill the 4 MB, so nothing big can be added.
- Each SH-2 has 4 KB of stack and the renderer once needed more, which crashed at the first picture: big arrays in fast.h are static, `makeShaded` isn't inlined. Keep it so.
- CLOUDED faces (the island) have one colour. The light of a corner = its own times the cloud map's at that place now (`cloudAt`), looked up once per corner and picture; then it is Gouraud as usual.
- In ares (estimates, not a 32X), pictures a second: canyon 13.95, hall 8.64, corridor 11.95, island 18.25 (14.8 before the clouds, with 5427 faces instead of 3065). All of them equal the SDL version's.

## Not done
- Hall and corridor are slower than the tape (20 a second): nearly all of it is drawing textures from the cartridge.
- Shared tiles with a light at each corner make the textures small, but in 16 bits they were slower: 7.3 pictures a second against 8.6.
- `tile` and `palette` in a scene (tools/tiles8.py): 8 bits, `pal_` in ../loops/fill.s. 32 ready-lit palettes of 128 colours (8 KB) and the tiles go to SDRAM, small tiles first, while there is room. One light level for a row of a face; the haze is the same thing as the dark (level 0 is the sky's colour). u and v wrap by a mask: in 16 bits a face whose texture repeats is drawn by the slow C lines (`slowline`), which the hall's floor did. Hall: 8.6 to 16.3. Corridor: 11.7 to 20.0. Tiles of 16 colours that lie side by side (as 4-bit tiles would) were 1% faster and looked worse in the hall, so no gain but half the room on the cartridge.
- `palette NAME N haze`: 72 palettes (18 KB), 16 steps of light and 8 of haze, for a scene whose haze is not dark (kind 6 in fill.s).
- Lens flare (`addFlare` in r3d.c): up to 20,000 points a picture that were each multiplied three times; now a table of 64 steps for a soft disc, only where it adds anything, three colours in one addition. The canyon with the sun in view: 5 to 11 pictures a second.
- Hybrid (strips from both ends): estimated slower, not built, by the coordinator's decision.
- The sun (`addFlare`, the island) is still r3d.c's slow code.

## Music (../sound)
- The whole song in the tape's order: `tools/fm/show_sound.py` lays track.fur out (build/sound/laid_out.fur), which is what the ROM takes: it begins 62 ticks after the pictures (START). The tape's black gap at 46.5 s is kept (RomScene.gap), or the music would be 1.4 s late from there on. Going to another scene with the joypad doesn't move the music.
- After the last scene, `ENDING=fade` (the usual): dark, while the 68000 turns the music down over 6 bars from its tick 9318 on (`fade` in play.c, the line of src/ending.h: FM levels, PSG volumes and the drums' multipliers); then the report, until Start begins again. If the joypad has put pictures and music apart, the report comes at once. `ENDING=loop`: they always do. The main SH-2 says so with AGAIN in COMM8, and the 68000 starts the song from its beginning. `over` is set when the music has gone, `finished` after the last scene.
- `make -C m32x/port SONG=/full/path/song.fur` puts another song in. `../sound/song.py` converts it and stops with a list of everything the player can't do. Limits are at the top of the lists in song.py (`EFFECTS`, `FLAGS1` to `FLAGS3`).
- The player (`play.c`), the song and the loop for television and joypad (`main68.c`) are one block, copied from the cartridge to the 68000's RAM (ff0000) before the SH-2s start. After that the 68000 never reads the cartridge. The Z80 is held.
- Time: the YM2612's timer A, several periods per tick, the fraction carried over. Late ticks don't add up.
- `look()` has to be called every few thousand cycles, or the end of a picture (COMM14) could be missed.
- `make -C m32x/sound check`: the player on the PC against Furnace's own export of the song, every register write in order. `random`: the same for 20 songs of random notes and effects. `check.py` also reads a register log from an emulator (`EXTRA=-DMARK` marks each tick's end).
- Registers shared with the SH-2s: COMM0/2 start (the 68000 writes GO68), COMM8 start of the second SH-2, then its next piece of work, COMM10 its answer, COMM12 joypad, COMM14 television pictures. COMM0 to COMM6: the drums, see below.

## When it stops: the crash screen (steps.h, crash.s, crash.c, crash68.c)
- Each processor notes what it begins: `REACHED(cpu, S_...)` counts and keeps the last step (`trace`, for the 68000 in its RAM at PLACE68). The list is in steps.h.
- The 68000 stops everything and writes a screen of text with the Mega Drive's own picture hardware, the 32X's picture off, when: an SH-2 has an exception (it puts DEAD into COMM8); COMM8 has not changed for 300 of the television's pictures (`due` changes it at least once a picture, also on a still card and while paused); it has an exception itself; an SH-2 is not there 4 seconds after the start; or Sega's start-up program says no (no 32X, PAL and NTSC mixed, memory).
- On it: build (`+`: with changes that aren't committed), why, scene and time in it (television pictures, hexadecimal), then for each SH-2 what happened, the last step, how many, PC, PR, SP, SR, r0 to r14; for the 68000 step, count, PC; the last line is COMM0 to COMM14 as they were. Look PC up with `sh-elf-addr2line`/`nm` in that build's demo.elf: keep it with every ROM that is given away.
- An SH-2 that only hangs is asked with the interrupt CMD, so both run with interrupt level 7; the drums' DMA has 15. If one can't answer, the other tells its last step. An SH-2 without a stack gets a new one. The code for all this runs from the cartridge: SDRAM may be what is broken.
- The Reset button: SDRAM and the 32X stay as they are and the SH-2s only get the interrupt VRES. crash.s copies .data anew and starts as after power on. `ares-headless --reset FRAME` presses it this way; ares itself starts the SH-2s from nothing instead.
- `make TESTCRASH=1` to 8 makes a ROM that fails on purpose. All eight seen in our ares, never on a real 32X. The original ares has no address errors: 2 and 6 do nothing there.
- Not every emulator tells an SH-2 which one it is (BCR1 bit 15; ares doesn't), so each has its own table of vectors. The original ares leaves out the first instruction of the handler of an illegal instruction, hence the nop.
- COMM0 is GO68 when the 68000 is ready; the main SH-2 clears it at once, because then it is a drum's.

## The report after the last scene (report.c, report.h, rates.txt)
- For each scene that isn't a card: pictures a second on this machine, what our ares had (rates.txt, copied by hand from `make rom-check`), how long the slowest picture stood, and the tape's time of that picture: `build/demo --mark --time SECONDS` goes there.
- `count` in main.c adds it up at every picture. Pauses and the free camera don't count; + marks a scene in which a button was pressed. A scene that is played twice shows its last time. On a PAL console the rates are for its own seconds.
- After a crash: switch off and on, go on with Right behind the scene that crashed; the report still comes at the end.
- The page and its code stay on the cartridge. `ENDING=loop` has no report.

## Starting up, the self-test and the speed test (`SELFTEST=0` leaves the two tests out)
- The 68000 writes a list with the Mega Drive's own picture hardware while things start (`bringup` in crash68.c): Genesis with its version register, 32X with its control register, both SH-2s, music, demo. What still has `...` behind it is what it waits for. It stays there also when the 68000 itself hangs.
- The self-test (`selftest` in main.c) is the demo's own code: it goes to every scene, draws one picture and adds up what is in the frame buffer, in 8 bands, and compares with what `build/demo` draws at that moment (golden.py makes golden.h when the ROM is built). BAD has an X for each band that differs. MS: how long that picture took, loading not included. Then three drums by way of the 68000, the communication registers, the second SH-2 and PWM; whether they sound is for a person to say.
- A wrong picture doesn't stop anything. If the self-test hangs or crashes, the crash screen says so, stays 20 seconds, then the 68000 resets the SH-2s and the show starts without the self-test. After a crash in the show nothing goes on by itself.
- 30 seconds after the report, if nobody presses Start, the 68000 resets the SH-2s again and they run ../timing.c, the same source as the ROM of `make -C m32x timing`, with its tables elsewhere (port.ld). It stays there, two pages in turn: number, hundredths of a clock, and a sum against misreading. Type them into a file and `python3 -I m32x/measured.py FILE build/m32x/timing-default.bin` puts them beside ares's (`make -C m32x check` makes the .bin). That is what to set ares's clock counts by.

## NTSC and PAL
- The tape is from a 60 Hz console: the 32X's 200 rows fill 198 of its 240 (at 50 Hz it would be about 167), and the cards are typed at .034 s a letter, two of the television's pictures at 60 Hz, not .04.
- The same ROM is for both. Scenes go by the television's pictures, the song by the FM chip's timer; on a PAL console the 68000 counts 313 pictures for every 262 (`look` in main68.c), so they stay together. Everything is then .9 % slower and lower than on NTSC, as the console's clock is.
- So on PAL the count of pictures sometimes goes on by two: wait for `pictures - from < n`, never for one exact number. The self-test's drums once waited for `==`; the 68000 stood there for ever and there was no music, while every picture was right. `make check` now listens as well: the FM chip must be heard in every ten seconds.

## PWM drums (drums.c, mix.s; ../sound/song.py makes drums.bin)
- Decided by the user on 2026-12-25: mixed on the 32X's side, not through the YM2612's DAC (4-bit samples at 13 kHz were too dull).
- The second SH-2 mixes up to 4 voices of 8 bits at 22041.5 Hz (cycle register 1045, which is 1044 clocks a sample: use 1044 to turn samples into seconds), live, each with its own volume. DMA channel 1 feeds the PWM; an interrupt every 32 samples (1.45 ms) starts the other buffer, then fills this one. Level 15; it doesn't touch the divider or, but for DRUMTIME, the timer.
- Fast because: samples are stored unsigned and in the order 2 0 3 1, so one long and two masks give two pairs in 16 bits; one multiplication for two samples; silent voices cost nothing (a loop for each number of voices); no clipping: song.py goes through the whole song and stops if a sum could leave 16 bits.
- COMM0, 2, 4, 6: a voice each, written by the 68000 only: 3 bits that count starts, 5 bits sound (0: stop), 8 bits half the multiplier. At the start COMM8 starts the second SH-2, and the main one says in COMM6 that the 68000 may begin.
- Code, state and buffers: `.sound` and `.soundbuf` in port.ld, 0603cc00 on, within SOUNDROOM.
- EDxx: so many ticks late, before a new row. Only C-4 of samples with 22050 Hz: the pitch can't be changed.
- Speech (samples named 'voice: ...'): packed to 4 bits at 7350 Hz by ../sound/voice.py, 72 KB for the song's five lines instead of 432. drums.c unpacks 32 samples into three blocks every third block. In ares: 1690 clocks a block while one speaks, mixing it included, 5% of one SH-2; 6400 at the longest, of 33440 a block. Every sample checked.
- The four COMM registers are read at once at the start: read one by one, a later note of a chord could come a block before an earlier one.
- LOUD in song.py: the balance between drums and FM as in Furnace, for ares' PWM level. A real 32X may need another number.
- `../sound/drums.py` checks every sample that reached the PWM against the same sum in Python, from a log of the emulator (`SOUNDPCM=prefix ares-headless ...`: prefix.raw, prefix.comm).
- Chaotix (github.com/sonicretro/chaotix, src/mars/pwm_driver.asm) has an interrupt for every sample and mixes two at every second one: no delay to speak of, but by a count of its instructions 15 to 25% of one SH-2.
- In ares, 32 samples a block, the beat of orders 06 to 08: 593 clocks a block, 1.8% of one SH-2 (64 samples: 1.4%), timed inside the handler: entering, leaving and most of the saved registers are not in it, a guess is 40 to 60 more; a note is heard 1.6 to 3.0 ms after the 68000 wrote it (64: 3.1 to 5.9).
- Hall and corridor: the camera never turns, as in X-Men, whose renderer only takes the camera's place away and has no rotation. There (32X prototype) a face is a texture, a place and edges, in 26 bytes; walls are drawn in columns (640 bytes from point to point), floors in rows, by one loop of six instructions a point at 0x20248C0, with a ready-lit palette for each strip. `src/wall.h` does the same: UPRIGHT faces in columns (their textures are stored column after column), LEVEL faces in rows with a texture that repeats. True perspective, so walls and floors aren't cut into pieces (`tools/join_walls.py`, `tools/join_floors.py`).
- With LEVEL faces the sky is filled last, and only the rows that no floor or ceiling covers from side to side. A filling must start at a multiple of 256 words: it stays within that block, and below 0x100 is the table of lines.
- With the manuals' clocks (`FLAGS=--timed`), pictures a second: hall 13.2 -> 20.5, corridor 14.9 -> 26.6. With the walls from shared tiles (one lamp, one panel each for foot and middle, half a door mirrored, a band with the pipe; 123 KB of tiles -> 61) the hall is at 22.2.
- The canyon without duplicate textures (the same mesh, ten random tiles of 32 x 32, 8 bits, lit at the corners; also fewer surfaces), pictures a second with the manuals' clocks, the tape has 13.8: canyon as it is 9.1; ten tiles 10.9; and the tiles really in SDRAM 12.5; about 900 surfaces of ground instead of 1560: 13.95; about 550: 15.6. So a new canyon may have up to 900, better 600 to 700.
- What was in the tiles' way: textured scenes with some shaded faces got 30 KB of list for each processor and need less than 15; both had a table of lines for `fillPoly` (8 KB) though each only fills rows of its own band. compare.py now prints how long the lists got.
- Island: 11.5 -> 18.0 (tape 19.7). Pairs of land triangles joined to quads: 14.1, and its corners, colours and faces then fit in SDRAM; corners that nobody misses taken out: 16.8 to 18.0; cells of 48 metres, the clouds in SDRAM: 1 % together. Tried without gain: nearly even pieces in one colour.
- Half the rows (`pairs` in a scene's file, after `rows`; `canyonp` is canyonsix4 with it, and what the ROM shows). The scene is drawn 320 x 100 and the table of lines shows each row twice, which costs nothing; src/scene.c does the same on the PC. In the canyon a row of a polygon costs about 870 clocks before its first point, 2,400 of them a picture, 3.1 of 5.3 million clocks on both processors: so rows are what to save, not points. Whole canyon: 8.32 pictures a second before, 13.09 now (13.21 in the whole show), the tape has 13.8. Not for walls and floors (src/wall.h).
- Tried for the same end and left out: a tinted polygon worked out by sections (between two corners, what changes from row to row in even steps). Equal to its C version bit for bit but slower, 8.91 6.43 5.81 pictures a second in three pieces of the canyon against 9.59 6.84 6.57: preparing the sections costs more than the rows save.
- With `pairs`, no perspective at all (TINTFLATTER 16000 in src/tint.h) would give 14.57, and only for errors beyond 40 points instead of 16 13.60.
- The last picture goes dark with the music (`fadeout` in scenes/sega.txt, with the ending `fade` only): brightness goes evenly with the music's dB (`fadelight` in src/ending.h), black at 298.9 s. convert.c works the steps out, DIM events, one for each 128th; the ROM keeps the picture in SDRAM and draws it anew for each.
- A cell is let into a processor's list only if all its faces would fit, also those that won't show. The walls by the gate brought the canyon to 454 of 440: a cell was left out there, one that didn't show. The list has 520 now, `test` prints the need counted that way, and `make check` fails when a list was too short, it only said so before.
- By hand in `scenes/canyonsix4.txt` and `canyonp.txt` (always both; they are the source, nothing in the build writes them): the ground square that was missing beside the start, and at 166 s a low wall on each side of the gate, from outlines traced on the tape (`corrections/trace.txt`). The walls have a bias of 10 in the sort: the ground right behind them would else be drawn over them.
- The canyon goes on to 183.4 s, until its door fills the picture; night begins there with the same colour. It was 183.0, with a brown polygon in the night for the rock.
