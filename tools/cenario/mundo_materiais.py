#!/usr/bin/env python3
# CTR Renaissance - materiais próprios do mundo reconstruído (pintura procedural, estilo cartoon esculpido).
# Uso: mundo_materiais.py <pasta>    grava NN_b.png (cor + altura), NN_n.png (normal xy, rugosidade, oclusão), NN_f.png (folhagem)
# Tudo sai de sementes fixas; nenhuma imagem de terceiros. Todos os materiais repetem sem emenda.
import os, sys
import numpy as np
import cv2
from scipy.spatial import cKDTree

N = 1024
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
fy, fx = np.meshgrid(np.fft.fftfreq(N) * N, np.fft.fftfreq(N) * N, indexing="ij")
Y, X = np.meshgrid(np.arange(N) / N, np.arange(N) / N, indexing="ij")


def ns(seed, beta=1.6, lo=1, hi=400, ax=1.0, ay=1.0):
    """Tileable 1/f noise, zero mean, unit deviation; ax/ay > 1 stretch it along that axis."""
    r = np.random.default_rng(seed)
    k = np.hypot(fx * ax, fy * ay)
    k[0, 0] = 1
    a = np.where((k >= lo) & (k <= hi), k ** -beta, 0)
    n = np.fft.ifft2(np.fft.fft2(r.standard_normal((N, N))) * a).real
    return (n - n.mean()) / n.std()


def cells(seed, n, sx=1.0, sy=1.0, warp=None):
    """Tileable Worley: distance to the 1st and 2nd point, id of the 1st."""
    r = np.random.default_rng(seed)
    p = r.random((n, 2)) * [sx, sy]
    x, y = X * sx, Y * sy
    if warp is not None:
        x, y = x + warp[0], y + warp[1]
    d, i = cKDTree(p, boxsize=[sx, sy]).query(np.stack([x % sx, y % sy], -1).reshape(-1, 2), k=2)
    s = np.sqrt(sx * sy / n)
    return d[:, 0].reshape(N, N) / s, d[:, 1].reshape(N, N) / s, i[:, 0].reshape(N, N), r


def blur(a, s):
    p = int(s * 4) + 2
    return cv2.GaussianBlur(np.pad(a, [(p, p), (p, p)] + [(0, 0)] * (a.ndim - 2), mode="wrap").astype(np.float32), (0, 0), s)[p:-p, p:-p]


def st(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ramp(t, *cs):
    t = np.clip(t, 0, 1)[..., None] * (len(cs) - 1)
    i = np.clip(t.astype(int), 0, len(cs) - 2)
    c = np.array(cs, float)
    f = t - i
    return c[i[..., 0]] * (1 - f) + c[i[..., 0] + 1] * f


def save(k, col, h, rough, strength, cav=0.35):
    """Hand-painted finish: crevices darker and warmer, crests lighter."""
    h = h.astype(np.float32)
    c1, c2 = h - blur(h, 3), h - blur(h, 14)
    e = np.clip(c1 / (c1.std() * 3 + 1e-6), -1, 1) * 0.5 + np.clip(c2 / (c2.std() * 3 + 1e-6), -1, 1) * 0.5
    col = np.clip(col, 0, 1) * (1 + cav * e[..., None] * np.array([0.9, 1.0, 1.1]))
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    L = np.sqrt(gx ** 2 + gy ** 2 + 1)
    ao = np.clip(1 + np.minimum(e, 0) * 0.55, 0.3, 1)
    hn = np.clip((h - np.percentile(h, 1)) / (np.percentile(h, 99) - np.percentile(h, 1) + 1e-6), 0, 1)
    b = np.dstack([np.clip(col, 0, 1), hn])
    n = np.dstack([-gx / L * 0.5 + 0.5, -gy / L * 0.5 + 0.5, np.clip(rough, 0.05, 1) * np.ones((N, N)), ao])
    for s, a in (("b", b), ("n", n)):
        cv2.imwrite("%s/%02d_%s.png" % (out, k, s), (a[..., [2, 1, 0, 3]] * 255 + 0.5).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 4])


# strokes: thousands of tapered blades, painted from the lowest to the highest
def strokes(seed, n, length, width, angle, spread, dark, light, tip):
    r = np.random.default_rng(seed)
    S = 2
    col = np.tile(np.array(dark, np.float32) * 0.55, (N * S, N * S, 1))
    hgt = np.zeros((N * S, N * S), np.float32)
    for i in range(n):
        t = i / n
        p = r.random(2) * N * S
        a = angle + r.normal() * spread
        L = length * S * r.uniform(0.6, 1.3)
        w = width * S * r.uniform(0.7, 1.3)
        d = np.array([np.cos(a), np.sin(a)])
        q = np.array([-d[1], d[0]])
        bend = q * L * r.normal() * 0.18
        mid = p + d * L * 0.5 + bend * 0.5
        end = p + d * L + bend
        g = np.clip(r.normal(0.5, 0.22), 0, 1)
        c = (np.array(dark) * (1 - g) + np.array(light) * g) * (0.62 + 0.45 * t)
        poly = np.array([p - q * w * 0.5, mid - q * w * 0.45, end, mid + q * w * 0.45, p + q * w * 0.5])
        half = np.array([mid - q * w * 0.40, end, mid + q * w * 0.10])
        lo, hi = poly.min(0), poly.max(0)
        for ox in ((0, -N * S) if hi[0] >= N * S else ((0, N * S) if lo[0] < 0 else (0,))):
            for oy in ((0, -N * S) if hi[1] >= N * S else ((0, N * S) if lo[1] < 0 else (0,))):
                P = np.round((poly + [ox, oy]) * 16).astype(np.int32)
                cv2.fillPoly(col, [P], tuple(float(x) for x in c), cv2.LINE_AA, 4)
                cv2.fillPoly(hgt, [P], float(t + 0.1 * g), cv2.LINE_AA, 4)
                cv2.fillPoly(col, [np.round((half + [ox, oy]) * 16).astype(np.int32)], tuple(float(x) for x in np.clip(c * 1.12 + np.array(tip) * 0.10, 0, 1)), cv2.LINE_AA, 4)
    return cv2.resize(col, (N, N), interpolation=cv2.INTER_AREA), cv2.resize(hgt, (N, N), interpolation=cv2.INTER_AREA)


rgb = lambda *c: tuple(x / 255 for x in c)

# 0 sand: wind ripples, soft mounds, few pebbles
w = ns(1, 2.2, 1, 12) * 0.035
rip = 0.5 + 0.5 * np.sin(2 * np.pi * (Y * 13 + X * 2 + w * 9 + ns(2, 2.0, 2, 30) * 0.10))
rip = rip ** 1.5 * st(-0.6, 0.9, ns(3, 2.2, 1, 8))
m = ns(4, 2.0, 1, 20)
g = ns(5, 0.3, 90, 500)
d1, d2, ci, r = cells(6, 420)
rad = r.random(420)[ci]
peb = st(0.0, 0.10, (0.06 + 0.13 * rad) - d1) * (rad > 0.90)
h = m * 0.16 + rip * 0.38 + g * 0.045 + peb * 0.75
col = ramp(0.45 + m * 0.10 + rip * 0.15 + g * 0.045, rgb(170, 120, 74), rgb(206, 158, 102), rgb(230, 188, 130), rgb(248, 218, 168))
col = col * (1 - peb[..., None]) + ramp(r.random(420)[ci], rgb(140, 100, 66), rgb(186, 150, 108), rgb(160, 112, 74)) * peb[..., None]
save(0, col, h, 0.86 - 0.05 * rip, 5.0, 0.28)

# 1 lawn: short blades seen from above, in every direction
c, hh = strokes(11, 26000, 34, 7.5, 0, 9.0, rgb(52, 92, 14), rgb(126, 176, 34), rgb(220, 240, 90))
v = ns(12, 2.0, 1, 14)[..., None]
save(1, c * (1 + v * 0.10) + np.array([0.03, 0.01, 0]) * np.clip(v, 0, 2), hh * 2.2 + ns(13, 2, 1, 20) * 0.10, 0.80, 2.6, 0.30)

# 2 and 3 sandstone: layered grain, chipped blocks, hairline cracks (2 cream, 3 baked red-brown)
for k, seed, cs in ((2, 21, (rgb(122, 100, 76), rgb(172, 146, 112), rgb(204, 180, 144), rgb(230, 212, 180))),
                    (3, 41, (rgb(92, 48, 24), rgb(146, 82, 42), rgb(182, 112, 62), rgb(212, 148, 92)))):
    warp = (ns(seed, 2.0, 1, 30) * 0.03, ns(seed + 1, 2.0, 1, 30) * 0.02)
    lam = ns(seed + 2, 1.7, 1, 90, ax=4.0, ay=1.0)  # long along x, only a hint of it
    lam2 = ns(seed + 3, 1.25, 2, 420)  # chipped grain, no direction
    d1, d2, ci, r = cells(seed + 4, 110, 1.0, 4.4, warp)
    crack = 1 - (1 - st(0.0, 0.06, d2 - d1)) * st(-0.4, 0.9, ns(seed + 9, 2, 1, 8))
    tone = r.random(200)[ci]
    f1, f2, _, _ = cells(seed + 5, 700, 1.0, 1.8, warp)
    chip = st(0.0, 0.25, f2 - f1)
    pit = np.clip(ns(seed + 6, 0.8, 30, 200) - 1.6, 0, 1)
    h = lam * 0.30 + lam2 * 0.34 + (crack - 1) * 0.8 + (tone - 0.5) * 0.7 + chip * 0.34 + ns(seed + 7, 0.6, 60, 500) * 0.07 - pit * 0.6
    t = 0.52 + lam * 0.075 + (tone - 0.5) * 0.20 + lam2 * 0.075 - pit * 0.25 + ns(seed + 8, 2, 1, 10) * 0.05
    save(k, ramp(t, *cs) * (0.74 + 0.26 * crack[..., None]), h, 0.84 - 0.04 * lam, 2.4, 0.34)

# 4 one plank: u along the board, v across it
warp = ns(61, 2.2, 1, 10, ax=3, ay=1) * 0.05
gr = ns(62, 1.0, 3, 420, ax=26, ay=1)
ring = 0.5 + 0.5 * np.sin(2 * np.pi * (Y * 7 + warp * 7 + ns(63, 2.0, 1, 9, ax=2.5) * 0.35))
r = np.random.default_rng(64)
knot = np.zeros((N, N))
for _ in range(4):
    cx, cy, s = r.random(), r.uniform(0.2, 0.8), r.uniform(0.018, 0.034)
    dx = (X - cx + 0.5) % 1 - 0.5
    e = np.sqrt((dx / 1.9) ** 2 + (Y - cy) ** 2) / s
    knot = np.maximum(knot, np.exp(-(e / 1.1) ** 2))
    ring = ring * (1 - np.exp(-(e / 3.2) ** 2)) + (0.5 + 0.5 * np.sin(e * 5)) * np.exp(-(e / 3.2) ** 2)
split = np.clip(ns(65, 1.2, 4, 160, ax=40, ay=1) - 1.7, 0, 1)
h = gr * 0.20 + ring * 0.45 - knot * 0.4 - split * 1.8
save(4, ramp(0.5 + gr * 0.10 + (ring - 0.5) * 0.34 - knot * 0.5 - split * 0.6, rgb(70, 42, 24), rgb(128, 84, 48), rgb(172, 122, 74), rgb(212, 166, 112)), h, 0.72, 2.6, 0.30)

# 5 log: grain along v, deep furrows
gr = ns(71, 1.0, 2, 420, ax=1, ay=22)
fu = np.clip(ns(72, 1.5, 3, 60, ax=1, ay=12) - 0.7, 0, 2)
h = gr * 0.24 - fu * 1.1 + ns(73, 1.0, 40, 400) * 0.05
save(5, ramp(0.52 + gr * 0.12 - fu * 0.28, rgb(66, 36, 20), rgb(122, 74, 42), rgb(164, 108, 64), rgb(204, 150, 98)), h, 0.78, 2.6, 0.32)

# 6 palm bark: overlapping ring scars with torn fibres
row = Y * 7 + ns(81, 2.0, 1, 8) * 0.06 + 0.10 * np.abs(np.sin(X * np.pi * 6))
f = row % 1.0
fib = ns(82, 0.9, 6, 420, ax=1, ay=8)
h = f ** 1.8 * 1.7 + fib * 0.17 - np.clip(ns(83, 1.4, 5, 60, ax=1, ay=5) - 1.0, 0, 1) * 0.6
save(6, ramp(0.30 + f * 0.42 + fib * 0.08, rgb(74, 46, 22), rgb(136, 92, 44), rgb(186, 138, 72), rgb(224, 184, 112)), h, 0.82, 3.2, 0.34)

# 7 turf hanging over the cliffs: long blades falling down (image down = world down), upper over lower
c, hh = strokes(91, 15000, 88, 11, np.pi / 2, 0.24, rgb(46, 88, 14), rgb(130, 178, 36), rgb(226, 244, 96))
save(7, c * (1 + ns(92, 2.0, 1, 12)[..., None] * 0.12), hh * 2.4 + ns(93, 2, 1, 14) * 0.25, 0.78, 2.6, 0.30)

# 8 shore: rounded pebbles in sand
d1, d2, ci, r = cells(101, 900, warp=(ns(102, 2, 2, 40) * 0.006, ns(103, 2, 2, 40) * 0.006))
sz = r.uniform(0.2, 1.0, 900)[ci]
on = sz > 0.45
p = np.sqrt(np.clip(1 - (d1 / (0.18 + 0.36 * sz)) ** 2, 0, 1)) * on
c = ramp(r.random(900)[ci], rgb(112, 92, 74), rgb(168, 140, 108), rgb(206, 184, 150), rgb(150, 98, 66), rgb(188, 176, 160))
g = ns(104, 0.4, 80, 500)
sand = ramp(0.45 + ns(105, 2, 1, 20) * 0.1 + g * 0.05, rgb(160, 104, 52), rgb(205, 150, 82), rgb(232, 188, 118))
k8 = st(0.0, 0.25, p)[..., None]
save(8, sand * (1 - k8) * (0.7 + 0.3 * st(0.3, 0.9, d1)[..., None]) + c * (0.82 + ns(106, 1, 20, 300)[..., None] * 0.05) * k8, p * 1.3 + g * 0.03, 0.80 - 0.18 * p, 3.6, 0.22)

# 9 dark weathered boards (old bridge): like 4, greyer, more splits
gr = ns(111, 1.0, 3, 420, ax=24, ay=1)
split = np.clip(ns(112, 1.2, 3, 120, ax=30, ay=1) - 1.3, 0, 1)
ring = 0.5 + 0.5 * np.sin(2 * np.pi * (Y * 6 + ns(113, 2.0, 1, 9, ax=2.5) * 0.5))
save(9, ramp(0.5 + gr * 0.12 + (ring - 0.5) * 0.28 - split * 0.7, rgb(58, 42, 30), rgb(112, 86, 60), rgb(156, 126, 88), rgb(204, 178, 134)), gr * 0.24 + ring * 0.4 - split * 2.0, 0.78, 2.8, 0.32)

# 12 water: tileable waves (normal); alpha of the colour = foam pattern
h = ns(121, 1.7, 2, 60) * 0.7 + 0.8 * (1 - np.abs(ns(122, 1.9, 2, 40))) + ns(123, 1.0, 40, 200) * 0.08
gx, gy = np.roll(h, -1, 1) - np.roll(h, 1, 1), np.roll(h, -1, 0) - np.roll(h, 1, 0)
s = 0.30 / max(gx.std(), gy.std())
d1, d2, _, _ = cells(124, 240, warp=(ns(125, 2, 1, 30) * 0.03, ns(126, 2, 1, 30) * 0.03))
f1, f2, _, _ = cells(127, 1500, warp=(ns(128, 2, 2, 60) * 0.01, ns(129, 2, 2, 60) * 0.01))
foam = np.clip(1 - st(0.02, 0.42, d2 - d1), 0, 1) * 0.75 + np.clip(1 - st(0.02, 0.5, f2 - f1), 0, 1) * 0.4
foam = np.clip(foam * (0.65 + 0.3 * ns(130, 2, 1, 10)), 0, 1)
cv2.imwrite(out + "/12_b.png", (np.dstack([np.full((N, N, 3), 0.5), foam]) * 255).astype(np.uint8))
nn = np.dstack([np.full((N, N), 0.2), np.clip(gy * s + 0.5, 0, 1), np.clip(gx * s + 0.5, 0, 1), np.ones((N, N))])
cv2.imwrite(out + "/12_n.png", (nn * 255).astype(np.uint8))

# ------------------------------------------------------------------ foliage (512, colour + cut-out)
M = 1536
F = 512


class Leafs:
    def __init__(s, seed):
        s.c = np.zeros((M, M, 3), np.float32)
        s.a = np.zeros((M, M), np.float32)
        s.r = np.random.default_rng(seed)

    def leaf(s, p, ang, L, w, dark, light, bend=0.0, fold=True, belly=0.4, n=12, notch=0.0):
        """One leaf from p, direction ang (0 = up): two halves of different light, midrib, soft gradient."""
        t = np.linspace(0, 1, n)
        a = ang + bend * t
        cx = p[0] + np.cumsum(np.r_[0, np.sin((a[1:] + a[:-1]) / 2)]) * L / (n - 1)
        cy = p[1] - np.cumsum(np.r_[0, np.cos((a[1:] + a[:-1]) / 2)]) * L / (n - 1)
        prof = np.sin(np.pi * t ** belly) ** 0.85 * w * 0.5
        if notch:
            prof = prof * (1 - notch * (np.arange(n) % 2))
        nx, ny = np.cos(a), np.sin(a)
        g = s.r.uniform(0, 1)
        base = np.array(dark) * (1 - g) + np.array(light) * g
        for k in range(n - 1):
            for sd in (-1, 1):
                q = np.array([[cx[k], cy[k]], [cx[k + 1], cy[k + 1]], [cx[k + 1] + sd * nx[k + 1] * prof[k + 1], cy[k + 1] + sd * ny[k + 1] * prof[k + 1]],
                              [cx[k] + sd * nx[k] * prof[k], cy[k] + sd * ny[k] * prof[k]]])
                c = base * (0.66 + 0.46 * t[k]) * ((1.10 if sd > 0 else 0.86) if fold else 1.0)
                P = np.round(q * 16).astype(np.int32)
                cv2.fillPoly(s.c, [P], tuple(float(x) for x in np.clip(c, 0, 1)), cv2.LINE_8, 4)
                cv2.fillPoly(s.a, [P], 1.0, cv2.LINE_8, 4)
        if fold:
            pts = np.round(np.stack([cx, cy], 1) * 16).astype(np.int32)
            cv2.polylines(s.c, [pts], False, tuple(float(x) for x in np.clip(base * 1.35 + 0.04, 0, 1)), max(1, int(w * 0.05)), cv2.LINE_AA, 4)

    def save(s, k):
        a = cv2.resize(s.a, (F, F), interpolation=cv2.INTER_AREA)
        c = cv2.resize(s.c * s.a[..., None], (F, F), interpolation=cv2.INTER_AREA) / np.maximum(a, 1e-3)[..., None]
        ok = a > 0.2
        _, lab = cv2.distanceTransformWithLabels((~ok).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        lut = np.zeros((lab.max() + 1, 3), np.float32)
        lut[lab[ok]] = c[ok]
        c = np.where(ok[..., None], c, lut[lab])
        a[0], a[-1], a[:, 0], a[:, -1] = 0, 0, 0, 0
        cv2.imwrite("%s/%02d_f.png" % (out, k), (np.clip(np.dstack([c[..., ::-1], a]), 0, 1) * 255 + 0.5).astype(np.uint8))


GD, GL = rgb(48, 92, 16), rgb(142, 188, 44)
# 0 grass tuft, root at the bottom
f = Leafs(200)
for i in range(46):
    x = f.r.normal(0.5, 0.13)
    f.leaf((x * M, M * 0.995), (x - 0.5) * 1.5 + f.r.normal() * 0.18, M * f.r.uniform(0.45, 0.97), M * 0.040, GD, GL, f.r.normal() * 0.55, False, 0.30)
f.save(0)
# 1 palm frond, stem at the bottom
f = Leafs(201)
for i in range(92):
    t = i / 92
    y = M * (0.93 - 0.88 * t)
    for sd in (-1, 1):
        L = M * 0.47 * np.sin(np.pi * (0.10 + 0.86 * t)) ** 0.6
        f.leaf((M * 0.5, y), sd * (1.25 - 0.75 * t) + f.r.normal() * 0.04, L, M * 0.030, rgb(56, 104, 18), rgb(156, 196, 46), sd * 0.35, True, 0.35, 8)
f.leaf((M * 0.5, M), 0, M * 0.97, M * 0.030, rgb(150, 156, 60), rgb(186, 182, 84), 0, False, 0.25)
f.save(1)
# 2 fern frond
f = Leafs(202)
for i in range(21):
    t = i / 21
    y = M * (0.92 - 0.86 * t)
    for sd in (-1, 1):
        L = M * 0.47 * (1 - t) ** 0.72 * min(1, 0.45 + t * 5) * f.r.uniform(0.93, 1.05)
        f.leaf((M * 0.5, y), sd * (1.30 - 0.50 * t) + f.r.normal() * 0.04, L, M * 0.052 * (1 - 0.55 * t), rgb(40, 92, 22), rgb(124, 184, 48), sd * 0.22, True, 0.32, 22, 0.16)
f.leaf((M * 0.5, M), 0, M * 0.96, M * 0.014, rgb(96, 120, 40), rgb(120, 140, 50), 0, False, 0.25)
f.save(2)
# 3 banana leaf, torn edges
f = Leafs(203)
f.leaf((M * 0.5, M), 0, M * 0.98, M * 0.62, rgb(74, 138, 30), rgb(110, 176, 44), 0, True, 0.62, 60, 0.10)
for i in range(70):
    y = M * (0.93 - 0.84 * i / 70)
    for sd in (-1, 1):
        q = np.array([[M * 0.5, y], [M * (0.5 + sd * 0.30), y - M * 0.09]])
        cv2.line(f.c, tuple(int(v) for v in q[0]), tuple(int(v) for v in q[1]), tuple(float(x) for x in np.array(rgb(70, 130, 30)) * f.r.uniform(0.85, 1.35)), int(M * 0.004), cv2.LINE_AA)
for i in range(9):
    y, sd = M * f.r.uniform(0.2, 0.8), f.r.choice([-1, 1])
    cv2.fillPoly(f.a, [np.array([[M * 0.5 + sd * M * 0.08, y], [M * 0.5 + sd * M * 0.36, y - M * 0.13], [M * 0.5 + sd * M * 0.36, y - M * 0.09]], np.int32)], 0.0)
f.save(3)
# 4 hanging vine (root at the top)
f = Leafs(204)
for s0 in range(5):
    x, ph = M * (0.14 + 0.18 * s0), f.r.random() * 6
    end = f.r.uniform(0.62, 0.98)
    for i in range(int(46 * end)):
        y = M * i / 46
        xx = x + np.sin(y / M * 7 + ph) * M * 0.035
        cv2.circle(f.c, (int(xx), int(y)), int(M * 0.0045), rgb(84, 70, 30), -1)
        cv2.circle(f.a, (int(xx), int(y)), int(M * 0.0045), 1.0, -1)
        for sd in (-1, 1):
            f.leaf((xx, y), np.pi + sd * f.r.uniform(0.6, 1.4), M * f.r.uniform(0.055, 0.092), M * 0.050, GD, GL, 0, True, 0.62, 8)
f.save(4)
# 5 bush: cluster of pointed leaves
f = Leafs(205)
for i in range(330):
    a, d = f.r.random() * 2 * np.pi, f.r.random() ** 0.55 * 0.37
    t = i / 330
    f.leaf((M * (0.5 + np.cos(a) * d), M * (0.52 + np.sin(a) * d)), np.arctan2(np.cos(a), -np.sin(a)) + f.r.normal() * 0.7, M * f.r.uniform(0.09, 0.15), M * 0.058,
           np.array(rgb(34, 76, 18)) * (0.7 + 0.5 * t), np.array(rgb(120, 172, 46)) * (0.7 + 0.5 * t), 0, True, 0.55, 8)
f.save(5)
# 6 hibiscus and leaves
f = Leafs(206)
for i in range(150):
    a, d = f.r.random() * 2 * np.pi, f.r.random() ** 0.6 * 0.36
    f.leaf((M * (0.5 + np.cos(a) * d), M * (0.52 + np.sin(a) * d)), np.arctan2(np.cos(a), -np.sin(a)) + f.r.normal() * 0.6, M * 0.15, M * 0.075, rgb(36, 84, 22), rgb(98, 152, 44), 0, True, 0.6, 8)
for i in range(13):
    p = np.array([f.r.uniform(0.2, 0.8), f.r.uniform(0.2, 0.82)]) * M
    pal = [(rgb(206, 38, 52), rgb(255, 98, 96)), (rgb(228, 78, 128), rgb(255, 162, 190)), (rgb(236, 150, 28), rgb(255, 214, 92))][i % 3]
    a0 = f.r.random() * 6
    for j in range(5):
        f.leaf(p, a0 + j * 2 * np.pi / 5, M * 0.080, M * 0.085, *pal, 0, True, 0.75, 8)
    cv2.circle(f.c, tuple(int(v) for v in p), int(M * 0.013), rgb(255, 232, 130), -1, cv2.LINE_AA)
f.save(6)
# 7 fringe of grass falling over an edge (root at the top)
f = Leafs(207)
for i in range(120):
    f.leaf((M * f.r.uniform(0.04, 0.96), -M * 0.01), np.pi + f.r.normal() * 0.13, M * f.r.uniform(0.35, 0.96), M * 0.046, GD, GL, f.r.normal() * 0.25, False, 0.28)
f.save(7)
# 8 dry beach grass
f = Leafs(208)
for i in range(40):
    x = f.r.normal(0.5, 0.08)
    f.leaf((x * M, M * 0.995), (x - 0.5) * 3.2 + f.r.normal() * 0.25, M * f.r.uniform(0.5, 0.98), M * 0.022, rgb(128, 116, 44), rgb(216, 200, 110), f.r.normal() * 0.8, False, 0.28)
f.save(8)
# 9 wild flowers: stems and round blooms of four colours
f = Leafs(209)
for i in range(34):
    x = f.r.normal(0.5, 0.15)
    f.leaf((x * M, M * 0.995), (x - 0.5) * 1.8 + f.r.normal() * 0.25, M * f.r.uniform(0.25, 0.60), M * 0.036, GD, GL, f.r.normal() * 0.5, False, 0.30)
PAL = [(rgb(226, 62, 128), rgb(255, 150, 196)), (rgb(240, 150, 20), rgb(255, 218, 80)), (rgb(150, 84, 214), rgb(212, 164, 255)), (rgb(226, 222, 236), rgb(255, 255, 255)), (rgb(222, 44, 48), rgb(255, 116, 92))]
for i in range(17):
    x, y = f.r.uniform(0.10, 0.90), f.r.uniform(0.09, 0.58)
    b = np.array([0.5 + (x - 0.5) * 0.35, 0.995])
    d = np.array([x, y]) - b
    f.leaf(b * M, np.arctan2(d[0], -d[1]), np.hypot(*d) * M, M * 0.017, GD, GL, 0, False, 0.2)
    c = np.array([x, y]) * M
    pal, R0, a0, m = PAL[i % 5], M * f.r.uniform(0.058, 0.086), f.r.random() * 6, 6 if i % 2 else 5
    for j in range(m):
        f.leaf(c, a0 + j * 2 * np.pi / m, R0, R0 * 0.86, *pal, 0, True, 0.80, 9)
    cv2.circle(f.c, tuple(int(v) for v in c), int(R0 * 0.24), rgb(255, 214, 70) if i % 5 != 1 else rgb(150, 80, 20), -1, cv2.LINE_AA)
f.save(9)
# 10 split leaf (monstera), stem at the bottom
f = Leafs(210)
f.leaf((M * 0.5, M), 0, M * 0.34, M * 0.030, rgb(80, 120, 40), rgb(104, 146, 50), 0, False, 0.25)
f.leaf((M * 0.5, M * 0.80), 0, M * 0.76, M * 0.86, rgb(34, 104, 34), rgb(58, 146, 44), 0, True, 0.70, 40)
for i in range(8):
    y = M * (0.70 - 0.075 * i)
    for sd in (-1, 1):
        o = np.array([M * 0.5, y])
        e = o + np.array([sd * M * 0.46, -M * 0.13])
        cv2.line(f.c, tuple(int(v) for v in o), tuple(int(v) for v in e), rgb(74, 150, 54), int(M * 0.005), cv2.LINE_AA)
        a = o + np.array([sd * M * (0.13 + 0.01 * i), -M * 0.075])
        cv2.fillPoly(f.a, [np.round([a, a + [sd * M * 0.40, -M * 0.145], a + [sd * M * 0.40, -M * 0.090]]).astype(np.int32)], 0.0)
f.save(10)
print("materiais do mundo gravados em", out)
