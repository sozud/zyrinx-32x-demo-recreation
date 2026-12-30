// Evolves the feedback howl's patch against its overtones as read along the bends of six notes on the tape
// (howl_target.py): 12 overtones and the space above each, all counting nearly the same, with the drums' level there
// (-99: none) added to ours.
//   howl TARGET.txt SECONDS SEED OUT.tfi [START.tfi ...]     LEAST in the environment: how loud the note must be, dB;
//   SQUARE: a PSG square so many dB under the note (15) howl TARGET.txt show PATCH.tfi howl TARGET.txt rank PATCH.tfi
//   ...     each patch, held, played at the note, an octave or a twelfth below, two below or an octave above it (DIV 1
//   2 3 4 .5)
// In the environment also: DIV (the patch plays the note divided by this), CLEAN (what the tape has between the
// overtones is the drums': only more than that counts against a patch, and an overtone that doesn't stand 3 dB clear of
// it is only a limit), NEAR (search only around the starts).
#define main phrase_main
#include "phrase.cpp"
#undef main
struct Note {
    double f;
    int n;
    double on[12], off[12], bon[12], boff[12];
};
static std::vector<Note> N;
static View H;
static const int FN = 4096;
static double SQ = getenv("SQUARE") ? atof(getenv("SQUARE")) : 15,
              LEAST = getenv("LEAST") ? atof(getenv("LEAST")) : -1e9;
struct Heard {
    double on[12], off[12], loud, sag, under;
};
static double UNDER = getenv("DIV") ? atof(getenv("DIV")) : 1;
static const bool CLEAN = getenv("CLEAN"), NEAR = getenv("NEAR");
static Heard hear(const Patch &p, double f, int n) { // the held note from .1 s on
    Voice y;
    y.patch(p);
    y.pitch(f / UNDER);
    y.y.one();
    y.key(true);
    const int skip = RATE / 10, len = skip + 6 * FN;
    Sound s(len);
    double ph = 0;
    float top = 0, dc = 0;
    for (int i = 0; i < len; i++) {
        float v = y.y.one();
        dc += (v - dc) * .0005f;
        s[i] = v - dc;
    }
    std::vector<double> e(FN / 2);
    double first = 0, last = 0;
    std::vector<std::complex<float>> a(FN);
    for (int t = 0; t < 6; t++) {
        for (int i = 0; i < FN; i++)
            a[i] = s[skip + t * FN + i] * H.win[i];
        fft2(a, H.tw);
        double q = 0;
        for (int i = 0; i < FN / 2; i++) {
            double v = std::norm(a[i]);
            e[i] += v / 6;
            q += v;
        }
        (t < 3 ? first : last) += q;
    }
    Heard h;
    h.sag = 10 * log10((first + 1e-12) / (last + 1e-12));
    const double b = double(RATE) / FN;
    double o0 = 0;
    for (int k = 0; k < n; k++) {
        double c = (k + 1) * f, w = std::max(25., .012 * c), on = 0, off = 0;
        int m = 0, z = 0;
        for (int i = std::max(1, int((c - w) / b)); i <= (c + w) / b + 1; i++)
            if (std::abs(i * b - c) < w + b / 2)
                on += e[i], m++;
        const double d = (k + 1.5) * f;
        for (int i = int((d - .3 * f) / b); i <= (d + .3 * f) / b; i++)
            off += e[i], z++;
        if (!k)
            o0 = on;
        h.on[k] = on;
        h.off[k] = off / z * m;
    }
    h.loud = 10 * log10(o0 + 1e-12);
    double u = 0;
    for (int i = std::max(1, int(.2 * f / b)); i * b < .8 * f; i++)
        u += e[i];
    h.under = 10 * log10(u / (o0 + 1e-12) + 1e-9);
    for (int k = 0; k < n; k += 2)
        h.on[k] += o0 * pow(10, -SQ / 10) / ((k + 1) * (k + 1));
    return h;
}
static double miss(const Patch &p, bool show = false) {
    double all = 0;
    for (auto &o : N) {
        Heard h = hear(p, o.f, o.n);
        double e = 0, w = 0, o0 = h.on[0];
        std::string A, B, C, D;
        char t[16];
        auto add = [&](std::string &s, double v) {
            snprintf(t, 16, "%4.0f", v);
            s += t;
        };
        for (int k = 0; k < o.n; k++) {
            double x = 10 * log10(h.on[k] / o0 + (k ? pow(10, o.bon[k] / 10) : 0) + 1e-9),
                   y = 10 * log10(h.off[k] / o0 + pow(10, o.boff[k] / 10) + 1e-9);
            const double g = k < 6 ? 1 : .7;
            const bool faint = CLEAN && o.on[k] < o.off[k] + 3;
            double p = x - o.on[k], q = y - o.off[k];
            if (faint)
                p = std::max(0., p);
            if (CLEAN)
                q = std::max(0., q);
            if (k)
                e += g * std::abs(p), w += faint ? 0 : g;
            e += .4 * std::abs(q);
            w += CLEAN ? 0 : .4;
            if (show)
                add(A, o.on[k]), add(B, x), add(C, o.off[k]), add(D, y);
        }
        all += e / w + .1 * std::max(0., LEAST - h.loud) + .3 * std::abs(h.sag) +
               .3 * std::max(0., h.under + 22); // a tone under the note would sound as another note
        if (show)
            printf(
                "%5.0f Hz  overtones: tape %s\n                      ours %s\n             between: tape %s\n                      ours %s   loud %.1f, under the note %.0f\n",
                o.f, A.c_str(), B.c_str(), C.c_str(), D.c_str(), h.loud, h.under);
    }
    return all / N.size();
}
int main(int n, char **a) {
    H = view(FN, FN, 90, 4000, .25);
    {
        FILE *f = fopen(a[1], "r");
        if (!f) {
            perror(a[1]);
            return 1;
        }
        Note o;
        while (fscanf(f, "%lf %d", &o.f, &o.n) == 2) {
            for (double *q : {o.on, o.off, o.bon, o.boff})
                for (int k = 0; k < o.n; k++)
                    (void)!fscanf(f, "%lf", q + k);
            N.push_back(o);
        }
        fclose(f);
    }
    auto load = [](const char *k) {
        Patch p = {};
        FILE *f = fopen(k, "rb");
        if (!f) {
            perror(k);
            exit(1);
        }
        for (int i = 0; i < 42; i++)
            p.v[i] = fgetc(f);
        fclose(f);
        return p;
    };
    if (!strcmp(a[2], "show")) {
        printf("%.2f dB off\n", miss(load(a[3]), true));
        return 0;
    }
    if (!strcmp(a[2], "rank")) {
        for (int k = 3; k < n; k++) {
            Patch p = load(a[k]);
            for (int o = 0; o < 4; o++) {
                int *q = p.v + 2 + o * 10;
                q[3] = 0;
                q[4] = 31;
                q[5] = q[6] = 0;
                q[7] = 8;
                q[8] = q[9] = 0;
            }
            for (double d : {1., 2., 3., 4., .5})
                UNDER = d, printf("%.2f %g %s\n", miss(p), d, a[k]);
        }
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
    auto plain = [](Patch p) {
        for (int o = 0; o < 4; o++) {
            int *q = p.v + 2 + o * 10;
            q[3] = 0;
            q[4] = CLEAN ? 31 : 20;
            q[5] = q[6] = 0;
            q[7] = 8;
            q[8] = q[9] = 0;
        }
        return p;
    }; // held notes: the song's volumes do the rest
    auto fresh = [&] {
        Patch p = {};
        p.v[0] = R(8);
        p.v[1] = R(8);
        for (int o = 0; o < 4; o++) {
            int *q = p.v + 2 + o * 10;
            q[0] = R(4) ? R(5) : R(16);
            q[1] = R(7);
            q[2] = R(55);
        }
        return plain(p);
    };
    std::vector<One> P;
    for (int k = 5; k < n; k++) {
        Patch p = plain(load(a[k]));
        P.push_back({miss(p), p});
    }
    while (P.size() < 60) {
        Patch p = NEAR ? P[R(n - 5)].p : fresh();
        if (NEAR) {
            int o = 2 + 10 * R(4);
            p.v[o + 2] = std::clamp(p.v[o + 2] + R(17) - 8, 0, 127);
        }
        P.push_back({miss(p), p});
    }
    auto less = [](const One &x, const One &y) { return x.e < y.e; };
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
        double e = miss(p);
        tries++;
        bool same = false;
        for (auto &o : P)
            same |= o.e == e;
        if (!same && e < P.back().e) {
            P.back() = {e, p};
            std::sort(P.begin(), P.end(), less);
        }
    }
    FILE *f = fopen(a[4], "wb");
    for (int i = 0; i < 42; i++)
        fputc(P[0].p.v[i], f);
    fclose(f);
    printf("%.2f dB off after %ld tries; algorithm %d feedback %d |", P[0].e, tries, P[0].p.v[0], P[0].p.v[1]);
    for (int o = 0; o < 4; o++)
        printf(" x%d dt%d tl%d,", P[0].p.v[2 + o * 10], P[0].p.v[3 + o * 10], P[0].p.v[4 + o * 10]);
    puts("");
}
