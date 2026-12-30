// Evolves the feedback howl's patch with its grit: tone, buzz and hiss of each overtone (grit_target.py), all in dB
// under the note and all wanted, too little counting as much as too much. The chip's LFO at 72 Hz shakes pitch and
// level for the buzz; patches are .tfi files with one more byte (pitch depth | level depth << 3) and bit 7 of an
// operator's decay for the level part.
//   grit TARGET.txt SECONDS SEED OUT.tfi [START.tfi ...]   |   grit TARGET.txt show PATCH.tfi
// In the environment: LEAST, how loud the note must be, dB; DIV, what the patch divides its note by
#pragma push_macro("main")
#undef main
#define main phrase_main
#include "phrase.cpp"
#pragma pop_macro("main")

struct Target {
    double f;
    int n;
    std::vector<double> tone, buzz, hiss;
};
static std::vector<Target> T;
static View H;
static const int FN = 4096, FRAMES = 6;
static const double LEAST = getenv("LEAST") ? atof(getenv("LEAST")) : -1e9,
                    UNDER = getenv("DIV") ? atof(getenv("DIV")) : 1, FAINT = -45;
struct Heard {
    std::vector<double> tone, buzz, hiss;
    double loud, sag, under;
};

static double db(double v) {
    return 10 * log10(v + 1e-12);
}

static Heard hear(const Patch &p, double f, int n) { // the held note from .1 s on
    Voice y;
    y.reg(0x22, 8 | 7);
    y.patch(p);
    y.reg(0xb4, 0xc0 | (p.v[42] >> 3 & 3) << 4 | (p.v[42] & 7));
    y.pitch(f / UNDER);
    y.y.one();
    y.key(true);
    const int skip = RATE / 10, len = skip + FRAMES * FN;
    Sound s(len);
    float dc = 0;
    for (int i = 0; i < len; i++) {
        float v = y.y.one();
        dc += (v - dc) * .0005f;
        s[i] = v - dc;
    }
    std::vector<double> e(FN / 2);
    std::vector<std::complex<float>> a(FN);
    double half[2] = {};
    for (int t = 0; t < FRAMES; t++) {
        for (int i = 0; i < FN; i++)
            a[i] = s[skip + t * FN + i] * H.win[i];
        fft2(a, H.tw);
        for (int i = 0; i < FN / 2; i++) {
            double v = std::norm(a[i]);
            e[i] += v / FRAMES;
            half[t * 2 / FRAMES] += v;
        }
    }
    const double b = double(RATE) / FN;
    Heard h;
    double note = 0;
    auto sum = [&](double lo, double hi, int *count = nullptr) {
        double v = 0;
        for (int i = std::max(1, int(ceil(lo / b))); i * b < hi && i < FN / 2; i++) {
            v += e[i];
            if (count)
                ++*count;
        }
        return v;
    };
    for (int k = 1; k <= n; k++) {
        int wide = 0, side = 0;
        const double c = k * f, tone = sum(c - 35, c + 35), hiss = sum(c + 100, c + f - 100, &wide);
        double buzz = sum(c - 100, c - 45, &side) + sum(c + 45, c + 100, &side);
        buzz = std::max(0., buzz - hiss / std::max(1, wide) * side);
        if (k == 1)
            note = tone;
        h.tone.push_back(db(tone / note));
        h.buzz.push_back(db(buzz / note));
        h.hiss.push_back(db(hiss / note));
    }
    h.loud = db(note);
    h.sag = db(half[0]) - db(half[1]);
    h.under = db(sum(.15 * f, f - 110) / note);
    return h;
}

static double miss(const Patch &p, bool show = false) {
    double all = 0;
    for (auto &t : T) {
        Heard h = hear(p, t.f, t.n);
        double e = 0, w = 0;
        auto part = [&](const std::vector<double> &want, const std::vector<double> &have, double weight, int from) {
            for (int k = from; k < t.n; k++) {
                const double g = weight * (k < 5 ? 1 : .5);
                e += g * std::min(25., std::abs(std::max(FAINT, want[k]) - std::max(FAINT, have[k])));
                w += g;
            }
        };
        part(t.tone, h.tone, 1, 1);
        part(t.buzz, h.buzz, .7, 0);
        part(t.hiss, h.hiss, .7, 0);
        all += e / w + .1 * std::max(0., LEAST - h.loud) + .3 * std::abs(h.sag) +
               .3 * std::max(0., h.under + 14); // much below the note would sound as another note
        if (show) {
            auto line = [&](const char *name, const std::vector<double> &want, const std::vector<double> &have) {
                printf("  %s  tape", name);
                for (int k = 0; k < std::min(t.n, 14); k++)
                    printf("%4.0f", want[k]);
                printf("\n        ours");
                for (int k = 0; k < std::min(t.n, 14); k++)
                    printf("%4.0f", have[k]);
                puts("");
            };
            printf("%.0f Hz, loud %.1f, under the note %.0f\n", t.f, h.loud, h.under);
            line("tone", t.tone, h.tone);
            line("buzz", t.buzz, h.buzz);
            line("hiss", t.hiss, h.hiss);
        }
    }
    return all / T.size();
}

static Patch load(const char *name) {
    Patch p = {};
    FILE *f = fopen(name, "rb");
    if (!f) {
        perror(name);
        exit(1);
    }
    for (int i = 0; i < 43; i++) {
        int c = fgetc(f);
        p.v[i] = c < 0 ? 0 : c;
    }
    fclose(f);
    return p;
}

int main(int n, char **a) {
    H = view(FN, FN, 90, 4000, .25);
    FILE *f = fopen(a[1], "r");
    if (!f) {
        perror(a[1]);
        return 1;
    }
    Target t;
    while (fscanf(f, "%lf %d", &t.f, &t.n) == 2) {
        for (auto *v : {&t.tone, &t.buzz, &t.hiss}) {
            v->assign(t.n, 0);
            for (double &q : *v)
                (void)!fscanf(f, "%lf", &q);
        }
        T.push_back(t);
    }
    fclose(f);
    if (!strcmp(a[2], "show")) {
        printf("%.2f dB off\n", miss(load(a[3]), true));
        return 0;
    }
    std::mt19937 r(atoi(a[3]));
    auto R = [&](int k) { return int(r() % k); };
    const time_t end = time(0) + atoi(a[2]);
    long tries = 0;
    struct One {
        double e;
        Patch p;
    };
    std::vector<One> P;
    auto held = [](Patch p) {
        for (int o = 0; o < 4; o++) {
            int *q = p.v + 2 + o * 10;
            q[3] = 0;
            q[4] = 31;
            q[5] &= 128;
            q[6] = 0;
            q[7] = 8;
            q[8] = q[9] = 0;
        }
        return p;
    };
    auto fresh = [&] {
        Patch p = {};
        p.v[0] = R(8);
        p.v[1] = R(8);
        p.v[42] = R(32);
        for (int o = 0; o < 4; o++) {
            int *q = p.v + 2 + o * 10;
            q[0] = R(4) ? R(5) : R(16);
            q[1] = R(7);
            q[2] = R(55);
            q[5] = R(2) * 128;
        }
        return held(p);
    };
    auto less = [](const One &x, const One &y) { return x.e < y.e; };
    for (int k = 5; k < n; k++)
        for (int again = 0; again < 4; again++) {
            Patch p = held(load(a[k]));
            if (again)
                p.v[42] = R(32), p.v[1] = std::min(7, p.v[1] + again);
            P.push_back({miss(p), p});
        }
    while (P.size() < 60) {
        Patch p = fresh();
        P.push_back({miss(p), p});
    }
    std::sort(P.begin(), P.end(), less);
    while (time(0) < end) {
        auto pick = [&] {
            int z = P.size();
            return P[std::min(R(z), std::min(R(z), R(z)))].p;
        };
        Patch p = pick();
        if (!R(3)) {
            Patch q = pick();
            for (int o = 0; o < 4; o++)
                if (R(2))
                    memcpy(p.v + 2 + o * 10, q.v + 2 + o * 10, 40);
            if (R(2))
                p.v[42] = q.v[42];
        }
        for (int k = 1 + R(3); k--;) {
            const int o = 2 + 10 * R(4);
            switch (R(11)) {
            case 0:
                p.v[0] = R(8);
                break;
            case 1:
            case 2:
                p.v[1] = R(8);
                break;
            case 3:
                p.v[o] = R(16);
                break;
            case 4:
                p.v[o + 1] = R(7);
                break;
            case 5:
                p.v[42] = (p.v[42] & 24) | R(8);
                break;
            case 6:
                p.v[42] = (p.v[42] & 7) | R(4) << 3;
                break;
            case 7:
                p.v[o + 5] ^= 128;
                break;
            default:
                p.v[o + 2] = std::clamp(p.v[o + 2] + R(17) - 8, 0, 127);
            }
        }
        if (!R(25))
            p = fresh();
        const double e = miss(p);
        tries++;
        bool same = false;
        for (auto &o : P)
            same |= o.e == e;
        if (!same && e < P.back().e) {
            P.back() = {e, p};
            std::sort(P.begin(), P.end(), less);
        }
    }
    f = fopen(a[4], "wb");
    for (int i = 0; i < 43; i++)
        fputc(P[0].p.v[i], f);
    fclose(f);
    printf("%.2f dB off after %ld tries; algorithm %d feedback %d, LFO pitch %d level %d |", P[0].e, tries, P[0].p.v[0],
           P[0].p.v[1], P[0].p.v[42] & 7, P[0].p.v[42] >> 3);
    for (int o = 0; o < 4; o++) {
        int *q = P[0].p.v + 2 + o * 10;
        printf(" x%d dt%d tl%d%s,", q[0], q[1], q[2], q[5] ? " am" : "");
    }
    puts("");
}
