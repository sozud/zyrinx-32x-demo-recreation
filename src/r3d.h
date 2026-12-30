/* The renderer. Integers only, fixed buffers: what is in r3d.c, voxel.c and swirl.c has to run on a 32X. */
#ifndef R3D_H
#define R3D_H
#include <stdint.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int16_t s16;
typedef int32_t s32;
typedef int64_t s64;
#define W 320
#define H 200
#define ONE 256 /* a metre */
#define MAXV 9000
#define MAXF 6000
#define MAXTEX 12
#define RGB(r, g, b) ((u16)((r) | (g) << 5 | (b) << 10))
#ifndef M32X
#define MUL(a, b, s) ((s32)(((s64)(a) * (b)) >> (s))) /* dmuls.l */
#define BAND0 0                                       /* the rows to draw. On the 32X each processor has its own */
#define BAND1 VH
#endif
enum {
    FLAT = 0,
    TEXTURED = 1,
    GLOW = 2,
    LAND = 3,
    LEVEL = 8
}; /* LEVEL: a floor or ceiling, corners (x0, z0) (x1, z0) (x1, z1) (x0, z1); uv is u0, u1, v0, v1 in 16 bits:
      src/wall.h */
typedef struct {
    s32 x, y, z;
} Vec;
typedef struct {
    u16 v[4], tex;
    u8 n, kind, bias; /* bias: nearer in the sort by that many quarter metres */
    u8 c[4][3];       /* light is baked: 0..255 for each corner; textured: c[i][0] is light */
    u8 uv[4][2];      /* GLOW: uv[0] is the size in quarter metres */
} Face; /* LAND: one colour, c[0]; uv[i][0] is the light that stays at corner i. The shadows of the clouds come on top
         */
typedef struct {
    s32 x, y, z, yaw, pitch, roll;
} Cam; /* angles: 4096 in a turn, 4 more bits */
typedef struct {
    s32 polys, pixels, texels, divs;
} Cost;
#ifdef M32X
#include "m32x.h" /* m32x/port: where the big buffers are there */
#else
extern u16 fb[H][W];
extern Vec vtx[MAXV];
extern Face face[MAXF];
#endif
extern s32 nvtx, nface;
#ifdef OWNERS /* only in the viewer: which face drew a point last, or CELL + z * VMW + x of the landscape's map, or    \
                 THING + number; -1: none */
#define CELL 0x1000000
#define THING 0x2000000
#define LAYERS 12 /* with layerson: what was drawn at a point, the last on top */
extern s32 owners[H][W], owner, faceline[MAXF], layerson, layers[H][W][LAYERS];
extern u8 nlayers[H][W];
const char *voxelThing(s32 i, float *x, float *z);
#endif
extern s32 tinted; /* 1: the scene's tiles are grey patterns of 16 levels, coloured from the corners: src/tint.h */
#ifndef M32X
extern u16 tintpal[8 * 2048];
void tintPal(const u16 *c);
#endif
extern s32 dropnear; /* 1: a face with a corner behind the camera is left out whole, not cut */
extern s32
    splitnear; /* panes nearer than this are drawn in pieces, twice as many each way at half the distance; 0: never */
extern s32 firstface; /* the faces before it aren't drawn */
extern s32 nflat;     /* the first faces lie on the ground: drawn first, as they come, without sorting */
#ifndef M32X
extern u16 tex[MAXTEX][64 * 64];
#endif
/* textures from files, numbered from MAXTEX on: sides are powers of two up to 256 */
#define MAXSHEET 512
#define SHEETTEXELS (1 << 21)
typedef struct {
    const u16 *at;
    u8 wide, set;
    u16 rows;
} Sheet; /* wide: the width as a shift; rows: the height less one */
#ifndef M32X
extern Sheet sheet[MAXSHEET];
extern u16 sheettex[SHEETTEXELS];
#endif
extern s32 nsheet;
extern s32 rows0, rows1, cols0, cols1; /* the picture is black outside these rows and columns */
extern s32 pairs; /* 1: the scene is drawn with half the rows, 0 to H / 2 - 1, and each is shown twice. On the 32X the
                     table of lines does that for nothing. Not for walls and floors (src/wall.h) */
#define VH (pairs ? H / 2 : H)
#define FLATTEN(q) (pairs ? (q) >> 1 : (q)) /* what a height is multiplied by */
extern s16 sine[4096 + 1024];
extern Cost cost;
/* A sheet in 8 bits: `wide` has LOW set and `at` points to bytes. A byte is twice the colour's number less 128, an
   offset into the middle of a palette of 128 colours that is already lit: tilepal[level]. One level for each row of a
   face. Level 31: the colour itself, 0: the sky's, so the haze and the dark are one. */
#define LOW 16
/* with FOGGY too: 16 steps of light and 8 of haze, stepped every 8 points along a row, counted from its right end
 * (MIST: haze and light in one number, 16 bits each). Both together are never more than full, so that 72 palettes do:
 * number haze * (17 - haze) + light */
#define FOGGY 32
/* only in the ROM: 4 bits a texel, two tiles in the same bytes, this one in the lower or the upper half. `set`: which
 * 16 colours of the 128 */
#define LOWER 64
#define UPPER 128
#define MIST(haze, light) (((u32)((haze) + 0x40000) >> 12 << 16) | ((u32)((light) + 0x40000) >> 12))
#define MISTSTEP(haze, light) (((u32)((haze) >> 12) << 16) + (u32)((light) >> 12))
#define MISTPAL(m) (((m) >> 29) * (17 - ((m) >> 29)) + ((m) >> 12 & 15))
#define PALETTES 72
#ifndef M32X
extern u16 tilepal[PALETTES][128];
#else
extern u16 (*tilepal)[128];
#endif
void lightPal(const u16 *colors, s32 n, s32 hazy); /* makes tilepal */
extern u8 sky[3];
extern s32 fognear, fogfar;
/* the clouds' shadows: a map of light (255: none) with a square of 8 m, that drifts over the land. cloudat: where its
 * corner is now */
#define CLOUDMAX 32768
#ifndef M32X
extern u8 cloudlight[CLOUDMAX];
#else
extern const u8 *cloudlight;
#endif
extern s32 cloudwide, cloudrows, cloudatx, cloudatz;
s32 cloudAt(s32 x, s32 z); /* the light at that place, 0..255 */
#define MAXLIT 32
extern Vec litlamp[MAXLIT];
extern s32 nlit; /* lamps that shine, with their reflections in the lens */
extern s32 lens;
extern s32 sunOn;
extern Vec sun;
extern s32 sunAt; /* 1: sun is a place, 0: a direction */
#define SIN(a) sine[(a) & 4095]
#define COS(a) sine[((a) & 4095) + 1024]
void render3d(const Cam *c);
void clearTo(u16 c);
void addGlow(s32 x, s32 y, s32 radius, s32 r, s32 g, s32 b, s32 ring);
void drawText(s32 x, s32 y, const char *s, s32 count, u16 color);
s32 textWidth(const char *s);
extern const u8 font[96][7];
/* voxel.c */
#define VMW 1024
#define VMH 1024
/* The landscape's map: blocks of 32 x 32 points, each kept once however often it is used. Block 0 is empty: ground that
 * the camera never sees. On a 32X the blocks would stay in the cartridge */
#define VB 32
extern u16 vblock[VMH * VMW / (VB * VB) + 1][VB][VB];
extern u16 vindex[VMH / VB][VMW / VB];
extern s32 vshiftx, vshiftz; /* how far the blocks lie off the map's own edge, so that they take the road whole */
static inline u16 landAt(s32 z, s32 x) {
    z = (z + vshiftz) & (VMH - 1), x = (x + vshiftx) & (VMW - 1);
    return vblock[vindex[z / VB][x / VB]][z % VB][x % VB];
}
void renderVoxel(const Cam *c);
void voxelReset(void);
void voxelPlain(void);
s32 voxelLine(const char *w, const char *p);
/* swirl.c */
void swirlReset(void);
void swirlStep(s32 n);
void swirlDraw(void);
s32 swirlAt(s32 ms);
s32 swirlLine(const char *w, const char *p);
#endif
