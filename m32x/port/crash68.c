/* When the demo has stopped: a screen of text on the Mega Drive's own picture, which needs nothing from the 32X. Runs
   from the cartridge, wherever that is just now (at 0 without a 32X, at 0x880000 with one), so nothing here may know
   its own address: -mpcrel, no tables of pointers. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int s32;
#include "steps.h"
#define B(at) (*(volatile u8 *)(at))
#define W(at) (*(volatile u16 *)(at))
#define L(at) (*(volatile u32 *)(at))
#define COMM 0xa15120
#define CTRL W(0xc00004)
#define DATA W(0xc00000)
_Static_assert(S_WAIT_MAIN == 1 && S_WAIT_SECOND == 2 && S_COPY_PLAYER == 3 && BY_68000 == 2 && NO_START == 3,
               "boot68.s has these numbers too");
extern const u8 letters[95][8];
extern __attribute__((noreturn)) void again(void); /* boot68.s */
static const char sh_names[] = SH_STEPS(STEPNAME) "", m68_names[] = M68_STEPS(STEPNAME) "";
static const char scenes[] = SCENES "\0";
static const char build[] = BUILD;
/* no variables of the compiler's: they would lie in the cartridge */
#define col W(PLACE68 + 6)
#define color W(PLACE68 + 8)
static void vram(u32 at) {
    L(0xc00004) = 0x40000000 | (at & 0x3fff) << 16 | at >> 14;
}
static void put(char c) {
    if (col < 40) {
        DATA = color | (c < 32 || c > 126 ? 0 : c - 32);
        col++;
    }
}
static void at(int x, int y) {
    col = x;
    vram(0xc000 + (y * 64 + x) * 2);
}
static void say(const char *s) {
    while (*s)
        put(*s++);
}
static void pick(const char *s, u32 n) {
    while (n-- && *s) {
        while (*s)
            s++;
        s++;
    }
    if (*s)
        say(s);
    else
        say("?");
}
static void hex(u32 v, int digits) {
    while (digits--) {
        u16 d = v >> digits * 4 & 15;
        put(d < 10 ? '0' + d : 'A' + d - 10);
    }
}
static int ask(u32 *t, int cpu) { /* what an SH-2 has to tell */
    int i;
    u32 n;
    u16 q;
    for (i = 0; i < TELL * 2; i++) {
        q = ASK | cpu << 6 | i;
        W(COMM + 12) = q;
        for (n = 60000; n && W(COMM + 10) != q; n--)
            ;
        if (!n)
            return 0;
        ((u16 *)t)[i] = W(COMM + 14);
    }
    W(COMM + 12) = 0;
    return 1;
}
static void what(const u32 *t) {
    switch (t[T_VECTOR]) {
    case V_HANG:
        say("ASKED TO STOP");
        break;
    case 4:
        say("ILLEGAL INSTRUCTION");
        break;
    case 6:
        say("ILLEGAL SLOT INSTR.");
        break;
    case 9:
        say("ADDRESS ERROR");
        break;
    case 10:
        say("DMA ADDRESS ERROR");
        break;
    case 11:
        say("NMI");
        break;
    default:
        say("EXCEPTION ");
        hex(t[T_VECTOR], 2);
    }
}
static void one(const u32 *t, int x, int answers, const u32 *other) {
    int i;
    at(x, 8);
    say(x < 20 ? "MAIN SH-2" : "SECOND SH-2");
    at(x, 9);
    if (!answers) {
        say("NO ANSWER");
        if (other) {
            at(x, 10);
            pick(sh_names, other[T_STEP2]);
            at(x, 11);
            say("COUNT ");
            hex(other[T_COUNT2], 8);
        }
        return;
    }
    what(t);
    at(x, 10);
    pick(sh_names, t[T_STEP]);
    at(x, 11);
    say("COUNT ");
    hex(t[T_COUNT], 8);
    at(x, 12);
    if (t[T_SR] == ~0u)
        say("STACK LOST");
    else {
        say("PC ");
        hex(t[T_PC], 8);
    }
    at(x, 13);
    say("PR ");
    hex(t[T_PR], 8);
    at(x, 14);
    say("SP ");
    hex(t[T_SP], 8);
    say(" SR ");
    hex(t[T_SR], 3);
    for (i = 0; i < 4 && t[T_FROM + i]; i++) {
        if (!(i & 1)) {
            at(x, 15 + (i >> 1));
            say(i ? "     " : "FROM ");
        }
        hex(t[T_FROM + i], 5);
        put(' ');
    } /* the addresses all begin with 060 */
    for (i = 0; i < 15; i++) {
        if (!(i & 1))
            at(x, 17 + (i >> 1));
        hex(t[T_R0 + i], 8);
        put(' ');
    }
}
static void unlock(void) {
    if (B(0xa10001) & 15)
        L(0xa14000) = 0x53454741; /* later consoles keep the picture hardware shut until "SEGA" is written there */
}
/* the Mega Drive's own picture: empty, with the letters ready. back: its colour */
static void screen(u16 back) {
    static const u16 regs[] = {0x8004, 0x8144, 0x8230, 0x8338, 0x8407, 0x8578, 0x8700, 0x8a00,
                               0x8b00, 0x8c81, 0x8d3c, 0x8f02, 0x9001, 0x9100, 0x9200};
    u32 i, j, n;
    for (i = 0; i < sizeof regs / 2; i++)
        CTRL = regs[i];
    vram(0);
    for (n = 0; n < 32768; n++)
        DATA = 0;
    L(0xc00004) = 0x40000010;
    for (n = 0; n < 40; n++)
        DATA = 0;
    L(0xc00004) = 0xc0000000;
    for (n = 0; n < 64; n++)
        DATA = n == 0 ? back : n == 17 ? 0x0ee : 0xeee; /* line 0 white, line 1 yellow */
    vram(0);
    for (i = 0; i < 95; i++)
        for (j = 0; j < 8; j++) {
            u32 v = 0;
            for (n = 0; n < 8; n++)
                v = v << 4 | (letters[i][j] >> (7 - n) & 1);
            L(0xc00000) = v;
        }
}
static void silence(void) {
    u32 i, n;
    B(0xc00011) = 0x9f;
    B(0xc00011) = 0xbf;
    B(0xc00011) = 0xdf;
    B(0xc00011) = 0xff;
    W(0xa11100) = 0x100;
    W(0xa11200) = 0x100;
    for (n = 1000; n && B(0xa11100) & 1; n--)
        ;
    for (i = 0; i < 7; i++)
        if (i != 3) {
            for (n = 100; n && B(0xa04000) & 128; n--)
                ;
            B(0xa04000) = 0x28;
            for (n = 0; n < 10; n++)
                (void)B(0xa04000);
            B(0xa04001) = i;
        }
}
static __attribute__((noreturn)) void
restart(u32 how) { /* both SH-2s begin again with the 32X's boot program, which copies ours to SDRAM anew */
    u32 n;
    W(0xa15100) &= 0x7fff;
    W(0xa15180) = 0;
    L(PLACE68 + 10) = how;
    for (n = 0; n < 16; n += 4)
        L(COMM + n) = 0;
    W(0xa15100) = 1;
    for (n = 0; n < 1000; n++)
        asm volatile("nop");
    W(0xa15100) = 3;
    again();
}
/* While everything starts: what is done, and what is being waited for. If the demo dies before its first picture, the
   last line says where. done: UP_... in steps.h */
void bringup(u32 done) {
    static const char names[] = "MAIN SH-2\0SECOND SH-2\0MUSIC\0DEMO\0";
    if (done == UP_ALL) {
        L(PLACE68 + 10) = W(COMM + 6) == UP_TESTS ? TESTS : 0;
        CTRL = 0x8238; /* the text's place is an empty one now: nothing may lie over the 32X's picture */
        return;
    }
    if (done == UP_TIMING) {
        silence();
        restart(TIMING);
    }
    if (done == UP_68000) {
        unlock();
        screen(0);
        color = 0x2000;
        at(1, 1);
        say("32X DEMO STARTS");
        color = 0;
        at(1, 2);
        say("BUILD ");
        say(build);
        at(1, 4);
        say("GENESIS        OK ");
        hex(B(0xa10001), 2); /* its version, and PAL or NTSC */
        at(1, 5);
        say("32X            OK ");
        hex(W(0xa15100), 4);
    } else {
        at(16, 5 + done);
        say("OK ");
    }
    at(1, 6 + done);
    pick(names, done);
    at(16, 6 + done);
    say("...");
}
/* why, and for BY_68000 the stack as the exception left it with the vector's number before it, for NO_START the code of
 * Sega's start-up program or 0 */
__attribute__((noreturn)) void crash(u32 why, u32 number, const u16 *stack) {
    u32 t[2][TELL], count = L(PLACE68), step = W(PLACE68 + 4), i, n;
    int ok[2] = {0, 0}, mars = !(why == NO_START && number == 1);
    u16 comm[8];
    if (mars) {
        for (i = 0; i < 8; i++)
            comm[i] = W(COMM + i * 2);
        if (why != NO_START || !number) {
            if (comm[4] == DEAD)
                for (i = 0; i < 2; i++)
                    ok[i] = ask(t[i], i);
            for (i = 0; i < 2; i++)
                if (!ok[i]) {
                    W(0xa15102) = 1 << i;
                    ok[i] = ask(t[i], i);
                    W(0xa15102) = 0;
                } /* the interrupt CMD: stop, and tell */
        }
        W(0xa15100) &= 0x7fff;
        W(0xa15180) = 0; /* the picture hardware is ours, the 32X's picture off */
    }
    unlock();
    silence();
    screen(0x400); /* dark blue */
    color = 0x2000;
    at(1, 1);
    say("32X DEMO STOPPED. PLEASE SEND A PHOTO");
    color = 0;
    at(1, 2);
    say("BUILD ");
    say(build);
    color = 0x2000;
    at(1, 4);
    if (why == NO_START && number)
        switch (number) {
        case 1:
            say("NO 32X FOUND");
            break;
        case 2:
            say("CONSOLE AND 32X: PAL OR NTSC DIFFER");
            break;
        case 0x20:
            say("CARTRIDGE CHECKSUM IS WRONG");
            break;
        case 0x40:
        case 0x80:
            say("32X MEMORY TEST FAILED");
            break;
        default:
            say("START-UP ERROR ");
            hex(number, 4);
        }
    else if (why == NO_START)
        say("AN SH-2 DOES NOT START");
    else if (why == BY_SH2) {
        int k = !(ok[0] && t[0][T_VECTOR] != V_HANG);
        say(k ? "SECOND SH-2: " : "MAIN SH-2: ");
        if (ok[k])
            what(t[k]);
    } else if (why == NO_BEAT)
        say("NO NEW PICTURE FOR 5 SECONDS");
    else {
        say("68000: ");
        if (number == 2)
            say("BUS ERROR");
        else if (number == 3)
            say("ADDRESS ERROR");
        else if (number == 4)
            say("ILLEGAL INSTRUCTION");
        else {
            say("EXCEPTION ");
            hex(number, 2);
        }
    }
    color = 0;
    if (ok[0] || ok[1]) {
        const u32 *k = ok[0] ? t[0] : t[1];
        at(1, 5);
        say("SCENE ");
        pick(scenes, k[T_SCENE]);
        say(" TIME ");
        hex(k[T_TIME], 4);
    }
    if (mars && !(why == NO_START && number)) {
        one(t[0], 1, ok[0], ok[1] ? t[1] : 0);
        one(t[1], 21, ok[1], ok[0] ? t[0] : 0);
    }
    at(1, 25);
    say("68000 ");
    if (why == NO_START && number)
        step = 0;
    pick(m68_names, step);
    if (!(why == NO_START && number)) {
        put(' ');
        hex(count, 8);
    }
    if (why == BY_68000) {
        at(1, 26);
        if (number < 4) {
            say("PC ");
            hex((u32)stack[5] << 16 | stack[6], 8);
            say(" AT ");
            hex((u32)stack[1] << 16 | stack[2], 8);
            say(" SR ");
            hex(stack[4], 4);
        } else {
            say("PC ");
            hex((u32)stack[1] << 16 | stack[2], 8);
            say(" SR ");
            hex(stack[0], 4);
        }
    }
    if (mars) {
        at(1, 27);
        for (i = 0; i < 8; i++)
            hex(comm[i], 4), put(' ');
    }
    if (L(PLACE68 + 10) == TESTS) { /* only the self-test has stopped: the show may still work */
        color = 0x2000;
        at(1, 6);
        say("IN THE SELF-TEST. THE DEMO STARTS SOON");
        for (n = 0; n < 7060000; n++) /* 20 seconds, for the photo */
            asm volatile("nop");
        restart(SKIP);
    }
    for (;;)
        ;
}
