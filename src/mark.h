/* Marking what looks wrong, in the viewer: faces (or points and plants of the landscape) are picked with the mouse and
 * get a note. Kept in review/polys.txt */
#ifndef MARK_H
#define MARK_H
#include "scene.h"
#include <SDL3/SDL.h>
typedef struct {
    const char *scene;
    float now;
    Cam c;
    s32 x, y;
} View;                                                 /* x, y: the point of the picture under the mouse, or -1 */
extern int markTyping, markBrush, markEdges, markHoles; /* markHoles: where nothing was drawn shows pink */
void markScene(const char *name); /* the scene was read (again): its notes are looked up, nothing is selected */
void markPoll(void);              /* the file was changed by somebody else? */
void markPick(s32 x, s32 y, int more, int paint); /* more: added to what is selected, or taken out; paint: only added */
void markBox(s32 x0, s32 y0, s32 x1, s32 y1);     /* a part of the picture, with all that shows in it */
void markClear(void);
int markKey(SDL_Window *w, const SDL_Event *e, const View *v, const u16 *tape); /* 1: used up */
void markTint(u16 *row, s32 y); /* a row of the picture: what is selected or has a note lights up */
void markText(SDL_Renderer *r, float x, float y, int columns, const View *v); /* four lines below the picture */
void markFace(s32 o);                                                         /* one more selected */
/* textures.c: the page of all textures of a scene, where those that are the same are put into groups. Kept in
 * review/textures.txt */
extern int texOpen, texTyping;
extern float texTime; /* texTime: the show should go there, where the clicked one is seen best; or -1 */
void texPick(s32 o);  /* the texture of a face, clicked in the scene */
void texScene(const char *name);
int texKey(SDL_Window *w, const SDL_Event *e, float mx, float my,
           s32 under); /* 1: used up. under: what is under the mouse in the picture, or -1 */
void texDraw(SDL_Renderer *r, float top, float foot, int ww, float sc, float mx, float my);
#endif
