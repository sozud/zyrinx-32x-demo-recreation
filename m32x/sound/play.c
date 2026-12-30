// Plays a song the way Furnace does: the same registers, the same values, in the same order for each tick (check.py
// compares them). Rows first, then what goes on from tick to tick, then the registers. Only what song.py lets through.
#include "song.h"
#define S ((const Song *)song)
#define PATCHES ((const Ins *)(song + S->ins))
typedef struct {
    const Macro *m;
    s16 pos, val;
    u8 delay, has, had, began;
} Step;
typedef struct {
    const u8 *at;
    const Ins *patch;
    const u8 *lateat;
    Step step[MACROS];
    s32 pitch2, fine;
    s16 arpoff;
    u8 steps, released, fixed, out, late, tl[4]; // out: the volume after the macro
    s32 base, pitch;                             // 128 to a semitone
    s32 portanote, portaspeed;
    s16 volume, volspeed; // 256 to a step of the chip's
    s16 note;
    s16 lastins, chipnote, cut;
    u8 ch, skip, vol, arp, arpticks, vibdepth, vibrate, vibpos;
    s8 arpstage;
    u8 donote, keyon, keyoff, inporta, slidereset, resetarp; // the pattern's side
    u8 inschanged, active, on, off, freq, writevol;          // the chip's side
} Chan;
static Chan chans[CHANS];
static u16 want[2][0x90], have[2][0x90];
static u32 dirty[2]; // registers from 28 to b7, NONE: never set; a bit of dirty for each 8 of them
#define NONE 0xffff
static struct {
    const u8 *at;
    s16 late;
    u8 skip, count, sound, vol;
} voice[VOICES];
static u8 lfo = 8, speeds[16], speedat, noisemode, noisenew;
static s16 row, order, nextorder, nextpos, ticks;
static u16 tempo;
// The fade at the end, as in ../../src/ending.h: from tick FADE on (0: never), a value for each half bar of 48 ticks,
// 1/256 of .75 dB; then silence for good.
#ifndef FADE
#define FADE 0
#endif
enum { BAR = 48, BARS = 12 };
static const u16 fade[BARS + 1] = {0, 614, 1092, 1775, 2731, 3755, 4949, 6485, 8021, 9899, 12288, 15360, 20480};
static u16 played, down256;
static u8 down; // ticks so far; how far down: 1/256 of .75 dB, and .75 dB, a step of the FM's
static int quieter(int v) {
    static const u16 part[8] = {256, 235, 215, 197, 181, 166, 152, 140};
    return down ? (v * part[down & 7] >> 8) >> (down >> 3) : v;
} // for the drums

static const u32 bit[18] = {1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072};
static void set(int port, int reg, int v) {
    reg -= 0x28;
    want[port][reg] = v;
    dirty[port] |= bit[reg >> 3];
}
static void levels(const Chan *c, int all) {
    int port = c->ch >= 3, low = c->ch - port * 3, i;
    for (i = 0; i < 4; i++) {
        int tl = c->tl[i];
        if (c->patch->scale >> i & 1) {
            tl += 127 - c->out + down;
            if (tl > 127)
                tl = 127;
        } else if (!all)
            continue;
        set(port, 0x40 + i * 4 + low, tl);
    }
}
static void commit(Chan *c) {
    int port = c->ch >= 3, low = c->ch - port * 3, i, r;
    if (c->inschanged) {
        c->patch = PATCHES + (c->lastins + 1);
        u16 *w = want[port] + 0x30 - 0x28 + low;
        const u8 *p = c->patch->reg[0];
        for (r = 0; r < 7; r++)
            for (i = 0; i < 4; i++, w += 4) {
                u8 v = *p++;
                if (r != 1)
                    *w = v;
            }
        for (i = 0; i < 4; i++)
            c->tl[i] = c->patch->reg[1][i];
        w[0x10] = c->patch->fb;
        w[0x14] = c->patch->lr; // b0, b4
        dirty[port] |= 0x27ffe;
        levels(c, 1);
    } else if (!c->active)
        levels(c, 0);
    c->inschanged = 0;
}
// the macros: Furnace's DivMacroStruct
static Step *macro(Chan *c, int code) {
    int i;
    for (i = 0; i < c->steps; i++)
        if (c->step[i].m->code == code)
            return &c->step[i];
    return 0;
}
static void startmacros(Chan *c, int ins) {
    u32 o = ((const u32 *)(song + S->macros))[ins + 1];
    int i;
    c->steps = c->released = c->fixed = 0;
    c->arpoff = 0;
    c->pitch2 = 0;
    if (!o)
        return;
    const s16 *p = (const s16 *)(song + o);
    c->steps = *p++;
    for (i = 0; i < c->steps; i++) {
        Step *s = &c->step[i];
        s->m = (const Macro *)p;
        s->pos = s->val = 0;
        s->delay = 0;
        s->has = s->had = s->began = 1;
        p = s->m->val + s->m->len;
    }
}
static void nextstep(const Chan *c, Step *s) {
    const Macro *m = s->m;
    if (c->released && m->flags & JUMPS && s->pos < m->rel && m->rel < m->len)
        s->delay = 0, s->pos = m->rel;
    if (s->delay) {
        s->delay--;
        if (!(m->flags & LINGERS))
            s->had = 0;
        return;
    }
    s->delay = s->began && m->delay ? m->delay : m->speed - 1;
    s->began = 0;
    s->had = s->has;
    if (!s->has)
        return;
    s->val = m->val[s->pos++];
    if (s->pos > m->rel && !c->released) {
        if (m->loop < m->len && m->loop < m->rel)
            s->pos = m->loop;
        else
            s->pos--;
    }
    if (s->pos >= m->len) {
        if (m->loop < m->len && (m->loop >= m->rel || m->rel >= m->len))
            s->pos = m->loop;
        else if (m->flags & LINGERS)
            s->pos--;
        else
            s->has = 0;
    }
}
static void macros(Chan *c) {
    Step *s = c->step, *end = s + c->steps;
    for (; s < end; s++) {
        nextstep(c, s);
        if (!s->had)
            continue;
        int v = s->val, most = c->ch < FMS ? 127 : 15;
        switch (s->m->code) {
        case MVOL:
            if (c->ch < FMS && v > most)
                v = most;
            v += c->vol - most;
            c->out = v < 0 ? 0 : v > most ? most : v;
            if (c->ch < FMS)
                levels(c, 1);
            else
                c->writevol = 1;
            break;
        case MARP:
            c->fixed = v >= FIXED;
            c->arpoff = c->fixed ? v - FIXED : v;
            c->freq = 1;
            break;
        case MDUTY:
            if (c->ch == FMS + 3 && v != noisemode) {
                noisemode = v;
                if (v < 2)
                    c->freq = 0;
                noisenew = 1;
            }
            break;
        case MPITCH:
            if (s->m->flags & ADDS)
                c->pitch2 += v;
            else
                c->pitch2 = v;
            c->freq = 1;
            break;
        }
    }
}
static s32 height(const Chan *c) {
    return (c->fixed ? (s32)c->arpoff * 128 : c->base + (s32)c->arpoff * 128) + c->pitch + c->pitch2;
}
static int hasvolume(Chan *c) {
    Step *s = macro(c, MVOL);
    return s && s->has;
}
static void setvolume(Chan *c) {
    int v = c->volume >> 8;
    if (c->ch < FMS) {
        c->vol = v;
        if (!hasvolume(c))
            c->out = v;
        levels(c, 1);
    } else if (c->vol != v) {
        c->vol = v;
        if (!hasvolume(c))
            c->out = v;
        if (c->active)
            c->writevol = 1;
    }
}
static void setpitch(Chan *c) {
    c->pitch = c->fine + ((c->vibdepth * S->vib[c->vibpos] * 15) >> 4) / 15;
    c->freq = 1;
}
static void legato(Chan *c, int note) {
    if (c->ch < FMS && c->inschanged)
        commit(c);
    c->base = (s32)note * 128;
    c->chipnote = note;
    c->freq = 1;
}
static void noteon(Chan *c) {
    startmacros(c, c->lastins);
    if (c->ch < FMS) {
        if (c->ch == 5)
            set(0, 0x2b, 0);
        if (!macro(c, MVOL))
            c->out = c->vol;
        commit(c);
        c->on = 1;
    } else {
        c->off = 0;
        c->writevol = 1;
        c->out = c->vol;
    }
    c->active = 1;
}
static int slideto(Chan *c) { // 1: arrived
    s32 to = c->portanote * 128, by = c->portaspeed * S->slide;
    c->freq = 1;
    if (to > c->base) {
        c->base += by;
        if (c->base < to)
            return 0;
    } else {
        c->base -= by;
        if (c->base > to)
            return 0;
    }
    c->base = to;
    return 1;
}
static void noslide(Chan *c) {
    c->portanote = c->portaspeed = -1;
}

static void loaddrums(int skip) {
    int i, n;
    for (i = 0; i < S->voices; i++) {
        const u8 *p = song + ((const u32 *)(song + S->drums))[(u16)order * S->voices + i];
        voice[i].skip = 0;
        for (n = skip; n > 0;)
            if (*p & 128) {
                int b = (*p++ & 127) + 1;
                if (b > n)
                    voice[i].skip = b - n;
                n -= b;
            } else
                p += 3, n--;
        voice[i].at = p;
    }
}
static void drumrow(void) {
    int i;
    for (i = 0; i < S->voices; i++) {
        if (voice[i].skip) {
            voice[i].skip--;
            continue;
        }
        const u8 *p = voice[i].at;
        if (*p & 128) {
            voice[i].skip = *p & 127;
            voice[i].at = p + 1;
            continue;
        }
        voice[i].late = *p + 1;
        voice[i].sound = p[1];
        voice[i].vol = p[2];
        voice[i].at = p + 3;
    }
}
static void drums(void) {
    int i;
    for (i = 0; i < S->voices; i++)
        if (voice[i].late && !--voice[i].late)
            drum(i, (++voice[i].count & 7) << 13 | voice[i].sound << 8 | quieter(voice[i].vol));
}
static void loadorder(int skip) {
    const u8 *o = song + S->orders + (u16)order * S->chans;
    int i;
    loaddrums(skip);
    for (i = 0; i < S->chans; i++) {
        Chan *c = &chans[i];
        int n = skip;
        c->at = song + ((const u32 *)(song + S->patterns))[*o++];
        c->skip = 0;
        while (n > 0) {
            int b = *c->at++;
            if (b & EMPTY) {
                b = (b & 127) + 1;
                if (b > n)
                    c->skip = b - n;
                n -= b;
            } else {
                c->at += (b & 1) + (b >> 1 & 1) + (b >> 2 & 1) + (b >> 3) * 2;
                n--;
            }
        }
        look();
    }
}
// effects 11 to 16: the sound itself, until the instrument changes
static void sound(Chan *c, int fx, int v) {
    static const u8 place[4] = {0, 2, 1, 3};
    int port = c->ch >= 3, low = c->ch - port * 3, i;
    if (c->ch >= FMS)
        return;
    if (fx == 0x11) {
        set(port, 0xb0 + low, (c->patch->fb & 7) | (v & 7) << 3);
        return;
    }
    if (fx == 0x16) {
        if (v >> 4 && v >> 4 < 5)
            i = place[(v >> 4) - 1], set(port, 0x30 + i * 4 + low, (c->patch->reg[0][i] & 0x70) | (v & 15));
        return;
    }
    i = place[fx - 0x12];
    c->tl[i] = v;
    if (c->patch->scale >> (fx - 0x12) & 1) {
        v += 127 - c->out + down;
        if (v > 127)
            v = 127;
    } // Furnace asks the operators 2 and 3 for each other's setting
    set(port, 0x40 + i * 4 + low, v);
}
static void jumps(int fx, int v) { // at once, also in a row that comes late
    switch (fx) {
    case 0x09:
        if (v)
            speeds[0] = v;
        break;
    case 0x0f:
        if (v)
            speeds[S->speeds == 2] = v;
        break;
    case 0x0b:
        nextorder = v;
        break;
    case 0x0d:
        if (nextorder < 0)
            nextorder = -2;
        nextpos = v;
        break;
    }
}
static const u8 *play(Chan *c, const u8 *at, int after) { // a row; after: its delay is over
    int b = *at++, new = 0, porta = 0, e = b >> 3, left = 0;
    const u8 *last = 0;
    {
        int note = -1, n;
        if (b & NOTE)
            note = *at++;
        if (b & INS) {
            n = *at++;
            if (c->lastins != n) {
                c->lastins = n;
                c->inschanged = new = 1;
            }
        }
        if (note == OFF || note == RELEASE) {
            c->keyon = 0;
            c->keyoff = 1;
            if (c->inporta) {
                if (c->ch >= FMS)
                    noslide(c);
                c->slidereset = 1;
            }
            if (c->ch < FMS)
                c->on = 0;
            if (c->ch < FMS || note == OFF)
                c->off = 1, c->active = 0;
            if (note == RELEASE)
                c->released = 1;
            else if (c->ch >= FMS)
                startmacros(c, -1);
        } else if (note == MACROOFF)
            c->released = 1;
        else if (note >= 0) {
            c->note = note;
            c->donote = 1;
            if (!c->keyon && c->ch >= FMS)
                c->arp = 0;
        }
        if (b & VOL) {
            c->volume = *at++ << 8;
            setvolume(c);
        }
    }
    for (; e; e--) {
        int fx = *at++, v = *at++;
        switch (fx) {
        case 0x00:
            c->arp = v;
            if (!v)
                c->resetarp = 1;
            break;
        case 0x01:
        case 0x02:
            if (!v) {
                noslide(c);
                c->inporta = 0;
                break;
            }
            c->portanote = fx == 1 ? 255 : -60;
            c->portaspeed = v;
            c->slidereset = c->inporta = 0;
            break;
        case 0x03:
            if (!v) {
                noslide(c);
                c->inporta = 0;
                break;
            }
            porta = 1;
            c->portanote = c->note;
            c->portaspeed = v;
            c->inporta = 1;
            if (c->keyon)
                c->donote = 0;
            c->slidereset = 0;
            break;
        case 0x04:
            c->vibdepth = v & 15;
            c->vibrate = v >> 4;
            setpitch(c);
            break;
        case 0x0a:
            c->volspeed = v & 15 ? -(v & 15) * 64 : (v >> 4) * 64;
            break;
        case 0x09:
        case 0x0f:
        case 0x0b:
        case 0x0d:
            if (!after)
                jumps(fx, v);
            break;
        case 0x10:
            v = (v & 7) | (v >> 4 & 1) << 3;
            if (v != lfo)
                ym(0, 0x22, lfo = v);
            break; // the YM2612's vibrato: at once, as in Furnace
        case 0x11:
        case 0x12:
        case 0x13:
        case 0x14:
        case 0x15:
        case 0x16:
            if (!last)
                last = at - 2, left = e;
            break; // after the note
        case 0xe5:
            c->fine = v - 128;
            setpitch(c);
            break;
        case 0xec:
            if (v)
                c->cut = v + 1;
            break;
        case 0x20:
            noisemode = (v & 1) | (v & 16) >> 3;
            noisenew = 1;
            break;
        }
    }
    if (new && (c->inporta || porta))
        noteon(c);
    if (c->donote) {
        c->vibpos = 0;
        setpitch(c);
        if (c->inporta && c->keyon)
            c->portanote = c->note;
        else {
            noteon(c);
            c->base = (s32)c->note * 128;
            c->chipnote = c->note;
        }
        c->donote = 0;
        if (!c->keyon && c->slidereset) {
            noslide(c);
            c->slidereset = c->inporta = 0;
        }
        c->keyon = 1;
        c->keyoff = 0;
    }
    for (; left; left--, last += 2)
        if (*last >= 0x11 && *last <= 0x16)
            sound(c, *last, last[1]);
    return at;
}
static void dorow(Chan *c) {
    if (c->skip) {
        c->skip--;
        return;
    }
    int b = *c->at;
    if (b & EMPTY) {
        c->skip = b & 127;
        c->at++;
        return;
    }
    const u8 *fx = c->at + 1 + (b & 1) + (b >> 1 & 1) + (b >> 2 & 1);
    int e = b >> 3;
    if (!e || *fx != 0xed) {
        c->at = play(c, c->at, 0);
        return;
    }
    c->late = fx[1];
    c->lateat = c->at;
    c->at = fx + e * 2;
    for (; e; e--, fx += 2)
        jumps(*fx, fx[1]);
}
static void nextrow(void) {
    int i;
    drumrow();
    for (i = 0; i < S->chans; i++) {
        dorow(&chans[i]);
        look();
    }
    if (nextorder != -1) {
        row = nextpos;
        order = nextorder == -2 ? order + 1 : nextorder;
        nextpos = 0;
        nextorder = -1;
        if (order >= S->length)
            order = 0;
        loadorder(row);
    } else if (++row >= S->rows) {
        row = 0;
        if (++order >= S->length)
            order = 0;
        loadorder(0);
    }
    ticks = speeds[speedat] * S->timebase;
    if (++speedat >= S->speeds)
        speedat = 0;
}
static void goon(Chan *c) { // what goes on from tick to tick
    if (c->volspeed) {
        if (c->ch >= FMS && !hasvolume(c))
            c->volume = (c->volume & 255) | c->out << 8; // from what the chip plays: a macro may have left it elsewhere
        s32 v = (s32)c->volume + c->volspeed, max = c->ch < FMS ? 0x7fff : 0xfff;
        if (v > max)
            v = max, c->volspeed = 0;
        else if (v < 0)
            v = 0, c->volspeed = 0;
        c->volume = v;
        setvolume(c);
    }
    if (c->vibdepth) {
        c->vibpos = (c->vibpos + c->vibrate) & 63;
        setpitch(c);
    }
    if ((c->keyon || c->keyoff) && c->portaspeed > 0 && slideto(c)) {
        c->portaspeed = 0;
        c->note = c->portanote;
        c->inporta = 0;
        legato(c, c->note);
    }
    if (c->cut && !--c->cut) {
        if (c->inporta) {
            c->keyoff = 1;
            c->keyon = 0;
            if (c->ch >= FMS)
                noslide(c);
            c->slidereset = 1;
        }
        c->active = 0;
        c->off = 1;
        if (c->ch < FMS)
            c->on = 0;
        else
            startmacros(c, -1);
    }
    if (c->resetarp) {
        legato(c, c->note);
        c->resetarp = 0;
    }
    if (c->arp && c->portaspeed < 1 && --c->arpticks < 1) {
        c->arpticks = S->arp;
        if (++c->arpstage > 2)
            c->arpstage = 0;
        legato(c, c->note + (c->arpstage == 0 ? 0 : c->arpstage == 1 ? c->arp >> 4 : c->arp & 15));
    }
}
// The octave and the place in it.
static int octave(s32 *p) {
    int o = 0;
    while (*p < 0)
        *p += 1536, o--;
    while (*p >= 1536)
        *p -= 1536, o++;
    return o;
}
static int fnum(s32 p) {
    if (p > 33283)
        return 7 << 11; // Furnace's number overflows there (a slide up that nobody stopped)
    int o = octave(&p), block = o < 0 ? 0 : o > 7 ? 7 : o;
    u32 v = ((const u32 *)(song + S->fm))[p];
    if (o >= 0)
        v = o < 8 ? (v + (0x8000 >> o)) >> 16 : o == 8 ? (v * 2 + 0x100) >> 16 : 2047;
    else
        v = o > -16 ? (v + ((u32)0x8000 << -o)) >> (16 - o) : 0;
    return block << 11 | (v > 2047 ? 2047 : v);
}
static int period(const Chan *c) {
    int o;
    u32 v;
    s32 p = height(c), q = c->fixed ? (s32)c->arpoff * 128 : p;
    if (q > S->easy) {
        s32 r = (2048 - (q - S->easy)) >> 7;
        return r < 0 ? 0 : r;
    }
    o = octave(&p);
    if (o < 0)
        return 1023;
    v = (((const u32 *)(song + S->psg))[p] + ((u32)0x8000 << o)) >> (16 + o);
    return v > 1023 ? 1023 : v;
}
static void flush(void) {
    int port, i, reg;
    for (port = 0; port < 2; port++) {
        u32 d = dirty[port];
        u16 *w = want[port], *h = have[port];
        if (!d)
            continue;
        dirty[port] = 0;
        for (reg = 0x28; d; d >>= 1, reg += 8) {
            if (d & 1) {
                for (i = 0; i < 8; i++, w++, h++)
                    if (*w != *h) {
                        *h = *w;
                        ym(port, reg + i, *w);
                    }
                look();
            } else
                w += 8, h += 8;
        }
    }
}
static void registers(void) {
    int i;
    Chan *c;
    for (i = 0, c = chans; i < S->chans && c->ch < FMS; i++, c++) {
        macros(c);
        look();
    }
    flush();
    for (i = 0, c = chans; i < S->chans && c->ch < FMS; i++, c++)
        if (c->on || c->off) {
            ym(0, 0x28, c->ch + (c->ch >= 3));
            c->off = 0;
        }
    for (i = 0, c = chans; i < S->chans && c->ch < FMS; i++, c++) {
        int port = c->ch >= 3, low = c->ch - port * 3;
        if (c->freq) {
            int f = fnum(height(c));
            ym(port, 0xa4 + low, f >> 8);
            ym(port, 0xa0 + low, f & 255);
            c->freq = 0;
        }
        if (c->on) {
            ym(0, 0x28, c->patch->mask | (low + port * 4));
            c->on = 0;
        }
        look();
    }
    {
        Chan *first = c;
        int left = S->chans - i, f;
        Chan *noise = 0;
        for (i = 0; i < left; i++)
            macros(c + i);
        for (i = 0; i < left; i++, c++) {
            int n = c->ch - FMS;
            if (n == 3) {
                noise = c;
                break;
            }
            if (c->freq) {
                f = period(c);
                psg(0x80 | n << 5 | (f & 15));
                psg(f >> 4);
                c->freq = 0;
            }
        }
        if (noisenew || (noise && noise->freq)) {
            if (noisemode & 2) {
                psg(0xe3 | (noisemode & 1) << 2);
                if (noisenew)
                    psg(0xdf);
                if (noise && noise->freq) {
                    f = period(noise);
                    psg(0xc0 | (f & 15));
                    psg(f >> 4);
                }
            } else {
                Step *a = noise ? macro(noise, MARP) : 0;
                u8 v = noise
                           ? (a && a->had ? (noise->fixed ? 0 : noise->chipnote) + noise->arpoff : noise->chipnote) % 12
                           : 0;
                if (v < 3)
                    psg(0xe0 | (2 - v) | (noisemode & 1) << 2);
            }
            if (noise)
                noise->freq = 0;
            noisenew = 0;
        }
        for (i = 0, c = first; i < left; i++, c++) {
            int n = (c->ch - FMS) << 5;
            if (c->writevol) {
                int v = c->out - ((down256 * 3 + 1024) >> 11);
                psg((0x9f - (v < 0 ? 0 : v)) | n);
                c->writevol = 0;
            }
            if (c->off) {
                psg(0x9f | n);
                c->off = 0;
            }
        }
        look();
    }
}
static void fadeout(void) {
    int bar, at, i;
    if (!FADE || played < FADE)
        return;
    at = played - FADE;
    bar = at / BAR;
    at -= bar * BAR;
    down256 = fade[bar] + (u16)((u32)(fade[bar + 1] - fade[bar]) * at / BAR);
    if (down256 >> 8 == down)
        return;
    down = down256 >> 8;
    for (i = 0; i < S->chans; i++) {
        Chan *c = &chans[i];
        if (c->ch < FMS)
            levels(c, 1);
        else if (c->active)
            c->writevol = 1;
    }
}
void play_stop(void) {
    int i;
    for (i = 0; i < 16; i++)
        if ((i & 3) < 3)
            ym(0, 0x80 + i, 255), ym(1, 0x80 + i, 255);
    for (i = 0; i < 7; i++)
        if (i != 3)
            ym(0, 0x28, i);
    ym(0, 0x22, 8);
    psg(0x9f);
    psg(0xbf);
    psg(0xdf);
    psg(0xff);
    for (i = 0; i < S->voices; i++)
        drum(i, (++voice[i].count & 7) << 13);
}
void play_init(void) {
    int i, ch;
    volatile u8 *z = (volatile u8 *)chans; // volatile: no memset here
    for (i = 0; i < (int)sizeof chans; i++)
        z[i] = 0;
    for (i = 0; i < VOICES; i++)
        voice[i].late = 0;
    dirty[0] = dirty[1] = 0;
    tempo = played = down256 = 0;
    down = speedat = 0;
    lfo = 8;
    for (i = 0; i < 0x90; i++)
        want[0][i] = want[1][i] = have[0][i] = have[1][i] = NONE;
    for (i = 0; i < S->chans; i++) {
        Chan *c = &chans[i];
        ch = S->chan[i];
        c->ch = ch;
        c->patch = PATCHES;
        c->lastins = -1;
        c->note = -1;
        c->portanote = c->portaspeed = -1;
        c->arpstage = -1;
        c->arpticks = 1;
        c->volume = ch < FMS ? 0x7fff : 0xfff;
        if (ch < FMS) {
            int k;
            for (k = 0; k < 4; k++)
                c->tl[k] = c->patch->reg[1][k];
        }
        c->out = c->vol = c->volume >> 8;
        c->inschanged = 1;
    }
    for (i = 0; i < 16; i++)
        speeds[i] = S->speed[i];
    noisemode = 3;
    noisenew = 1;
    ticks = 1;
    nextorder = -1;
    order = row = nextpos = 0;
    loadorder(0);
}
void play_tick(void) {
    int i;
    if (FADE && played >= FADE + BARS * BAR) {
        if (played == FADE + BARS * BAR)
            play_stop(), played++;
        return;
    }
    fadeout();
    played++;
    for (i = 0; i < S->chans; i++)
        if (chans[i].late && !--chans[i].late) {
            play(&chans[i], chans[i].lateat, 1);
            look();
        }
    tempo += S->tempoN;
    while (tempo >= S->tempoD) {
        tempo -= S->tempoD;
        if (--ticks <= 0) {
            nextrow();
            break;
        }
    }
    if (tempo > 1023)
        tempo = 1023;
    for (i = 0; i < S->chans; i++) {
        goon(&chans[i]);
        look();
    }
    registers();
    drums();
}
