/* Tracing on the tape: the outline of a leaf (or anything else) is clicked corner by corner, picture by picture, for the
 * programs that fit a shape to it. Kept in review/trace.txt */
#ifndef TRACE_H
#define TRACE_H
#include "r3d.h"
#include <SDL3/SDL.h>
extern int traceOpen, traceOurs; /* traceOurs: our picture is shown instead of the tape's, with the same outlines */
void traceStart(void);           /* reads what there is, whole picture in view */
SDL_FRect tracePart(void);       /* the part of the picture that fills the window */
/* to: where that part is in the window; t: the tape picture's time. 1: used up; *way: pictures to go on or back */
int traceEvent(const SDL_Event *e, const SDL_FRect *to, float t, int *way);
void traceDraw(SDL_Renderer *r, const SDL_FRect *to, float t);
void traceText(SDL_Renderer *r, float x, float y, float t); /* four lines */
#endif
