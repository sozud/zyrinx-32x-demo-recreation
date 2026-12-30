#!/usr/bin/env python3
"""Lemon's landscape once more, all 425 pictures, the worst first: every point of the map up or down and recoloured wherever that brings the pictures nearer to the tape.
usage: voxel_refit.py [--cameras] [ROUNDS]    changes build/voxel/ and the feet in scenes/voxel.txt. 4 rounds, 4 minutes. After voxel_map.py and voxel_sky.py; tools/assets.py has the whole order
--cameras first moves the cameras, plants and stones too, and changes scenes/voxel.path: those in the repository are better than what it finds.
Held-back pictures are never used. Nothing may grow past the tape's skyline, and points left standing in its sky go back to what they were."""

import sys, os, time

MOVE = "--cameras" in sys.argv
ROUNDS_ = ([int(a) for a in sys.argv[1:] if a != "--cameras"] or [4])[0]
sys.argv = ["tools/voxel_map.py", "--on", "0"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(sys.path[0] + "/..")
src = open("tools/voxel_map.py").read()
src = src[: src.index("\nif ON:\n")].replace("build/voxel_fit.dylib", "build/voxel_fit_refit.dylib")
exec(src)  # its first part: the pictures, the cameras, the masks
b = np.fromfile("build/voxel/map.bin", np.uint8)[4:]
m = b[524:].view("<u2").reshape(MH, MW).copy()
H[:] = (m >> 8) / 4
q0 = b[:384].reshape(128, 3)[m & 127].astype(np.float32)
fog[:] = b[384:524] / 255.0
C[:] = to(q0[..., ::-1])


def view(n):
    out = np.empty((160, 200, 3), np.uint8)
    cell = np.empty((160, 200), np.int32)
    e = L.render(int(n), fp(out), fp(cell))
    return e, out, cell


from scipy.ndimage import distance_transform_edt, gaussian_filter

L.aim.restype = ctypes.c_double
held_ = set(held.tolist())
for n in range(N):  # one brightness for each picture, by its sky
    s_ = np.median(v[n, 8:50, 20:300].reshape(-1, 3), 0).sum()
    g_ = np.clip(SKY.sum() / s_, 0.85, 1.05)
    w = v[n] * g_
    u = to(w + 0.5 * (w - cv2.GaussianBlur(w, (0, 0), 1.0)))
    img[n] = ((u[:, 0::2] + u[:, 1::2]) / 2).clip(0, 255).round().astype(np.uint8).transpose(1, 0, 2)
step = np.float32([1.2, 1.2, 0.6, 0.006, 1.2])
q5 = np.zeros(5, np.float32)
free = np.ones((MH, MW), bool)


def aim(n, starts):  # masks() is looked up when called
    best = None
    for s in starts:
        cam[n] = s
        e = L.aim(int(n), fp(q5), fp(step), 12)
        if best is None or e < best[0]:
            best = (e, cam[n].copy())
    cam[n] = best[1]
    masks(n)
    return best[0]


def paint(use):
    keep = C.copy()
    num, sn = np.empty((MH * MW, 3), np.float32), np.empty(MH * MW, np.float32)
    L.colours(fp(use), len(use), fp(num), fp(sn), f32(40), f32(0.02))
    C[~free] = keep[~free]
    return sn.reshape(MH, MW)


dE = np.empty((MH * MW, 8), np.float32)


def errs(use):
    return np.array([view(n)[0] for n in use])


def between(n, k=1):
    a, b = max(n - k, 0), min(n + k, N - 1)
    return cam[a] + (cam[b] - cam[a]) * ((n - a) / max(b - a, 1))


t0 = time.time()
LG = lambda *a: print("%4.0f s" % (time.time() - t0), *a, flush=True)
OB[:] = [list(o) for o in OB]
SPR = {k: (to(c[0]), c[1]) for k, c in cuts.items()}


def sprite(n, o):  # rows, columns (of 160) and colours of a thing in a picture
    d, a, e, b, f = box(n, o)
    if d < 6.5 or d > 136 or b < 0 or a > 320 or f < 0 or e > 200 or b - a < 2 or f - e < 2:
        return None
    im, al = SPR[o[0]]
    h, w = al.shape
    r = np.arange(max(int(np.ceil(e)), 0), min(int(np.ceil(f)), 200))
    c = np.arange(max(int(a) // 2, 0), min(int(b) // 2 + 1, 160))
    if not len(r) or not len(c):
        return None
    v_ = ((r + 0.5 - e) / (f - e) * h).clip(0, h - 1).astype(int)
    u = (c * 2 + 1 - a) / (b - a) * w
    ok = (u >= 0) & (u < w)
    c = c[ok]
    u = u[ok].astype(int)
    if not len(c):
        return None
    return d, r, c, im[v_[:, None], u[None]], al[v_[:, None], u[None]]


def masks(n):
    m = np.zeros((200, 160), np.uint8)
    for o in OB:
        s = sprite(n, o)
        if s is not None:
            m[np.ix_(s[1], s[2])] |= s[4].astype(np.uint8)
    m = cv2.dilate(m, np.ones((7, 5), np.uint8))
    mask[n] = m.T
    mask[n, :2] = mask[n, -1:] = 1
    mask[n, :, :2] = mask[n, :, 198:] = 1


def things():  # each thing where it matches best, in the pictures that show it large and free
    moved = []
    for o in OB:
        F = []
        for n in range(N):
            d, a, e, b, f = box(n, o)
            if 10 < d < 110 and a > -10 and b < 330 and f < 205 and b - a > 5:
                F.append((d, n))
        F = [n for d, n in sorted(F)[:36:3]]
        if len(F) < 3:
            continue
        V = {
            n: (img[n].transpose(1, 0, 2).astype(np.float32), view(n)[1].transpose(1, 0, 2).astype(np.float32))
            for n in F
        }

        def cost(q):
            t = 0
            w = 0
            for n in F:
                s = sprite(n, [o[0], *q])
                if s is None:
                    t += 60
                    w += 1
                    continue
                _, r, c, im, al = s
                T_, G = V[n]
                i = np.ix_(r, c)
                a1 = np.abs(T_[i] - im).sum(-1).clip(0, 140)[al]
                a0 = np.abs(T_[i] - G[i]).sum(-1).clip(0, 140)[al]
                t += (a1 - 0.6 * a0).mean() if al.any() else 60
                w += 1
            return t / w

        q = np.array(o[1:], float)
        b0 = best = cost(q)
        st = np.array([2.0, 2.0, 1.0])
        for r in range(9):
            got = False
            for j in range(3):
                for s in (-1, 1):
                    k = q.copy()
                    k[j] += s * st[j]
                    e = cost(k)
                    if e < best - 0.05:
                        best, q, got = e, k, True
            if not got:
                st /= 2
        if np.hypot(q[0] - o[1], q[1] - o[2]) < 18:
            moved.append(np.hypot(q[0] - o[1], q[1] - o[2]))
            o[1:] = q.tolist()
    LG("things moved %.2f on average, most %.1f" % (np.mean(moved), max(moved)))


# where the tape's land begins, for the height nothing may pass
GR = np.empty((N, 160, 200), bool)
for n in range(N):
    x = cv2.GaussianBlur(
        v[n] * np.clip(SKY.sum() / np.median(v[n, 8:50, 20:300].reshape(-1, 3), 0).sum(), 0.85, 1.05), (0, 0), 1.0
    )
    GR[n] = (np.abs(x - SKY).sum(-1) > 18).reshape(200, 160, 2).any(-1).T


def cap():
    low = np.empty((N, 160), np.int16)
    for n in range(N):
        g = GR[n] & ~cv2.dilate(mask[n].copy(), np.ones((3, 3), np.uint8)).astype(bool)
        g[:, :5] = 0
        g[:, 196:] = 1
        r = g.argmax(1).astype(float)
        bad = mask[n][:, 20:190].any(1)
        bad[:3] = bad[-2:] = 1
        if (~bad).sum() > 9:
            r[bad] = np.minimum(np.interp(np.where(bad)[0], np.where(~bad)[0], r[~bad]), r[bad]) - 3
        low[n] = r - 3
    low[:, :3] = low[:, -3:] = -1
    m = np.full((MH, MW), 62, np.float32)
    u = np.arange(N).astype(np.int32)
    L.hull(fp(u), N, fp(low), fp(m), 100)
    m = m.clip(2)
    return np.maximum(m, cv2.erode(m, np.ones((3, 3))))


def heights(use, rounds, lam, most):
    use = np.array([n for n in use if n not in held_], np.int32)
    for r in range(rounds):
        nb = [np.roll(H, s, a) for s, a in ((1, 0), (-1, 0), (1, 1), (-1, 1))]
        med = np.median(np.stack(nb + [H]), 0)
        g = cv2.GaussianBlur(H, (0, 0), 1.0)
        s1, s2 = rng.choice([0.25, 0.5, 1.0, 2.0, 4.0], 2)
        W = (
            np.stack([nb[r % 4], nb[(r + 1) % 4], nb[(r + 2) % 4], med, g, (H + g) / 2, H + s1, H - s2], -1)
            .clip(0, 63.75)
            .astype(np.float32)
        )
        W = np.minimum(W, np.maximum(most + 0.5, H)[..., None])
        L.changeTo(fp(use), len(use), fp(W), 8, fp(dE))
        E = dE.reshape(MH, MW, 8).copy()
        Q = np.stack(nb)
        ro = lambda h: (np.minimum(abs(h - Q), 6) + 0.1 * abs(h - Q)).sum(0)
        r0 = ro(H)
        for k in range(8):
            E[..., k] += lam * (ro(W[..., k]) - r0)
        E[..., 3] -= np.where(np.abs(H - med) > 5, 100.0, 0.0)
        b_ = E.argmin(-1)
        qq = np.take_along_axis(E, b_[..., None], -1)[..., 0]
        go = (qq < -2) & (rng.random(H.shape) < 0.6)
        H[go] = np.take_along_axis(W, b_[..., None], -1)[..., 0][go]
        if r % 2 == 0:
            paint(use)


def clip():  # only single points that stand out come down
    med = np.median(np.stack([np.roll(H, (a, b), (0, 1)) for a in (-2, -1, 0, 1, 2) for b in (-2, -1, 0, 1, 2)]), 0)
    s = (H > most + 0.5) & (H > med + 2.5)
    H[s] = np.maximum(np.minimum(most, H), med)[s]
    LG("spikes", s.sum())


[masks(n) for n in range(N)]
alln = range(N)
hl = sorted(held_)


def rep(w):
    e = errs(alln)
    LG(
        w,
        "%.3f held %.3f worst half seconds" % (e.mean(), e[hl].mean()),
        sorted([(round(float(e[(T >= s) & (T < s + 0.5)].mean()), 1), float(s)) for s in np.arange(259, 277.5, 0.5)])[
            -5:
        ],
    )


rep("start")
[masks(n) for n in alln]
most = cap()
clip()
paint(np.array([n for n in alln if n not in held_], np.int32))
rep("capped")
for r in range(ROUNDS_):
    e = errs(alln)
    order = np.argsort(-e)
    todo = order if r % 2 == 0 else order[: N // 2]  # the worst first
    if MOVE:
        for n in todo:
            if T[n] < 277.1:
                aim(n, [cam[n].copy(), between(n), between(n, 3)] if r < 2 else [cam[n].copy(), between(n)])
        LG("cameras")
        things()
    [masks(n) for n in alln]
    most = cap()
    clip()
    ex = np.concatenate([np.arange(N), order[: N // 3]])
    ex = ex[T[ex] < 277.1]
    heights(ex, 12, (14, 11, 9, 7, 6, 6)[min(r, 5)], most)
    rep("round %d" % r)
nm = "voxel"
before = np.fromfile("build/voxel/map.bin", np.uint8)
d = dict(cam=cam.copy(), obn=[o[0] for o in OB], obq=np.array([o[1:] for o in OB]))
c = rgb(C)[..., ::-1]
seen = np.zeros(MH * MW)
for n in range(N):
    cam[n] = d["cam"][n]
    k = view(n)[2]
    k, m_ = np.unique(k[k >= 0], return_counts=True)
    seen[k] += np.minimum(m_, 20)
w = np.minimum(seen, 60)
r2 = np.random.default_rng(3)
smp = np.vstack(
    [c.reshape(-1, 3)[r2.choice(MH * MW, 60000, p=w / w.sum())]]
    + [x[0][x[1]][r2.integers(0, x[1].sum(), 2500)][:, ::-1] for x in cuts.values()]
).astype(np.float32)
pal = kmeans2(smp, 128, iter=25, minit="++", seed=4)[0].clip(0, 255)
near = lambda P: np.concatenate(
    [((P[a : a + 65536, None] - pal[None]) ** 2).sum(-1).argmin(1) for a in range(0, len(P), 65536)]
).astype(np.uint8)
h = np.round(H * 4).clip(0, 255).astype(np.uint16)
open(f"build/{nm}/map.bin", "wb").write(
    b"VOXL"
    + pal.round().astype(np.uint8).tobytes()
    + (fog * 255).round().astype(np.uint8).tobytes()
    + (h << 8 | near(c.reshape(-1, 3)).reshape(MH, MW)).astype("<u2").tobytes()
)
for k, (im, al) in cuts.items():
    open(f"build/{nm}/{k}.bin", "wb").write(
        b"VOXP"
        + np.array(al.shape[::-1], "<u2").tobytes()
        + np.where(al.ravel(), near(im[..., ::-1].reshape(-1, 3)), 255).astype(np.uint8).tobytes()
    )
q = p.copy()
cc = d["cam"]
q[:, 1], q[:, 3], q[:, 2] = cc[:, 0], cc[:, 1], cc[:, 2]
q[:, 4] = np.degrees(cc[:, 3])
q[:, 5] = np.degrees((cc[:, 4] - 100) / 212)
lines = open("scenes/voxel.path").read().split("\n")
rows = [j for j, l in enumerate(lines) if l.strip() and not l.startswith("#")]
for n in range(N):
    lines[rows[n]] = " ".join(
        [lines[rows[n]].split()[0]] + ["%.3f" % x for x in q[n, 1:6]] + lines[rows[n]].split()[6:]
    )
if MOVE:
    open(f"scenes/{nm}.path", "w").write("\n".join(lines))
it = iter(zip(d["obn"], d["obq"]))


def th(m):
    a, (x, z, y) = next(it)
    assert a == m[1]
    return "thing %s %.1f %.1f %.2f   # %.2f" % (a, x, z, y - h[int(z) % MH, int(x) % MW] / 4, y)


t = (
    re.sub(r"^thing (\S+) (\S+) (\S+) \S+ *# (\S+)", th, scene, flags=re.M)
    .replace("build/voxel/", f"build/{nm}/")
    .replace("voxel.path", nm + ".path")
)
open(f"scenes/{nm}.txt", "w").write(t)
print("written", nm)
# points in the tape's sky go back
ob = before
o = ob[528:].view("<u2").reshape(MH, MW)
nb = np.fromfile("build/voxel/map.bin", np.uint8)
pn = nb[4:388].reshape(128, 3).astype(int)
po = ob[4:388].reshape(128, 3).astype(int)
to_ = np.array([((pn - c) ** 2 @ np.array([3, 6, 1])).argmin() for c in po])
conv = ((o >> 8) << 8 | to_[o & 127]).astype("<u2")
m = nb[528:].view("<u2").reshape(MH, MW).copy()
sky = np.empty((N, 160, 200), bool)
for n in range(N):
    x = cv2.GaussianBlur(
        v[n] * np.clip(SKY.sum() / np.median(v[n, 8:50, 20:300].reshape(-1, 3), 0).sum(), 0.85, 1.05), (0, 0), 1.0
    )
    sky[n] = (np.abs(x - SKY).sum(-1) <= 24).reshape(200, 160, 2).all(-1).T
sky[:, :3] = sky[:, 3:4]
sky[:, -3:] = sky[:, -4:-3]  # the tape's own dark border
for r in range(4):
    H[:] = (m >> 8) / 4
    inn = np.zeros(MH * MW)
    out = np.zeros(MH * MW)
    for n in range(N):
        k = view(n)[2]
        g = k >= 0
        s = sky[n]
        inn += np.bincount(k[g & s], minlength=MH * MW)
        out += np.bincount(k[g & ~s], minlength=MH * MW)
    bad = ((inn > 12) & (inn > 1.5 * out)).reshape(MH, MW) & ((m >> 8).astype(int) > (o >> 8).astype(int) + 2)
    print(
        "round", r, "points in the sky", bad.sum(), "of which lifted a lot", ((m >> 8).astype(int) - (o >> 8))[bad][:12]
    )
    if not bad.any():
        break
    m[bad] = conv[bad]
nb[528:] = np.frombuffer(m.tobytes(), np.uint8)
nb.tofile("build/voxel/map.bin")
