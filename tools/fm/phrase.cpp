// Evolves the intro lead against the tape's own sound: the first 2.9 s of the riff with its echo, on one or two FM
// channels and up to two PSG squares. phrase_target.py writes phrase.f32 and events.txt into DIR (build/fm/phrase). The
// score: every band of hearing counts the same up to 12.5 kHz (evolve.cpp counts treble up to 3.3 times less and stops
// at 8 kHz), half in dB over the tape's noise, half in loudness, so that a loud wrong tone costs as well. LOUD in the
// environment: the level the lead must reach. Without it the search finds patches so quiet that the chip's 9-bit output
// makes their grit, which is gone once they are turned up. phrase score FILE.f32...  |  phrase search SECONDS SEED
// CHANNELS(1|2) SQUARES(0..2) OUT [START ...]  |  phrase play IN OUT.wav
#pragma push_macro("main")
#undef main
#define main evolve_main
#include "evolve.cpp"
#pragma pop_macro("main")
static const std::string W = std::string(getenv("DIR") ? getenv("DIR") : "build/fm/phrase") + "/";
static const int L = int(2.9 * RATE), TICKS = 16 * 6;
static const double TICK = RATE * .17647058823 / 6;
static const float ECHO = .70f;
static const int LATE = int(2 * .17647058823 * RATE);
struct Fast : ymfm::ym2612 {
    using ymfm::ym2612::ym2612;
    float one() {
        m_fm.clock(1);
        output_data t;
        t.clear();
        m_fm.output(t, 5, 256, 1);
        return (t.data[0] < 0 ? t.data[0] - 3 : t.data[0] + 4) * 128.f * 64 / 65 / 6 / 32768;
    }
}; // one channel only
struct Voice : ymfm::ymfm_interface {
    Fast y;
    Voice() : y(*this) {
        y.reset();
        reg(0x22, 0);
        reg(0x27, 0);
        reg(0x2b, 0);
    }
    void reg(int a, int d) {
        y.write_address(a);
        y.write_data(d);
    }
    void key(bool on) {
        reg(0x28, on ? 0xf0 : 0);
    }
    void patch(const Patch &p) {
        static const int DT[8] = {7, 6, 5, 0, 1, 2, 3, 4};
        reg(0xb0, p.v[1] << 3 | p.v[0]);
        reg(0xb4, 0xc0);
        for (int o = 0; o < 4; o++) {
            const int *q = p.v + 2 + o * 10, a = o * 4;
            reg(0x30 + a, DT[q[1]] << 4 | q[0]);
            reg(0x40 + a, q[2]);
            reg(0x50 + a, q[3] << 6 | q[4]);
            reg(0x60 + a, q[5]);
            reg(0x70 + a, q[6]);
            reg(0x80 + a, q[8] << 4 | q[7]);
            reg(0x90 + a, 0);
        }
    }
    void loud(const Patch &p, int vol) {
        static const char *C[8] = {"3", "3", "3", "3", "23", "123", "123", "0123"};
        for (const char *c = C[p.v[0]]; *c; c++) {
            int o = *c - '0';
            reg(0x40 + o * 4, std::min(127, p.v[4 + o * 10] + 127 - vol));
        }
    }
    void pitch(double f) {
        int b = 0;
        double n = f * (1 << 21) / RATE;
        while (n >= 1100 && b < 7)
            n /= 2, b++;
        int k = int(n + .5);
        reg(0xa4, b << 3 | k >> 8);
        reg(0xa0, k & 255);
    }
};
struct Event {
    int at, voice, note, vol, slide;
};
static std::vector<Event> EV;
struct Sq {
    int oct, vol;
}; // oct: 0 an octave down, 1 at the note, 2 up; vol: 2 dB steps, 15 silent
struct Ins {
    Patch p[2];
    int fine[2];
    Sq q[2];
    float e;
};
static float FULL;
static void part(Sound &out, const Ins &g, int voice, bool two,
                 int squares) { // the low voice has one FM channel, the lead both
    for (int c = 0; c < (two && voice ? 2 : 1); c++) {
        Voice y;
        y.patch(g.p[c]);
        double n = 0;
        int slide = 0;
        size_t e = 0;
        float dc = 0;
        for (int t = 0, i = 0; t < TICKS + 1; t++) {
            bool fresh = false;
            for (; e < EV.size() && EV[e].at <= t; e++) {
                const Event &v = EV[e];
                if (v.voice != voice)
                    continue;
                if (v.note == 0)
                    y.key(false);
                else {
                    if (v.note > 0) {
                        y.key(false);
                        y.y.one();
                        n = v.note;
                        y.loud(g.p[c], v.vol);
                        fresh = true;
                    }
                    slide = v.slide;
                }
            }
            if (n) {
                if (!fresh && slide)
                    n += slide / 128.;
                y.pitch(261.6256 * pow(2, (n - 108 + g.fine[c] / 128.) / 12));
                if (fresh)
                    y.key(true);
            }
            for (int end = std::min(L, int((t + 1) * TICK)); i < end; i++) {
                float s = y.y.one();
                dc += (s - dc) * .0005f;
                out[i] += s - dc;
            }
        }
    }
    if (squares)
        for (int k = 0; k < squares; k++)
            if (g.q[k].vol < 15) {
                double n = 0, ph = 0;
                int slide = 0;
                size_t e = 0;
                float a = 0;
                for (int t = 0, i = 0; t < TICKS + 1; t++) {
                    bool fresh = false;
                    for (; e < EV.size() && EV[e].at <= t; e++) {
                        const Event &v = EV[e];
                        if (v.voice != voice)
                            continue;
                        if (v.note == 0)
                            a = 0;
                        else {
                            if (v.note > 0) {
                                n = v.note;
                                fresh = true;
                                int d = g.q[k].vol + int((127 - v.vol) * .75 / 2 + .5);
                                a = d < 15 ? FULL * powf(10, -d / 10.f) : 0;
                            }
                            slide = v.slide;
                        }
                    }
                    if (n && !fresh && slide)
                        n += slide / 128.;
                    double f = n ? 261.6256 * pow(2, (n - 108) / 12 + g.q[k].oct - 1) : 200,
                           per = std::min(1023., std::round(3579545 / 32. / f)), st = 3579545 / 32. / per / RATE;
                    for (int end = std::min(L, int((t + 1) * TICK)); i < end; i++) {
                        if (a)
                            for (int j = 0; j < 4; j++) {
                                ph += st / 4;
                                if (ph >= 1)
                                    ph -= 1;
                                out[i] += (ph < .5 ? a : -a) / 4;
                            }
                    }
                }
            }
}
static Sound phrase(const Ins &g, bool two, int squares) {
    Sound s(L);
    part(s, g, 0, two, squares);
    part(s, g, 1, two, squares);
    for (int i = L - 1; i >= LATE; i--)
        s[i] += ECHO * s[i - LATE];
    return s;
}
// The ear: what the inner ear passes on (loudness goes with about the 4th root of the energy), every band of hearing
// (ERB) counting the same. Fine: 77 ms, to tell overtones apart, 90 to 4000 Hz. Quick: 19 ms, half a band wide, 300 to
// 12500 Hz
struct View {
    int N, hop;
    std::vector<std::vector<std::pair<int, float>>> band;
    std::vector<float> hz, w, ear;
    std::vector<float> win;
    std::vector<std::complex<float>> tw;
};
static double erb(double f) {
    return 21.4 * log10(1 + .00437 * f);
}
static double inv(double e) {
    return (pow(10, e / 21.4) - 1) / .00437;
}
static View view(int N, int hop, double lo, double hi, double step) {
    View v;
    v.N = N;
    v.hop = hop;
    const double b = double(RATE) / N;
    std::vector<double> c;
    for (double f = lo; f < hi;) {
        c.push_back(f);
        f = std::max(f + b, inv(erb(f) + step));
    }
    for (size_t k = 1; k + 1 < c.size(); k++) {
        std::vector<std::pair<int, float>> q;
        for (int i = int(c[k - 1] / b); i <= c[k + 1] / b + 1; i++) {
            double f = i * b, a = f < c[k] ? (f - c[k - 1]) / (c[k] - c[k - 1]) : (c[k + 1] - f) / (c[k + 1] - c[k]);
            if (a > 0)
                q.push_back({i, float(a)});
        }
        v.band.push_back(q);
        v.hz.push_back(c[k]);
        v.w.push_back(erb((c[k] + c[k + 1]) / 2) - erb((c[k] + c[k - 1]) / 2));
        double k1 = c[k] / 1000, q0 = 3.64 * pow(k1, -.8) - 6.5 * exp(-.6 * pow(k1 - 3.3, 2)) + 1e-3 * pow(k1, 4);
        v.ear.push_back(pow(10, (-q0 + 3.4) / 10));
    }
    for (int i = 0; i < N; i++)
        v.win.push_back((.5 - .5 * cos(2 * M_PI * i / N)) / sqrt(N * .375));
    for (int i = 0; i < N / 2; i++)
        v.tw.push_back(std::polar(1.f, float(-2 * M_PI * i / N)));
    return v;
}
static void fft2(std::vector<std::complex<float>> &a, const std::vector<std::complex<float>> &w) {
    int n = a.size();
    for (int i = 1, j = 0; i < n; i++) {
        int b = n >> 1;
        for (; j & b; b >>= 1)
            j ^= b;
        j ^= b;
        if (i < j)
            std::swap(a[i], a[j]);
    }
    for (int l = 2; l <= n; l <<= 1) {
        const int st = n / l;
        for (int i = 0; i < n; i += l)
            for (int k = 0; k < l / 2; k++) {
                auto u = a[i + k], x = a[i + k + l / 2], z = w[k * st];
                std::complex<float> v(x.real() * z.real() - x.imag() * z.imag(),
                                      x.real() * z.imag() + x.imag() * z.real());
                a[i + k] = u + v;
                a[i + k + l / 2] = u - v;
            }
    }
}
static std::vector<float> energy(const Sound &s, const View &v) {
    std::vector<float> o;
    std::vector<std::complex<float>> a(v.N);
    std::vector<float> two;
    const int B = v.band.size();
    for (int t = 0; t + v.hop + v.N <= (int)s.size(); t += 2 * v.hop) {
        for (int i = 0; i < v.N; i++)
            a[i] = {s[t + i] * v.win[i], s[t + v.hop + i] * v.win[i]};
        fft2(a, v.tw);
        two.assign(B, 0);
        for (int k = 0; k < B; k++) {
            float x = 0, y = 0;
            for (auto &q : v.band[k]) {
                auto p = a[q.first], m = std::conj(a[v.N - q.first]);
                x += q.second * std::norm(p + m) * .25f;
                y += q.second * std::norm(p - m) * .25f;
            }
            o.push_back(x * v.ear[k]);
            two[k] = y * v.ear[k];
        }
        o.insert(o.end(), two.begin(), two.end());
    }
    return o;
}
static View V[2];
static std::vector<float> TAPE[2], NTAPE[2];
static double WSUM[2];
static float K;
static double power(const std::vector<float> &e) {
    double s = 0;
    for (float x : e)
        s += x;
    return s;
}
static float felt(float e) {
    return 3.0103f * log2f(e / K + 1);
}
static float loudly(float e) {
    return sqrtf(sqrtf(e / (K * 10) + 1)) - 1;
} // what dominates: a wrong loud tone
static std::vector<float> LTAPE[2];
static double LSUM[2];
static void ready() {
    V[0] = view(4096, 1024, 90, 4000, .25);
    V[1] = view(1024, 512, 300, 12300, .5);
}
static double level(const Sound &s) {
    return 10 * log10(power(energy(s, V[0])) + 1e-20);
}
static double LOUD =
    getenv("LOUD") ? atof(getenv("LOUD")) : -1e9; // dB the lead must reach, or it pays 1% for each dB it is short
static double
apart(const Sound &s,
      double *by = 0) { // 0: the same; 1: as far off as silence. by: per 6 regions, signed loudness excess of ours
    double all = 0;
    for (int k = 0; k < 2; k++) {
        auto e = energy(s, V[k]);
        static std::vector<float> n;
        n.resize(e.size());
        double best = 1e9;
        const double g0 = power(TAPE[1]) / (1e-20 + (k ? power(e) : power(energy(s, V[1]))));
        const int B = V[k].band.size();
        double g = g0;
        double d = 0, d2 = 0;
        if (k == 0) {
        }
        for (size_t i = 0; i < e.size(); i++)
            d += V[k].w[i % B] * std::abs(felt(e[i] * g) - NTAPE[k][i]),
                d2 += V[k].w[i % B] * std::abs(loudly(e[i] * g) - LTAPE[k][i]);
        all += d2 / LSUM[k] / 2;
        best = d;
        all += best / WSUM[k] / 3;
        if (k == 1) {
            const int T = e.size() / B / 2;
            double z = 0;
            for (int b = 0; b < B;
                 b++) { /* the same, smoothed over 77 ms: shimmer that falls at other moments does not count */
                static std::vector<float> q;
                q.assign(2 * T, 0);
                for (int t = 0; t < T; t++)
                    for (int h = 0; h < 2; h++) {
                        size_t i = (2 * t + h) * B + b;
                        q[2 * t + h] = felt(e[i] * g) - NTAPE[1][i];
                    }
                for (int t = 0; t + 8 <= 2 * T; t += 4) {
                    float m = 0;
                    for (int j = 0; j < 8; j++)
                        m += q[t + j];
                    z += V[1].w[b] * std::abs(m) / 8 * 4;
                }
            }
            all += z / WSUM[1] / 3;
        }
        if (by && k == 1) {
            static const double ED[7] = {300, 700, 1500, 3000, 5000, 8000, 12500};
            for (int r = 0; r < 6; r++) {
                double a = 0, b = 0;
                for (size_t i = 0; i < e.size(); i++)
                    if (V[1].hz[i % B] >= ED[r] && V[1].hz[i % B] < ED[r + 1])
                        a += felt(e[i] * g), b += NTAPE[1][i];
                by[r] = 100 * (a / b - 1);
            }
        }
    }
    return all / 2;
}
static Sound file(const std::string &n) {
    Sound s(L);
    FILE *f = fopen(n.c_str(), "rb");
    if (!f) {
        perror(n.c_str());
        exit(1);
    }
    (void)!fread(s.data(), 4, L, f);
    fclose(f);
    return s;
}
static void save(const Ins &g, const std::string &n) {
    FILE *f = fopen(n.c_str(), "w");
    for (auto &p : g.p) {
        for (int i = 0; i < 42; i++)
            fprintf(f, "%d ", p.v[i]);
        fputs("\n", f);
    }
    fprintf(f, "%d %d  %d %d %d %d\n", g.fine[0], g.fine[1], g.q[0].oct, g.q[0].vol, g.q[1].oct, g.q[1].vol);
    fclose(f);
}
static Ins open_(const std::string &n) {
    Ins g = {};
    FILE *f = fopen(n.c_str(), "r");
    if (!f) {
        perror(n.c_str());
        exit(1);
    }
    for (auto &p : g.p)
        for (int i = 0; i < 42; i++)
            (void)!fscanf(f, "%d", p.v + i);
    (void)!fscanf(f, "%d %d %d %d %d %d", g.fine, g.fine + 1, &g.q[0].oct, &g.q[0].vol, &g.q[1].oct, &g.q[1].vol);
    fclose(f);
    return g;
}
int main(int n, char **a) {
    std::string m = a[1];
    {
        FILE *f = fopen((W + "events.txt").c_str(), "r");
        Event e;
        while (fscanf(f, "%d %d %d %d %d", &e.at, &e.voice, &e.note, &e.vol, &e.slide) == 5)
            EV.push_back(e);
        fclose(f);
        std::stable_sort(EV.begin(), EV.end(), [](auto &x, auto &y) { return x.at < y.at; });
    }
    {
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
        Voice c;
        c.patch(q);
        c.pitch(261.63);
        c.key(true);
        float t = 0;
        for (int i = 0; i < 4000; i++)
            t = std::max(t, std::abs(c.y.one()));
        FULL = t * .6026f * float(M_PI / 4);
    }
    ready();
    Sound tape = file(W + "phrase.f32");
    for (int k = 0; k < 2; k++)
        TAPE[k] = energy(tape, V[k]);
    float top = 0;
    for (float x : TAPE[1])
        top = std::max(top, x);
    K = top * 1e-5f; // 50 dB under the loudest: about where the tape's own noise is
    for (int k = 0; k < 2; k++) {
        for (size_t i = 0; i < TAPE[k].size(); i++) {
            NTAPE[k].push_back(felt(TAPE[k][i]));
            LTAPE[k].push_back(loudly(TAPE[k][i]));
            LSUM[k] += LTAPE[k][i] * V[k].w[i % V[k].band.size()];
            WSUM[k] += NTAPE[k][i] * V[k].w[i % V[k].band.size()];
        }
    }
    auto tell = [&](const std::string &name, const Sound &s) {
        double b[6], e = apart(s, b);
        printf("%-34s %5.1f%% off | loudness by region 300 700 1.5k 3k 5k 8k..12.5k Hz:", name.c_str(), 100 * e);
        for (double x : b)
            printf(" %+4.0f%%", x);
        printf(" | level %.1f\n", level(s));
    };
    if (m == "score") {
        for (int k = 2; k < n; k++) {
            Sound s = file(a[k]);
            tell(a[k] + (strrchr(a[k], '/') ? strrchr(a[k], '/') - a[k] + 1 : 0), s);
        }
        auto A = look(tape);
        double w[2] = {}, u[2] = {};
        const int nb = BINS - 2;
        for (size_t i = 0; i < A.size(); i++) {
            double f = (i % nb + 1) * double(RATE) / FFT, k = (1 + A[i] / 20) / sqrt(1 + (i % nb) / 60.);
            w[f > 5000] += k;
        }
        for (int k = 0; k < 2; k++)
            for (size_t i = 0; i < NTAPE[1].size(); i++)
                if (!k)
                    u[V[1].hz[i % V[1].band.size()] > 5000] += V[1].w[i % V[1].band.size()] * NTAPE[1][i];
        printf("say of what lies above 5 kHz: old score %.0f%% (nothing above 8 kHz), new score's quick view %.0f%%\n",
               100 * w[1] / (w[0] + w[1]), 100 * u[1] / (u[0] + u[1]));
        for (int k = 2; k < n; k++)
            printf("  old score, %s: %.2f dB\n", strrchr(a[k], '/') + 1, away(look(file(a[k])), A));
        return 0;
    }
    if (m == "play") {
        Ins g = open_(a[2]);
        Sound s = phrase(g, atoi(a[4]) == 2, atoi(a[5]));
        tell(a[2], s);
        wav(a[3], s);
        return 0;
    }
    const time_t end = time(0) + atoi(a[2]);
    std::mt19937 r(atoi(a[3]));
    const bool two = atoi(a[4]) == 2;
    const int squares = atoi(a[5]);
    auto R = [&](int k) { return int(r() % k); };
    long tries = 0;
    auto rate = [&](Ins &g) {
        tries++;
        Sound s = phrase(g, two, squares);
        g.e = apart(s) + .01 * std::max(0., LOUD - level(s));
    };
    auto fp = [&] {
        Patch p;
        p.v[42] = p.v[43] = 15;
        p.v[0] = R(8);
        p.v[1] = R(8);
        for (int o = 0; o < 4; o++) {
            int *q = p.v + 2 + o * 10;
            for (int k = 0; k < 10; k++)
                q[k] = R(MOST[k] + 1);
            q[0] = R(3) ? R(4) : q[0];
            q[2] = R(60);
            q[3] = 0;
            q[4] = 22 + R(10);
            q[5] = R(10);
            q[6] = R(6);
            q[7] = 5 + R(8);
            q[8] = R(5);
        }
        return p;
    };
    auto fresh = [&] {
        Ins g;
        g.p[0] = fp();
        g.p[1] = fp();
        g.fine[0] = R(9) - 4;
        g.fine[1] = R(9) - 4;
        for (auto &q : g.q)
            q = {R(3), 3 + R(12)};
        return g;
    };
    std::vector<Ins> P;
    for (int k = 7; k < n; k++) {
        Ins g = open_(a[k]);
        rate(g);
        P.push_back(g);
    }
    while (P.size() < 50) {
        Ins g = fresh();
        rate(g);
        P.push_back(g);
    }
    auto less = [](const Ins &x, const Ins &y) { return x.e < y.e; };
    std::sort(P.begin(), P.end(), less);
    while (time(0) < end) {
        auto pick = [&] {
            int z = P.size();
            return P[std::min(R(z), std::min(R(z), R(z)))];
        };
        Ins g = pick();
        if (!R(3)) {
            Ins h = pick();
            if (two && R(2)) {
                int c = R(2);
                g.p[c] = h.p[R(2)];
                g.fine[c] = h.fine[c];
            } else
                for (int c = 0; c < 2; c++)
                    for (int o = 0; o < 4; o++)
                        if (R(2))
                            memcpy(g.p[c].v + 2 + o * 10, h.p[c].v + 2 + o * 10, 40);
            if (R(2))
                std::copy(h.q, h.q + 2, g.q);
        }
        for (int k = 1 + R(3); k--;) {
            int z = R(42 + (squares ? 5 : 0) + 3);
            if (z < 42) {
                Patch &p = g.p[two ? R(2) : 0];
                int top = z < 2 ? 7 : MOST[(z - 2) % 10];
                if (!top)
                    continue;
                int w = std::max(1, top / 8);
                p.v[z] = R(4) ? std::clamp(p.v[z] + R(2 * w + 1) - w, 0, top) : R(top + 1);
            } else if (z < 45) {
                int c = two ? R(2) : 0;
                g.fine[c] = std::clamp(g.fine[c] + R(7) - 3, -40, 40);
            } else {
                Sq &q = g.q[R(std::max(1, squares))];
                if (R(3))
                    q.vol = std::clamp(q.vol + R(5) - 2, 0, 15);
                else
                    q.oct = R(3);
            }
        }
        if (!R(60))
            g = fresh();
        rate(g);
        if (g.e < P.back().e && g.e != P[0].e) {
            bool same = false;
            for (auto &o : P)
                same |= o.e == g.e;
            if (!same) {
                P.back() = g;
                std::sort(P.begin(), P.end(), less);
            }
        }
    }
    save(P[0], a[6]);
    Sound s = phrase(P[0], two, squares);
    tell(a[6] + (strrchr(a[6], '/') ? strrchr(a[6], '/') - a[6] + 1 : 0), s);
    wav((std::string(a[6]) + ".wav").c_str(), s);
    printf("  %ld tries; algorithms %d %d, fine %d %d, squares octave %d down %d dB, octave %d down %d dB\n", tries,
           P[0].p[0].v[0], P[0].p[1].v[0], P[0].fine[0], P[0].fine[1], P[0].q[0].oct - 1, P[0].q[0].vol * 2,
           P[0].q[1].oct - 1, P[0].q[1].vol * 2);
}
