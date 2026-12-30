/* What each memory costs an SH-2, measured with its own timer. Runs on an emulator and on a real 32X.
   The answers are on the screen and at 0x06030000: name, clocks / 8 of the timer, units. check.py compares them. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned u32;
#define IO8(a) (*(volatile u8 *)(a))
#define IO16(a) (*(volatile u16 *)(a))
#define IO32(a) (*(volatile u32 *)(a))
#define RAW 0x20000000 /* past the cache */
#define COMM 0x20004020
#ifdef PORT /* at the end of the demo's own ROM, whose code is in the way: port/port.ld */
#define TABLE 0x06014000
#define TABLE2 0x06024000
#define ROWS 0x26020000 /* 56 KB, a word in every 512 bytes is written: not over this program, not over RESULT */
#else
#define TABLE 0x06012000 /* 8 KB each, for the two SH-2s, in different banks */
#define TABLE2 0x06022000
#define ROWS 0x26012000
#endif
#define RESULT ((volatile struct result *)0x26030000)
struct result {
    char name[24];
    u32 time, units;
};
typedef void kernel(u32 a, u32 n, u32 s);
u32 measure(kernel *k, u32 a, u32 n, u32 s);
kernel k_empty, k_nop, k_readl, k_readw, k_writel, k_writew, k_use, k_even, k_odd, k_branch, k_slot, k_muls, k_dmuls,
    k_mul4, k_call, k_divide, k_divide40, k_writew_slow, k_mix, k_tas, k_copy, k_dma, k_dma_nop, k_code_1k, k_code_8k,
    kr_code_1k, kr_code_8k;
const u32 table[2048] __attribute__((aligned(8192))) = {1};
static int count;
static u32 none;

static volatile struct {
    kernel *k;
    u32 a, n, s, runs, time, busy;
} job; /* for the second SH-2; read past the cache */
#define JOB (*(__typeof__(job) *)((u32) & job | RAW))
#define RAMCODE __attribute__((section(".ram")))
static RAMCODE void doze(int n) {
    while (n--)
        __asm__ volatile("nop");
}
RAMCODE void slave(void) {
    for (;;) {
        kernel *k = JOB.k;
        if (!k) {
            JOB.busy = 0;
            doze(1500);
            continue;
        }
        u32 t = measure(k, JOB.a, JOB.n, JOB.s);
        JOB.time = t;
        JOB.runs++;
    }
}
static RAMCODE void put(const char *name, u32 time, u32 units) {
    volatile struct result *r = &RESULT[count++];
    int i = 0;
    for (; name[i] && i < 23; i++)
        r->name[i] = name[i];
    for (; i < 24; i++)
        r->name[i] = 0;
    r->time = time;
    r->units = units;
}
static RAMCODE u32 timed(kernel *k, u32 a, u32 n, u32 s) {
    measure(k, a, n, s);
    return measure(k, a, n, s) - none;
}
static RAMCODE void one(const char *name, u32 units, kernel *k, u32 a, u32 n, u32 s) {
    u32 t = timed(k, a, n, s);
    put(name, t, units);
}

/* one SH-2, both; the 68000 in its RAM, on the cartridge */
static RAMCODE void four(const char *name, u32 units, kernel *k, u32 a, u32 b, u32 n, u32 s) {
    char full[24];
    int l = 0;
    while (name[l]) {
        full[l] = name[l];
        l++;
    }
    full[l] = ' ';
    full[l + 3] = 0;
    for (int m = 0; m < 4; m++) {
        full[l + 1] = m & 1 ? '2' : '1';
        full[l + 2] = m & 2 ? 'c' : 'r';
        IO16(COMM + 12) = m >> 1;
        doze(4000);
        if (m & 1) {
            JOB.a = b;
            JOB.n = n;
            JOB.s = s;
            JOB.runs = 0;
            JOB.busy = 1;
            JOB.k = k;
            while (JOB.runs < 2)
                doze(300);
        }
        u32 t = timed(k, a, n, s);
        u32 u = JOB.time - none;
        JOB.k = 0;
        while (m & 1 && JOB.busy)
            doze(1000); /* its last run while we ran too */
        put(full, t, units);
        if (m & 1) {
            full[l + 1] = 's';
            put(full, u, units);
        }
    }
    IO16(COMM + 12) = 0;
    doze(4000);
}
/* 4 KB with an empty cache: loop and all come in once */
static RAMCODE void copy(const char *name, u32 from, u32 to) {
    IO8(0xfffffe92) = 0x11;
    u32 t = measure(k_copy, from, 256, to) - none;
    put(name, t, 256);
}
static void dma(const char *name, u32 from, u32 to, u32 bytes, int burst, int busy) {
    u32 t = 0;
    for (int i = 0; i < 2; i++) {
        IO32(0xffffff80) = from;
        IO32(0xffffff84) = to;
        IO32(0xffffff88) = bytes / 4;
        IO32(0xffffffb0) = 1;
        t = measure(busy ? k_dma_nop : k_dma, 0xffffff80, busy ? 2048 : 1, 0x5e01 | burst << 4) - none;
        while (!(IO32(0xffffff8c) & 2))
            ;
        IO32(0xffffff8c);
        IO32(0xffffff8c) = 0;
    }
    put(name, t, busy ? 32768 : bytes / 16);
}

#ifdef PORT
#define PAGE 66
#else
#define PAGE 64
#endif
#ifdef PORT /* to be photographed: large letters, the numbers in their order without the names. show.py knows those */
extern const u8 smallfont[95][8];
static void say(int x, int y, const char *s) {
    for (; *s; s++, x += 8)
        for (int k = 0; k < 64; k++)
            if (smallfont[*s - 32][k >> 3] >> (7 - (k & 7)) & 1)
                IO16(0x24000200 + ((y + (k >> 3)) * 320 + x + (k & 7)) * 2) = 0x7fff;
}
static void digits(char *s, int n, u32 v) {
    s[n] = 0;
    while (n--)
        s[n] = '0' + v % 10, v /= 10;
}
static void page(int from) {
    char s[12];
    u32 sum = 0;
    for (int i = 0; i < 224; i++)
        IO16(0x24000000 + i * 2) = i < 12 || i >= 212 ? 0x100 + 200 * 320 : 0x100 + (i - 12) * 320;
    for (u32 a = 0; a < 201 * 640; a += 4)
        IO32(0x24000200 + a) = 0;
    say(8, 0, "32X SPEED TEST. PLEASE SEND A PHOTO");
    for (int i = 0; i < PAGE && from + i < count; i++) {
        volatile struct result *r = &RESULT[from + i];
        u32 v = r->time * 800 / r->units;
        sum += v * (i + 1);
        digits(s, 3, from + i);
        say(8 + i / 22 * 104, 16 + i % 22 * 8, s);
        digits(s, 6, v); /* hundredths of a clock */
        say(40 + i / 22 * 104, 16 + i % 22 * 8, s);
    }
    say(224, 192, "SUM");
    digits(s, 6, sum % 1000000);
    say(256, 192, s);
    int shown = IO16(0x2000410a) & 1;
    IO16(0x2000410a) = shown ^ 1;
    while ((IO16(0x2000410a) & 1) == shown)
        ;
}
#else
/* 3x5 letters, fifteen bits each, rows from the top */
static const u16 font[] = {
    ['0'] = 0x7b6f, ['1'] = 0x2c97, ['2'] = 0x73e7, ['3'] = 0x73cf, ['4'] = 0x5bc9, ['5'] = 0x79cf, ['6'] = 0x79ef,
    ['7'] = 0x7249, ['8'] = 0x7bef, ['9'] = 0x7bcf, ['a'] = 0x2bed, ['b'] = 0x6bae, ['c'] = 0x3923, ['d'] = 0x6b6e,
    ['e'] = 0x79a7, ['f'] = 0x79a4, ['g'] = 0x396b, ['h'] = 0x5bed, ['i'] = 0x7497, ['j'] = 0x126a, ['k'] = 0x5bad,
    ['l'] = 0x4927, ['m'] = 0x5fed, ['n'] = 0x6b6d, ['o'] = 0x2b6a, ['p'] = 0x6ba4, ['q'] = 0x2b73, ['r'] = 0x6bad,
    ['s'] = 0x388e, ['t'] = 0x7492, ['u'] = 0x5b6f, ['v'] = 0x5b6a, ['w'] = 0x5bfd, ['x'] = 0x5aad, ['y'] = 0x5a92,
    ['z'] = 0x72a7, ['.'] = 2,      ['-'] = 0x1c0,  ['/'] = 0x12a4, ['+'] = 0x5d0};
static void text(int x, int y, const char *s) {
    for (; *s; s++, x += 4)
        for (int k = 0; k < 15; k++)
            if (font[(int)*s] >> (14 - k) & 1)
                IO16(0x24000200 + ((y + k / 3) * 320 + x + k % 3) * 2) = 0x7fff;
}
static void page(int from) {
    for (int i = 0; i < 224; i++)
        IO16(0x24000000 + i * 2) = i < 200 ? 0x100 + i * 320 : 0x100 + 199 * 320;
    for (u32 a = 0; a < 200 * 640; a += 4)
        IO32(0x24000200 + a) = 0;
    for (int i = 0; i < PAGE && from + i < count; i++) {
        char s[40];
        int l = 0;
        volatile struct result *r = &RESULT[from + i];
        while (r->name[l]) {
            s[l] = r->name[l];
            l++;
        }
        while (l < 24)
            s[l++] = ' ';
        u32 v = r->time * 800 / r->units;
        for (int k = 9; k >= 0; k--) {
            if (k == 7)
                s[l + k] = '.';
            else {
                s[l + k] = v || k > 5 ? '0' + v % 10 : ' ';
                v /= 10;
            }
        }
        s[l + 10] = 0;
        text(4 + i / 32 * 158, 3 + i % 32 * 6, s);
    }
    int shown = IO16(0x2000410a) & 1;
    IO16(0x2000410a) = shown ^ 1;
    while ((IO16(0x2000410a) & 1) == shown)
        ;
}
#endif

int main(void) {
    IO16(0x20004100) = 0; /* picture off while measuring */
    IO8(0xfffffe16) = 0;
    IO8(0xfffffe10) = 1; /* the timer: clock / 8 */
    for (int i = 0; i < 2048; i++) {
        IO32(TABLE + RAW + i * 4) = i;
        IO32(TABLE2 + RAW + i * 4) = i;
    }
    JOB.k = 0;
    JOB.busy = 0;
    IO32(COMM + 4) = 0x474f5f5f;
    measure(k_empty, 0, 1, 0);
    none = measure(k_empty, 0, 1, 0);
    u32 rom = (u32)table, fb = 0x24000400;

    one("nop", 4096, k_nop, 0, 256, 0);
    one("branch bf", 2048, k_branch, 0, 2048, 0);
    one("branch bf/s", 2048, k_slot, 0, 2048, 0);
    one("jsr rts", 1024, k_call, 0, 1024, 0);
    one("load at 4n", 2048, k_even, TABLE, 256, 0);
    one("load at 4n+2", 2048, k_odd, TABLE, 256, 0);
    one("load then use", 2048, k_use, TABLE, 256, 0);
    one("muls.w sts", 2048, k_muls, 3, 256, 5);
    one("dmuls.l sts", 2048, k_dmuls, 3, 256, 5);
    one("dmuls.l 4 sts", 2048, k_mul4, 3, 256, 5);
    one("divide", 256, k_divide, 0xffffff00, 256, 0);
    one("divide 40 nops", 256, k_divide40, 0xffffff00, 256, 0);

    one("sdram long raw", 2048, k_readl, TABLE + RAW, 256, 4);
    one("sdram word raw", 2048, k_readw, TABLE + RAW, 256, 2);
    one("sdram long new row", 256, k_readl, 0x26000000, 32, 512);
    one("sdram write long", 2048, k_writel, TABLE + RAW, 256, 4);
    one("sdram write word", 2048, k_writew, TABLE + RAW, 256, 2);
    one("sdram write row", 112, k_writew, ROWS, 14, 512);
    one("sdram write slow", 1024, k_writew_slow, TABLE + RAW, 128, 2);
    one("sdram tas", 1024, k_tas, TABLE, 128, 0);
    one("cart word raw", 2048, k_readw, rom + RAW, 256, 2);
    one("cart long raw", 2048, k_readl, rom + RAW, 256, 4);
    one("fb read word", 2048, k_readw, fb, 256, 2);
    one("fb read long", 2048, k_readl, fb, 256, 4);
    one("fb write word", 2048, k_writew, fb, 256, 2);
    one("fb write long", 2048, k_writel, fb, 256, 4);
    one("fb write slow", 1024, k_writew_slow, fb, 128, 2);
    one("fb write 4", 4, k_writew, fb, 1, 2);
    one("fb write 4 read 1", 1024, k_mix, fb, 128, 0);
    one("system register", 2048, k_readw, 0x20004020, 256, 0);
    one("vdp register", 2048, k_readw, 0x2000410a, 256, 0);
    one("palette read", 256, k_readw, 0x20004200, 32, 0);
    one("dma register", 2048, k_readl, 0xffffffb0, 256, 0);
    one("timer register", 2048, k_readw, 0xfffffe12, 256, 0);

    copy("copy cart sdram", rom, TABLE2);
    copy("copy cart sdram raw", rom + RAW, TABLE2);
    dma("dma cart sdram", rom, TABLE2, 4096, 1, 0);
    dma("dma cart sdram steal", rom, TABLE2, 4096, 0, 0);
    copy("copy sdram sdram", TABLE, TABLE2);
    dma("dma sdram sdram", TABLE, TABLE2, 4096, 1, 0);
    copy("copy cart fb", rom, fb);
    dma("dma cart fb", rom, fb, 4096, 1, 0);
    copy("copy sdram fb", TABLE, fb);
    dma("dma sdram fb", TABLE, fb, 4096, 1, 0);
    dma("nops beside dma", rom, TABLE2, 4096, 1, 1);

    four("read sdram hit", 1024, k_readl, TABLE, TABLE2, 128, 0);
    four("read cart hit", 1024, k_readl, rom, rom + 0x1000, 128, 0);
    four("read sdram miss", 1024, k_readl, TABLE, TABLE2, 128, 16);
    four("read cart miss", 512, k_readl, rom, rom, 64, 16);
    four("read sdram raw", 1024, k_readl, TABLE + RAW, TABLE2 + RAW, 128, 4);
    four("read cart raw", 1024, k_readl, rom + RAW, rom + RAW, 128, 4);
    four("code sdram hit", 8192, k_code_1k, 0, 0, 16, 0);
    four("code cart hit", 8192, kr_code_1k, 0, 0, 16, 0);
    four("code sdram miss", 8192, k_code_8k, 0, 0, 2, 0);
    four("code cart miss", 8192, kr_code_8k, 0, 0, 2, 0);
    four("code sdram raw", 8192, (kernel *)((u32)k_code_8k | RAW), 0, 0, 2, 0);
    four("code cart raw", 8192, (kernel *)((u32)kr_code_8k | RAW), 0, 0, 2, 0);
    four("write sdram", 1024, k_writel, TABLE + RAW, TABLE2 + RAW, 128, 4);
    four("write fb", 1024, k_writew, fb, fb + 0x8000, 128, 2);

    IO32(0x2602fff0) = count;
    IO32(0x2602fff4) = 0x444f4e45; /* DONE */
    IO16(0x20004100) = 2;
    for (int p = 0;; p = p + PAGE < count ? p + PAGE : 0) {
        page(p);
#ifdef PORT
        for (int i = 0; i < 12000; i++)
#else
        for (int i = 0; i < 1200; i++)
#endif
            doze(4000);
    }
}
