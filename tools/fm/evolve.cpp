// Evolves a YM2612 patch towards a target sound, on the emulator that comes with Furnace (ymfm).
//   evolve TARGET SECONDS SEED OUT.tfi OUT.wav [HZ HELD [START.tfi ...]]     START: patches to begin with; HZ, HELD: a
//   bass in FILE.f32 (of any length) at that pitch, held that many seconds; compared up to 3 kHz in finer steps evolve
//   FILE.f32 SECONDS SEED OUT.tfi OUT.wav psg [START.tfi ...]     a stack: with the FM patch two PSG squares, at the
//   note and an octave up, whose volumes evolve too evolve FILE.f32 SECONDS SEED OUT.tfi OUT.wav howl HZ HELD DIV
//   [START.tfi ...]     a stack like `psg`, for a high held note: FILE.f32 (any length) at HZ, FILE.f32.hi at twice
//   that; the FM plays HZ / DIV (its operators multiply that), the squares HZ and an octave up
//      TARGET: saw | wide | soft | FILE.f32 (mono floats at 53267 Hz, .6 s: a C-4 held for .25 s, then let go;
//      FILE.f32.hi: the same for C-5, if there is one)
// The sound is compared as spectra over time, in dB, at C-4 and (for the built-in targets) C-5; the loudness doesn't
// count. SHARP=4 in the environment: the loud overtones count far more than the many quiet bins (for a sound with one
// strong peak)
#include "ymfm_opn.h"
#include <algorithm>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <random>
#include <string>
#include <vector>
typedef std::vector<float> Sound;
static const int CLOCK = 7670453, RATE = CLOCK / 144, HOP = 2048;
static int LEN = RATE * 6 / 10, HELD = RATE / 4, FFT = 4096, BINS = 620;
static float FLOOR = 55; // bins: to about 8 kHz
static bool STACK;
static double DIV = 1;
struct Patch {
    int v[44];
}; // the last two: how far down the squares are, in the PSG's steps of 2 dB (15: silent)
//   // as in a .tfi file: algorithm, feedback, then four operators of mul dt tl rs ar dr sr rr sl ssg
static const int MOST[10] = {15, 6, 127, 3, 31, 31, 31, 15, 15, 0};
struct Chip : ymfm::ymfm_interface {
    ymfm::ym2612 y;
    Chip() : y(*this) {
        y.reset();
        reg(0x22, 0);
        reg(0x27, 0);
        reg(0x2b, 0);
    }
    void reg(int a, int d) {
        y.write_address(a);
        y.write_data(d);
    }
    void key(int c, bool on) {
        reg(0x28, c | (on ? 0xf0 : 0));
    }
    void patch(int c, const Patch &p) {
        static const int DT[8] = {7, 6, 5, 0, 1, 2, 3, 4}; // Furnace's numbers: 3 is none
        reg(0xb0 + c, p.v[1] << 3 | p.v[0]);
        reg(0xb4 + c, 0xc0);
        for (int o = 0; o < 4; o++) {
            const int *q = p.v + 2 + o * 10, a = c + o * 4;
            reg(0x30 + a, DT[q[1]] << 4 | q[0]);
            reg(0x40 + a, q[2]);
            reg(0x50 + a, q[3] << 6 | q[4]);
            reg(0x60 + a, q[5]);
            reg(0x70 + a, q[6]);
            reg(0x80 + a, q[8] << 4 | q[7]);
            reg(0x90 + a, 0);
        }
    }
    void pitch(int c, double f) {
        int b = 0;
        double n = f * (1 << 21) / RATE;
        while (n >= 1100 && b < 7)
            n /= 2, b++;
        int k = (int)(n + .5);
        reg(0xa4 + c, b << 3 | k >> 8);
        reg(0xa0 + c, k & 255);
    }
    float next() {
        ymfm::ym2612::output_data o;
        y.generate(&o, 1);
        return o.data[0] / 32768.f;
    }
};
static void
squares(Sound &s, const Patch &p,
        double f) { // a PSG square at full volume has a fundamental 4.4 dB below a full FM sine's, measured in Furnace
    static const float FULL = [] {
        Patch q = {};
        q.v[0] = 7;
        for (int o = 0; o < 4; o++) {
            int *k = q.v + 2 + o * 10;
            k[0] = 1;
            k[1] = 3;
            k[2] = o ? 127 : 0;
            k[4] = 31;
            k[7] = 8;
        }
        Chip c;
        c.patch(0, q);
        c.pitch(0, 261.63);
        c.key(0, true);
        float m = 0;
        for (int i = 0; i < 4000; i++)
            m = std::max(m, std::abs(c.next()));
        return m * .6026f * float(M_PI / 4);
    }();
    for (int k = 0; k < 2; k++)
        if (p.v[42 + k] < 15) {
            double period = std::round(3579545 / 32. / (f * (k + 1))), g = 3579545 / 32. / period;
            float a = FULL * pow(10, -p.v[42 + k] / 10.);
            for (int i = 0; i < HELD && i < (int)s.size(); i++) {
                float m = 0;
                for (int j = 0; j < 4; j++)
                    m += fmod((i + j / 4.) * g / RATE, 1) < .5 ? a : -a;
                s[i] += m / 4;
            }
        }
}
static Sound play(const Patch &p, double f, int len = LEN) {
    Chip c;
    c.patch(0, p);
    c.pitch(0, f / DIV);
    Sound s(len);
    c.key(0, true);
    for (int i = 0; i < len; i++) {
        if (i == HELD)
            c.key(0, false);
        s[i] = c.next();
    }
    if (STACK)
        squares(s, p, f);
    return s;
}
static Sound saw(double f, std::vector<double> cents, double dark,
                 int len = LEN) { // sum of sines, so nothing folds back
    Sound s(len);
    for (size_t k = 0; k < cents.size(); k++) {
        double g = f * pow(2, cents[k] / 1200);
        for (int h = 1; h * g < 12000; h++) {
            double a = 1. / h / (1 + pow(h * g / dark, 2)), w = 2 * M_PI * h * g / RATE, ph = k * 1.7 * h;
            for (int i = 0; i < len; i++)
                s[i] += a * sin(w * i + ph);
        }
    }
    for (int i = 0; i < len; i++) {
        double t = (double)i / RATE;
        s[i] *= std::min(1., t / .004) * (i < HELD ? exp(-t * 1.2) : exp(-.25 * 1.2 - (t - .25) / .12));
    }
    return s;
}
static void fft(std::vector<std::complex<float>> &a) {
    static std::vector<std::complex<float>> w;
    int n = a.size();
    if (w.empty())
        for (int i = 0; i < n / 2; i++)
            w.push_back(std::polar(1.f, float(-2 * M_PI * i / n)));
    for (int i = 1, j = 0; i < n; i++) {
        int b = n >> 1;
        for (; j & b; b >>= 1)
            j ^= b;
        j ^= b;
        if (i < j)
            std::swap(a[i], a[j]);
    }
    for (int l = 2; l <= n; l <<= 1)
        for (int i = 0; i < n; i += l)
            for (int k = 0; k < l / 2; k++) {
                auto u = a[i + k], v = a[i + k + l / 2] * w[k * (n / l)];
                a[i + k] = u + v;
                a[i + k + l / 2] = u - v;
            }
}
static std::vector<float> look(const Sound &s) { // dB above a floor 55 below the loudest; neighbours pooled so that a
                                                 // slight detune still counts as near
    std::vector<float> o;
    std::vector<std::complex<float>> a(FFT);
    float top = 0;
    for (size_t t = 0; t + FFT <= s.size(); t += HOP) {
        for (int i = 0; i < FFT; i++)
            a[i] = s[t + i] * (.5f - .5f * cosf(2 * M_PI * i / FFT));
        fft(a);
        std::vector<float> e(BINS);
        for (int i = 0; i < BINS; i++)
            e[i] = std::norm(a[i]);
        for (int i = 1; i + 1 < BINS; i++) {
            float v = e[i - 1] * .5f + e[i] + e[i + 1] * .5f;
            o.push_back(v);
            top = std::max(top, v);
        }
    }
    for (float &v : o)
        v = std::max(0.f, FLOOR + 10 * log10f(v / (top + 1e-12f) + 1e-9f));
    return o;
}
static const float SHARP = getenv("SHARP") ? atof(getenv("SHARP")) : 0; // how much more what is loud counts
static float away(const std::vector<float> &a, const std::vector<float> &b) {
    double s = 0, w = 0;
    int n = BINS - 2;
    for (size_t i = 0; i < a.size() && i < b.size(); i++) {
        double k = (1 + std::max(a[i], b[i]) / 20) / sqrt(1 + (i % n) * (4096. / FFT) / 60.);
        if (SHARP)
            k *= powf(std::max(a[i], b[i]) / FLOOR, SHARP) + 1e-3f;
        s += k * std::abs(a[i] - b[i]);
        w += k;
    }
    return s / w;
}
static void wav(const char *n, const Sound &s) {
    FILE *f = fopen(n, "wb");
    if (!f)
        return;
    float m = 1e-9;
    for (float v : s)
        m = std::max(m, std::abs(v));
    auto u = [&](unsigned v, int k) {
        while (k--)
            fputc(v & 255, f), v >>= 8;
    };
    fwrite("RIFF", 1, 4, f);
    u(36 + s.size() * 2, 4);
    fwrite("WAVEfmt ", 1, 8, f);
    u(16, 4);
    u(1, 2);
    u(1, 2);
    u(RATE, 4);
    u(RATE * 2, 4);
    u(2, 2);
    u(16, 2);
    fwrite("data", 1, 4, f);
    u(s.size() * 2, 4);
    for (float v : s)
        u((int)(v / m * 26000), 2);
    fclose(f);
}
static Sound riff(const Patch *p, const std::string &kind) { // C C# C C#, an octave up and down: a row each, four
                                                             // voices in turn; p = 0: the target itself
    static const int N[8] = {0, 1, 12, 13, 12, 1, 0, 1};
    const int row = RATE * 6 / 34, n = 32;
    Sound s(row * (n + 4));
    auto f = [](int k) { return 261.63 * pow(2, N[k & 7] / 12.); };
    if (!p) {
        for (int k = 0; k < n; k++) {
            Sound a = kind == "wide" ? saw(f(k), {-14, 0, 13}, 5000) : saw(f(k), {0}, kind == "soft" ? 1500 : 6000);
            for (size_t i = 0; i < a.size() && k * row + i < s.size(); i++)
                s[k * row + i] += a[i];
        }
        return s;
    }
    Chip c;
    static const int CH[4] = {0, 1, 2, 0};
    for (int k = 0; k < 3; k++)
        c.patch(CH[k], *p);
    for (size_t i = 0; i < s.size(); i++) {
        int k = i / row, at = i % row;
        if (k < n && !at) {
            c.key(k % 3, false);
            c.pitch(k % 3, f(k));
            c.next();
            c.key(k % 3, true);
        }
        if (k < n && at == row * 9 / 10)
            c.key(k % 3, false);
        s[i] = c.next();
    }
    return s;
}
static Sound
solo(const Patch &p) { // the notes of 138 to 146 s, read from the tape: 16 rows, three times; a row is .17647 s
    static const int N[16][3] = {{60, 67, 72}, {72}, {60},     {60}, {60},     {60}, {60, 72},     {60},
                                 {72},         {72}, {72, 84}, {72}, {60, 72}, {72}, {60, 67, 72}, {72}};
    static const int CH[6] = {0, 1, 2, 0, 1, 2};
    const int row = RATE * .17647;
    Sound s(row * 50);
    Chip lo, hi;
    for (int k = 0; k < 3; k++)
        lo.patch(CH[k], p), hi.patch(CH[k], p);
    int v = 0, used[3][2] = {}, m = 0;
    auto chip = [&](int k) -> Chip & { return k < 3 ? lo : hi; };
    for (size_t i = 0; i < s.size(); i++) {
        int k = i / row, at = i % row;
        if (!at) {
            for (int j = 0; j < m; j++)
                chip(used[j][0]).key(used[j][0] % 3, false);
            m = 0;
            lo.next();
            hi.next();
            if (k < 48)
                for (int j = 0; j < 3 && N[k & 15][j]; j++) {
                    chip(v).pitch(v % 3, 440 * pow(2, (N[k & 15][j] - 69 + .09) / 12));
                    chip(v).key(v % 3, true);
                    used[m++][0] = v;
                    v = (v + 1) % 6;
                }
        }
        s[i] = lo.next() + hi.next();
    }
    return s;
}
int main(int n, char **a) {
    if (n < 6) {
        fprintf(stderr, "evolve TARGET SECONDS SEED OUT.tfi OUT.wav\n");
        return 1;
    }
    std::string kind = a[1];
    std::mt19937 r(atoi(a[3]));
    auto R = [&](int k) { return int(r() % k); };
    double F[2] = {261.63, 523.25};
    const bool howl = n > 9 && !strcmp(a[6], "howl");
    STACK = howl || (n > 6 && !strcmp(a[6], "psg"));
    if (howl)
        F[0] = atof(a[7]), F[1] = 2 * F[0], HELD = int(atof(a[8]) * RATE), DIV = atof(a[9]);
    const int starts = howl ? 10 : STACK ? 7 : 8;
    const bool bass = n > 7 && !STACK;
    if (bass)
        F[0] = atof(a[6]), HELD = int(atof(a[7]) * RATE), FFT = 8192, BINS = 460, FLOOR = 45;
    if (bass || howl)
        if (FILE *f = fopen(a[1], "rb")) {
            fseek(f, 0, SEEK_END);
            LEN = ftell(f) / 4;
            fclose(f);
        }
    std::vector<std::vector<float>> want;
    int two = 2;
    if (kind == "saw" || kind == "wide" || kind == "soft")
        for (double f : F)
            want.push_back(
                look(kind == "wide" ? saw(f, {-14, 0, 13}, 5000) : saw(f, {0}, kind == "soft" ? 1500 : 6000)));
    else {
        FILE *f = fopen(a[1], "rb");
        if (!f) {
            perror(a[1]);
            return 1;
        }
        Sound s(LEN);
        if (fread(s.data(), 4, LEN, f) < (size_t)FFT)
            return 1;
        fclose(f);
        want.push_back(look(s));
        two = 1;
        f = fopen((kind + ".hi").c_str(), "rb");
        if (f) {
            if (fread(s.data(), 4, LEN, f) < (size_t)FFT)
                return 1;
            fclose(f);
            want.push_back(look(s));
            two = 2;
        }
    }
    struct One {
        float e;
        Patch p;
    };
    auto rate = [&](const Patch &p) {
        float e = 0;
        for (int k = 0; k < two; k++)
            e += away(look(play(p, F[k])), want[k]);
        return e / two;
    };
    auto fresh = [&] {
        Patch p;
        p.v[42] = STACK ? R(16) : 15;
        p.v[43] = STACK ? R(16) : 15;
        p.v[0] = R(8);
        p.v[1] = R(8);
        for (int o = 0; o < 4; o++) {
            int *q = p.v + 2 + o * 10;
            for (int k = 0; k < 10; k++)
                q[k] = R(MOST[k] + 1);
            q[0] = R(3) ? 1 + R(4) : q[0];
            q[2] = R(60);
            q[4] = 24 + R(8);
            q[5] = R(12);
            q[6] = R(8);
            q[7] = 4 + R(8);
            q[8] = R(5);
        }
        return p;
    };
    std::vector<One> P;
    for (int i = 0; i < 80; i++) {
        Patch p = fresh();
        P.push_back({rate(p), p});
    }
    for (int k = starts; k < n; k++) {
        FILE *f = fopen(a[k], "rb");
        if (!f) {
            perror(a[k]);
            return 1;
        }
        Patch p;
        for (int i = 0; i < 42; i++)
            p.v[i] = fgetc(f);
        p.v[42] = p.v[43] = 7;
        fclose(f);
        P[k - starts] = {rate(p), p};
    }
    long tries = 80;
    time_t end = time(0) + atoi(a[2]);
    auto less = [](const One &x, const One &y) { return x.e < y.e; };
    std::sort(P.begin(), P.end(), less);
    while (time(0) < end) {
        auto pick = [&] { return P[std::min(R((int)P.size()), std::min(R((int)P.size()), R((int)P.size())))].p; };
        Patch p = pick();
        if (!R(3)) {
            Patch q = pick();
            for (int o = 0; o < 4; o++)
                if (R(2))
                    memcpy(p.v + 2 + o * 10, q.v + 2 + o * 10, 40);
            if (R(2))
                p.v[0] = q.v[0], p.v[1] = q.v[1];
        }
        for (int k = 1 + R(3); k--;) {
            int i = R(STACK ? 48 : 42), m = i >= 44 ? 15 : i >= 42 ? 15 : i < 2 ? 7 : MOST[(i - 2) % 10];
            if (i >= 44)
                i = 42 + (i & 1);
            if (!m)
                continue;
            int w = std::max(1, m / 8);
            p.v[i] = R(4) ? std::clamp(p.v[i] + R(2 * w + 1) - w, 0, m) : R(m + 1);
        }
        if (!R(40))
            p = fresh();
        float e = rate(p);
        tries++;
        int worst = P.size() - 1;
        bool same = false;
        for (auto &o : P)
            same |= !memcmp(o.p.v, p.v, sizeof p.v);
        if (!same && e < P[worst].e) {
            P[worst] = {e, p};
            std::sort(P.begin(), P.end(), less);
        }
    }
    const Patch &b = P[0].p;
    FILE *f = fopen(a[4], "wb");
    if (!f) {
        perror(a[4]);
        return 1;
    }
    for (int i = 0; i < 42; i++)
        fputc(b.v[i], f);
    fclose(f);
    if (STACK)
        printf("squares: %d dB down at the note, %d dB an octave up\n", b.v[42] * 2, b.v[43] * 2);
    if (bass || STACK)
        wav(a[5], play(b, F[1 - bass]));
    else
        wav(a[5], riff(&b, kind));
    if (!bass && !STACK)
        wav((std::string(a[5]) + ".solo.wav").c_str(), solo(b));
    if (kind == "saw" || kind == "wide" || kind == "soft")
        wav((std::string(a[5]) + ".target.wav").c_str(), riff(0, kind));
    Patch sine = {};
    sine.v[0] = 7;
    for (int o = 0; o < 4; o++) {
        int *q = sine.v + 2 + o * 10;
        q[0] = 1;
        q[1] = 3;
        q[2] = o ? 127 : 0;
        q[4] = 31;
        q[7] = 8;
    }
    printf("%s: %.2f dB away after %ld tries (a plain sine: %.2f); algorithm %d feedback %d\n", a[1], P[0].e, tries,
           rate(sine), b.v[0], b.v[1]);
    for (int o = 0; o < 4; o++) {
        printf("  op %d:", o + 1);
        for (int k = 0; k < 10; k++)
            printf(" %d", b.v[2 + o * 10 + k]);
        puts("");
    }
}
