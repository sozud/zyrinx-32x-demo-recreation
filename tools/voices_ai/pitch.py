# pitch by harmonics: every candidate is scored by the strength of its harmonics against the gaps between them; the smoothest strong path wins, so it doesn't jump octaves
import numpy as np

R = 24000
H = 0.005
LO, HI, STEP = 70.0, 420.0, 0.25


def track(x, lo=LO, hi=HI, jump=1.2):
    n = 2048
    hop = int(R * H)
    w = np.hanning(n)
    N = 8192
    T = len(x) // hop + 1
    X = np.pad(x, n // 2)
    fr = np.stack([X[i * hop : i * hop + n] * w for i in range(T)])
    A = np.abs(np.fft.rfft(fr, N))
    L = np.log(A + 1e-3 * A.max())
    L -= np.stack([np.convolve(l, np.ones(121) / 121, "same") for l in L])
    c = lo * 2 ** (np.arange(0, 12 * np.log2(hi / lo), STEP) / 12)
    k = np.arange(1, 13)
    wt = 0.86 ** (k - 1)

    def at(f):
        b = f * N / R
        i = np.clip(b.astype(int), 0, L.shape[1] - 2)
        u = b - i
        return L[:, i] * (1 - u) + L[:, i + 1] * u

    s = sum(q * (at(c * h) - 0.5 * at(c * (h - 0.5)) - 0.5 * at(c * (h + 0.5))) for h, q in zip(k, wt)) / wt.sum()
    D = np.abs(np.arange(len(c))[:, None] - np.arange(len(c))[None]) * STEP
    cost = np.minimum(D * 0.35, 3.0) * jump
    e = np.log(np.sqrt((fr**2).mean(1)) + 1e-9)
    loud = np.clip((e - e.max() + 4.5) / 3, 0, 1)[:, None]
    S = s * loud
    P = np.zeros_like(S, int)
    V = S[0].copy()
    for t in range(1, T):
        q = V[None] - cost
        P[t] = q.argmax(1)
        V = q.max(1) + S[t]
    i = np.zeros(T, int)
    i[-1] = V.argmax()
    for t in range(T - 1, 0, -1):
        i[t - 1] = P[t, i[t]]
    f = c[i]
    v = S[np.arange(T), i]
    return f, v
