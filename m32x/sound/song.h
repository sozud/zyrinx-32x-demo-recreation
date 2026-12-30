// A song as song.py writes it: big-endian for the 68000, little-endian for the check on the PC. Offsets count from the
// song's first byte.
typedef signed char s8;
typedef unsigned char u8;
typedef signed short s16;
typedef unsigned short u16;
typedef signed int s32;
typedef unsigned int u32;
enum {
    FMS = 6,
    CHANS = 10,
    NOTE = 1,
    INS = 2,
    VOL = 4,
    EFFECT = 8,
    EMPTY = 128,
    MACROOFF = 253,
    OFF = 254,
    RELEASE = 255
};
typedef struct {
    u32 period; // of timer A between two overflows, 1/65536 of its steps
    u32 orders, patterns, ins, fm, psg, drums,
        macros; // orders: a byte for each channel in chan[], then those of the next order; patterns: a u32 each;
                // macros: one for each instrument, 0: none
    s32 easy;   // above this pitch the PSG's periods go down one by one, as in Furnace
    u16 rows, length, tempoN, tempoD;              // length: orders
    u8 steps, speeds, timebase, arp, slide, chans; // steps: overflows per tick
    u8 chan[CHANS], speed[16];
    s8 vib[64];
    u8 voices, none; // drums: for each order and voice a u32, where its rows are
} Song;
// A pattern: a byte with bit 7: so many rows + 1 are empty. Otherwise its bits say what follows: note (0: C-0, OFF,
// RELEASE), instrument, volume, and from bit 3 the number of effects, two bytes each. A delay (ED) is the first of
// them.
typedef struct {
    u8 reg[7][4], fb, lr, mask, scale;
} Ins; // registers 30 to 9c, b0, b4, operators on (as for 28), those the volume changes
// An instrument's macros: a s16, how many (4 at most), then each: what it moves, how many values, where it loops and is
// released (255: never), the flags below, ticks before the first step, ticks a step, 0; then its values. Arpeggio:
// FIXED + a note, or steps up.
typedef struct {
    u8 code, len, loop, rel, flags, delay, speed, none;
    s16 val[];
} Macro;
enum { MVOL, MARP, MDUTY, MPITCH = 4, MACROS = 4, FIXED = 0x4000, ADDS = 1, LINGERS = 2, JUMPS = 4 };
extern const u8 song[];
void play_init(void);
void play_tick(void);
void play_stop(void); // silence; play_init() starts the song again
// The drums' rows: 128 and up: so many + 1 are empty. Otherwise three bytes: ticks it comes late, sound (0: stop),
// volume.
enum { VOICES = 4 };
// what the player needs from the machine
void ym(int port, int reg, int value);
void psg(int value);
void drum(int voice, int value); // bits 13 to 15 count, so that every start shows, 8 to 12 the sound, 0: stop, 0 to 7
                                 // half of what the samples are multiplied by
void look(void);                 // called at least every few thousand cycles
