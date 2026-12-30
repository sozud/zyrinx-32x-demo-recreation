// Evolves a YM2612 patch towards the levels of a held note's overtones, nothing else (so no operator at half the note,
// whose tones lie between them): for a sound with a fixed peak, where evolve.cpp gets stuck. The envelopes stay plain
// (15 ms up, flat, quickly gone).
//   overtones HZ SECONDS SEED OUT.tfi LEVEL ...      LEVEL: dB of overtone 1, 2, ... ; what is loud counts more. Built
//   like evolve.cpp, with which it shares the chip
#define main evolve_main
#include "evolve.cpp"
#undef main
int main(int n, char **a) {
    double hz = atof(a[1]);
    std::mt19937 r(atoi(a[3]));
    auto R = [&](int k) { return int(r() % k); };
    std::vector<double> want;
    for (int k = 5; k < n; k++)
        want.push_back(atof(a[k]));
    const int N = want.size(), M = N + 6, at = RATE * .03, len = RATE * .11;
    HELD = RATE;
    std::vector<float> co(M * len), si(M * len);
    for (int h = 0; h < M; h++)
        for (int i = 0; i < len; i++) {
            double w = 2 * M_PI * hz * (h + 1) * i / RATE, g = .5 - .5 * cos(2 * M_PI * i / len);
            co[h * len + i] = cos(w) * g;
            si[h * len + i] = sin(w) * g;
        }
    auto levels = [&](const Patch &p) {
        Sound s = play(p, hz, at + len);
        std::vector<double> v(M);
        double top = 1e-12;
        for (int h = 0; h < M; h++) {
            double x = 0, y = 0;
            for (int i = 0; i < len; i++)
                x += s[at + i] * co[h * len + i], y += s[at + i] * si[h * len + i];
            v[h] = x * x + y * y;
            top = std::max(top, v[h]);
        }
        for (double &q : v)
            q = std::max(-45., 10 * log10(q / top + 1e-9));
        return v;
    };
    double best0 = *std::max_element(want.begin(), want.end());
    for (double &q : want)
        q = std::max(-45., q - best0);
    while ((int)want.size() < M)
        want.push_back(std::max(-45., want.back() - 5));
    auto rate = [&](const Patch &p) {
        auto v = levels(p);
        double e = 0, w = 0;
        for (int h = 0; h < M; h++) {
            double k = pow(10, std::max(v[h], want[h]) / 30);
            e += k * pow(v[h] - want[h], 2);
            w += k;
        }
        return sqrt(e / w);
    };
    auto fresh = [&] {
        Patch p = {};
        p.v[42] = p.v[43] = 15;
        p.v[0] = R(8);
        p.v[1] = R(8);
        for (int o = 0; o < 4; o++) {
            int *q = p.v + 2 + o * 10;
            q[0] = 1 + R(15);
            q[1] = 3;
            q[2] = R(50);
            q[4] = 22;
            q[7] = 9;
        }
        return p;
    };
    struct One {
        double e;
        Patch p;
    };
    One top = {1e9, {}};
    const time_t end = time(0) + atoi(a[2]);
    long tries = 0;
    while (time(0) <
           end) { // from the best of 150 random ones downhill, until nothing better is found for a while; then again
        One b = {1e9, {}};
        for (int k = 0; k < 150; k++) {
            Patch p = fresh();
            double e = rate(p);
            if (e < b.e)
                b = {e, p};
        }
        for (int idle = 0; idle < 700 && time(0) < end; idle++, tries++) {
            Patch p = b.p;
            for (int k = 1 + R(3); k--;) {
                int o = 2 + 10 * R(4);
                switch (R(6)) {
                case 0:
                    p.v[o] = 1 + R(15);
                    break;
                case 1:
                    p.v[1] = R(8);
                    break;
                default:
                    p.v[o + 2] = std::min(127, std::max(0, p.v[o + 2] + R(13) - 6));
                }
            }
            double e = rate(p);
            if (e < b.e)
                b = {e, p}, idle = 0;
        }
        if (b.e < top.e)
            top = b;
    }
    FILE *f = fopen(a[4], "wb");
    if (!f) {
        perror(a[4]);
        return 1;
    }
    for (int i = 0; i < 42; i++)
        fputc(top.p.v[i], f);
    fclose(f);
    auto v = levels(top.p);
    printf("%.2f dB away after %ld tries\n want ", top.e, tries);
    for (double q : want)
        printf("%4.0f", q);
    printf("\n have ");
    for (double q : v)
        printf("%4.0f", q);
    puts("");
}
