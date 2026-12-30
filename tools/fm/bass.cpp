// Evolves a held bass patch against the tape's overtones (bass_target.py): 2 to 14 as levels, 1 at half weight (the
// kick is on it), the rest up to 48 only as limits, as the drums cover them there.
//   bass TARGET.txt pluck PLUCK.txt SECONDS SEED OUT.tfi PATCH.tfi     keeps the patch's held tone and evolves only how
//   its operators begin (bass_average.py) bass TARGET.txt SECONDS SEED OUT.tfi [START.tfi ...]   |   bass TARGET.txt
//   show PATCH.tfi   |   bass TARGET.txt rank PATCH.tfi ...
// In the environment: LEAST, how loud it must be, dB; DIV, what the patch divides its note by; NEAR, keep the start's
// algorithm and search only around the starts
#pragma push_macro("main")
#undef main
#define main phrase_main
#include "phrase.cpp"
#pragma pop_macro("main")

static const int FN = 16384, COUNT = 48, HEARD_TO = 14;
static double HZ, WANT[COUNT];
static View H;
static double UNDER = getenv("DIV") ? atof(getenv("DIV")) : 1;
static const double LEAST = getenv("LEAST") ? atof(getenv("LEAST")) : -1e9;
static const bool NEAR = getenv("NEAR");

static double db(double v) {
    return 10 * log10(v + 1e-12);
}

static int SETTLE = RATE / 12; // samples before the held tone is judged
static double miss(const Patch &p, bool show = false) {
    Voice y;
    y.patch(p);
    y.pitch(HZ / UNDER);
    y.y.one();
    y.key(true);
    const int skip = SETTLE;
    std::vector<std::complex<float>> a(FN);
    float dc = 0;
    double first = 0, last = 0;
    for (int i = 0; i < skip; i++) {
        float v = y.y.one();
        dc += (v - dc) * .0005f;
    }
    for (int i = 0; i < FN; i++) {
        float v = y.y.one();
        dc += (v - dc) * .0005f;
        v -= dc;
        a[i] = v * H.win[i];
        (i < FN / 2 ? first : last) += v * v;
    }
    fft2(a, H.tw);
    const double b = double(RATE) / FN;
    double have[COUNT], between = 0, all = 0;
    std::vector<double> e(FN / 2);
    for (int i = 1; i < FN / 2; i++)
        e[i] = std::norm(a[i]);
    for (int k = 0; k < COUNT; k++) {
        const double c = (k + 1) * HZ;
        have[k] = 0;
        for (int i = int((c - 7) / b); i * b <= c + 7; i++)
            have[k] += e[i];
        for (int i = int((c + 11) / b); i * b <= c + HZ - 11; i++)
            between += e[i];
        all += have[k];
        have[k] = db(have[k]);
    }
    std::vector<double> d;
    for (int k = 1; k < HEARD_TO; k++)
        d.push_back(have[k] - WANT[k]);
    std::sort(d.begin(), d.end());
    const double level = d[d.size() / 2];
    double off = 0, w = 0;
    for (int k = 0; k < COUNT; k++) {
        const double x = have[k] - level - WANT[k];
        if (k < HEARD_TO) {
            const double g = k == 0 ? .5 : WANT[k] > -13 ? 1.5 : 1;
            off += g * std::abs(x);
            w += g;
        } else
            off += .3 * std::max(0., x);
    }
    double under = 0;
    for (int i = 2; i * b < HZ - 11; i++)
        under += e[i];
    const double score = off / w + .1 * std::max(0., LEAST - db(all)) + .3 * std::abs(db(first) - db(last)) +
                         .2 * std::max(0., db((between + under) / all) + 28);
    if (show) {
        printf("tape");
        for (int k = 0; k < 24; k++)
            printf("%4.0f", WANT[k]);
        printf("\nours");
        for (int k = 0; k < 24; k++)
            printf("%4.0f", have[k] - level);
        printf("\nloud %.1f, between the overtones %.0f, late against early %.1f dB\n", db(all), db(between / all),
               db(last) - db(first));
    }
    return score;
}

static Patch load(const char *name) {
    Patch p = {};
    FILE *f = fopen(name, "rb");
    if (!f) {
        perror(name);
        exit(1);
    }
    for (int i = 0; i < 42; i++)
        p.v[i] = fgetc(f);
    fclose(f);
    return p;
}
static Patch held(Patch p) {
    for (int o = 0; o < 4; o++) {
        int *q = p.v + 2 + o * 10;
        q[3] = 0;
        q[4] = 31;
        q[5] = q[6] = 0;
        q[7] = 14;
        q[8] = q[9] = 0;
    }
    p.v[42] = p.v[43] = 0;
    return p;
}

struct Band {
    double lo, hi, want[4];
};
static std::vector<Band> B;
static double start_miss(const Patch &p, bool show = false) { // the first tenth of a second, in bands
    Voice y;
    y.patch(p);
    y.pitch(HZ / UNDER);
    y.y.one();
    y.key(true);
    const int len = int(.036 * RATE), M = 8192;
    Sound s(int(.115 * RATE));
    for (float &v : s)
        v = y.y.one();
    static std::vector<double> window;
    static View V;
    if (window.empty()) {
        V = view(M, M, 60, 4000, .25);
        for (int i = 0; i < len; i++)
            window.push_back(.5 - .5 * cos(2 * M_PI * i / (len - 1)));
    }
    std::vector<std::vector<double>> have(B.size(), std::vector<double>(4));
    for (int t = 0; t < 4; t++) {
        std::vector<std::complex<float>> a(M);
        const int from = int(.025 * t * RATE);
        double mean = 0;
        for (int i = 0; i < len; i++)
            mean += s[from + i] / len;
        for (int i = 0; i < len; i++)
            a[i] = (s[from + i] - mean) * window[i];
        fft2(a, V.tw);
        const double b = double(RATE) / M;
        for (size_t k = 0; k < B.size(); k++) {
            double e = 0;
            for (int i = int(B[k].lo / b) + 1; i * b < B[k].hi; i++)
                e += std::norm(a[i]);
            have[k][t] = db(e);
        }
    }
    const double base = have[0][3];
    double off = 0, w = 0;
    for (size_t k = 0; k < B.size(); k++) {
        if (show)
            printf("  %5.0f-%4.0f Hz  tape", B[k].lo, B[k].hi), [&] {
                for (double v : B[k].want)
                    printf("%6.1f", v);
                printf("   ours");
                for (double v : have[k])
                    printf("%6.1f", v - base);
                puts("");
            }();
        for (int t = 0; t < 4; t++) {
            const double g = t == 0 ? 2 : 1, floor = -36;
            off += g * std::abs(std::max(floor, have[k][t] - base) - std::max(floor, B[k].want[t]));
            w += g;
        } // below that the tape can't be read
    }
    return off / w;
}

int main(int n, char **a) {
    H = view(FN, FN, 30, 4000, .25);
    FILE *f = fopen(a[1], "r");
    if (!f) {
        perror(a[1]);
        return 1;
    }
    if (fscanf(f, "%lf", &HZ) != 1)
        return 1;
    for (int k = 0; k < COUNT; k++) {
        double early, late, between;
        if (fscanf(f, "%lf %lf %lf", &early, &late, &between) != 3)
            return 1;
        WANT[k] = (early + late) / 2;
    }
    fclose(f);
    if (!strcmp(a[2], "show")) {
        const Patch p = load(a[3]);
        printf("%.2f dB off as it is\n", miss(p, true));
        return 0;
    }
    if (!strcmp(a[2], "rank")) {
        for (int k = 3; k < n; k++)
            for (double d : {1., 2., 4., .5})
                UNDER = d, printf("%.2f %g %s\n", miss(held(load(a[k]))), d, a[k]);
        return 0;
    }
    if (!strcmp(a[2], "pluck")) {
        FILE *q = fopen(a[3], "r");
        if (!q) {
            perror(a[3]);
            return 1;
        }
        Band v;
        while (fscanf(q, "%lf %lf %lf %lf %lf %lf", &v.lo, &v.hi, v.want, v.want + 1, v.want + 2, v.want + 3) == 6)
            B.push_back(v);
        fclose(q);
        SETTLE = RATE / 8;
        const Patch base = load(a[7]);
        const double held0 = miss(base);
        std::mt19937 r(atoi(a[5]));
        auto R = [&](int k) { return int(r() % k); };
        struct Go {
            int sl[4], dr[4];
        };
        auto with = [&](const Go &g) {
            Patch p = base;
            for (int o = 0; o < 4; o++) {
                int *z = p.v + 2 + o * 10;
                const int sl = std::min(g.sl[o], z[2] / 4);
                z[2] -= sl * 4;
                z[8] = sl;
                z[5] = sl ? g.dr[o] : 0;
            }
            return p;
        }; // a step of sustain level is 3 dB, one of total level .75
        auto cost = [&](const Go &g) {
            const Patch p = with(g);
            return start_miss(p) + 1.5 * std::max(0., miss(p) - held0);
        };
        const time_t end = time(0) + atoi(a[4]);
        Go best = {};
        double e = cost(best);
        long tries = 0;
        Go cur = best;
        double ce = e;
        while (time(0) < end) {
            Go g = R(200) ? cur : Go{{R(12), R(12), R(12), R(6)}, {R(32), R(32), R(32), R(32)}};
            for (int k = 1 + R(2); k--;) {
                int o = R(4);
                if (R(2))
                    g.sl[o] = std::clamp(g.sl[o] + R(5) - 2, 0, 14);
                else
                    g.dr[o] = std::clamp(g.dr[o] + R(9) - 4, 4, 31);
            }
            const double c = cost(g);
            tries++;
            if (c < ce + .15 * (R(100) / 100.) * (R(4) == 0))
                cur = g, ce = c;
            if (c < e)
                best = g, e = c;
        }
        const Patch p = with(best);
        f = fopen(a[6], "wb");
        for (int i = 0; i < 42; i++)
            fputc(p.v[i], f);
        fclose(f);
        printf("start %.2f dB off, was %.2f; held tone %.2f, was %.2f; %ld tries |", start_miss(p), start_miss(base),
               miss(p), held0, tries);
        for (int o = 0; o < 4; o++)
            printf(" tl%d dr%d sl%d,", p.v[4 + o * 10], p.v[7 + o * 10], p.v[10 + o * 10]);
        puts("");
        start_miss(p, true);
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
    auto fresh = [&] {
        Patch p = {};
        p.v[0] = R(8);
        p.v[1] = R(8);
        for (int o = 0; o < 4; o++) {
            int *q = p.v + 2 + o * 10;
            q[0] = R(4) ? R(6) : R(16);
            q[1] = R(7);
            q[2] = R(50);
        }
        return held(p);
    };
    auto less = [](const One &x, const One &y) { return x.e < y.e; };
    for (int k = 5; k < n; k++) {
        Patch p = held(load(a[k]));
        P.push_back({miss(p), p});
    }
    while (P.size() < 60) {
        Patch p = NEAR && n > 5 ? P[R(n - 5)].p : fresh();
        if (NEAR) {
            int &tl = p.v[4 + 10 * R(4)];
            tl = std::clamp(tl + R(21) - 10, 0, 127);
        }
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
        }
        for (int k = 1 + R(3); k--;) {
            int o = 2 + 10 * R(4);
            switch (R(8)) {
            case 0:
                if (!NEAR)
                    p.v[0] = R(8);
                break;
            case 1:
                p.v[1] = R(8);
                break;
            case 2:
                p.v[o] = R(16);
                break;
            case 3:
                p.v[o + 1] = R(7);
                break;
            default:
                p.v[o + 2] = std::clamp(p.v[o + 2] + R(17) - 8, 0, 127);
            }
        }
        if (!NEAR && !R(25))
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
    for (int i = 0; i < 42; i++)
        fputc(P[0].p.v[i], f);
    fclose(f);
    printf("%.2f dB off after %ld tries; algorithm %d feedback %d |", P[0].e, tries, P[0].p.v[0], P[0].p.v[1]);
    for (int o = 0; o < 4; o++)
        printf(" x%d dt%d tl%d,", P[0].p.v[2 + o * 10], P[0].p.v[3 + o * 10], P[0].p.v[4 + o * 10]);
    puts("");
}
