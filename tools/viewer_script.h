/* For testing the viewer without a hand on the mouse (cc -DSCRIPT): reads commands from the file $VIEWER_SCRIPT, one
   every third picture. click X Y [shift] | drag X Y X2 Y2 [shift, alt] | wheel N | key NAME | text WORDS | scene X
   (0..1 along the names) | bar X (0..1 along the times) | shot FILE.bmp | quit      X Y: points of the 320 x 200
   picture */
static void script(SDL_Window *w, SDL_Renderer *r, const SDL_FRect *to) {
    static FILE *f;
    static int n;
    static SDL_Event up;
    static int later;
    (void)w;
    if (!f && !(f = fopen(getenv("VIEWER_SCRIPT"), "r")))
        exit(1);
    if (later) {
        SDL_PushEvent(&up);
        later = 0;
        return;
    }
    if (n++ % 3) {
        if (n % 3 == 0)
            SDL_SetModState(SDL_KMOD_NONE);
        return;
    }
    char l[300], c[16], s[16] = "";
    float x = 0, y = 0, x2 = 0, y2 = 0;
    int at = 0;
    if (!fgets(l, 300, f))
        exit(0);
    l[strcspn(l, "\n")] = 0;
    if (sscanf(l, "%15s %n", c, &at) != 1)
        return;
    SDL_Event e = {0};
    float k = to->w / across, q = to->h / H;
    if (!strcmp(c, "click") || !strcmp(c, "drag") || !strcmp(c, "scene") || !strcmp(c, "bar")) {
        int d = *c == 'd';
        if (d)
            sscanf(l + at, "%f%f%f%f%15s", &x, &y, &x2, &y2, s);
        else
            sscanf(l + at, "%f%f%15s", &x, &y, s);
        SDL_SetModState(*s == 'a' ? SDL_KMOD_LALT : *s ? SDL_KMOD_LSHIFT : SDL_KMOD_NONE);
        float ax = to->x + (x + .5f) * k, ay = to->y + (y + .5f) * q;
        if (*c == 's') {
            int ww;
            SDL_GetWindowSize(w, &ww, 0);
            ax = x * ww;
            ay = 4;
        }
        if (*c == 'b') {
            int ww, wh;
            SDL_GetWindowSize(w, &ww, &wh);
            ax = x * ww;
            ay = wh - 4;
        }
        e.type = SDL_EVENT_MOUSE_BUTTON_DOWN;
        e.button.button = 1;
        e.button.x = ax;
        e.button.y = ay;
        SDL_PushEvent(&e);
        up = e;
        if (d)
            for (int i = 1; i <= 8; i++) {
                SDL_Event m = {0};
                m.type = SDL_EVENT_MOUSE_MOTION;
                m.motion.x = ax + (x2 - x) * k * i / 8;
                m.motion.y = ay + (y2 - y) * q * i / 8;
                m.motion.xrel = (x2 - x) * k / 8;
                m.motion.yrel = (y2 - y) * q / 8;
                SDL_PushEvent(&m);
                up.button.x = m.motion.x;
                up.button.y = m.motion.y;
            }
        up.type = SDL_EVENT_MOUSE_BUTTON_UP;
        later = 1;
    } else if (!strcmp(c, "wheel")) {
        e.type = SDL_EVENT_MOUSE_WHEEL;
        e.wheel.y = atof(l + at);
        SDL_PushEvent(&e);
    } else if (!strcmp(c, "key")) {
        e.type = SDL_EVENT_KEY_DOWN;
        e.key.key = SDL_GetKeyFromName(l + at);
        if (!e.key.key)
            fprintf(stderr, "no key %s\n", l + at);
        SDL_PushEvent(&e);
    } else if (!strcmp(c, "text")) {
        static char keep[300];
        snprintf(keep, 300, "%s", l + at);
        e.type = SDL_EVENT_TEXT_INPUT;
        e.text.text = keep;
        SDL_PushEvent(&e);
    } else if (!strcmp(c, "shot")) {
        SDL_Surface *p = SDL_RenderReadPixels(r, 0);
        if (!p || !SDL_SaveBMP(p, l + at))
            fprintf(stderr, "%s\n", SDL_GetError());
        SDL_DestroySurface(p);
    } else if (!strcmp(c, "quit"))
        exit(0);
}
