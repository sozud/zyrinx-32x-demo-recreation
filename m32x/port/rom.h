/* What convert.c writes and the 32X reads. Big endian; places are counted from the start of the scene's file */
#ifndef ROM_H
#define ROM_H
typedef struct {
    s32 kind, ticks, lens, fognear, fogfar, dropnear, splitnear, pairs, rows0, rows1, cols0, cols1;
    u8 sky[4];
    s32 nsheet, nlit, ncell, ncorner, ntint, nface, nother, npane, nflat, spanx, spany, sun0, sun1, sunat, sunx, suny,
        sunz, untilcells;
    u32 lamps, cams, cells, corners, tints, faces, others, panes, sheets,
        pal; /* pal: 32 lit palettes of 128 colours for tiles in 8 bits, or 0 */
    s32 palbytes;
    s32 nevent, striprow, nunder;
    u32 events, still, under; /* a card: what happens on it, in order; its picture, packed; from this row on it appears
                                 letter by letter; so many rows of what lies beneath, not packed */
    s32 nthing, nkind;
    u32 over, rows, things, kinds,
        points; /* a landscape: tables for each distance; what stands on it, and its
                   pictures, column after column. The blocks of its map are a file of their own */
    s32 shiftx, shiftz;
    u32 blocks; /* 32 rows of 16 numbers: which block is there. The map begins so far off the blocks' edge */
    s32 seen;   /* so many steps can be seen */
    s32 cloudwide, cloudrows, cloud[4];
    u32 clouds; /* the clouds' shadows, r3d.h: size, place at the start, drift in 256 pictures of the television; the
                   light, a byte for each square */
    s32 firststep;
    u32 swirl; /* a swirl: a step every three pictures of the television, the first at this one */
    s32 dims;  /* 1: a card with DIM */
    s32 gap;   /* so many pictures of the television stay black before it, as on the tape */
    s32 nfall;
    u32 falls; /* cells that fall, as src/scene.h says; those of the scene must be in SDRAM */
    s32 level; /* 1: it has LEVEL faces. They cover most of the picture, so the sky is filled last, and only where they
                  leave it open */
    s32 mostseen, oneseen, mostinsight, polyroom; /* how long its lists are (m32x.h); polyroom 0: by its kind */
} RomScene;
typedef struct {
    s32 cell, y, period, phase, push, pull;
} RomFall; /* y: where the cell's middle starts */
/* a card is nothing but these, one after the other. Each frame buffer catches up with them by itself */
enum { CLEARED, LETTER, STILL, TYPED, DIM };
typedef struct {
    u16 tick;
    u8 what, letter;
    s16 x, y;
} RomEvent; /* LETTER: at x, y. TYPED: columns x to y - 1 of the strip. DIM: the whole picture, `letter` 128ths as
               bright */
/* a packed picture: words that say how many follow (the lower 14 bits) and what: 0 as they are, 1 the last one again, 2
   as in the row above, 3 as they were so many words earlier (the next word) */
typedef struct {
    s32 x, y, z;
    u16 yaw;
    s16 pitch, roll;
    u16 cells;
} RomCam; /* cells: how many; bit 15: without the first `untilcells` */ /* all that is stored about the path */
/* the world, cut into cells: the same for every camera. It is copied to SDRAM as it is, if there is room */
typedef struct {
    s32 x, y, z, r;
    u16 corner, face, ncorners, nfaces;
} Cell; /* its middle and radius; its corners and faces are the ones from there on */
#define ONECOLOR 3
#define SHADED 4 /* the colours are the corners' own */
/* r3d.h's LAND: one colour, c; at each corner the light that stays (Tint.c[0], with c[3] = 1), and the clouds */
#define CLOUDED 6
/* r3d.h's LEVEL, 8, stays: its Pane has the four 16-bit numbers in uv and the light in light[0] */
/* the same, a wall that src/wall.h draws in columns; its texture is stored column after column */
#define UPRIGHT 7
#define PANE 5 /* with a texture from the cartridge: c[0], c[1] say which Pane */
typedef struct {
    u8 uv[4][2], light[4];
    u16 sheet, tint;
} Pane; /* tint: src/tint.h, 4 bits for each corner, 2 for each colouring */
typedef struct {
    s16 x, y, z;
} Corner; /* from the cell's middle */
typedef struct {
    u16 v[4];
    u8 c[3], bias, n, kind;
    u16 index;
} Quick; /* v: the corner's number in the cell * 16. kind ONECOLOR: its colour is c; SHADED: Tint has the colours;
            otherwise as in Face, and c[0], c[1] say which Face. index: its place in the file */
typedef struct {
    u8 c[4];
} Tint; /* a corner's colour, in the order of Corner */
typedef struct {
    u32 at;
    u16 wide, rows;
} RomSheet;
typedef struct {
    s16 w, h, wide, high;
    s32 at;
} RomKind; /* as VKind in m32x/loops/voxel.h */
typedef struct {
    s32 nspark, nzoom, nturn, nrow, rowdots, rowr, rowa, shades, loss;
    u16 ramp[256];
} RomSwirl; /* then the zooms, turns, rows of lights and lights, as in m32x/loops/swirl.h */
#endif
