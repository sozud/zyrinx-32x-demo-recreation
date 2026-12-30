# ares for the 32X version

`emu/ares` is a submodule: ares v148 with our changes, the branch `32xdemo` of [github.com/sozud/ares](https://github.com/sozud/ares/tree/32xdemo). The clock counts come from Sega's and Hitachi's manuals; they have not been compared with a real 32X.

In what follows ares is built in `build/ares` of this project, where `config.mk` looks for it; anywhere else will do with `ARES_DIR = /where/it/is` in `local.mk`. The changes are under ares's own licence (ISC).

The clock counts are off unless switched on (`--timed`); then the interpreter is used.

## Build

Needs Xcode, CMake and Ninja. ares's own configure step downloads its prebuilt libraries. `/usr/bin` first, or it may find another `xattr`.

    git submodule update --init emu/ares
    export PATH=/usr/bin:$PATH
    cmake -S emu/ares -B build/ares/build -G "Ninja Multi-Config" -DARES_CORES=md -DENABLE_CCACHE=OFF -DARES_BUILD_OPTIONAL_TARGETS=OFF -DENABLE_IPO=OFF
    cmake --build build/ares/build --config Release --target ares-headless -j3

Without `--target` it builds the desktop program too.

## Run

    A=build/ares/build/headless/Release/ares-headless
    $A ROM --timed --frames 600 --shot a.ppm@599 --fb pictures.raw --profile --counters c.json
    python3 -I emu/profile.py c.json PROGRAM.elf sh-elf-nm

| option | |
|---|---|
| `--timed` | our clock counts. Without it ares's own; `--fast`: ares's recompiler, own counts |
| `--frames N`, `--until ADDRESS=VALUE` | stop after N frames of 1/60 s, or when a long in SDRAM or a COMM register has the value. Not reached: exit code 3 |
| `--from ADDRESS=VALUE`, `--from-frame N` | count from there on |
| `--fb FILE` | the 32X's shown frame buffer, through its line table, each time it was swapped: 320x224 words, low byte first, red in bits 0 to 4, the priority bit 15 as it is. Looked at once a frame: two swaps within one frame show as none |
| `--shot FILE.ppm@FRAME` | the screen with borders, for looking |
| `--mem ADDRESS,BYTES,FILE` | SDRAM, frame buffer or COMM registers at the end |
| `--press BUTTON@FROM-TO` | hold Start, A, B, C, Up, ... between two frames |
| `--counters FILE` | clocks by cause and accesses for each SH-2, the time of every frame buffer swap |
| `--profile` | with `--counters`: also by address, which `profile.py` adds up by function |
| `--set NAME=NUMBER` | see below. For a slow machine: `--set rom=17 --set fbRead=14` |

Every clock is counted once. `execute` and `pipeline` are the program itself; `fill-*` cache misses (code or data, SDRAM or cartridge); `fetch-*` and `read-*` accesses past the cache; `write-*` waiting for an earlier write; `other-cpu` waiting while the other SH-2 has the bus; `own-dma`, `68000-on-rom`, `arbitrate` (handing over the bus, refresh), `io`, `on-chip`, `divide`, `sleep`.

`make -C m32x check` runs the timing ROM five times and compares it with the manuals.

`--video FILE.raw` keeps the whole screen of every frame. `m32x/port/movie.py` makes a film of a ROM with it, sound included, at the speed the emulator says a 32X has.

`--checks` lists, once for each place in the code, what ares forgives and a real 32X may not (`md/m32x/checks.cpp`): an SH-2 using the frame buffer or the palette when the 68000 has it, during a fill or before a swap; a fill during a fill; the cartridge read while RV is set; SDRAM read that nobody has written; a cached copy older than SDRAM; addresses where nothing is; writes to the cartridge. It also prints how deep both stacks go. `--noise N` fills the memories nobody clears at power on (68000, Z80, video RAM, frame buffers) with noise. The 32X's own boot program clears SDRAM. Not checked: the 40 clocks at the start of a line's blanking in which the frame buffer is busy, and how long an interrupt takes to go away after it was cleared.

    make -C m32x/port check ARES=$A FLAGS="--timed --checks --noise 1"      # with every picture compared too
    make -C m32x/port demo TESTCRASH=9                                      # a ROM that makes these mistakes on purpose

## Does hot code and data have to be in SDRAM?

Mostly yes. The cartridge costs nothing extra while the cache has the line, and a lot when it hasn't. Estimates from the timing ROM; there was no real 32X. Lowest and highest wait Sega gives:

| clocks | SDRAM | cartridge |
|---|---|---|
| read or instruction, in the cache | 1 | 1 |
| cache miss, 16 bytes | 10 to 12 | 64 to 136 |
| the same, both SH-2s missing all the time | about 24 to 26 | 128 to 272 |
| a long read past the cache | 10 to 12 | 16 to 34 |
| straight code that always misses, per instruction | 2.3 | 9 to 18 |
| 68000 running from the cartridge | no change | about 14 more a miss at the lowest wait |

- Sega's 32X Hardware Manual p. 77: cartridge 6 to 15 waits a word on top of 2 clocks; SDRAM 12 clocks for 8 words. P. 74: SH-2s and 68000 wait for each other on the cartridge, and speed comes back by loading the contents to SDRAM first. SDRAM 10 to 12: SH7604 manual 7.5.6 with the boot program's settings.
- So: inner loops and tables read at random in SDRAM, or small enough to stay in the cache (4 KB for code and data together, 16-byte lines). Code that runs once a frame and lists read once in order can stay on the cartridge.
- Copying 16 bytes from cartridge to SDRAM: 73 clocks by DMA in bursts (145 at the highest wait), 83 (156) by the CPU. The gain is small, but the CPU goes on beside the DMA as long as it stays in its cache; anything that needs the bus waits for the whole burst.
- Keep the 68000 in its own RAM while the SH-2s draw.
- A frame buffer word written costs 3 clocks, 5 when written without a pause; this limit is for both SH-2s together. Reading one costs 7 to 14.

## Numbers that can be changed: `--set NAME=NUMBER`

In SH-2 clocks (23 MHz). HW = Sega 32X Hardware Manual p. 77 and 78 (waits there + 2), SH = Hitachi SH7604 manual.

| name | default | range | from |
|---|---|---|---|
| rom | 8 | 8 to 17 | HW: a word from the cartridge |
| fbRead | 7 | 7 to 14 | HW: a word from the frame buffer |
| fbWrite, fbFull, fifo | 3, 5, 4 | | HW: a word written with room in the FIFO, without, and its size |
| fifoDrain | 1 | 0 or 1 | HW Supplement 1 p. 4: a frame buffer read, VDP register or palette access waits until the FIFO is empty; up to 8 more |
| vdpReg, palette, sysReg, bootRom | 7, 7, 3, 3 | palette can wait longer | HW |
| sdramFlat | 0 | 0 or 1 | 0: SH 7.5.6 with the settings of the 32X's boot program (read 10 to 12, write 1 to 3); 1: HW, always 12 and 2 |
| arbIdle, arbBusy, arbBack | 3, 2, 2 | 1 to 3 | handing the bus over; read off the figures in SH 7.10, not given as a number |
| refresh, refreshLength | 360, 7 | | SH 7.5.7 with the boot program's settings |
| romHold, rom68k | 9, 5 | | HW: the most either side waits for the cartridge. When exactly is an assumption |
| dmaGap | 1 | | assumption: between two units in cycle-steal mode |
| ioPosted | 1 | 0 or 1 | assumption: the CPU goes on while an on-chip register is written |

## Compared with the MiSTer core

[S32X_MiSTer](https://github.com/MiSTer-devel/S32X_MiSTer) (read at commit 28ab9a4) is somebody else's reconstruction, not a measurement. Its code:

- SDRAM always takes 12 clocks a read and 2 a word written: `sdramFlat=1` here.
- The second SH-2 gets the bus after 2 to 3 clocks, the first gets it back after about 2; the pipeline stalls for the same reasons as here.
- The cartridge's speed there is that of MiSTer's own memory, so it says nothing about the 6 to 15 waits.
- The frame buffer takes a word every 3 clocks from the FIFO; Sega's manual says 5, used here.
- The SH-2 keeps the cartridge for a whole cache line; here the 68000 can come between two words. Not settled.
- The DREQ length register rounds down to four words, here it rounds up. Not settled; only matters for data sent by the 68000 through the FIFO.
