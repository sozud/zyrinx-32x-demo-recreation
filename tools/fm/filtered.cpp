// Evolves a YM2612 patch that can stand for a sound going through a resonant low-pass: operators 1 and 2 play the body,
// 3 and 4 the filter's peak. While the song runs two effects of Furnace's turn the "filter":
//   164y puts the peak on overtone y (the filter's frequency / the note's), 12xx sets how bright the body is, 15xx how
//   loud the peak is.   One patch, and one table of 12xx and 15xx, for all filter positions and notes. What lies
//   between the overtones counts as well: strong feedback turns into noise at some levels START in the environment: go
//   on from "feedback mult1 mult3 level3, seven 12xx, seven 15xx" (decimal) filtered SECONDS SEED OUT.tfi Q LEVEL ...
//   Q: the filter's; LEVEL: dB of overtone 1, 2, ... with the filter open.   Built like evolve.cpp, with which it
//   shares the chip
#define main evolve_main
#include "evolve.cpp"
#undef main
static const int FC = 7, NOTES = 3;
static const double AT[FC] = {1800, 2200, 2700, 3300, 4000, 4900, 6000}, NOTE[NOTES] = {269, 392, 523.25};
int main(int n, char **a) {
    std::mt19937 r(atoi(a[2]));
    auto R = [&](int k) { return int(r() % k); };
    const double Q = atof(a[4]);
    std::vector<double> open;
    for (int k = 5; k < n; k++)
        open.push_back(atof(a[k]));
    const int at = RATE * .03, len = RATE * .06;
    HELD = RATE;
    int M[NOTES];
    std::vector<float> co[NOTES], si[NOTES];
    std::vector<double> want[FC][NOTES];
    for (int k = 0; k < NOTES; k++) {
        M[k] = std::min(24, int(9000 / NOTE[k]));
        for (int h = 0; h < M[k] + 8; h++)
            for (int i = 0; i < len; i++) {
                double w = 2 * M_PI * NOTE[k] * (h < M[k] ? h + 1 : (h - M[k]) * M[k] / 8 + 1.5) * i / RATE,
                       g = .5 - .5 * cos(2 * M_PI * i / len);
                co[k].push_back(cos(w) * g);
                si[k].push_back(sin(w) * g);
            }
        for (int f = 0; f < FC; f++) {
            double top = -1e9;
            for (int h = 0; h < M[k]; h++) {
                double u = NOTE[k] * (h + 1) / AT[f], o = h < (int)open.size() ? open[h] : open.back();
                want[f][k].push_back(o - 10 * log10(pow(1 - u * u, 2) + u * u / Q / Q));
                top = std::max(top, want[f][k].back());
            }
            for (double &q : want[f][k])
                q = std::max(-42., q - top);
            want[f][k].resize(M[k] + 8, -42.);
        }
    }
    auto levels = [&](Patch p, int f, int k, int bright, int loud) {
        p.v[4] = bright;
        p.v[34] = loud;
        p.v[32] = std::min(15, std::max(1, int(AT[f] / NOTE[k] + .5)));
        Sound s = play(p, NOTE[k], at + len);
        std::vector<double> v(M[k] + 8);
        double top = 1e-12;
        for (int h = 0; h < M[k] + 8; h++) {
            double x = 0, y = 0;
            for (int i = 0; i < len; i++)
                x += s[at + i] * co[k][h * len + i], y += s[at + i] * si[k][h * len + i];
            v[h] = x * x + y * y;
            top = std::max(top, v[h]);
        }
        for (double &q : v)
            q = std::max(-42., 10 * log10(q / top + 1e-9));
        return v;
    };
    auto one = [&](const Patch &p, int f, int bright, int loud) {
        double all = 0;
        for (int k = 0; k < NOTES; k++) {
            auto v = levels(p, f, k, bright, loud);
            double e = 0, w = 0;
            for (int h = 0; h < M[k] + 8; h++) {
                double g = h < M[k] ? pow(10, std::max(v[h], want[f][k][h]) / 30) : .15;
                e += g * pow(v[h] - want[f][k][h], 2);
                w += g;
            }
            all += e / w;
        }
        return all / NOTES;
    };
    struct One {
        double e;
        Patch p;
        int b[FC], l[FC];
    };
    auto rate = [&](One &o) {
        o.e = 0;
        for (int f = 0; f < FC; f++)
            o.e += one(o.p, f, o.b[f], o.l[f]) / FC;
        for (int f = 1; f < FC; f++)
            o.e += .02 * (abs(o.b[f] - o.b[f - 1]) + abs(o.l[f] - o.l[f - 1]));
        o.e = sqrt(o.e);
    };
    auto fresh = [&] {
        One o;
        Patch p = {};
        p.v[42] = p.v[43] = 15;
        p.v[0] = 4;
        p.v[1] = R(7);
        static const int MUL[4] = {1, 1, 1, 1};
        for (int k = 0; k < 4; k++) {
            int *q = p.v + 2 + k * 10;
            q[0] = MUL[k];
            q[1] = 3;
            q[2] = k == 0 ? 25 : k == 1 ? 20 + R(25) : k == 2 ? 0 : R(20);
            q[4] = 22;
            q[7] = 9;
        }
        o.p = p;
        const int b0 = 15 + R(25), l0 = R(25);
        for (int &b : o.b)
            b = b0;
        for (int &l : o.l)
            l = l0;
        return o;
    };
    One top;
    top.e = 1e9;
    const time_t end = time(0) + atoi(a[1]);
    long tries = 0;
    while (time(0) < end) {
        One b;
        b.e = 1e9;
        for (int k = 0; k < 12; k++) {
            One o = fresh();
            rate(o);
            if (o.e < b.e)
                b = o;
        }
        if (const char *g = getenv("START")) {
            b = fresh();
            int k = 0, v, used;
            int *to[4] = {&b.p.v[1], &b.p.v[2], &b.p.v[12], &b.p.v[14]};
            for (; sscanf(g, "%d%n", &v, &used) == 1; g += used, k++)
                if (k < 4)
                    *to[k] = v;
                else if (k < 4 + FC)
                    b.b[k - 4] = v;
                else if (k < 4 + 2 * FC)
                    b.l[k - 4 - FC] = v;
            rate(b);
        }
        for (int idle = 0; idle < (getenv("START") ? 1 << 30 : 260) && time(0) < end; idle++, tries++) {
            One o = b;
            for (int k = 1 + R(2); k--;)
                switch (R(10)) {
                case 0:
                    o.p.v[1] = R(7);
                    break;
                case 1:
                    o.p.v[2] = 1 + R(3);
                    break;
                case 2:
                    o.p.v[12] = 1 + R(3);
                    break;
                case 3:
                    o.p.v[14] = std::min(127, std::max(0, o.p.v[14] + R(13) - 6));
                    break;
                case 4: {
                    int d = R(13) - 6;
                    int *q = R(2) ? o.b : o.l;
                    for (int f = 0; f < FC; f++)
                        q[f] = std::min(127, std::max(0, q[f] + d));
                    break;
                }
                default: {
                    int f = R(FC), *q = R(2) ? o.b : o.l;
                    q[f] = std::min(127, std::max(0, q[f] + R(13) - 6));
                }
                }
            rate(o);
            if (o.e < b.e)
                b = o, idle = 0;
        }
        if (b.e < top.e)
            top = b;
    }
    top.p.v[4] = top.b[FC - 1];
    top.p.v[34] = top.l[FC - 1];
    top.p.v[32] = 15;
    FILE *f = fopen(a[3], "wb");
    if (!f) {
        perror(a[3]);
        return 1;
    }
    for (int i = 0; i < 42; i++)
        fputc(top.p.v[i], f);
    fclose(f);
    printf("%.2f dB away after %ld tries; feedback %d, op 1 mult %d, op 3 mult %d level %d\n", top.e, tries, top.p.v[1],
           top.p.v[2], top.p.v[12], top.p.v[14]);
    for (int q = 0; q < FC; q++) {
        printf("%5.0f Hz: 12%02X 15%02X  %.1f dB\n", AT[q], top.b[q], top.l[q],
               sqrt(one(top.p, q, top.b[q], top.l[q])));
        if (q % 3 == 0) {
            auto v = levels(top.p, q, 0, top.b[q], top.l[q]);
            printf("   want");
            for (double x : want[q][0])
                printf("%4.0f", x);
            printf("\n   have");
            for (double x : v)
                printf("%4.0f", x);
            puts("");
        }
    }
}
