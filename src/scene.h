#ifndef SCENE_H
#define SCENE_H
#include "r3d.h"
enum { CARD, WORLD, VOXEL, SWIRL };
typedef struct {
    float t, x, y, z, yaw, pitch, roll;
} Key;
typedef struct {
    float t;
    int x, y, big;
    char s[64];
} Line;
#define MOSTLATE 4
typedef struct {
    char name[32];
    int kind;
    float t0, t1;
    int nkeys, nlines, npath;
    float sun0, sun1, still0, still1, typed0, typedstep;
    int ntyped;
    short typed[64];
    int dims;
    float late[MOSTLATE];
    int nearly[MOSTLATE], nlate; /* the faces from number `nearly` on are drawn from the second `late` on */
    float until;
    int nuntil;   /* the faces before number `nuntil` are drawn up to the second `until` only */
    s32 cloud[4]; /* where the clouds' map is at the start, and how far it drifts in 256 pictures of the television */
    Key key[64], path[1024];
    Line line[8];
} Scene;
/* Faces that fall, again and again (drops of water): `first` and the n - 1 after it start every `period` pictures of
 * the television, `phase` earlier, and have fallen (push + pull * pictures) * pictures / 256 */
#define MOSTFALLS 16
typedef struct {
    s32 first, n, period, phase, push, pull;
} Fall;
extern Fall fall[MOSTFALLS];
extern s32 nfall;
void sceneFalls(s32 tick);
extern int fitted; /* the cameras as fitted to the tape (NAME.path), not the release's few keys (NAME.keys) */
extern Scene scene;
extern u16 tilecolors[128];
extern s32 ntilecolors, tilehazy;
int loadScene(const char *path); /* 0: could not be read */
void sceneCam(float t, Cam *c);  /* t: seconds on the tape */
void sceneDraw(float t, const Cam *c);
extern s32 endfade;
int sceneLight(float t); /* 0..128, how bright a picture is that goes dark with the music */
#define DIMMED(c, l)                                                                                                   \
    RGB((((c) & 31) * (l) + 64) >> 7, (((c) >> 5 & 31) * (l) + 64) >> 7, (((c) >> 10 & 31) * (l) + 64) >> 7)
const char *sheetName(int i);
#endif
