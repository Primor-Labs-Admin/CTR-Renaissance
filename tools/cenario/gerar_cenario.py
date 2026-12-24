#!/usr/bin/env python3
# CTR Renaissance - builds the HD scenery of one track (cena.bin, see source/renaissance/ren_scene.c)
# from the track exported by REN_LEVEL_EXPORT (local_data/levels/lvlNN.obj/json).
#
# Original design around the unchanged track (level units, +Y up):
#   - a sea plane from the edge of the game's water out to the horizon;
#   - distant islands (own relief, beaches, palms, a watch tower as landmark);
#   - half-sunk rocks on the shore, away from everything the karts can reach.
# The game's own track, sea and props are kept and drawn by the game.
#
#   python3 tools/cenario/gerar_cenario.py <lvl.obj> <lvl.json> <style> <out/cena.bin>
import json, struct, sys, math
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter

obj_path, json_path, style_name, out_path = sys.argv[1:5]

STYLES = {
    "enseada": dict(
        grass=(0.26, 0.50, 0.16), grass2=(0.40, 0.60, 0.20), sand=(0.92, 0.80, 0.56), wet=(0.66, 0.55, 0.38),
        rock=(0.50, 0.45, 0.40), water=(0.16, 0.34, 0.78),
        islands=[  # (angle deg, distance, radius, height, palms, landmark)
            (200, 34000, 9000, 5200, 70, "torre"), (235, 52000, 15000, 9000, 60, None), (160, 46000, 7000, 3000, 40, None),
            (300, 40000, 8000, 4200, 50, None), (20, 44000, 11000, 6500, 50, None), (60, 60000, 18000, 11000, 40, None),
            (110, 38000, 6000, 2600, 35, None), (340, 64000, 16000, 8000, 30, None),
        ],
        shore_rocks=12),
}
# land biomes: ground ring at the height of the track's outer edge + a ring of own relief masses
LAND = {
    #           ground colour        low colour          high colour          shape   height  cap colour (None)   vegetation
    "deserto": ((0.80, 0.52, 0.30), (0.74, 0.40, 0.22), (0.86, 0.62, 0.38), "mesa", 7000, None, []),
    "deserto_baixo": ((0.82, 0.58, 0.36), (0.76, 0.44, 0.26), (0.88, 0.66, 0.42), "mesa", 9000, None, []),
    "neve": ((0.90, 0.93, 0.98), (0.48, 0.44, 0.46), (0.62, 0.60, 0.64), "pico", 14000, (0.95, 0.97, 1.0), []),
    "selva": ((0.20, 0.42, 0.14), (0.18, 0.40, 0.13), (0.30, 0.52, 0.18), "monte", 8000, None, ["palmeira", "bananeira"]),
    "selva_noite": ((0.08, 0.16, 0.10), (0.07, 0.15, 0.09), (0.12, 0.22, 0.12), "monte", 9000, None, ["palmeira"]),
    "parque": ((0.30, 0.56, 0.20), (0.28, 0.54, 0.18), (0.42, 0.64, 0.24), "monte", 4500, None, ["bananeira"]),
}
# only where the surroundings are actually seen; the others are enclosed by the track's own
# cliffs and backdrop (need per-track work, as in Crash Cove)
LEVEL_BIOME = {2: "neve", 3: "enseada", 7: "deserto_baixo"}
if style_name == "auto":
    style_name = LEVEL_BIOME.get(json.load(open(json_path))["level"], "")
    if not style_name:
        sys.exit("sem bioma para esta pista")
LAND_STYLE = LAND.get(style_name)
S = STYLES.get(style_name, {"islands": [], "shore_rocks": 0, "water": (0, 0, 0)})
rng = np.random.default_rng(7)

# ------------------------------------------------------------------ track
V = np.array([[float(x) for x in l.split()[1:4]] for l in open(obj_path) if l.startswith("v ")])
D = json.load(open(json_path))
blocks = D["blocks"]
water_v = set(D.get("water", []))
SUB = ((0, 4, 6, 5), (4, 1, 7, 6), (5, 6, 8, 2), (6, 7, 3, 8))
is_water = [all(i in water_v for i in b["idx"][:4]) for b in blocks]
# the game's sea rises gently towards its outer edge (y 0 near the track, up to ~384)
water_y = float(max(V[i][1] for i in water_v if i >= 0)) if water_v else 128.0
# original game objects replaced by original HD props (tools/cenario/props_originais.py);
# their blocks were located by texture (REN_LEVEL_EXPORT) and listed in lvlNN_objetos.json
hidden = []
objects = {}
obj_json = json_path.replace(".json", "_objetos.json")
if "--com-objetos" in sys.argv:  # trocas por props inventados: desligadas por decisão do produtor
    try:
        objects = json.load(open(obj_json))
    except FileNotFoundError:
        objects = {}
for key in ("navio",):
    hidden += objects.get(key, [])
for group in objects.get("totens", []):
    hidden += group

CELL = 200.0
X0, X1, Z0, Z1 = -26000.0, 26000.0, -20000.0, 20000.0
NX, NZ = int((X1 - X0) / CELL) + 1, int((Z1 - Z0) / CELL) + 1
gx = X0 + np.arange(NX) * CELL
gz = Z0 + np.arange(NZ) * CELL
land_m = np.zeros((NZ, NX), bool)
wat_m = np.zeros((NZ, NX), bool)


def raster(b, mask):
    for q in SUB:
        p = [V[b["idx"][k]] for k in q]
        for tri in ((p[0], p[1], p[2]), (p[0], p[2], p[3])):
            a, bb, c = tri
            i0 = max(int((min(a[0], bb[0], c[0]) - X0) // CELL), 0)
            i1 = min(int((max(a[0], bb[0], c[0]) - X0) // CELL) + 1, NX - 1)
            j0 = max(int((min(a[2], bb[2], c[2]) - Z0) // CELL), 0)
            j1 = min(int((max(a[2], bb[2], c[2]) - Z0) // CELL) + 1, NZ - 1)
            if i1 < i0 or j1 < j0:
                continue
            px, pz = np.meshgrid(gx[i0:i1 + 1], gz[j0:j1 + 1])
            d = (bb[2] - c[2]) * (a[0] - c[0]) + (c[0] - bb[0]) * (a[2] - c[2])
            if abs(d) < 1e-6:
                continue
            w0 = ((bb[2] - c[2]) * (px - c[0]) + (c[0] - bb[0]) * (pz - c[2])) / d
            w1 = ((c[2] - a[2]) * (px - c[0]) + (a[0] - c[0]) * (pz - c[2])) / d
            mask[j0:j1 + 1, i0:i1 + 1] |= (w0 >= -0.05) & (w1 >= -0.05) & (1 - w0 - w1 >= -0.05)


for bi, b in enumerate(blocks):
    raster(b, wat_m if is_water[bi] else land_m)
d_land = distance_transform_edt(~land_m) * CELL   # distance to anything that is not the sea
d_any = distance_transform_edt(~(land_m | wat_m)) * CELL
cx_track = float((V[:, 0].min() + V[:, 0].max()) / 2)
cz_track = float((V[:, 2].min() + V[:, 2].max()) / 2)
track_r = float(max(V[:, 0].max() - V[:, 0].min(), V[:, 2].max() - V[:, 2].min()) / 2)

PM_TERRAIN, PM_WATER = 0, 1


def pack(c, pm):
    c = np.clip(c, 0, 1)
    return (int(c[0] * 255), int(c[1] * 255), int(c[2] * 255), (pm + 1) * 32)


meshes = []
inst = []

# ------------------------------------------------------------------ sea plane to the horizon
# a ring: the game's water covers the middle, this plane lies a little below it
sea_y = water_y - 90.0  # just under the outer edge of the game's sea, so the game's water stays on top
wc = pack(np.array((1.0, 0.0, 1.0)) if "--debug-mar" in sys.argv else np.array(S["water"]), 0)  # matte: no white fresnel at the horizon
R = 150000.0
segs = 48
wv, wi = [], []
# starts beyond every non-water vertex of the track (never under the track itself)
land_pts = np.array([V[i] for b, w in zip(blocks, is_water) if not w for i in b["idx"]])
r_in = float(np.max(np.hypot(land_pts[:, 0] - cx_track, land_pts[:, 2] - cz_track))) + 600.0
print("sea ring from r =", r_in)
for k in range(segs):
    a = 2 * math.pi * k / segs
    for r in (r_in, r_in + 8000.0, r_in + 30000.0, R):
        wv.append((cx_track + r * math.cos(a), sea_y, cz_track + r * math.sin(a), (0, 1, 0), wc))
for k in range(segs):
    k2 = (k + 1) % segs
    for r in range(3):
        a, b, c, d = k * 4 + r, k * 4 + r + 1, k2 * 4 + r + 1, k2 * 4 + r
        wi += [a, c, b, a, d, c]  # facing up only: invisible from below
meshes.append((wv, wi, 0)) if ("--sem-mar" not in sys.argv and LAND_STYLE is None) else None


# ------------------------------------------------------------------ islands
def fbm(n, scale, seed, octaves=5):
    r = np.random.default_rng(seed)
    acc = np.zeros((n, n))
    amp = 1.0
    for o in range(octaves):
        g = r.standard_normal((n, n))
        acc += amp * gaussian_filter(g, max(scale / (2 ** o), 0.6), mode="wrap")
        amp *= 0.5
    return acc / (acc.std() + 1e-9)


def rot_y(yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


# glTF and the level share +Y up: props only get yaw, lean and scale


def place(name, x, y, z, size, yaw, lean=0.0):
    cl, sl = math.cos(lean), math.sin(lean)
    rl = np.array([[cl, -sl, 0], [sl, cl, 0], [0, 0, 1]])
    m = rot_y(yaw) @ rl * size
    inst.append((name, [m[0, 0], m[0, 1], m[0, 2], x, m[1, 0], m[1, 1], m[1, 2], y, m[2, 0], m[2, 1], m[2, 2], z]))


for n_isl, (ang, dist, rad, height, palms, landmark) in enumerate(S["islands"]):
    a = math.radians(ang)
    icx = cx_track + math.cos(a) * dist
    icz = cz_track + math.sin(a) * dist
    N = 96
    ext = rad * 1.35
    u = np.linspace(-1, 1, N)
    U, W = np.meshgrid(u, u)
    rr = np.sqrt(U ** 2 + W ** 2)
    warp = fbm(N, 10, 100 + n_isl, 3) * 0.18
    shape = np.clip(1.0 - (rr + warp) / 0.78, 0, 1)
    ridge = 0.55 + 0.45 * np.tanh(fbm(N, 14, 200 + n_isl, 4))
    detail = fbm(N, 4, 300 + n_isl, 4)
    hgt = height * (shape ** 1.6) * ridge + 260.0 * detail * shape  # metres up (positive)
    beach = 220.0
    hgt = np.where(shape > 0, hgt + beach * np.clip(shape * 6, 0, 1), hgt) - 400.0 * (1 - np.clip(shape * 6, 0, 1))
    ys = sea_y + hgt  # level y (up)
    xs = icx + U * ext
    zs = icz + W * ext
    gzz, gxx = np.gradient(hgt, 2 * ext / (N - 1))
    slope = np.sqrt(gxx ** 2 + gzz ** 2)
    c_grass = np.array(S["grass"]) * (1 - (0.5 + 0.5 * np.tanh(detail))[..., None]) + np.array(S["grass2"]) * (0.5 + 0.5 * np.tanh(detail))[..., None]
    sand_t = np.clip(1.0 - (hgt - 120.0) / 260.0, 0, 1)[..., None]
    col = c_grass * (1 - sand_t) + np.array(S["sand"]) * sand_t
    wet_t = np.clip(1.0 - (hgt + 30.0) / 90.0, 0, 1)[..., None]
    col = col * (1 - wet_t) + np.array(S["wet"]) * wet_t
    rock_t = np.clip((slope - 0.7) / 0.5, 0, 1)[..., None]
    col = col * (1 - rock_t) + np.array(S["rock"]) * rock_t
    nrm = np.stack([-gxx, np.ones_like(hgt), -gzz], -1)  # (-hx, 1, -hz)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    verts = [(xs[j, i], ys[j, i], zs[j, i], nrm[j, i], pack(col[j, i], PM_TERRAIN)) for j in range(N) for i in range(N)]
    idx = []
    for j in range(N - 1):
        for i in range(N - 1):
            if max(hgt[j, i], hgt[j + 1, i], hgt[j, i + 1], hgt[j + 1, i + 1]) < -200:
                continue
            a0, b0, c0, d0 = j * N + i, j * N + i + 1, (j + 1) * N + i + 1, (j + 1) * N + i
            idx += [a0, c0, b0, a0, d0, c0]
    meshes.append((verts, idx, 0))
    # palms on the low green band, banana plants inland
    cand = [(j, i) for j in range(N) for i in range(N) if 140 < hgt[j, i] < height * 0.35 and slope[j, i] < 0.45]
    rng.shuffle(cand)
    for (j, i) in cand[:palms]:
        place("palmeira", xs[j, i] + rng.uniform(-80, 80), ys[j, i] - 20, zs[j, i] + rng.uniform(-80, 80), rng.uniform(2600, 3800),
              rng.uniform(0, 6.28), rng.uniform(-0.15, 0.15))
    for (j, i) in cand[palms:palms + palms // 3]:
        place("bananeira", xs[j, i], ys[j, i] - 20, zs[j, i], rng.uniform(1600, 2300), rng.uniform(0, 6.28))
    if landmark:
        # on a flat-ish spot near the top
        best = min(((abs(hgt[j, i] - height * 0.55) + slope[j, i] * 2000, j, i) for j in range(N) for i in range(N) if hgt[j, i] > 0))
        _, j, i = best
        place(landmark, xs[j, i], ys[j, i] - 60, zs[j, i], 4200.0, rng.uniform(0, 6.28))

# ------------------------------------------------------------------ land biomes
def land_mass(icx, icz, rad, height, base_y, kind, low, high, cap, seed, veg):
    N = 80
    ext = rad * 1.3
    u = np.linspace(-1, 1, N)
    U, W = np.meshgrid(u, u)
    rr = np.sqrt(U ** 2 + W ** 2)
    warp = fbm(N, 10, 100 + seed, 3) * 0.2
    shape = np.clip(1.0 - (rr + warp) / 0.8, 0, 1)
    detail = fbm(N, 4, 300 + seed, 4)
    if kind == "mesa":   # steep sides, flat top, strata
        hgt = height * np.clip(shape * 3.2, 0, 1) ** 2.5 * (0.85 + 0.15 * np.tanh(fbm(N, 16, 200 + seed, 3))) + 120 * detail * shape
    elif kind == "pico":  # sharp ridged peaks
        ridge = 1.0 - np.abs(fbm(N, 9, 200 + seed, 4)) * 0.35
        hgt = height * shape ** 1.25 * ridge + 300 * detail * shape
    else:                # rounded hills
        hgt = height * shape ** 1.8 * (0.6 + 0.4 * np.tanh(fbm(N, 14, 200 + seed, 4))) + 200 * detail * shape
    hgt -= 300.0 * (1 - np.clip(shape * 8, 0, 1))  # skirt below the ground ring
    ys = base_y + hgt
    xs = icx + U * ext
    zs = icz + W * ext
    gzz, gxx = np.gradient(hgt, 2 * ext / (N - 1))
    slope = np.sqrt(gxx ** 2 + gzz ** 2)
    t = np.clip(hgt / max(height, 1.0), 0, 1)
    col = np.array(low) * (1 - t[..., None]) + np.array(high) * t[..., None]
    if kind == "mesa":
        band = (0.5 + 0.5 * np.sin(hgt / 260.0 + detail)) * 0.18
        col = col * (0.9 + band[..., None])
    if cap is not None:
        snow = np.clip((t - 0.22) / 0.12, 0, 1) * np.clip(1.6 - slope / 2.5, 0, 1)
        col = col * (1 - snow[..., None]) + np.array(cap) * snow[..., None]
    col *= (0.9 + 0.1 * np.tanh(detail))[..., None]
    nrm = np.stack([-gxx, np.ones_like(hgt), -gzz], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    verts = [(xs[j, i], ys[j, i], zs[j, i], nrm[j, i], pack(col[j, i], PM_TERRAIN)) for j in range(N) for i in range(N)]
    idx = []
    for j in range(N - 1):
        for i in range(N - 1):
            if max(hgt[j, i], hgt[j + 1, i], hgt[j, i + 1], hgt[j + 1, i + 1]) < -150:
                continue
            a0, b0, c0, d0 = j * N + i, j * N + i + 1, (j + 1) * N + i + 1, (j + 1) * N + i
            idx += [a0, c0, b0, a0, d0, c0]
    meshes.append((verts, idx, 0))
    if veg:
        cand = [(j, i) for j in range(N) for i in range(N) if 150 < hgt[j, i] < height * 0.5 and slope[j, i] < 0.5]
        rng.shuffle(cand)
        for (j, i) in cand[:45]:
            name = veg[int(rng.integers(0, len(veg)))]
            place(name, xs[j, i], ys[j, i] - 20, zs[j, i], rng.uniform(2600, 3800) if name == "palmeira" else rng.uniform(1700, 2400), rng.uniform(0, 6.28), rng.uniform(-0.1, 0.1))


if LAND_STYLE is not None:
    g_col, low, high, kind, height, cap, veg = LAND_STYLE
    # ground: just under the track's outer edge (deep below for tracks in the sky)
    pts = np.array([V[i] for b, w in zip(blocks, is_water) if not w for i in b["idx"]])
    rr_ = np.hypot(pts[:, 0] - cx_track, pts[:, 2] - cz_track)
    r_in = float(rr_.max()) + 600.0
    edge = pts[rr_ > 0.8 * rr_.max(), 1]
    base_y = float(np.percentile(edge, 10)) - 250.0
    if style_name == "deserto_baixo":
        base_y = float(pts[:, 1].min()) - 9000.0
        r_in = 0.0
    print("land", style_name, "ground y", round(base_y), "ring from", round(r_in))
    gc = pack(np.array(g_col), PM_TERRAIN)
    gv, gi = [], []
    segs = 64
    radii = (r_in, r_in + 6000.0, r_in + 25000.0, 150000.0)
    for k in range(segs):
        a = 2 * math.pi * k / segs
        for r in radii:
            gv.append((cx_track + r * math.cos(a), base_y, cz_track + r * math.sin(a), (0, 1, 0), gc))
    for k in range(segs):
        k2 = (k + 1) % segs
        for r in range(3):
            a0, b0, c0, d0 = k * 4 + r, k * 4 + r + 1, k2 * 4 + r + 1, k2 * 4 + r
            gi += [a0, c0, b0, a0, d0, c0]
    meshes.append((gv, gi, 0))
    n_mass = 14
    for k in range(n_mass):
        a = 2 * math.pi * (k + rng.uniform(-0.3, 0.3)) / n_mass
        rad = rng.uniform(5000, 11000) * (1.4 if k % 3 == 0 else 1.0)
        dist = max(r_in, track_r) + rad * 0.9 + rng.uniform(3000, 22000)
        land_mass(cx_track + math.cos(a) * dist, cz_track + math.sin(a) * dist, rad, height * rng.uniform(0.6, 1.3), base_y, kind, low, high, cap, 50 + k, veg)
    # rocks scattered on the near ground ring
    for k in range(40):
        a = rng.uniform(0, 2 * math.pi)
        r = r_in + rng.uniform(800, 12000)
        size = rng.uniform(500, 1600)
        place("rocha", cx_track + r * math.cos(a), base_y - 0.25 * size, cz_track + r * math.sin(a), size, rng.uniform(0, 6.28), rng.uniform(-0.2, 0.2))

# ------------------------------------------------------------------ shore rocks (in the sea, away from the karts)
placed = 0
tries = 0
# a few clusters of half-sunk rocks (no rock walls)
n_rocks = 0 if ("--sem-rochas" in sys.argv or LAND_STYLE is not None) else S["shore_rocks"]
while placed < n_rocks and tries < 20000:
    tries += 1
    j = rng.integers(0, NZ)
    i = rng.integers(0, NX)
    if land_m[j, i] or not (2200.0 < d_land[j, i] < 8000.0):
        continue
    for k in range(int(rng.integers(2, 5))):
        size = rng.uniform(450, 1300) * (1.0 if k == 0 else 0.55)
        place("rocha", gx[i] + rng.uniform(-700, 700), sea_y - 0.30 * size, gz[j] + rng.uniform(-700, 700), size, rng.uniform(0, 6.28), rng.uniform(-0.25, 0.25))
    placed += 1
print("shore rocks", placed, "water y", water_y)
if "--teste-largada" in sys.argv:
    # props beside the start line, to inspect their materials up close
    cp0 = [b for b, w in zip(blocks, is_water) if not w and b["checkpoint"] == 0]
    c0 = np.mean([V[i] for b in cp0 for i in b["idx"]], axis=0)
    inst.clear()
    for k, nm in enumerate(["rocha", "palmeira", "bananeira", "torre", "rocha", "palmeira"]):
        place(nm, c0[0] + (k - 2.5) * 900.0, c0[1], c0[2] - 1800.0, 1400.0 if nm != "torre" else 2500.0, 0.0)
    print("start test at", c0)

# ------------------------------------------------------------------ original props in place of hidden game objects
sys.path.insert(0, __import__("os").path.dirname(__file__))
import props_originais as po


def add_prop_mesh(mesh, scale, yaw, pos):
    R = rot_y(yaw)
    for two, (verts_, idx_) in mesh.groups.items():
        out = []
        for p_, n_, c_ in verts_:
            q = R @ (np.array(p_) * scale) + np.array(pos)
            nn = R @ np.array(n_)
            out.append((q[0], q[1], q[2], nn, c_))
        meshes.append((out, list(idx_), 1 if two else 0))


if objects.get("navio_bbox"):
    (mnx, mny, mnz), (mxx, mxy, mxz) = objects["navio_bbox"]
    hx = objects.get("navio_casco", [-6190.0, -150.0, 10580.0])
    add_prop_mesh(po.escuna(), 160.0, 0.0, hx)
for k, ((mnx, mny, mnz), (mxx, mxy, mxz)) in enumerate(objects.get("totens_bbox", [])):
    add_prop_mesh(po.marco_pedra(seed=k + 1), (mxy - mny) / 0.80, rng.uniform(0, 6.28), ((mnx + mxx) / 2, mny - 10.0, (mnz + mxz) / 2))

# ------------------------------------------------------------------ the track's own surfaces, rebuilt in HD
if "--reconstruir" in sys.argv:
    import reconstruir as rc
    Ccol = np.array([[float(x) for x in l.split()[4:7]] for l in open(obj_path) if l.startswith("v ")])
    skip = set()
    for key in ("navio",):
        skip |= set(json.load(open(obj_json)).get(key, [])) if __import__("os").path.exists(obj_json) else set()
    if __import__("os").path.exists(obj_json):
        for g in json.load(open(obj_json)).get("totens", []):
            skip |= set(g)
    root = __import__("os").path.join(__import__("os").path.dirname(__file__), "..", "..", "local_data")
    mesh_rc, hid_rc = rc.rebuild(V, Ccol, blocks, is_water, skip, [root + "/texdump2", root + "/texdump"], water_set=water_v)
    meshes += mesh_rc
    hidden += hid_rc

# ------------------------------------------------------------------ the track rebuilt from its own textures (ladrilhos.py)
if "--ladrilhos" in sys.argv:
    import ladrilhos as ld
    _V, _C, _B, _W, _T = ld.load_level(D["level"])
    mesh_ld, hid_ld = ld.build(_V, _C, _B, _W, _T)
    meshes += mesh_ld
    hidden += hid_ld

# ------------------------------------------------------------------ write
with open(out_path, "wb") as f:
    f.write(b"RSC1")
    f.write(struct.pack("<III", len(meshes), len(inst), len(hidden)))
    for m in meshes:
        verts_, idx_, flags = m[0], m[1], m[2]
        mat = m[3] if len(m) > 3 else None
        if isinstance(verts_, np.ndarray):
            ld.write_mesh(f, m)
            continue
        f.write(struct.pack("<III", len(verts_), len(idx_), flags | (2 if mat else 0)))
        buf = bytearray()
        if mat:
            f.write(struct.pack("<i4if", mat[0], *mat[1], mat[2]))
            for (p_, n, c, uv, tn, sw) in verts_:
                buf += struct.pack("<6f4B6f4B", p_[0], p_[1], p_[2], n[0], n[1], n[2], *c, uv[0], uv[1], *tn, *sw)
        else:
            for (x, y, z, n, c) in verts_:
                buf += struct.pack("<6f4B", x, y, z, n[0], n[1], n[2], *c)
        f.write(buf)
        f.write(np.array(idx_, np.uint32).tobytes())
    for name, w in inst:
        f.write(name.encode().ljust(32, b"\0"))
        f.write(struct.pack("<12f", *[float(x) for x in w]))
    f.write(np.array(hidden, np.uint32).tobytes())
print("meshes", len(meshes), "tris", sum(len(m[1]) // 3 for m in meshes), "instances", len(inst))
