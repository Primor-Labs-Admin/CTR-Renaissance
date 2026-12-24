#!/usr/bin/env python3
# CTR Renaissance - materiais PBR próprios, repetíveis (tileable), para reconstruir as pistas em HD.
# Tudo procedural (ruído periódico): areia, grama, rocha em camadas, tábuas de madeira, pedra de mureta.
# Saída: <dir>/<nome>_base.png (RGB + altura no alfa), <nome>_normal.png, <nome>_orm.png (AO, rugosidade, metal)
#
#   python3 tools/cenario/gerar_materiais.py assets_hd/cenarios/materiais [tamanho]
import sys, os
import numpy as np
import cv2

out = sys.argv[1]
N = int(sys.argv[2]) if len(sys.argv) > 2 else 1024
os.makedirs(out, exist_ok=True)
yy, xx = np.mgrid[0:N, 0:N] / N


def noise(freq, seed, aniso=(1.0, 1.0)):
    """Periodic band-limited noise (zero mean, ~unit std) around `freq` cycles per tile."""
    r = np.random.default_rng(seed)
    f = np.fft.fftfreq(N) * N
    fx, fy = np.meshgrid(f * aniso[0], f * aniso[1])
    k = np.sqrt(fx ** 2 + fy ** 2)
    amp = np.exp(-((np.log((k + 1e-6) / freq)) ** 2) / 0.5)
    amp[0, 0] = 0
    z = np.fft.ifft2(amp * np.exp(2j * np.pi * r.random((N, N)))).real
    return z / (z.std() + 1e-9)


def fbm(freq, seed, octaves=5, aniso=(1.0, 1.0), gain=0.5):
    acc = np.zeros((N, N))
    a = 1.0
    for o in range(octaves):
        acc += a * noise(freq * 2 ** o, seed + o * 31, aniso)
        a *= gain
    return acc / 1.6


def cells(count, seed):
    """Periodic Voronoi: distance to nearest and second nearest site, and the id of the nearest."""
    r = np.random.default_rng(seed)
    pts = r.random((count, 2))
    d1 = np.full((N, N), 9.0)
    d2 = np.full((N, N), 9.0)
    idn = np.zeros((N, N), np.int32)
    for i, (px, py) in enumerate(pts):
        dx = np.abs(xx - px)
        dx = np.minimum(dx, 1 - dx)
        dy = np.abs(yy - py)
        dy = np.minimum(dy, 1 - dy)
        d = np.sqrt(dx ** 2 + dy ** 2)
        closer = d < d1
        d2 = np.where(closer, d1, np.minimum(d2, d))
        idn = np.where(closer, i, idn)
        d1 = np.where(closer, d, d1)
    return d1, d2, idn


def lerp(a, b, t):
    return np.asarray(a)[None, None, :] * (1 - t[..., None]) + np.asarray(b)[None, None, :] * t[..., None]


def save(name, rgb, height, rough, ao=None, strength=6.0):
    h = (height - height.min()) / (np.ptp(height) + 1e-9)
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.stack([-gx, gy, np.ones_like(h)], -1)  # +Y up in the image = glTF convention
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    if ao is None:
        ao = np.clip(1.0 - (cv2.GaussianBlur(h, (0, 0), N / 128) - h) * 3.0, 0.4, 1.0)
    rgb = np.clip(rgb, 0, 1)
    base = np.dstack([rgb[..., 2], rgb[..., 1], rgb[..., 0], h])  # BGRA
    cv2.imwrite(os.path.join(out, name + "_base.png"), (base * 255 + 0.5).astype(np.uint8))
    nrm = (n * 0.5 + 0.5)
    cv2.imwrite(os.path.join(out, name + "_normal.png"), (nrm[..., ::-1] * 255 + 0.5).astype(np.uint8))
    rough = np.broadcast_to(np.asarray(rough, float), h.shape)
    orm = np.dstack([np.zeros_like(h), np.clip(rough, 0.05, 1), np.clip(ao, 0, 1)])  # BGR = metal, rough, ao
    cv2.imwrite(os.path.join(out, name + "_orm.png"), (orm * 255 + 0.5).astype(np.uint8))
    print(name)


# ---------------------------------------------------------------- areia (sand): ripples + grains + pebbles
rip = np.sin((yy * 9 + 0.35 * fbm(3, 1, 3)) * 2 * np.pi)
grain = noise(220, 2) * 0.5 + noise(120, 3) * 0.5
big = fbm(2, 4, 3)
d1, d2, _ = cells(90, 5)
peb = np.clip(1 - d1 / 0.012, 0, 1) ** 0.6 * (noise(40, 6) > 0.8)
h = rip * 0.25 + grain * 0.15 + big * 0.4 + peb * 1.5
t = np.clip(0.5 + 0.18 * big + 0.12 * grain, 0, 1)
rgb = lerp((0.80, 0.64, 0.42), (0.95, 0.84, 0.62), t)
rgb = rgb * (1 - peb[..., None] * 0.5) + peb[..., None] * np.array((0.55, 0.50, 0.46)) * 0.5
save("areia", rgb, h, 0.88 - 0.1 * peb, strength=4.0)

# ---------------------------------------------------------------- grama (grass): dense blades, clover patches, soil
blades = noise(260, 11, (1.0, 0.35)) * 0.6 + noise(160, 12, (1.0, 0.4)) * 0.4
clump = fbm(4, 13, 4)
soil = np.clip((fbm(3, 14, 4) - 1.1) * 1.5, 0, 1)
h = blades * 0.6 + clump * 0.5 - soil * 0.8
t = np.clip(0.5 + 0.25 * blades + 0.2 * clump, 0, 1)
rgb = lerp((0.16, 0.34, 0.08), (0.42, 0.62, 0.16), t)
dry = np.clip(fbm(2, 15, 3) * 0.6, 0, 1)
rgb = rgb * (1 - dry[..., None] * 0.35) + dry[..., None] * np.array((0.58, 0.58, 0.24)) * 0.35
rgb = rgb * (1 - soil[..., None]) + soil[..., None] * lerp((0.36, 0.26, 0.16), (0.46, 0.34, 0.20), np.clip(0.5 + 0.3 * blades, 0, 1))
save("grama", rgb, h, 0.82, strength=5.0)

# ---------------------------------------------------------------- rocha (layered sandstone cliff: coloured strata, eroded edges)
warp = fbm(2, 21, 3) * 0.035 + fbm(6, 26, 2) * 0.006
sy = yy + warp
# strata of varying thickness: cumulative random thicknesses over the tile (periodic: 10 layers)
r_ = np.random.default_rng(27)
th = r_.uniform(0.5, 1.6, 10)
bounds = np.concatenate([[0], np.cumsum(th) / th.sum()])
lay = np.searchsorted(bounds, sy % 1.0, side="right") - 1
lay = np.clip(lay, 0, 9)
lo, hi = bounds[lay], bounds[lay + 1]
tl = ((sy % 1.0) - lo) / (hi - lo)              # 0..1 inside the layer
pal = np.array([(0.86, 0.72, 0.54), (0.78, 0.56, 0.38), (0.90, 0.80, 0.62), (0.70, 0.46, 0.30), (0.84, 0.66, 0.46),
                (0.92, 0.84, 0.68), (0.74, 0.52, 0.34), (0.86, 0.70, 0.50), (0.66, 0.42, 0.28), (0.88, 0.76, 0.58)])
base_c = pal[lay]
bevel = np.minimum(tl, 1 - tl)                   # 0 at the layer seams
ledge = np.clip(bevel / 0.18, 0, 1) ** 0.5
grain = noise(160, 28) * 0.5 + noise(70, 29) * 0.5
pits = np.clip(noise(40, 30) - 1.6, 0, 1)
d1, d2, _ = cells(40, 23)
crack = np.clip(1 - (d2 - d1) / 0.004, 0, 1) * (np.abs(noise(3, 31)) > 0.9)   # only a few cracks
hard = (np.sin(lay * 3.7) * 0.5 + 0.5)          # harder layers stick out
h = ledge * (0.6 + 0.5 * hard[..., None][..., 0]) + grain * 0.08 - pits * 0.4 - crack * 0.6 + fbm(5, 32, 3) * 0.15
rgb = base_c * (0.92 + 0.08 * grain[..., None]) * (0.72 + 0.28 * ledge[..., None])
rgb *= (1 - 0.45 * crack[..., None]) * (1 - 0.3 * pits[..., None])
stain = np.clip(fbm(2, 33, 3) * 0.5, 0, 1)[..., None] * np.clip(1 - xx, 0, 1)[..., None] * 0
save("rocha", rgb, h, 0.88, strength=7.0)

# ---------------------------------------------------------------- madeira (planks along U, 8 per tile)
P = 8
plank = np.floor(yy * P)
pr = (np.sin(plank * 78.233 + 1.7) * 43758.5453) % 1.0
gap = np.abs((yy * P) % 1.0 - 0.5) * 2
seam = np.clip((gap - 0.93) / 0.07, 0, 1)
off = pr * 0.7
endj = np.abs(((xx + off) * 2) % 1.0 - 0.5) * 2
ends = np.clip((endj - 0.985) / 0.015, 0, 1)
grain = noise(6, 31, (0.08, 1.0)) * 0.6 + noise(24, 32, (0.1, 1.0)) * 0.4
rings = np.sin((yy * P * 3 + grain * 0.8 + pr * 6) * 2 * np.pi) * 0.5 + 0.5
d1, d2, _ = cells(18, 33)
knot = np.clip(1 - d1 / 0.02, 0, 1) ** 2
nail = (np.clip(1 - np.hypot(((xx + off) * 2) % 1.0 - 0.03, ((yy * P) % 1.0 - 0.5) / P * 2 * P / 2 / 4) / 0.012, 0, 1) > 0.2) | \
       (np.clip(1 - np.hypot(((xx + off) * 2) % 1.0 - 0.97, ((yy * P) % 1.0 - 0.5) / P * 2 * P / 2 / 4) / 0.012, 0, 1) > 0.2)
nail = nail.astype(float)
h = -seam * 1.0 - ends * 0.8 + grain * 0.12 + rings * 0.06 - knot * 0.2 + pr * 0.25
t = np.clip(0.35 + pr * 0.4 + grain * 0.12 + rings * 0.12, 0, 1)
rgb = lerp((0.50, 0.32, 0.18), (0.80, 0.58, 0.36), t)
rgb *= (1 - 0.7 * seam[..., None]) * (1 - 0.6 * ends[..., None]) * (1 - 0.4 * knot[..., None])
rgb = rgb * (1 - nail[..., None]) + nail[..., None] * np.array((0.30, 0.30, 0.32))
save("madeira", rgb, h, 0.72 - 0.2 * nail, strength=5.0)

# ---------------------------------------------------------------- pedra (dry-stone masonry for low walls)
rows = 5
rowi = np.floor(yy * rows)
shift = ((np.sin(rowi * 12.3) * 4375.85) % 1.0)
bx = (xx * 3 + shift) % 1.0
bxi = np.floor(xx * 3 + shift)
seed_b = (np.sin(rowi * 91.7 + bxi * 37.1) * 43758.5) % 1.0
mx = np.abs(bx - 0.5) * 2
my = np.abs((yy * rows) % 1.0 - 0.5) * 2
mort = np.clip((np.maximum(mx ** 6, my ** 4) - 0.55) / 0.45, 0, 1)
bump = fbm(10, 41, 4)
h = (1 - mort) * (0.8 + seed_b * 0.3) + bump * 0.2 - mort * 0.4
t = np.clip(0.3 + seed_b * 0.5 + bump * 0.1, 0, 1)
rgb = lerp((0.46, 0.44, 0.40), (0.70, 0.66, 0.58), t)
moss = np.clip(fbm(3, 42, 4) - 0.6, 0, 1) * (1 - yy * 0.7)
rgb = rgb * (1 - mort[..., None] * 0.45)
rgb = rgb * (1 - moss[..., None]) + moss[..., None] * np.array((0.30, 0.42, 0.14))
save("pedra", rgb, h, 0.85, strength=7.0)

# ---------------------------------------------------------------- neve (packed snow: soft drifts, sparkle, wind ripples)
drift = fbm(2, 51, 4)
rip = np.sin((yy * 6 + xx * 1.5 + 0.3 * fbm(3, 52, 3)) * 2 * np.pi) * 0.5 + 0.5
fine = noise(200, 53) * 0.5 + noise(90, 54) * 0.5
h = drift * 0.6 + rip * 0.15 + fine * 0.08
t = np.clip(0.75 + 0.12 * drift + 0.05 * fine, 0, 1)
rgb = lerp((0.78, 0.84, 0.94), (0.97, 0.98, 1.0), t)
save("neve", rgb, h, 0.55 - 0.2 * np.clip(fine - 1.5, 0, 1), strength=3.0)
