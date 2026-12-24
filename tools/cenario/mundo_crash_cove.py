#!/usr/bin/env python3
# CTR Renaissance - Crash Cove reconstruída: mesmo traçado, tudo esculpido de novo sobre os blocos do jogo.
#
# Uso: mundo_crash_cove.py malha            monta as malhas (local_data/mundo/lvl03.npz + luz.npz de entrada)
#      blender -b -P mundo_luz.py -- ...    calcula a luz indireta por vértice
#      mundo_crash_cove.py grava            junta tudo em assets_hd/cenarios/lvl03/{mundo.bin,cena.bin}
#
# Regras (Bíblia do Presto Furioso, AP04 e Q12): camadas do primeiro plano ao horizonte, bordas naturais,
# leito livre (nada novo a menos de FOLGA da área de corrida), chão exatamente onde a física está.
import os, sys, struct
import numpy as np
import cv2
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ladrilhos import load_level, corners, SUB, GRID, ROOT, crease_normals, L2, build
from reconstruir import fbm3
import colisao

LV = 3
OUT = os.path.join(ROOT, "assets_hd/cenarios/lvl%02d" % LV)
TMP = os.path.join(ROOT, "local_data/mundo")
SUN = np.array([0.80, 0.56, 0.10])
SUN /= np.linalg.norm(SUN)
SKYSUN = np.array([0.942, 0.335, 0.0])
AREIA, GRAMA = {0, 24, 25, 16, 21, 22, 23}, {15}
ROCHA, FRANJA = {26, 27, 28, 31, 33, 45, 46, 118, 119}, {29, 30, 32}
MURETA = {66, 67, 68, 69, 70, 74, 75, 76}
CERCA, FOLHA, TRONCO = set(range(1, 7)), {7, 8, 9, 10}, {11, 12, 13}
PONTE, BAIXO = {50, 51}, {52, 53}
VIGA, POSTE = {47, 48, 49, 54}, set()
QUEDA, LARGADA = {72, 73}, {107}
rng = np.random.default_rng(303)
V, C, B, W, T = load_level(LV)
V = V.astype(float)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def nz(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


# ---------------------------------------------------------------- output parts
VT = np.dtype([("p", "<f4", 3), ("n", "<u4"), ("u", "<f4", 2), ("c", "u1", 4), ("g", "u1", 4), ("m", "u1", 4)])
PARTS = []  # dict(kind, p, n, uv, col, mat, f, bake)


def add(kind, p, n, uv, col, mat, f, bake=True, name=""):
    p = np.asarray(p, np.float32)
    k = len(p)
    if k == 0 or len(f) == 0:
        return
    full = lambda a, w: np.broadcast_to(np.asarray(a, np.float32), (k, w)).astype(np.float32).copy()
    PARTS.append(dict(kind=kind, p=p, n=np.asarray(n, np.float32), uv=full(uv, 2), col=full(col, 4), mat=full(mat, 4), f=np.asarray(f, np.int32), bake=bake, name=name))


def weld_mesh(p, f, *attrs, tol=0.5):
    """Merges equal positions; attributes of the first copy win unless averaged ones are asked for."""
    _, first, inv = np.unique(np.round(p / tol).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    cnt = np.bincount(inv).astype(float)
    out = []
    for a in attrs:
        a = a.reshape(len(p), -1)
        out.append(np.stack([np.bincount(inv, a[:, j]) / cnt for j in range(a.shape[1])], 1))
    f = inv[f]
    ok = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    return p[first], f[ok], ok, out


def vnormals(p, f):
    fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    n = np.stack([np.bincount(f.reshape(-1), np.repeat(fn[:, j], 3), len(p)) for j in range(3)], 1)
    return nz(n)


def edges(f):
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
    return np.unique(e, axis=0, return_counts=True)


def laplace(p, f, fixed, it, lam=0.5):
    e, _ = edges(f)
    deg = np.bincount(e.reshape(-1), minlength=len(p)).astype(float)[:, None]
    for _ in range(it):
        s = np.stack([np.bincount(e[:, 0], p[e[:, 1], j], len(p)) + np.bincount(e[:, 1], p[e[:, 0], j], len(p)) for j in range(3)], 1)
        q = p + lam * (s / np.maximum(deg, 1) - p)
        p = np.where(fixed[:, None], p, q)
    return p


def face_grid(bi, f, step):
    """Subdivided face: points, uv, triangles, painted light. Bilinear on the game's own corners."""
    b = B[bi]
    idx = b["idx"]
    s = SUB[f]
    P = np.array([V[idx[k]] for k in s])
    K = np.array([C[idx[k]] for k in s])
    co = corners(b["dlow"], f)
    U = np.array([co.get(k, (0, 0)) for k in s], float)
    if len(co) < 4:  # one of the corners has no uv of its own (triangle)
        miss = [i for i, k in enumerate(s) if k not in co]
        for i in miss:
            U[i] = U[(i + 1) % 4] + U[(i + 3) % 4] - U[(i + 2) % 4]
    L = max(np.linalg.norm(P[1] - P[0]), np.linalg.norm(P[2] - P[3]))
    H = max(np.linalg.norm(P[3] - P[0]), np.linalg.norm(P[2] - P[1]))
    # 2^n steps, chosen per edge pair in a way both neighbours agree on: fixed count for the whole class
    nx = ny = step
    x, y = np.meshgrid(np.arange(nx + 1) / nx, np.arange(ny + 1) / ny)
    x, y = x.reshape(-1, 1), y.reshape(-1, 1)
    w = np.concatenate([(1 - x) * (1 - y), x * (1 - y), x * y, (1 - x) * y], 1)
    a = (np.arange(ny)[:, None] * (nx + 1) + np.arange(nx)).reshape(-1)
    t = np.concatenate([np.stack([a, a + 1, a + nx + 2], 1), np.stack([a, a + nx + 2, a + nx + 1], 1)])
    return w @ P, w @ U, w @ K, t


def gather(tiles, step, pred=None):
    p, u, k, t, tid, own, n = [], [], [], [], [], [], 0
    for bi, b in enumerate(B):
        if W[bi] or b["flags"] & 0x8000 or (pred and not pred(b)):
            continue
        for f in range(4):
            if b["tile"][f] in tiles:
                a, c, d, e = face_grid(bi, f, step)
                p.append(a), u.append(c), k.append(d), t.append(e + n), tid.append(np.full(len(a), b["tile"][f])), own.append(np.full(len(e), bi))
                n += len(a)
    return [np.concatenate(x) for x in (p, u, k, t, tid, own)]


def sample(tid, uv, fn, soft=5):
    """Value of fn(tile image) at the uv of each point, softened."""
    out = np.zeros(len(uv))
    for t in np.unique(tid):
        a = T[t][1]
        m = cv2.GaussianBlur(fn(a).astype(np.float32), (0, 0), soft * a.shape[1] / 256, borderType=cv2.BORDER_REPLICATE)
        i = tid == t
        out[i] = m[np.clip((uv[i, 1] * a.shape[0]).astype(int), 0, a.shape[0] - 1), np.clip((uv[i, 0] * a.shape[1]).astype(int), 0, a.shape[1] - 1)]
    return out


def green(a):
    h = cv2.cvtColor(a[..., :3].copy(), cv2.COLOR_RGB2HSV).astype(int)
    return (h[..., 0] >= 29) & (h[..., 0] <= 80) & (h[..., 1] > 110) & (a[..., 3] > 0)


def orient(p, f, up=True):
    fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    bad = fn[:, 1] < 0
    f = f.copy()
    f[bad] = f[bad][:, [0, 2, 1]]
    return f


# ---------------------------------------------------------------- ground
def ground():
    p, u, k, f, tid, own = gather(AREIA | GRAMA | LARGADA, 6)
    g = np.where(np.isin(tid, list(GRAMA)), 1.0, sample(tid, u, green, 4))
    g[tid == 107] = 0
    f = orient(p, f)
    p, f, _, (g, start) = weld_mesh(p, f, g, (tid == 107).astype(float))
    return p, f, g[:, 0], start[:, 0]


def boundary(f):
    """Directed boundary edges of a consistently wound mesh."""
    d = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    key = d.min(1).astype(np.int64) * (1 << 32) + d.max(1)
    _, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    return d[cnt[inv.reshape(-1)] == 1]


# ---------------------------------------------------------------- route
def route_uv(p):
    """Signed distance to the centre line of the track and distance along it (level units), for the wear of the ground."""
    r = np.loadtxt(os.path.join(ROOT, "local_data/levels/lvl%02d_rota.txt" % LV), int)
    q, i = [], 0
    while len(q) < len(r):
        q.append(r[i, 1:4])
        i = r[i, 5]
        if i == 0:
            break
    q = np.array(q, float)
    for _ in range(2):  # the nodes are not evenly placed
        q = 0.5 * q + 0.25 * (np.roll(q, 1, 0) + np.roll(q, -1, 0))
    a, b, c, d = np.roll(q, 1, 0), q, np.roll(q, -1, 0), np.roll(q, -2, 0)
    t = (np.arange(48) / 48)[:, None, None]
    s = 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)
    s = s.transpose(1, 0, 2).reshape(-1, 3)
    e = np.roll(s, -1, 0) - s
    L = np.hypot(e[:, 0], e[:, 2])
    al = np.r_[0, np.cumsum(L)[:-1]]
    _, j = cKDTree(s * [1, 0.5, 1]).query(p * [1, 0.5, 1])
    t = nz(e[j] * [1, 0, 1])
    v = p - s[j]
    print("rota: %d nós, %.0f unidades" % (len(q), L.sum()))
    return np.stack([v[:, 0] * t[:, 2] - v[:, 2] * t[:, 0], al[j] + (v * t).sum(1)], 1)


# ---------------------------------------------------------------- cliffs
LAYER_Y = np.cumsum(np.r_[-900.0, np.random.default_rng(17).choice([70, 95, 120, 150, 190], 60, p=[.24, .26, .22, .18, .10])])
_r = np.random.default_rng(18)
LAYER_OFF = _r.uniform(-46, 40, 61) * np.where(np.arange(61) % 2, 1.0, 0.55)
LAYER_BAND = _r.random(61) < 0.24
LAYER_TONE = _r.uniform(-1, 1, (61, 2))


def strata(p, n, keep=1.0):
    """Displacement along the normal, layer index, band mask and crevice of points on a cliff."""
    yw = p[:, 1] + 46 * fbm3(p, 5, 1 / 1500.0, 2) + 13 * fbm3(p, 6, 1 / 330.0, 2)
    i = np.clip(np.searchsorted(LAYER_Y, yw) - 1, 0, 59)
    t = (yw - LAYER_Y[i]) / (LAYER_Y[i + 1] - LAYER_Y[i])
    th = LAYER_Y[i + 1] - LAYER_Y[i]
    q = p * [1, 0, 1] + np.stack([i * 731.0, i * 0.0, i * 377.0], 1)
    along = fbm3(q, 7, 1 / 520.0, 2)
    # joints: each layer is broken into blocks
    size = 210.0
    cell = np.floor(q[:, [0, 2]] / size)
    best, second, bid = np.full(len(p), 1e9), np.full(len(p), 1e9), np.zeros(len(p))
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            c = cell + [dx, dz]
            h = np.sin(c[:, 0] * 127.1 + c[:, 1] * 311.7 + i * 74.7) * 43758.5453
            h2 = np.sin(c[:, 0] * 269.5 + c[:, 1] * 183.3 + i * 21.3) * 43758.5453
            r1, r2 = h - np.floor(h), h2 - np.floor(h2)
            d = np.hypot(q[:, 0] - (c[:, 0] + r1) * size, q[:, 2] - (c[:, 1] + r2) * size)
            nb = d < best
            second = np.where(nb, best, np.minimum(second, d))
            bid = np.where(nb, r1 * 0.61 + r2 * 0.39, bid)
            best = np.minimum(best, d)
    joint = np.clip((second - best) / 34.0, 0, 1)
    e = np.minimum(t, 1 - t) * th
    bulge = smooth(0, 26, e) - 1  # rounded lips, deep seams between the layers
    under = -16 * (1 - t) ** 2  # each layer leans out a little at the top
    d = LAYER_OFF[i] + 44 * along + (bid - 0.5) * 52 + bulge * 30 + under - (1 - smooth(0, 1, joint)) * 26 + 7 * fbm3(p, 9, 1 / 85.0, 2)
    crev = np.clip(smooth(0, 22, e) * (0.35 + 0.65 * smooth(0, 1, joint)), 0, 1)
    return d, i, LAYER_BAND[i], crev, bid, t


def cliffs(gp, road):
    p, u, k, f, tid, own = gather(ROCHA | FRANJA | MURETA, 13)
    # turf painted over the rock in the original
    g = sample(tid, u, green, 7)
    g[~np.isin(tid, list(FRANJA | {28}))] = 0
    low = np.isin(tid, list(MURETA)).astype(float)
    # grass tiles that are walls or caps (not driven on)
    p2, u2, k2, f2, tid2, own2 = gather(GRAMA, 13, lambda b: (b["flags"] & 0x2000) != 0)
    f = np.concatenate([f, f2 + len(p)])
    g = np.r_[g, np.ones(len(p2))]
    low = np.r_[low, np.zeros(len(p2))]
    p = np.concatenate([p, p2])
    if FLIP:
        f = f[:, [0, 2, 1]]  # outwards, to the side the track sees
    p, f, _, (g, low) = weld_mesh(p, f, g, low)
    g, low = g[:, 0], low[:, 0]
    be = boundary(f)
    fixed = np.zeros(len(p), bool)
    fixed[be.reshape(-1)] = True
    n = vnormals(p, f)
    p0 = p.copy()
    p = laplace(p, f, fixed, 26)
    n = laplace(vnormals(p, f), f, np.zeros(len(p), bool), 14)
    n = nz(n)
    # border distance: full relief only away from the open edges
    d_edge = cKDTree(p0[np.unique(be.reshape(-1))]).query(p0)[0]
    d, li, band, crev, bid, t = strata(p, n)
    near = road.query(p0)
    dy = p0[:, 1] - gp[near[1], 1]
    # beside the road and at kart height the rock may only grow a little towards the track
    cap = np.where((dy < 420) & (near[0] < 700), 30.0, 95.0)
    d = np.minimum(d, cap)
    d = d * (1 - 0.75 * g) * (1 - 0.72 * low)
    turf = g * (26 + 16 * fbm3(p, 31, 1 / 120.0, 2))
    lim = 0.22 + 0.78 * smooth(0, 150, d_edge)
    p = p + n * ((d + turf) * lim)[:, None]
    n = vnormals(p, f)
    flat = smooth(0.45, 0.8, n[:, 1])
    tone = LAYER_TONE[li]
    col = np.stack([1.0 + 0.10 * tone[:, 0] + 0.05 * tone[:, 1], 0.98 + 0.09 * tone[:, 0], 0.94 + 0.10 * tone[:, 0] - 0.06 * tone[:, 1]], 1)
    col *= (0.90 + 0.20 * bid)[:, None] * (0.50 + 0.50 * crev)[:, None]
    col = col * (1 - 0.45 * flat[:, None]) + np.array([0.92, 1.0, 0.62]) * 0.45 * flat[:, None]
    # damp dark foot of the rock, salt line by the sea
    foot = np.clip(1 - np.maximum(dy, 0) / 170, 0, 1) * (near[0] < 500)
    col *= (1 - 0.28 * foot)[:, None]
    wet = 1 - smooth(20, 110, p[:, 1] + 20 * fbm3(p, 44, 1 / 200.0, 2))
    col = np.where(g[:, None] > 0.5, np.array([0.86, 0.80, 0.80]) * (0.80 + 0.40 * np.clip(fbm3(p, 45, 1 / 260.0, 2) + 0.5, 0, 1))[:, None], col)
    return dict(p=p, f=f, n=n, g=g, band=band.astype(float), col=col, wet=wet * 0.8, be=be, p0=p0, li=li, low=low)


def split_pairs(R):
    """Two material pairs: cream/red-brown stone and stone/turf. A triangle takes the turf pair when any corner has turf."""
    f, g, band = R["f"], R["g"], R["band"].copy()
    tf = (g[f] > 0.02).any(1)
    hasg = np.zeros(len(g), bool)
    hasg[f[tf].reshape(-1)] = True
    band[hasg] = 0
    # soft edge of the coloured layers
    for m, a, b, w in ((~tf, 2, 3, band), (tf, 2, 7, g)):
        q = f[m]
        ix, inv = np.unique(q, return_inverse=True)
        c = np.concatenate([enc(R["col"][ix]), R["wet"][ix, None]], 1)
        add(0, R["p"][ix], R["n"][ix], 0, c, np.stack([np.full(len(ix), a), np.full(len(ix), b), np.clip(w[ix], 0, 1) * 255, np.zeros(len(ix))], 1), inv.reshape(-1, 3), name="rocha")


def enc(c):
    """Linear multiplier (1 = neutral) to the vertex colour code of the shader (tint = c*c*4)."""
    return np.sqrt(np.clip(c, 0, 3.9) / 4)


def plateau_room(R, gp, base, out, inv):
    """How far the turf may go inwards: half way to the opposite face of the rock, and never over the driving area."""
    wall, ground = cKDTree(R["p"]), cKDTree(gp[:, [0, 2]])
    lim = np.full(len(base), 760.0)
    for t in np.arange(40.0, 1521.0, 30.0):
        q = base - out * t
        hit = np.zeros(len(q), bool)
        if t > 110:
            for h in (-60, -170):
                hit |= wall.query(q + [0, h, 0])[0] < 48
        lim = np.where(hit, np.minimum(lim, t * 0.52), lim)
        if t <= 760:
            d, i = ground.query(q[:, [0, 2]])
            dy = q[:, 1] - gp[i, 1]
            lim = np.where((d < 150) & (dy > -120) & (dy < 460), np.minimum(lim, max(t - 40.0, 0.0)), lim)
    # neighbours change little by little
    L = np.linalg.norm(base[inv[:, 0]] - base[inv[:, 1]], axis=1) * 0.8
    for _ in range(80):
        a = lim.copy()
        np.minimum.at(a, inv[:, 0], lim[inv[:, 1]] + L)
        np.minimum.at(a, inv[:, 1], lim[inv[:, 0]] + L)
        lim = a
    print("platô: %d pontos, %d encurtados" % (len(lim), (lim < 755).sum()))
    return lim


def ribbons(R, gp, gf):
    """The original cliffs are paper thin: close the tops with a turf plateau and sink the feet below the ground."""
    p, be, n0 = R["p"], R["be"], R["n"]
    a, b = be[:, 0], be[:, 1]
    mid = (p[a] + p[b]) / 2
    horiz = np.abs(p[a, 1] - p[b, 1]) < 0.9 * np.linalg.norm(p[a] - p[b], axis=1)
    # is the wall below or above this edge?
    cen = np.zeros_like(p)
    cnt = np.zeros(len(p))
    fc = p[R["f"]].mean(1)
    for j in range(3):
        np.add.at(cen, R["f"][:, j], fc)
        np.add.at(cnt, R["f"][:, j], 1)
    cen /= np.maximum(cnt, 1)[:, None]
    top = horiz & ((cen[a, 1] + cen[b, 1]) / 2 < mid[:, 1] - 4)
    foot = horiz & ~top
    for sel, kind in ((top, "topo"), (foot, "pe")):
        e = be[sel]
        vs, inv = np.unique(e, return_inverse=True)
        inv = inv.reshape(-1, 2)
        out = n0[vs] * [1, 0, 1]
        # smooth the direction along the line, so the strip does not fold
        for _ in range(12):
            s = np.zeros_like(out)
            np.add.at(s, inv[:, 0], out[inv[:, 1]])
            np.add.at(s, inv[:, 1], out[inv[:, 0]])
            out = nz(out + s)
        base = p[vs]
        if kind == "topo":
            steps = [(0, 0), (-60, 34), (-150, 52), (-300, 60), (-520, 20), (-760, -160)]
        else:
            steps = [(0, 0), (-14, -90), (-50, -330)]
        s = np.ones(len(vs))
        if kind == "topo":
            s = plateau_room(R, gp, base, out, inv) / 760.0
        full = smooth(0.8, 1.0, s)
        rows = []
        for j, (o, h) in enumerate(steps):
            hh = h * np.minimum(1, s * 1.6)
            if kind == "topo" and j == len(steps) - 1:  # the two sides of a thin rock meet on top of it
                hh = 14 * np.minimum(1, s * 1.6) * (1 - full) + h * full
            q = base + out * (o * s)[:, None] + np.stack([0 * hh, hh, 0 * hh], 1)
            if j:
                q = q + np.stack([0 * q[:, 0], 26 * fbm3(q, 51, 1 / 260.0, 2) * (kind == "topo") * np.minimum(1, s * 2), 0 * q[:, 0]], 1)
            rows.append(q)
        P = np.concatenate(rows)
        m = len(vs)
        F = []
        for j in range(len(steps) - 1):
            A, Bb = inv[:, 0] + j * m, inv[:, 1] + j * m
            F += [np.stack([Bb, A, A + m], 1), np.stack([Bb, A + m, Bb + m], 1)]
        F = np.concatenate(F)
        nn = vnormals(P, F)
        if kind == "topo":
            nn = np.where(nn[:, 1:2] < 0, -nn, nn)
            nn[:m] = nz(nn[:m] + n0[vs])
            add(0, P, nn, 0, np.r_[enc(np.array([0.84, 0.80, 0.78])), 0], [2, 7, 255, 0], F, name="topo")
            R["plateau"] = (rows[1], rows[2], rows[3])
        else:
            nn = np.tile(out, (len(steps), 1))
            add(0, P, nn, 0, np.r_[enc(np.array([0.62, 0.58, 0.52])), 0.3], [2, 3, 0, 0], F, name="pe")


# ---------------------------------------------------------------- vegetation helpers
class Cards:
    """Cut-out leaves: every card is a small curved strip."""
    def __init__(s):
        s.p, s.n, s.u, s.c, s.m, s.f, s.k = [], [], [], [], [], [], 0

    def strip(s, root, dirv, side, L, w, layer, droop, tint, sway, tr=200, rows=4, nrm=None, flip=False, taper=1.0):
        """root (N,3); leaf grows along dirv, bends to the ground by droop (0..1.5)."""
        N = len(root)
        if N == 0:
            return
        L, w, droop = (np.broadcast_to(np.asarray(x, float), (N,)) for x in (L, w, droop))
        t = np.linspace(0, 1, rows + 1)
        up = np.array([0.0, 1.0, 0.0])
        q, prev = [], root.astype(float).copy()
        d0 = nz(dirv)
        for j, x in enumerate(t):
            if j:
                a = nz(d0 - up * (droop * x)[:, None])
                prev = prev + a * (L / rows)[:, None]
            q.append(prev.copy())
        q = np.stack(q, 1)  # N, rows+1, 3
        sd = nz(side)
        hw = (w / 2)[:, None, None] * (taper + (1 - taper) * smooth(0, 0.55, t))[None, :, None]  # hanging clumps start narrow
        P = np.stack([q - sd[:, None] * hw, q + sd[:, None] * hw], 2)  # N,r,2,3
        if nrm is None:
            tan = np.gradient(q, axis=1)
            nr = nz(np.cross(np.broadcast_to(sd[:, None], tan.shape), tan))
            nr = np.where(nr[..., 1:2] < 0, -nr, nr)
        else:
            nr = np.broadcast_to(nrm[:, None], q.shape)
        v = t if flip else 1 - t
        uv = np.zeros((N, rows + 1, 2, 2))
        uv[:, :, 0, 0], uv[:, :, 1, 0] = 0.01, 0.99
        uv[..., 1] = np.clip(v, 0.005, 0.995)[None, :, None]
        shade = (0.55 + 0.55 * t)[None, :, None, None]
        c = np.broadcast_to(np.asarray(tint, float).reshape(-1, 1, 1, 3), (N, rows + 1, 2, 3)) * shade
        m = np.zeros((N, rows + 1, 2, 4))
        m[..., 0], m[..., 2] = layer, tr
        m[..., 3] = (np.broadcast_to(np.asarray(sway, float), (N,))[:, None] * t[None])[..., None]
        k = (rows + 1) * 2
        b = (np.arange(N) * k)[:, None, None] + s.k
        r = np.arange(rows)[None, :, None] * 2
        f = np.concatenate([b + r + np.array([0, 1, 3]), b + r + np.array([0, 3, 2])], 1).reshape(-1, 3)
        s.p.append(P.reshape(-1, 3)), s.n.append(np.repeat(nr[:, :, None], 2, 2).reshape(-1, 3)), s.u.append(uv.reshape(-1, 2)), s.c.append(c.reshape(-1, 3)), s.m.append(m.reshape(-1, 4)), s.f.append(f)
        s.k += N * k

    def done(s, name):
        if s.k:
            add(1, np.concatenate(s.p), np.concatenate(s.n), np.concatenate(s.u), np.concatenate([enc(np.concatenate(s.c)), np.zeros((s.k, 1))], 1), np.concatenate(s.m), np.concatenate(s.f), bake=False, name=name)


def rnd_dir(N, tilt=0.0):
    a = rng.random(N) * 2 * np.pi
    return np.stack([np.cos(a), np.full(N, tilt), np.sin(a)], 1), np.stack([-np.sin(a), np.zeros(N), np.cos(a)], 1)


def var_tint(N, base=(1, 1, 1), v=0.16):
    return np.asarray(base) * (1 + rng.normal(0, v, (N, 1))).clip(0.6, 1.5) * (1 + rng.normal(0, 0.06, (N, 3)))


def tufts(K, at, size, layer=0, per=3, tint=(1, 1, 1), nrm=None, sway=120):
    """Crossed grass cards, lit like the ground they stand on."""
    for j in range(per):
        d, s = rnd_dir(len(at))
        h = size * rng.uniform(0.75, 1.25, len(at))
        up = np.array([0, 1.0, 0]) + d * 0.22
        K.strip(at - [0, 4, 0], up, s, h, h * 1.15, layer, 0.25, var_tint(len(at), tint), sway, rows=2, nrm=np.tile([0.0, 1.0, 0.0], (len(at), 1)) if nrm is None else nrm)


def ferns(K, at, size):
    for j in range(9):
        a = j / 9 * 2 * np.pi + rng.random(len(at)) * 0.6
        d = np.stack([np.cos(a), np.full(len(at), rng.uniform(0.75, 1.25)), np.sin(a)], 1)
        s = np.stack([-np.sin(a), np.zeros(len(at)), np.cos(a)], 1)
        L = size * rng.uniform(0.8, 1.2, len(at))
        K.strip(at, d, s, L, L * 0.52, 2, 1.25, var_tint(len(at)), 90, rows=5)


def bushes(K, at, size, layer=5, n=11):
    for j in range(n):
        d, s = rnd_dir(len(at))
        c = at + d * (size * 0.42 * rng.random(len(at)))[:, None] + np.array([0, 1, 0]) * (size * rng.uniform(0.05, 0.42, len(at)))[:, None]
        up = nz(np.array([0, 1.0, 0]) + d * rng.uniform(0.1, 1.0, (len(at), 1)))
        w = size * rng.uniform(0.72, 1.05, len(at))
        K.strip(c - up * (w / 2)[:, None], up, s, w, w, layer, 0.15, var_tint(len(at)), 55, rows=2, nrm=nz(d * 0.8 + [0, 0.8, 0]))


def bananas(K, at, size):
    for j in range(8):
        a = j * 2.4 + rng.random(len(at)) * 0.7
        d = np.stack([np.cos(a), np.full(len(at), 1.5 - 0.09 * j), np.sin(a)], 1)
        s = np.stack([-np.sin(a), np.zeros(len(at)), np.cos(a)], 1)
        L = size * rng.uniform(0.85, 1.15, len(at))
        K.strip(at + [0, 0, 0], d, s, L, L * 0.46, 3, 1.15, var_tint(len(at), (0.95, 1.0, 0.9)), 70, rows=7)


# ---------------------------------------------------------------- solids
def tube(path, rad, seg, uvs, bark, tint, mat, name, cap=True, flat=0.0, wob=0.0):
    """Round (or slightly squared) trunk along a path; bark(u,v) relief."""
    path, rad = np.asarray(path, float), np.asarray(rad, float)
    t = nz(np.gradient(path, axis=0))
    ref = np.array([0, 0, 1.0]) if abs(t[0, 1]) > 0.7 else np.array([0, 1.0, 0])
    s = nz(np.cross(t, ref))
    w = np.cross(t, s)
    a = np.linspace(0, 2 * np.pi, seg + 1)
    ln = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    sq = 1 / np.maximum(np.abs(np.cos(a)) ** 6 + np.abs(np.sin(a)) ** 6, 1e-6) ** (1 / 6)
    prof = 1 + flat * (sq - 1)
    P, U = [], []
    for i in range(len(path)):
        r = rad[i] * prof * (1 + bark(a, ln[i]))
        P.append(path[i] + s[i] * (np.cos(a) * r)[:, None] + w[i] * (np.sin(a) * r)[:, None])
        U.append(np.stack([a / (2 * np.pi) * uvs[0], np.full(seg + 1, ln[i] / uvs[1])], 1))
    m = seg + 1
    P, U = np.concatenate(P), np.concatenate(U)
    i, j = np.meshgrid(np.arange(len(path) - 1), np.arange(seg), indexing="ij")
    q = (i * m + j).reshape(-1)
    F = np.concatenate([np.stack([q, q + 1, q + m + 1], 1), np.stack([q, q + m + 1, q + m], 1)])
    N = vnormals(P, F)
    for i in range(len(path)):
        x = nz(N[i * m] + N[i * m + seg])
        N[i * m] = N[i * m + seg] = x
    cen = np.repeat(path, m, 0)
    if np.mean(np.einsum("ij,ij->i", N, P - cen)) < 0:
        N, F = -N, F[:, [0, 2, 1]]
    if cap:
        for e, sg in ((0, -1), (len(path) - 1, 1)):
            b = len(P)
            ring = P[e * m:e * m + m]
            P = np.concatenate([P, ring, path[e:e + 1] + t[e] * sg * rad[e] * 0.10])
            U = np.concatenate([U, np.stack([0.5 + np.cos(a) * 0.3, 0.5 + np.sin(a) * 0.3], 1), [[0.5, 0.5]]])
            N = np.concatenate([N, np.tile(t[e] * sg, (m + 1, 1))])
            jj = np.arange(seg)
            F = np.concatenate([F, np.stack([b + jj, b + jj + 1, np.full(seg, b + m)], 1)])
    add(0, P, N, U, np.r_[enc(np.asarray(tint, float)), 0], [mat, mat, 0, 1], F, name=name)


def board(q, th, bev, tint, mat, name, uvl=520.0, u0=0.0, v01=(0.02, 0.98), wear=0.0, bits=None):
    """Bevelled plank: q = 4 top corners (a,b along the length; c,d back), thickness downwards."""
    q = np.asarray(q, float)
    n = nz(np.cross(q[1] - q[0], q[3] - q[0]))
    if n[1] < 0 and abs(n[1]) > 0.2:
        q = q[[3, 2, 1, 0]]
        n = -n
    L, ln = q[1] - q[0], np.linalg.norm(q[1] - q[0])
    l, w = L / ln, nz(q[3] - q[0])
    W2 = np.linalg.norm(q[3] - q[0])
    rows = max(2, int(ln / 90))
    x = np.linspace(0, 1, rows + 1)
    prof = [(0, -th), (0, -bev), (bev, 0), (W2 - bev, 0), (W2, -bev), (W2, -th)]  # across, height
    P, U, N = [], [], []
    pn = [-w, nz(-w * 0.8 + n * 0.6), nz(n * 0.95 - w * 0.3), nz(n * 0.95 + w * 0.3), nz(w * 0.8 + n * 0.6), w]
    seed = rng.random(3) * 10
    for xi in x:
        for (c, h), nn in zip(prof, pn):
            sag = -wear * (0.5 + 0.5 * np.sin(xi * 7 + seed[0])) if h == 0 else 0
            wv = 2.0 * np.sin(xi * 9 + seed[1]) if c in (0, W2) else 0
            P.append(q[0] + L * xi + w * (c + wv) + n * (h + sag))
            U.append((u0 + xi * ln / uvl, v01[0] + (v01[1] - v01[0]) * c / W2))
            N.append(nn)
    P, U, N = np.array(P), np.array(U), np.array(N)
    k = len(prof)
    i, j = np.meshgrid(np.arange(rows), np.arange(k - 1), indexing="ij")
    a = (i * k + j).reshape(-1)
    F = np.concatenate([np.stack([a, a + k, a + k + 1], 1), np.stack([a, a + k + 1, a + 1], 1)])
    for e, sg in ((0, -1), (rows, 1)):  # end grain
        b = len(P)
        P = np.concatenate([P, P[e * k:e * k + k]])
        N = np.concatenate([N, np.tile(l * sg, (k, 1))])
        U = np.concatenate([U, U[e * k:e * k + k] * [0.0, 1.0] + [U[e * k, 0], 0]])
        F = np.concatenate([F, [[b, b + 1, b + 4], [b, b + 4, b + 5], [b + 1, b + 2, b + 3], [b + 1, b + 3, b + 4]]])
    if bits is not None:
        bits.append((P, N, U, np.tile(np.r_[enc(np.asarray(tint, float)), 0], (len(P), 1)), np.tile([mat, mat, 0, 1.0], (len(P), 1)), F))
    else:
        add(0, P, N, U, np.r_[enc(np.asarray(tint, float)), 0], [mat, mat, 0, 1], F, name=name)


def flush(bits, name):
    n, o = 0, [[] for _ in range(6)]
    for b in bits:
        for k in range(5):
            o[k].append(b[k])
        o[5].append(b[5] + n)
        n += len(b[0])
    if n:
        o = [np.concatenate(x) for x in o]
        add(0, *o, name=name)


def rocks(at, size, tint=(1, 1, 1), name="pedras", sink=0.3, wet=0.0):
    """Boulders of the same stone, chipped by the same layers."""
    import trimesh
    for k, (c, s) in enumerate(zip(at, size)):
        ico = trimesh.creation.icosphere(subdivisions=4 if s > 140 else 3)
        d = np.asarray(ico.vertices)
        r = np.random.default_rng(int(abs(c[0] * 7 + c[2] * 13)) % (1 << 31))
        ax = r.uniform(0.7, 1.25, 3) * [1.1, 0.8, 1.1]
        # cut by random planes: facets with rounded edges
        h = np.full(len(d), 1.0)
        for _ in range(11):
            q = nz(r.standard_normal(3))
            h = np.minimum(h, r.uniform(0.66, 0.92) / np.maximum(d @ q, 1e-3))
        h = np.minimum(h, 1.0)
        p = d * (h[:, None]) * ax * s
        p = p * (1 + 0.07 * fbm3(p + c, 61, 1.2 / s, 3))[:, None]
        lay = np.sin((p[:, 1] + c[1]) / (s * 0.16) + 2 * fbm3(p + c, 62, 0.6 / s, 2))
        p = p * (1 + 0.035 * np.sign(lay) * np.abs(lay) ** 0.5 * (1 - np.abs(d[:, 1])))[:, None]
        p = p + c + [0, s * ax[1] * (1 - 2 * sink) * 0.8, 0]
        F = np.asarray(ico.faces)
        n = vnormals(p, F)
        col = np.asarray(tint, float) * (0.86 + 0.24 * r.random()) * (0.8 + 0.3 * (n[:, 1:2] * 0.5 + 0.5))
        col = np.where(n[:, 1:2] > 0.72, col * [0.9, 1.0, 0.66], col)
        w = np.clip(1 - (p[:, 1] - 10) / 70, 0, 1) * wet
        add(0, p, n, 0, np.concatenate([enc(col), w[:, None]], 1), [2, 3, 60 if r.random() < 0.3 else 0, 0], F, bake=name != "seixos", name=name)


def components(tiles):
    F = [(bi, f) for bi, b in enumerate(B) for f in range(4) if b["tile"][f] in tiles]
    key, par = {}, list(range(len(F)))

    def fd(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for i, (bi, f) in enumerate(F):
        for s in SUB[f]:
            k = tuple(np.round(V[B[bi]["idx"][s]] / 2).astype(int))
            if k in key:
                par[fd(i)] = fd(key[k])
            else:
                key[k] = i
    g = {}
    for i in range(len(F)):
        g.setdefault(fd(i), []).append(F[i])
    return list(g.values())


def pts(c):
    return np.concatenate([V[[B[bi]["idx"][s] for s in SUB[f]]] for bi, f in c])


# ---------------------------------------------------------------- objects
def palms(K, extra):
    crowns = components(FOLHA)
    trunks = components(TRONCO)
    bark = lambda a, l: 0.055 * ((l / 46.0) % 1.0) ** 1.6 + 0.02 * np.sin(a * 5 + l * 0.07)
    done = []
    for t in trunks:
        q = np.unique(np.round(pts(t)), axis=0)
        cr = min(crowns, key=lambda c: np.linalg.norm(np.median(pts(c), 0) - q[q[:, 1] > q[:, 1].max() - 60].mean(0)))
        top = np.median(pts(cr), 0)
        # centre line: from the foot to the crown, through the rings of the original trunk
        y0 = q[:, 1].min()
        foot = q[q[:, 1] < y0 + 70].mean(0)
        head = q[q[:, 1] > q[:, 1].max() - 70].mean(0)
        mid = q[np.abs(q[:, 1] - (y0 + q[:, 1].max()) / 2) < (q[:, 1].max() - y0) * 0.2]
        mid = mid.mean(0) if len(mid) else (foot + head) / 2
        r0 = np.clip(np.linalg.norm(q[q[:, 1] < y0 + 70][:, [0, 2]] - foot[[0, 2]], axis=1).mean(), 45, 105)
        done.append((foot - [0, 30, 0], mid, head, r0 * 0.80))
    for foot, mid, head, r0 in done:
        s = np.linspace(0, 1, 34)[:, None]
        ctl = 2 * mid - (foot + head) / 2
        path = (1 - s) ** 2 * foot + 2 * s * (1 - s) * ctl + s ** 2 * head
        H = np.linalg.norm(head - foot)
        rad = r0 * (0.62 + 0.38 * np.exp(-s[:, 0] * 7) - 0.18 * s[:, 0]) * min(1.0, 0.55 + H / 1400)
        tube(path, rad, 18, (3, 320), bark, (1.0, 0.95, 0.86), 6, "palmeira")
        crown(K, path[-1], nz(path[-1] - path[-3]), 560 if H > 700 else 430)
    # young palms where the original has none: only up on the plateaus
    for c, h in extra:
        a = rng.random() * 6.28
        head = c + [np.cos(a) * h * 0.25, h, np.sin(a) * h * 0.25]
        s = np.linspace(0, 1, 22)[:, None]
        path = (1 - s) ** 2 * c + 2 * s * (1 - s) * (c + [0, h * 0.6, 0]) + s ** 2 * head
        tube(path, 46 * (1 - 0.35 * s[:, 0]), 12, (2, 320), bark, (0.95, 0.92, 0.85), 6, "palmeira")
        crown(K, head, nz(path[-1] - path[-3]), h * 0.75)


def crown(K, c, axis, L):
    N = 17
    for ring, (el, dr, ln, cnt) in enumerate(((1.25, 1.35, 0.86, 6), (0.62, 1.30, 1.0, 9), (0.05, 1.05, 0.96, 9), (-0.55, 0.65, 0.72, 6))):
        a = np.arange(cnt) / cnt * 2 * np.pi + ring * 0.37 + rng.normal(0, 0.12, cnt)
        d = np.stack([np.cos(a), np.full(cnt, el), np.sin(a)], 1) + axis * 0.15
        s = np.stack([-np.sin(a), np.zeros(cnt), np.cos(a)], 1)
        l = L * ln * rng.uniform(0.9, 1.1, cnt)
        tint = np.array([[1.0, 1.0, 0.95], [1.0, 1.02, 0.9], [0.92, 0.96, 0.8], [1.25, 0.95, 0.55]][ring])
        root = np.tile(c + axis * 6, (cnt, 1))
        # two leaning blades per frond give it a real V section
        for sg in (-1, 1):
            side = nz(s + np.array([0, 0.42 * sg, 0]))
            K.strip(root, d, side, l, l * 0.40, 1, dr, var_tint(cnt, tint, 0.08), 150, rows=9)
    import trimesh
    for j in range(5):
        a = j * 1.256 + 0.4
        ico = trimesh.creation.icosphere(subdivisions=2)
        p = np.asarray(ico.vertices) * [26, 31, 26] + c + [np.cos(a) * 40, -34, np.sin(a) * 40]
        add(0, p, np.asarray(ico.vertices), np.asarray(ico.vertices)[:, :2] * 0.3, np.r_[enc(np.array([0.62, 0.50, 0.34])), 0], [5, 5, 0, 1], ico.faces, name="coco")


def fence():
    """The stakes of the original cut-out picture, as real logs: position, height and lean read from its shape."""
    bits = 0
    for bi, b in enumerate(B):
        for f in range(4):
            t = b["tile"][f]
            if t not in CERCA:
                continue
            a = T[t][1][..., 3] > 0
            h, w = a.shape
            co = corners(b["dlow"], f)
            s = SUB[f]
            P = np.array([V[b["idx"][k]] for k in s])
            U = np.array([co.get(k, (0, 0)) for k in s], float)
            A = np.linalg.lstsq(np.c_[U, U[:, 0] * U[:, 1], np.ones(4)], P, rcond=None)[0]
            at = lambda u, v: np.array([u, v, u * v, 1.0]) @ A
            nl, lab, st, _ = cv2.connectedComponentsWithStats(a.astype(np.uint8))
            for k in range(1, nl):
                x0, y0, ww, hh, area = st[k]
                if area < 0.004 * w * h or hh < 0.12 * h:
                    continue
                m = lab == k
                ys = np.linspace(y0 + hh * 0.04, y0 + hh * 0.98, 9).astype(int)
                cx, hw = [], []
                for y in ys:
                    xs = np.nonzero(m[y])[0]
                    cx.append(xs.mean() if len(xs) else cx[-1])
                    hw.append(len(xs) / 2 if len(xs) else hw[-1])
                n_st = max(1, int(round(np.median(hw) * 2 / (w * 0.17))))
                for j in range(n_st):
                    off = (j - (n_st - 1) / 2) * np.array(hw) * 2 / n_st
                    path = np.array([at((x + o) / w, y / h) for x, o, y in zip(cx, off, ys)])
                    unit = np.linalg.norm(at(1, 0.5) - at(0, 0.5)) / w
                    r = np.clip(np.array(hw) / n_st * unit, 9, 34)
                    if path[0, 1] < path[-1, 1]:
                        path, r = path[::-1], r[::-1]
                    # broken, slanted top and a foot well into the ground
                    path = np.concatenate([[path[0] + (path[0] - path[1]) * 0.25], path, [path[-1] - [0, 60, 0]]])
                    r = np.r_[r[0] * 0.35, r[0] * 0.92, r[1:], r[-1]] * rng.uniform(0.92, 1.08)
                    tone = rng.uniform(0.78, 1.18)
                    ph = rng.random() * 6
                    tube(path, r, 9, (1.0, 430), lambda aa, l, ph=ph: 0.10 * np.sin(aa * 3 + ph) + 0.05 * np.sin(aa * 7 + l * 0.03), np.array([1.0, 0.94, 0.88]) * tone, 5, "cerca", flat=0.4)
                    bits += 1
    print("cerca:", bits, "estacas")


def bridge():
    """Real planks across the bridges, resting on beams; the top stays exactly at the height the karts roll on."""
    bits, nails = [], 0
    for bi, b in enumerate(B):
        for f in range(4):
            t = b["tile"][f]
            if t not in PONTE and t not in BAIXO:
                continue
            co = corners(b["dlow"], f)
            s = SUB[f]
            if len(co) < 4:
                continue
            P = np.array([V[b["idx"][k]] for k in s])
            U = np.array([co[k] for k in s], float)
            o = {tuple(u.astype(int)): p for u, p in zip(U, P)}
            if len(o) < 4:
                continue
            at = lambda u, v: o[(0, 0)] * (1 - u) * (1 - v) + o[(1, 0)] * u * (1 - v) + o[(0, 1)] * (1 - u) * v + o[(1, 1)] * u * v
            top = t in PONTE
            NB = 3 if top else 2
            for j in range(NB):
                g = 0.016
                v0, v1 = (j + g) / NB, (j + 1 - g) / NB
                ov = rng.uniform(-0.05, 0.03) if t in (50, 53) else 0.0
                q = [at(ov, v0), at(1, v0), at(1, v1), at(ov, v1)]
                if top:
                    d = -abs(rng.normal(0, 1.2))
                    q = [x + [0, d, 0] for x in q]
                tone = rng.uniform(0.74, 1.16)
                hue = rng.normal(0, 0.04)
                tint = np.array([1.08 + hue, 1.0, 0.90 - hue]) * tone * (1.0 if top else 0.55)
                k = int(abs(P[:, 0].sum() * 3 + P[:, 2].sum() + j))
                board(q, 26 if top else 14, 6, tint, 9, "ponte", 620.0, (k % 97) / 97, bits=bits, wear=0.0)
    flush(bits, "ponte")


def beams():
    """Posts and braces: same place and size, as squared logs with worn edges; fascia as real boards."""
    n = 0
    for c in components({47, 48}):
        q = np.unique(np.round(pts(c)), axis=0)
        m = q.mean(0)
        _, _, vt = np.linalg.svd(q - m)
        ax = vt[0]
        t = (q - m) @ ax
        o = (q - m) - t[:, None] * ax
        r = np.clip(np.linalg.norm(o, axis=1).mean() * 0.78, 24, 90)
        L = np.linspace(t.min(), t.max(), max(6, int(np.ptp(t) / 70)))
        path = m + ax * L[:, None]
        ph = rng.random() * 6
        tone = rng.uniform(0.80, 1.08)
        tube(path, np.full(len(L), r), 16, (1.0, 460), lambda a, l, ph=ph: 0.030 * np.sin(a * 5 + ph) + 0.02 * np.sin(l * 0.011 + ph) + 0.015 * np.sin(a * 11 + l * 0.02),
             np.array([1.0, 0.95, 0.90]) * tone, 5, "viga", flat=0.85)
        # rope wound near both ends
        for e in (0.16, 0.84):
            k = path[0] * (1 - e) + path[-1] * e
            for j in range(5):
                a = np.linspace(0, 2 * np.pi, 21)
                s1 = nz(np.cross(ax, [0.3, 0.2, 1.0]))
                s2 = np.cross(ax, s1)
                sq = 1 / (np.abs(np.cos(a)) ** 6 + np.abs(np.sin(a)) ** 6) ** (1 / 6)
                ref = [0, 0, 1.0] if abs(nz(np.gradient(path, axis=0))[0, 1]) > 0.7 else [0, 1.0, 0]
                s1 = nz(np.cross(ax, ref))
                s2 = np.cross(ax, s1)
                rr = r * (1 + 0.85 * (sq - 1)) + 5
                ring = k + ax * (j - 2) * 11 + s1 * (np.cos(a) * rr)[:, None] + s2 * (np.sin(a) * rr)[:, None]
                tube(ring, np.full(21, 6.5), 6, (1, 40), lambda aa, l: 0.12 * np.sin(aa * 2 + l * 0.3), (1.55, 1.35, 1.0), 4, "corda", cap=False)
        n += 1
    bits = []
    for bi, b in enumerate(B):
        for f in range(4):
            if b["tile"][f] not in (49, 54):
                continue
            P = np.array([V[b["idx"][k]] for k in SUB[f]])
            P = P[np.argsort(-P[:, 1])]
            h = np.argmax(np.ptp(P[:, [0, 2]], axis=0)) * 2
            a, c = P[:2][np.argsort(P[:2, h])], P[2:][np.argsort(P[2:, h])]
            for v0, v1 in ((0.0, 0.485), (0.515, 1.0)):
                A = [a[0] * (1 - v0) + c[0] * v0, a[1] * (1 - v0) + c[1] * v0, a[1] * (1 - v1) + c[1] * v1, a[0] * (1 - v1) + c[0] * v1]
                board(A, 20, 5, np.array([1.0, 0.92, 0.84]) * rng.uniform(0.72, 0.98), 4, "viga", 520, rng.random(), bits=bits)
    flush(bits, "viga")
    print("vigas:", n)


def generic():
    """Ship, sails, totems and the like stay as drawn: their own art enlarged, plus relief, grain and the real light."""
    done = AREIA | GRAMA | LARGADA | ROCHA | FRANJA | MURETA | CERCA | FOLHA | TRONCO | PONTE | BAIXO | VIGA | QUEDA
    keep = {t for t in range(len(T)) if t not in done and not T[t][0] & 6}
    p, u, k, f, tid, own = gather(keep, 4)
    if FLIP:
        f = f[:, [0, 2, 1]]
    nc, _ = crease_normals(p, f)
    fi = f.reshape(-1)
    P, U, N, I = p[fi], u[fi], nc.reshape(-1, 3), tid[fi]
    wood = np.isin(I, [14, 34, 35, 36, 39, 40, 43, 44, 58, 59, 60, 61, 62, 63, 65, 77, 78, 108, 109, 117])
    sail = (I >= 79) & (I <= 116) & (I != 107) & (I != 108) & (I != 109)
    col = np.where(sail[:, None], [1.0, 0.98, 0.94], np.where(wood[:, None], [0.66, 0.82, 0.90], [1.0, 1.0, 1.0]))
    m = np.stack([I, np.where(wood, 4, 99), np.full(len(I), 32), np.full(len(I), 2)], 1)
    add(0, P, N, U, np.concatenate([enc(col), np.zeros((len(P), 1))], 1), m, np.arange(len(P)).reshape(-1, 3), name="navio")
    hid = [bi for bi, b in enumerate(B) if not W[bi] and not b["flags"] & 0x8000 and any(t >= 0 for t in b["tile"]) and not any(t >= 0 and T[t][0] & 6 and t not in QUEDA for t in b["tile"])]
    return hid


FLIP = None


def build_all():
    global FLIP, CONF
    CONF = colisao.Conferidor(LV)
    s = 0
    for b in B:
        if b["flags"] & 0x1000 and b["tile"][0] in AREIA:
            q = [V[b["idx"][k]] for k in SUB[0]]
            s += np.sign(np.cross(q[1] - q[0], q[2] - q[0])[1])
    FLIP = s < 0
    gp, gf, g, start = ground()
    road = cKDTree(gp)
    R = cliffs(gp, road)
    print("rocha", len(R["p"]), "chão", len(gp))
    split_pairs(R)
    ribbons(R, gp, gf)
    K = Cards()

    # ---- ground surface
    rk = cKDTree(R["p0"])
    dr = rk.query(gp)[0]
    n = vnormals(gp, gf)
    n = laplace(n, gf, np.zeros(len(gp), bool), 6)
    sea = gp[:, 1] < 46
    wet = (1 - smooth(8, 60, gp[:, 1] + 14 * fbm3(gp, 71, 1 / 260.0, 2))) * 0.85
    # the raised pool of the beach: ground just around its shore is wet as well
    WP = np.unique(np.concatenate([V[B[i]["idx"]] for i in range(len(B)) if W[i]]), axis=0)
    wd = cKDTree(WP).query(gp)[0]
    wet = np.maximum(wet, 0.75 * (1 - smooth(20, 150, wd)))
    worn = 0.5 + 0.5 * np.clip(fbm3(gp, 72, 1 / 1400.0, 3), -1, 1)
    pat = np.clip(0.5 + 0.8 * fbm3(gp, 77, 1 / 620.0, 3), 0, 1)
    col = np.stack([0.84 + 0.12 * worn, 0.80 + 0.11 * worn, 0.89 + 0.06 * worn], 1) * (0.86 + 0.20 * pat)[:, None]
    ruv = route_uv(gp)
    col *= (1 - 0.22 * (1 - smooth(0, 120, dr)))[:, None]
    gcol = np.stack([0.84 + 0.30 * worn, 0.80 + 0.12 * worn, 0.8 * np.ones(len(gp))], 1)
    col = np.where(g[:, None] > 0.5, gcol, col)
    peb = np.clip((1 - smooth(40, 230, dr)) * 0.62 + (1 - smooth(30, 260, wd)) * 0.55 + 0.35 * fbm3(gp, 73, 1 / 300.0, 3) - 0.12, 0, 1)
    tg = (g[gf] > 0.02).any(1)
    st_ = (start[gf] > 0.6).all(1)
    touch = np.zeros(len(gp), bool)
    touch[gf[tg].reshape(-1)] = True
    peb[touch] = 0
    for m, b, w in ((tg & ~st_, 1, g), (~tg & ~st_, 8, peb)):
        ix, inv = np.unique(gf[m], return_inverse=True)
        add(0, gp[ix], n[ix], ruv[ix], np.concatenate([enc(col[ix]), wet[ix, None]], 1), np.stack([np.zeros(len(ix)), np.full(len(ix), b), np.clip(w[ix], 0, 1) * 255, np.full(len(ix), 4)], 1), inv.reshape(-1, 3), name="chao")
    startline()

    # ---- banks: the beach goes on under the sea, higher edges fall as earth and rock
    be = boundary(gf)
    vs, inv = np.unique(be, return_inverse=True)
    inv = inv.reshape(-1, 2)
    d = gp[be[:, 1]] - gp[be[:, 0]]
    on = nz(np.stack([-d[:, 2], 0 * d[:, 0], d[:, 0]], 1))
    cen = np.zeros_like(gp)
    cnt = np.zeros(len(gp))
    fc = gp[gf].mean(1)
    for j in range(3):
        np.add.at(cen, gf[:, j], fc)
        np.add.at(cnt, gf[:, j], 1)
    cen /= np.maximum(cnt, 1)[:, None]
    mid = (gp[be[:, 0]] + gp[be[:, 1]]) / 2
    sg = np.sign(np.einsum("ij,ij->i", on, mid - (cen[be[:, 0]] + cen[be[:, 1]]) / 2))
    on *= np.where(sg == 0, 1, sg)[:, None]
    out = np.zeros((len(vs), 3))
    np.add.at(out, inv[:, 0], on)
    np.add.at(out, inv[:, 1], on)
    out = nz(out)
    for _ in range(5):
        a = out.copy()
        np.add.at(a, inv[:, 0], out[inv[:, 1]])
        np.add.at(a, inv[:, 1], out[inv[:, 0]])
        out = nz(a)
    base = gp[vs]
    high = smooth(90, 260, base[:, 1])[:, None]
    steps = [(0, 0, 0, 0), (90, -22, 26, -60), (330, -110, 60, -200), (900, -300, 110, -420), (2200, -620, 200, -1100)]
    rows = []
    for j, (o1, h1, o2, h2) in enumerate(steps):
        q = base + out * (o1 * (1 - high) + o2 * high) + np.array([0, 1.0, 0]) * (h1 * (1 - high) + h2 * high)
        if j:
            q[:, 1] += 14 * j * fbm3(q, 74, 1 / 420.0, 2)
        rows.append(q)
    P = np.concatenate(rows)
    m = len(vs)
    F = np.concatenate([np.concatenate([np.stack([inv[:, 0] + j * m, inv[:, 1] + j * m, inv[:, 1] + j * m + m], 1), np.stack([inv[:, 0] + j * m, inv[:, 1] + j * m + m, inv[:, 0] + j * m + m], 1)]) for j in range(len(steps) - 1)])
    F = orient(P, F)
    # a bank never enters lower ground where karts drive (colisao.py): there it falls straight from the edge
    global BANK_MOVE
    cap = colisao.colunas(CONF, base, out, inv)
    PB = P.copy()
    for j in range(1, len(steps)):
        o = np.einsum("ij,ij->i", P[j * m:j * m + m] - base, out)
        PB[j * m:j * m + m] += out * (np.minimum(o, cap + 2 * j) - o)[:, None]
    BANK_MOVE = (P.copy(), PB - P)
    print("barranco: %d de %d colunas encurtadas" % ((cap < 110).sum(), m))
    nb = vnormals(P, F)
    nb = np.where(nb[:, 1:2] < 0, -nb, nb)
    nb[:m] = nz(nb[:m] + n[vs] * 2)
    lowF = (P[F][:, :, 1].max(1) < 5000) & (np.repeat(high[:, 0][None], len(steps), 0).reshape(-1)[F].max(1) < 0.5)
    wb = np.clip(1 - smooth(0, 60, P[:, 1]), 0, 1) * 0.85
    gb = np.tile(g[vs], len(steps))
    for sel, a, b, w, c in ((lowF, 0, 8, np.clip(0.4 + 0.5 * fbm3(P, 75, 1 / 300.0, 2), 0, 1), (0.80, 0.76, 0.82)), (~lowF, 2, 3, np.zeros(len(P)), (0.8, 0.75, 0.68))):
        if sel.any():
            ix, iv = np.unique(F[sel], return_inverse=True)
            add(0, PB[ix], nb[ix], 0, np.concatenate([np.tile(enc(np.array(c)), (len(ix), 1)), wb[ix, None]], 1), np.stack([np.full(len(ix), a), np.full(len(ix), b), w[ix] * 255, np.zeros(len(ix))], 1), iv.reshape(-1, 3), name="barranco")
    global GROUND_N, GROUND_F
    GROUND_N, GROUND_F = len(gp), gf
    floor = np.concatenate([gp, P])
    global FLOOR_N
    FLOOR_N = np.concatenate([vnormals(gp, gf), nb])

    # ---- sea
    sea_mesh(floor, R)
    falls()

    # ---- wood and objects
    fence()
    bridge()
    beams()
    hid = generic() + signs() + pads()

    plants(K, gp, gf, g, dr, wd, R, road)
    K.done("folhas")
    settle()
    return hid


GROUND_N, GROUND_F, FLOOR_N = 0, None, None
CONF, BANK_MOVE = None, None


def settle():
    """Nothing solid stands inside the area the karts reach unless it has its own collider (colisores.txt)."""
    P0, D = BANK_MOVE
    k = np.linalg.norm(D, axis=1) > 3
    t = cKDTree(P0[k])
    for d in PARTS:  # plants that hung from a shortened bank go with it
        if d["name"] == "folhas":
            q, i = t.query(d["p"], distance_upper_bound=70, workers=4)
            ok = np.isfinite(q)
            w = np.zeros(len(q))
            w[ok] = 1 - smooth(35, 70, q[ok])
            mv = np.zeros((len(q), 3))
            mv[ok] = D[k][i[ok]]
            d["p"] = (d["p"] + mv * w[:, None]).astype(np.float32)
    return colisao.gravar_colisores(CONF, PARTS, colisao.ajustar(CONF, PARTS), OUT + "/colisores.txt", LV)


def signs():
    """Arrow boards: the painted cut-out as three real planks with nails, on a post. Same place, size and direction."""
    from shapely.geometry import Polygon, box
    hid = []
    for bi, b in enumerate(B):
        if 17 not in b["tile"] or 18 not in b["tile"]:
            continue
        hid.append(bi)
        at = {}
        for f in range(4):
            co = corners(b["dlow"], f)
            for s in SUB[f]:
                at[(b["tile"][f],) + tuple(int(x) for x in co[s])] = V[b["idx"][s]]
        tail, mid, tip, low = at[(17, 1, 0)], at[(17, 0, 0)], at[(18, 0, 0)], at[(17, 0, 1)]
        W1, H1 = np.linalg.norm(tip - tail) / 2, mid[1] - low[1]
        l, up = nz(tip - tail), np.array([0, 1.0, 0])
        nn = nz(np.cross(l, up))
        r = np.random.default_rng(bi)
        shape = Polygon([(-0.98, -0.5), (0.29, -0.5), (0.27, -0.89), (0.55, -0.90), (1.0, 0), (0.55, 0.90), (0.27, 0.89), (0.29, 0.5), (-0.98, 0.5)])
        for y0, y1 in ((-0.93, -0.5), (-0.5, -0.165), (-0.165, 0.165), (0.165, 0.5), (0.5, 0.93)):
            j = r.uniform(-0.05, 0.03)
            g = shape.intersection(box(-0.98 + abs(j), y0 + 0.012, 1, y1 - 0.012))
            if g.is_empty or g.geom_type != "Polygon":
                continue
            o = np.array(g.exterior.coords)[:-1] * [W1, H1]
            c = o.mean(0)
            ins = c + (o - c) * (1 - 5.0 / np.maximum(np.linalg.norm(o - c, axis=1), 20))[:, None]
            tilt = r.normal(0, 1.6)
            tint = np.array([2.35, 0.40, 0.26]) * r.uniform(0.82, 1.12)
            to = lambda q, z: mid + l * q[:, :1] + up * q[:, 1:] + nn * (z + tilt)
            m = len(o)
            rings = [(ins, 13.0, nn), (o, 8.0, None), (o, -8.0, None), (ins, -13.0, -nn)]
            uv = lambda q: np.stack([q[:, 0] / 430 + bi * 0.17, (q[:, 1] / H1 - y0) / (y1 - y0) * 0.94 + 0.03], 1)
            for (q, z, n0) in (rings[0], rings[3]):
                F = np.array([[0, a, a + 1] for a in range(1, m - 1)])
                add(0, to(q, z), np.tile(n0, (m, 1)), uv(q), np.r_[enc(tint), 0], [4, 4, 0, 1], F, name="placa")
            for (qa, za, _), (qb, zb, _) in zip(rings[:-1], rings[1:]):
                for a in range(m):
                    k = (a + 1) % m
                    P = np.concatenate([to(qa[[a, k]], za), to(qb[[k, a]], zb)])
                    n0 = nz(np.cross(P[1] - P[0], P[3] - P[0]))
                    if n0 @ (P.mean(0) - to(c[None], 0)[0]) < 0:
                        n0 = -n0
                    add(0, P, np.tile(n0, (4, 1)), uv(np.concatenate([qa[[a, k]], qb[[k, a]]])), np.r_[enc(tint * (1.15 if za != 8.0 or zb != -8.0 else 0.8)), 0], [4, 4, 0, 1], np.array([[0, 1, 2], [0, 2, 3]]), name="placa")
        top, foot = mid + up * H1 * 0.62, low - up * 60
        for z in (-46.0,):
            s = np.linspace(0, 1, 8)[:, None]
            tube(foot + (top - foot) * s + nn * z, np.full(8, 32.0), 14, (1.0, 460), lambda a, x: 0.03 * np.sin(a * 5 + x * 0.01), np.array([0.92, 0.86, 0.80]), 5, "placa", flat=0.7)
        import trimesh
        ico = trimesh.creation.icosphere(subdivisions=2)
        d = np.asarray(ico.vertices)
        for y in (-0.33, 0.0, 0.33):
            for sg in (-1, 1):
                add(0, mid + d * 8 + up * y * H1 + nn * 12 * sg, d, d[:, :2] * 0.1, np.r_[enc(np.array([1.3, 1.5, 1.8])), 0.6], [2, 2, 0, 0], ico.faces, name="placa")
    print("placas:", len(hid))
    return hid


def pads():
    """Turbo pads: a plate with running arrows of light (mode 3 of the shader), exactly on the original faces."""
    hid = []
    for bi, b in enumerate(B):
        if 71 not in b["tile"]:
            continue
        hid.append(bi)
        q = V[b["idx"][:4]].astype(float)
        x1, x0 = q[[0, 1]], q[[2, 3]]  # karts come from +x
        P, U, F = [], [], []
        t = np.linspace(0, 1, 9)
        for v in t:
            for u in t:
                a = x1[0] * (1 - u) + x1[1] * u
                c = x0[0] * (1 - u) + x0[1] * u
                P.append(a * (1 - v) + c * v + [0, 3.0, 0]), U.append((u, v))
        for i in range(8):
            for j in range(8):
                a = i * 9 + j
                F += [[a, a + 1, a + 10], [a, a + 10, a + 9]]
        P = np.array(P)
        gap = PADGAP(P)
        P[:, 1] += gap
        add(0, P, np.tile([0.0, 1.0, 0.0], (81, 1)), np.array(U), np.r_[enc(np.ones(3)), 0], [0, 0, 0, 3], np.array(F), name="turbo")
    print("turbo:", len(hid))
    return hid


def PADGAP(P):
    g = [d for d in PARTS if d["name"] == "chao"]
    q = np.concatenate([d["p"] for d in g])
    d, i = cKDTree(q[:, [0, 2]]).query(P[:, [0, 2]], k=4)
    hit = d[:, 0] < 70
    over = (q[i, 1].max(1) - P[:, 1])[hit]
    print("  chão sob a almofada: %d de %d pontos, sobra %.1f" % (hit.sum(), len(P), over.max() if len(over) else 0))
    return max(0.0, min(12.0, over.max() + 3)) if len(over) else 0.0


def startline():
    p, u, k, f, tid, own = gather(LARGADA, 8)
    f = orient(p, f)
    n = np.tile([0.0, 1.0, 0.0], (len(p), 1))
    add(0, p, n, u, np.r_[enc(np.array([1.0, 1.0, 1.0])), 0], [120, 0, 40, 2], f, name="largada")
    # a crisp worn chequer, painted on packed sand
    os.makedirs(OUT + "/tiles", exist_ok=True)
    S = 512
    y, x = np.mgrid[0:S, 0:S]
    q = np.stack([x.ravel(), np.zeros(S * S), y.ravel()], 1).astype(float)
    r0 = np.random.default_rng(81)
    w = sum(a * (lambda m: m / m.std())(cv2.GaussianBlur(r0.standard_normal((S, S)).astype(np.float32), (0, 0), sg)) for sg, a in ((34, 0.55), (12, 0.34), (4, 0.26), (1.5, 0.16)))
    gr = fbm3(q, 82, 1 / 9.0, 2).reshape(S, S)
    src = T[107][1]
    black = src[src.shape[0] // 4, src.shape[1] // 4, :3].mean() < 128
    ck = ((x // 256 + y // 256) % 2 == (1 if black else 0))
    c = np.where(ck[..., None], [214, 206, 190], [44, 41, 42]).astype(float) * (1 + 0.05 * gr[..., None])
    sand = np.array([206, 158, 102]) * (1 + 0.08 * gr[..., None])
    k = np.clip(smooth(0.80, 1.35, w) + 0.10 * (w > 0.3), 0, 1)[..., None]
    c = c * (1 - k) + sand * k
    cv2.imwrite(OUT + "/tiles/120_b.jpg", np.clip(c[..., ::-1], 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95])
    h = cv2.GaussianBlur((1 - k[..., 0]).astype(np.float32), (0, 0), 1.5) + 0.05 * gr.astype(np.float32)
    gx, gy = cv2.Sobel(h, cv2.CV_32F, 1, 0) * 0.3, cv2.Sobel(h, cv2.CV_32F, 0, 1) * 0.3
    cv2.imwrite(OUT + "/tiles/120_n.jpg", np.clip(np.dstack([0.72 + 0 * h, -gy * 0.5 + 0.5, -gx * 0.5 + 0.5]) * 255, 0, 255).astype(np.uint8))


def sea_mesh(floor, R):
    """One sea to the horizon at the level of the game's water, plus the raised pool of the beach."""
    # height of the bottom, from above
    lo, cell = np.array([-26000.0, -20000.0]), 50.0
    nx, nz_ = 1040, 800
    H = np.full((nz_, nx), -1e9, np.float32)
    ij = ((floor[:, [0, 2]] - lo) / cell).astype(int)
    ok = (ij >= 0).all(1) & (ij[:, 0] < nx) & (ij[:, 1] < nz_)
    np.maximum.at(H, (ij[ok, 1], ij[ok, 0]), floor[ok, 1])
    known = H > -1e8
    k9 = np.ones((3, 3), np.uint8)
    for _ in range(6):
        d = cv2.dilate(H, k9)
        H = np.where(known, H, np.where(d > -1e8, d - 14, H))
        known = H > -1e8
    rp = np.concatenate([R["p"][::3], R["p0"][R["be"][:, 0]]])
    rp = rp[np.abs(rp[:, 1]) < 90]
    land = np.concatenate([np.stack([lo[0] + (np.nonzero(H > 0)[1] + 0.5) * cell, lo[1] + (np.nonzero(H > 0)[0] + 0.5) * cell], 1), rp[:, [0, 2]]])
    shore = cKDTree(land)

    def info(p, y):
        d = shore.query(p)[0]
        i = ((p - lo) / cell).astype(int)
        ins = (i >= 0).all(1) & (i[:, 0] < nx) & (i[:, 1] < nz_)
        h = np.full(len(p), -1e9)
        h[ins] = H[i[ins, 1], i[ins, 0]]
        dep = np.where(h > -1e8, y - h, 260 + d * 0.35)
        return np.clip(dep, -40, 900), d
    # fine near the land, coarse far away
    P, F, k = [], [], 0
    for (x0, x1, z0, z1, st) in ((-26000, 26000, -20000, 20000, 125.0),):
        X, Z = np.meshgrid(np.arange(x0, x1 + 1, st), np.arange(z0, z1 + 1, st))
        a = np.arange((X.shape[0] - 1) * X.shape[1]).reshape(X.shape[0] - 1, X.shape[1])[:, :-1].reshape(-1)
        P = np.stack([X.ravel(), Z.ravel()], 1)
        w = X.shape[1]
        F = np.concatenate([np.stack([a, a + w, a + w + 1], 1), np.stack([a, a + w + 1, a + 1], 1)])
    dep, d = info(P, 0.0)
    lvl = 4.0
    bury = (dep < -36)
    F = F[~bury[F].all(1)]
    # the shore: cells five times finer, with the depth of the ground surface itself
    near = ((dep > -60) & (dep < 60) | (d < 260))[F].any(1)
    nc = len(X[0])
    cid = np.unique(F[near].min(1))  # both triangles of a cell share its first corner
    M = 5
    g = np.arange(M + 1) / M * 125.0
    gx, gz = np.meshgrid(g, g)
    fp = (P[cid][:, None] + np.stack([gx.ravel(), gz.ravel()], 1)[None]).reshape(-1, 2)
    a = (np.arange(M)[:, None] * (M + 1) + np.arange(M)).reshape(-1)
    w = M + 1
    ff = np.concatenate([np.stack([a, a + w, a + w + 1], 1), np.stack([a, a + w + 1, a + 1], 1)])
    ff = (ff[None] + (np.arange(len(cid)) * w * w)[:, None, None]).reshape(-1, 3)
    fp, iv = np.unique(np.round(fp).astype(int), axis=0, return_inverse=True)
    ff, fp = iv.reshape(-1)[ff], fp.astype(float)
    F = F[~np.isin(F.min(1), cid)]
    k = (np.abs(floor[:, 1]) < 260) & (FLOOR_N[:, 1] > 0.3)
    fl, fn = floor[k], FLOOR_N[k]
    dd, ii = cKDTree(fl[:, [0, 2]]).query(fp, k=4)
    slope = -(fn[ii, 0] * (fp[:, None, 0] - fl[ii, 0]) + fn[ii, 2] * (fp[:, None, 1] - fl[ii, 2])) / fn[ii, 1]
    wg = 1 / (dd ** 2 + 4.0)
    h = ((fl[ii, 1] + np.clip(slope, -60, 60)) * wg).sum(1) / wg.sum(1)
    d1, dist = info(fp, 0.0)
    t = smooth(120, 260, dd[:, 0])
    d1 = (lvl - h) * (1 - t) + d1 * t
    dry = np.concatenate([fp[d1 < 0], rp[:, [0, 2]]])
    s1 = cKDTree(dry).query(fp)[0]
    s1 = np.maximum(s1 - 12, 0)
    ff = ff[~(d1[ff] < -14).all(1)]
    print("orla fina: %d células, %d triângulos" % (len(cid), len(ff)))
    up = lambda q: np.tile([0.0, 1.0, 0.0], (len(q), 1))
    p3 = lambda q: np.stack([q[:, 0], np.full(len(q), lvl), q[:, 1]], 1)
    add(2, p3(P), up(P), np.stack([dep, d], 1), [0.5, 0.5, 0.5, 1.0], 0, F, bake=False, name="mar")
    add(2, p3(fp), up(fp), np.stack([d1, s1], 1), [0.5, 0.5, 0.5, 1.0], 0, ff, bake=False, name="orla")
    # ring out to the horizon
    r = [(26000, 20000), (40000, 36000), (70000, 66000), (112000, 112000)]
    q, f = [], []
    for j, (a, b) in enumerate(r):
        t = np.linspace(-1, 1, 25)
        ring = np.concatenate([np.stack([t * a, 0 * t - b], 1), np.stack([0 * t + a, t * b], 1), np.stack([-t * a, 0 * t + b], 1), np.stack([0 * t - a, -t * b], 1)])
        q.append(ring)
        if j:
            m = len(ring)
            i = np.arange(m)
            i2 = (i + 1) % m
            f += [np.stack([(j - 1) * m + i, j * m + i, j * m + i2], 1), np.stack([(j - 1) * m + i, j * m + i2, (j - 1) * m + i2], 1)]
    q = np.concatenate(q)
    add(2, np.stack([q[:, 0], np.full(len(q), lvl), q[:, 1]], 1), np.tile([0.0, 1.0, 0.0], (len(q), 1)), [900.0, 9000.0], [0.5, 0.5, 0.5, 1.0], 0, np.concatenate(f), bake=False, name="mar_longe")
    # the pool that climbs the beach: the game's own surface
    PP, FF, k = [], [], 0
    for bi, b in enumerate(B):
        if not W[bi]:
            continue
        y = V[b["idx"]][:, 1]
        if y.max() < 10:
            continue
        for fc in range(4):
            P1 = np.array([V[b["idx"][s]] for s in SUB[fc]])
            t = np.linspace(0, 1, 5)
            x, yy = np.meshgrid(t, t)
            x, yy = x.reshape(-1, 1), yy.reshape(-1, 1)
            PP.append((1 - x) * (1 - yy) * P1[0] + x * (1 - yy) * P1[1] + x * yy * P1[2] + (1 - x) * yy * P1[3])
            a = (np.arange(4)[:, None] * 5 + np.arange(4)).reshape(-1)
            FF += [np.stack([a, a + 1, a + 6], 1) + k, np.stack([a, a + 6, a + 5], 1) + k]
            k += 25
    if PP:
        PP, FF = np.concatenate(PP), np.concatenate(FF)
        fl = cKDTree(floor[:, [0, 2]])
        dd, ii = fl.query(PP[:, [0, 2]], k=6)
        hh = floor[ii, 1].max(1)
        dp = np.where(dd[:, 0] < 260, PP[:, 1] - hh, 300)
        dry = floor[floor[:, 1] > 30]
        # shore of the pool = where the ground comes above its surface
        tree = cKDTree(PP[dp < 6][:, [0, 2]]) if (dp < 6).any() else None
        sh = tree.query(PP[:, [0, 2]])[0] if tree else np.full(len(PP), 500.0)
        print("poça:", len(PP), "prof", np.percentile(dp, [5, 50, 95]).round())
        # the karts drive on this surface: a sheet of water that deepens slowly away from the sand
        # distance to the drivable ground itself: its triangles near the pool, sampled every few units
        lo2, hi2 = PP.min(0) - 300, PP.max(0) + 300
        tri = floor[GROUND_F]
        tri = tri[((tri > lo2) & (tri < hi2)).all((1, 2))][:, :, [0, 2]]
        M = 9
        w3 = np.array([(i, j, M - i - j) for i in range(M + 1) for j in range(M + 1 - i)], float) / M
        gd = cKDTree(np.einsum("kv,tvc->tkc", w3, tri).reshape(-1, 2)).query(PP[:, [0, 2]])[0]
        dp = np.clip((gd - 26 + 22 * fbm3(PP, 76, 1 / 210.0, 3)) * 0.22, -6, 70)
        FO = orient(PP, FF)
        up = np.tile([0.0, 1.0, 0.0], (len(PP), 1))
        add(0, PP - np.array([0, 1.0, 0]) * (3 + np.maximum(dp, 0)[:, None] * 0.9), up, 0, np.r_[enc(np.array([0.93, 0.92, 0.90])), 0.75], [0, 8, 90, 0], FO, name="fundo")
        add(2, PP + [0, 1.5, 0], up, np.stack([dp, np.maximum(gd * 0.9 - 20, 0)], 1), [0.5, 0.5, 0.5, 0.12], 0, FO, bake=False, name="poca")


def falls():
    for c in components(QUEDA):
        q = pts(c)
        m = q.mean(0)
        _, _, vt = np.linalg.svd((q - m)[:, [0, 2]])
        ax = np.array([vt[0][0], 0, vt[0][1]])
        lo, hi = ((q - m) @ ax).min(), ((q - m) @ ax).max()
        y0, y1 = q[:, 1].min(), q[:, 1].max()
        for sheet, (off, su) in enumerate(((0.0, 0.0), (26.0, 0.43))):
            P, F, k = [], [], 0
            for bi, f in c:
                a, u, kk, t = face_grid(bi, f, 6)
                P.append(a)
                F.append(t + k)
                k += len(a)
            P, F = np.concatenate(P), np.concatenate(F)
            if FLIP:
                F = F[:, [0, 2, 1]]
            P, F, _, _ = weld_mesh(P, F)
            n = vnormals(P, F)
            s = ((P - m) @ ax - lo) / (hi - lo)
            P = P + n * (off + 14 * fbm3(P * [1, 0.25, 1], 91 + sheet, 1 / 160.0, 2))[:, None]
            foam = np.clip(1 - (P[:, 1] - max(y0, 0)) / 260, 0, 1)
            add(3, P, n, np.stack([s * (hi - lo) / 420.0 + su, -P[:, 1] / 420.0], 1), np.stack([s, foam, 0 * s, 0 * s], 1), 0, F, bake=False, name="cachoeira")


def scatter(p, f, n, want, weight=None, seed=0):
    """Random points on triangles, proportional to area (times a per-triangle weight)."""
    r = np.random.default_rng(1000 + seed)
    A = np.linalg.norm(np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]), axis=1) * (1 if weight is None else weight)
    if A.sum() <= 0:
        return np.zeros(0, int), np.zeros((0, 3)), np.zeros((0, 3))
    i = r.choice(len(f), int(want), p=A / A.sum())
    a, b = np.sqrt(r.random(len(i))), r.random(len(i))
    w = np.stack([1 - a, a * (1 - b), a * b], 1)[:, :, None]
    return i, (p[f[i]] * w).sum(1), nz((n[f[i]] * w).sum(1))


def thin(p, r):
    """Keeps points at least r apart."""
    keep, t = [], cKDTree(p)
    dead = np.zeros(len(p), bool)
    for i in range(len(p)):
        if not dead[i]:
            keep.append(i)
            dead[t.query_ball_point(p[i], r)] = True
    return np.array(keep, int)


def plants(K, gp, gf, g, dr, wd, R, road):
    n = vnormals(gp, gf)
    fg = g[gf].min(1)
    # lawn: a carpet of short tufts, taller away from the middle of the grass patches' driving side
    i, p, q = scatter(gp, gf, n, 15000, (fg > 0.45).astype(float), 1)
    h = 26 + 18 * smooth(160, 20, 0 * p[:, 0] + dr[gf[i]].mean(1)) + 9 * rng.random(len(p))
    tufts(K, p, h, 0, 2, (1.0, 1.0, 0.92), sway=70)
    # taller clumps, flowers and ferns only close to the rock (outside the racing width)
    foot = (dr < 95) & (gp[:, 1] > 20) & (wd > 200)
    ff = foot[gf].all(1).astype(float)
    i, p, q = scatter(gp, gf, n, 9000, ff, 2)
    p = p[thin(p, 46)]
    tufts(K, p, 78, 0, 3, (0.95, 1.0, 0.9), sway=110)
    p = p[thin(p, 210)]
    r = rng.random(len(p))
    away = np.zeros_like(p)
    d, j = cKDTree(R["p0"]).query(p)
    away = (R["p0"][j] - p) * [1, 0, 1]
    away = away / (np.linalg.norm(away, axis=1, keepdims=True) + 1e-6) * np.minimum(d, 34)[:, None]
    p = p + away
    ferns(K, p[r < 0.42], 128)
    bushes(K, p[(r >= 0.42) & (r < 0.60)] + [0, -8, 0], 112)
    bushes(K, p[(r >= 0.60) & (r < 0.72)] + [0, -8, 0], 104, 6, 7)
    ferns(K, p[(r >= 0.72) & (r < 0.80)], 104)
    s = p[r >= 0.80]
    rocks(s[:130], rng.uniform(26, 66, len(s[:130])), (0.95, 0.92, 0.88), "pedras", 0.35)

    # cliffs: grass falling over the edge of the turf, vines, ferns on the ledges
    P, F, N, G = R["p"], R["f"], R["n"], R["g"]
    gm = G[F]
    rim = ((gm.max(1) > 0.35) & (gm.min(1) < 0.75)).astype(float)
    i, p, q = scatter(P, F, N, 26000, rim * (np.abs(N[F].mean(1)[:, 1]) < 0.8), 3)
    k = thin(p, 40)
    p, q = p[k], q[k]
    h = nz(q * [1, 0, 1])
    side = nz(np.cross(h, [0, 1.0, 0]))
    L = rng.uniform(70, 165, len(p))
    K.strip(p + h * 6 + [0, 8, 0], nz(h * 0.55 + [0, -0.75, 0]), side, L, L * rng.uniform(0.9, 1.3, len(p)), 7, 0.9, var_tint(len(p), (1.02, 1.02, 0.92)), 60, rows=5, taper=0.18, flip=True, nrm=nz(h + [0, 0.55, 0]))
    print("franja", len(p))
    gy = gp[road.query(p)[1], 1]
    k = np.nonzero((rng.random(len(p)) < 0.20) & (p[:, 1] - gy > 260))[0]
    L = np.minimum(rng.uniform(130, 380, len(k)), p[k, 1] - gy[k] - 90)
    K.strip(p[k] + h[k] * 26 + [0, 20, 0], nz(h[k] * 0.22 + [0, -1.0, 0]), side[k], L, L * 0.27, 4, 0.5, var_tint(len(k), (0.95, 1.0, 0.9)), 70, rows=6, flip=True, nrm=nz(h[k] + [0, 0.35, 0]))
    # turf itself: standing grass over the hanging part
    i, p, q = scatter(P, F, N, 24000, (gm.min(1) > 0.6).astype(float), 4)
    up = nz(q * 0.8 + [0, 0.45, 0])
    side = nz(np.cross(up, rng.standard_normal((len(p), 3))))
    h = rng.uniform(42, 78, len(p))
    K.strip(p - q * 4, up, side, h, h * 1.3, 0, 0.85, var_tint(len(p), (1.0, 1.0, 0.9)), 90, rows=2, nrm=nz(q + [0, 0.4, 0]))
    ledge = ((N[F].mean(1)[:, 1] > 0.62) & (gm.max(1) < 0.3) & (P[F].mean(1)[:, 1] - gp[road.query(P[F].mean(1))[1], 1] > 90)).astype(float)
    i, p, q = scatter(P, F, N, 5200, ledge, 5)
    if len(p):
        k = thin(p, 48)
        p = p[k]
        r = rng.random(len(p))
        tufts(K, p[r < 0.72], 58, 0, 2, (1, 1, 0.9), sway=100)
        ferns(K, p[r > 0.93], 92)

    # plateaus: the second line of the composition
    a, b, c = R["plateau"]
    r = rng.random(len(a))
    line = np.concatenate([a * (1 - t) + b * t for t in (0.2, 0.6)] + [b * (1 - t) + c * t for t in (0.3, 0.8)])
    line = line[rng.permutation(len(line))]
    t1 = line[thin(line, 62)]
    tufts(K, t1, 84, 0, 2, (1, 1, 0.92), sway=130)
    t2 = line[thin(line, 250)]
    r = rng.random(len(t2))
    bushes(K, t2[r < 0.34] - [0, 14, 0], rng.uniform(130, 230, (r < 0.34).sum()))
    ferns(K, t2[(r >= 0.34) & (r < 0.62)], 175)
    bushes(K, t2[(r >= 0.62) & (r < 0.72)] - [0, 10, 0], 135, 6, 8)
    bananas(K, t2[(r >= 0.72) & (r < 0.86)], 330)
    far = np.concatenate([c, b])
    far = far[(far[:, 1] > 700)]
    t3 = far[rng.permutation(len(far))]
    t3 = t3[thin(t3, 1500)][:22]
    palms(K, [(x - [0, 30, 0], rng.uniform(420, 720)) for x in t3])

    # sea shore: boulders at the foot of the cliffs that stand in the water, dry grass on the beach rim
    low = R["p0"][(R["p0"][:, 1] < 40)]
    if len(low):
        low = low[rng.permutation(len(low))]
        low = low[thin(low, 330)]
        dd = road.query(low)[0]
        s = low[dd > 260][:150]
        rocks(s, rng.uniform(70, 190, len(s)), (0.9, 0.87, 0.82), "pedras_mar", 0.42, 1.0)
        print("pedras do mar", len(s))
    be = boundary(gf)
    e = gp[np.unique(be.reshape(-1))]
    e = e[(e[:, 1] > 26) & (e[:, 1] < 420)]
    e = e[(cKDTree(R["p0"]).query(e)[0] > 260)]
    if len(e):
        e = e[thin(e, 120)]
        tufts(K, e + rng.normal(0, 22, e.shape) * [1, 0, 1], 92, 8, 3, (1.05, 1.0, 0.95), sway=140)
        s = e[thin(e, 620)]
        rocks(s, rng.uniform(34, 78, len(s)), (0.98, 0.93, 0.86), "pedras_praia", 0.4)
    shells()
    garden(K, gp, gf, g, dr, wd, R)


def garden(K, gp, gf, g, dr, wd, R):
    """Second pass of the border: flowers, broad leaves and small stones, never beyond 95 units of the rock."""
    global rng
    keep, rng = rng, np.random.default_rng(909)
    n = vnormals(gp, gf)
    foot = (dr < 95) & (gp[:, 1] > 20) & (wd > 200)
    i, p, q = scatter(gp, gf, n, 7000, foot[gf].all(1).astype(float), 21)
    p = p[thin(p, 95)]
    tree = cKDTree(R["p0"])
    d, j = tree.query(p)
    v = nz((R["p0"][j] - p) * [1, 0, 1])
    p = p + v * np.minimum(d, 22)[:, None]
    # flowers grow in drifts, not evenly
    drift = fbm3(p, 95, 1 / 900.0, 2)
    r = rng.random(len(p))
    fl = (drift > 0.02) & (r < 0.80)
    tufts(K, p[fl], 74, 9, 3, (1, 1, 1), sway=90)
    lv = (drift <= 0.02) & (r < 0.30)
    bigleaves(K, p[lv] + v[lv] * 14, 78)
    st = r > 0.86
    s = p[st][:260]
    rocks(s, rng.uniform(13, 34, len(s)), (0.92, 0.88, 0.86), "seixos", 0.35)
    # rims of the turf over the cliffs
    a, b, c = R["plateau"]
    line = np.concatenate([a * (1 - t) + b * t for t in (0.15, 0.5)])
    line = line[rng.permutation(len(line))]
    t = line[thin(line, 120)]
    dv = fbm3(t, 96, 1 / 1100.0, 2)
    tufts(K, t[dv > 0.10] + [0, 4, 0], 104, 9, 3, (1, 1, 1), sway=120)
    bigleaves(K, t[(dv < -0.16)], 120)
    # low flowers on the lawns, away from the racing line
    ruv = route_uv(gp)
    fg = (g[gf].min(1) > 0.6) & (np.abs(ruv[gf][:, :, 0]).min(1) > 330)
    i, p, q = scatter(gp, gf, n, 2600, fg.astype(float), 22)
    if len(p):
        p = p[thin(p, 70)]
        p = p[fbm3(p, 97, 1 / 500.0, 2) > 0.05]
        tufts(K, p, 40, 9, 2, (1, 1, 1), sway=60)
    print("jardim: %d no pé, %d no lajedo, %d no gramado" % (fl.sum(), len(t), len(p)))
    rng = keep


def bigleaves(K, at, size):
    """Split leaves (monstera) on arching stems."""
    for j in range(7):
        a = j / 7 * 2 * np.pi + rng.random(len(at)) * 0.8
        d = np.stack([np.cos(a), np.full(len(at), rng.uniform(0.9, 1.7)), np.sin(a)], 1)
        s = np.stack([-np.sin(a), np.zeros(len(at)), np.cos(a)], 1)
        L = size * rng.uniform(0.75, 1.2, len(at))
        K.strip(at, d, s, L, L * 0.86, 10, 1.1, var_tint(len(at)), 70, rows=4)


def shells():
    """The starfish and shells painted on two of the sand tiles, now lying on it."""
    n = 0
    for bi, b in enumerate(B):
        for f in range(4):
            t = b["tile"][f]
            if t not in (24, 25):
                continue
            a = T[t][1][..., :3].astype(int)
            red = ((a[..., 0] - a[..., 2] < 95) & (a[..., 1] < 105)).astype(np.uint8)
            nl, lab, st, cen = cv2.connectedComponentsWithStats(cv2.morphologyEx(red, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)))
            co = corners(b["dlow"], f)
            if len(co) < 4:
                continue
            s = SUB[f]
            P = np.array([V[b["idx"][k]] for k in s])
            U = np.array([co[k] for k in s], float)
            A = np.linalg.lstsq(np.c_[U, U[:, 0] * U[:, 1], np.ones(4)], P, rcond=None)[0]
            for k in range(1, nl):
                if st[k][4] < 300:
                    continue
                u, v = cen[k][0] / a.shape[1], cen[k][1] / a.shape[0]
                c = np.array([u, v, u * v, 1.0]) @ A
                star = t == 24
                R0 = 44 if star else 27
                m, rr = 40, np.linspace(0, 1, 6)
                an = np.linspace(0, 2 * np.pi, m, endpoint=False)
                prof = (0.42 + 0.58 * np.abs(np.cos(an * 2.5)) ** 2.2) if star else (0.62 + 0.38 * np.cos(an)) * (1 + 0.05 * np.cos(an * 14))
                q = [np.array([[0, 9.0, 0]])]
                for r in rr[1:]:
                    ht = (9.0 if star else 13.0) * (1 - r ** 2.2) * (1 if star else 1 + 0.25 * np.cos(an * 9) * r)
                    q.append(np.stack([np.cos(an) * prof * r * R0, ht, np.sin(an) * prof * r * R0], 1))
                q = np.concatenate(q)
                F = [[0, 1 + (j + 1) % m, 1 + j] for j in range(m)]
                for i in range(4):
                    for j in range(m):
                        x, y = 1 + i * m + j, 1 + i * m + (j + 1) % m
                        F += [[x, y, y + m], [x, y + m, x + m]]
                rot = rng.random() * 6.28
                q = q @ np.array([[np.cos(rot), 0, np.sin(rot)], [0, 1, 0], [-np.sin(rot), 0, np.cos(rot)]])
                F = orient(q, np.array(F))
                tint = np.array([1.55, 0.50, 0.42]) if star else np.array([1.7, 1.05, 0.95])
                add(0, q + c + [0, 0.5, 0], vnormals(q, F), q[:, [0, 2]] / 60, np.r_[enc(tint), 0], [8 if star else 2, 2, 0, 0], F, name="concha")
                n += 1
    print("estrelas e conchas:", n)


# ---------------------------------------------------------------- sky
def sky():
    w, h = 4096, 1024
    v = (np.arange(h) + 0.5) / h
    e = (1 - v) ** 2 * np.pi / 2
    az = ((np.arange(w) + 0.5) / w - 0.5) * 2 * np.pi
    E, A = np.meshgrid(e, az, indexing="ij")
    d = np.stack([np.sin(A) * np.cos(E), np.sin(E), np.cos(A) * np.cos(E)], -1)
    sd = nz(SKYSUN)
    mu = d @ sd
    y = np.degrees(E)
    zen, midc, low, hor = (np.array(c) for c in ((0.045, 0.10, 0.52), (0.16, 0.27, 0.86), (0.62, 0.50, 0.86), (1.0, 0.60, 0.42)))
    k = lambda a, b: smooth(a, b, y)[..., None]
    toward = (0.5 + 0.5 * mu)[..., None] ** 2
    low = low * (1 - toward) + np.array([1.0, 0.62, 0.55]) * toward
    hor = np.array([0.88, 0.60, 0.72]) * (1 - toward) + np.array([1.12, 0.70, 0.36]) * toward
    c = hor * (1 - k(0.5, 9)) + low * k(0.5, 9)
    c = c * (1 - k(6, 27)) + midc * k(6, 27)
    c = c * (1 - k(26, 80)) + zen * k(26, 80)

    def f2(x, z, s, o, h=None):
        q = np.stack([x.ravel(), (np.zeros(x.size) if h is None else h.ravel()) + s * 17.3, z.ravel()], 1)
        return np.concatenate([fbm3(b, 200 + s, 1.0, o) for b in np.array_split(q, 16)]).reshape(x.shape)
    # high cloud sheet in true perspective, lit from the sun side
    r = 1 / (d[..., 1] + 0.10)
    X, Z = d[..., 0] * r, d[..., 2] * r
    wx = f2(X * 0.5, Z * 0.5, 1, 3) * 0.9
    den = lambda ox, oz: f2(X * 0.42 + ox + wx * 0.35, Z * 1.05 + oz + wx * 0.5, 2, 6) + 0.35 * f2(X * 0.25 + ox * 0.5, Z * 0.3, 3, 2)
    a0, a1 = den(0, 0), den(sd[0] * 0.10, sd[2] * 0.10)
    cov = smooth(0.06, 0.62, a0) * smooth(1.5, 10, y) * 0.92
    lit = np.clip(0.55 + (a0 - a1) * 1.9 + 0.25 * mu, 0, 1)
    dark, lite = np.array([0.50, 0.42, 0.74]), np.array([1.12, 0.90, 0.80])
    warm = np.array([1.25, 0.74, 0.46])
    lc = lite * (1 - toward * 0.6) + warm * toward * 0.6
    cc = dark + (lc - dark) * lit[..., None]
    c = c * (1 - cov[..., None]) + cc * cov[..., None]
    # cumulus banks standing on the horizon
    for bank, (yb, amp, sc, op) in enumerate(((1.0, 11.5, 2.2, 0.80), (0.6, 7.0, 3.6, 0.92))):
        cx, cz = np.sin(az) * sc, np.cos(az) * sc
        env = np.clip(f2(cx[None], cz[None], 10 + bank, 2)[0] * 1.6 + 0.28, 0, 1) ** 0.8
        bil = np.zeros_like(E)
        for o in range(5):
            s = 2.0 ** o
            n = f2(np.sin(A) * sc * 2.2 * s, np.cos(A) * sc * 2.2 * s, 20 + bank * 7 + o, 1, y * 0.075 * sc * s)
            bil += (1 - np.abs(n) * 2.0) * 0.5 ** o
        bil = bil / 1.94
        top = yb + amp * env[None] * (0.72 + 0.42 * bil)
        m = smooth(0.0, 0.55, top - y) * smooth(0.0, 0.10, env)[None] * op
        g = np.clip((y - yb) / np.maximum(top - yb, 0.1), 0, 1)
        gx = np.gradient(bil, axis=1) * w / 700 * np.sign(np.sin(az - np.arctan2(sd[0], sd[2])))[None] * -1
        l = np.clip(0.22 + 0.55 * g + 0.40 * (bil - 0.4) + gx * 0.35, 0, 1)
        base = np.array([0.66, 0.50, 0.78]) * (1 - toward) + np.array([0.98, 0.56, 0.52]) * toward
        hi = np.array([1.10, 0.92, 0.92]) * (1 - toward) + np.array([1.35, 0.98, 0.66]) * toward
        cc = base + (hi - base) * l[..., None]
        c = c * (1 - m[..., None]) + cc * m[..., None]
    # islands in the haze: two depths of ridges, away from the sun
    for j, (hm, tone, s0) in enumerate(((2.9, 0.80, 31), (1.9, 0.62, 37))):
        q = f2(np.sin(az)[None] * 2.6, np.cos(az)[None] * 2.6, s0, 2)[0]
        ridge = f2(np.sin(az)[None] * 16, np.cos(az)[None] * 16, s0 + 1, 6)[0]
        hgt = np.clip(q * 2.0 - 0.30, 0, 1) ** 0.6 * hm * (0.75 + 0.55 * ridge)
        m = smooth(0.0, 0.07, hgt[None] - y) * (hgt[None] > 0.12)
        isl = np.array([0.42, 0.42, 0.70]) * tone * (1 - 0.35 * toward) + hor * (0.42 if j == 0 else 0.22)
        c = c * (1 - m[..., None]) + isl * m[..., None]
    code = np.sqrt(np.clip(c, 0, 1.6) / 1.6)
    code += (np.random.default_rng(5).random(code.shape) - 0.5) / 255
    cv2.imwrite(OUT + "/ceu.png", (np.clip(code[..., ::-1], 0, 1) * 255 + 0.5).astype(np.uint8))


# ---------------------------------------------------------------- write
def pack_n(n):
    q = np.round(nz(n) * 511).astype(np.int32) & 0x3FF
    return (q[:, 0] | (q[:, 1] << 10) | (q[:, 2] << 20)).astype(np.uint32)


def fix_winding(d):
    p, f, n = d["p"], d["f"], d["n"]
    c = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    bad = np.einsum("ij,ij->i", c, n[f].sum(1)) < 0
    f[bad] = f[bad][:, [0, 2, 1]]
    d["f"] = f[np.linalg.norm(c, axis=1) > 1e-4]


def write(gi, hid):
    chunks = {}
    for d, g in zip(PARTS, gi):
        cell = 4200.0 if d["kind"] < 2 else 9000.0
        if d["kind"] == 3 or d["name"] == "mar_longe":
            groups = [(("u", len(chunks)), np.arange(len(d["f"])))]
        else:
            k = np.floor(d["p"][d["f"]].mean(1)[:, [0, 2]] / cell).astype(int)
            u, inv = np.unique(k, axis=0, return_inverse=True)
            groups = [(tuple(u[j]), np.nonzero(inv.reshape(-1) == j)[0]) for j in range(len(u))]
        vt = np.zeros(len(d["p"]), VT)
        vt["p"], vt["n"], vt["u"] = d["p"], pack_n(d["n"]), d["uv"]
        vt["c"] = np.clip(d["col"] * 255 + 0.5, 0, 255)
        vt["g"] = np.clip(g * 255 + 0.5, 0, 255)
        vt["m"] = np.clip(d["mat"] + 0.5, 0, 255)
        for key, i in groups:
            ix, inv = np.unique(d["f"][i], return_inverse=True)
            # whole, uninterpolated ids per mesh: surfaces of different modes may share a chunk
            chunks.setdefault((d["kind"],) + key, []).append((vt[ix], inv.reshape(-1).astype(np.uint32)))
    luz = np.zeros(32, np.float32)
    luz[0:3], luz[3:6] = SUN, (2.62, 2.24, 1.86)
    luz[6:9], luz[9] = (0.72, 0.62, 0.80), 1 / 52000.0
    luz[10:13], luz[13:16] = (0.10, 0.52, 0.56), (0.012, 0.10, 0.27)
    luz[16], luz[17:20], luz[20] = 1.0, SKYSUN, 1.95
    tris = 0
    with open(OUT + "/mundo.bin", "wb") as f:
        f.write(b"RWD1" + struct.pack("<I", len(chunks)) + luz.tobytes())
        for (kind, *_), L in sorted(chunks.items(), key=lambda x: str(x[0])):
            v = np.concatenate([a for a, _ in L])
            o = np.cumsum([0] + [len(a) for a, _ in L[:-1]])
            x = np.concatenate([b + k for (_, b), k in zip(L, o)]).astype(np.uint32)
            tris += len(x) // 3
            pad = 40 if kind == 1 else 0
            f.write(struct.pack("<III", kind, len(v), len(x)) + (v["p"].min(0) - pad).astype("<f4").tobytes() + (v["p"].max(0) + pad).astype("<f4").tobytes() + v.tobytes() + x.tobytes())
    with open(OUT + "/cena.bin", "wb") as f:  # only the list of replaced blocks
        f.write(b"RSC1" + struct.pack("<III", 0, 0, len(hid)) + np.array(hid, np.uint32).tobytes())
    print("mundo.bin: %d malhas, %d triângulos; %d blocos substituídos" % (len(chunks), tris, len(hid)))
    by = {}
    for d in PARTS:
        by[d["name"]] = by.get(d["name"], 0) + len(d["f"])
    print("  " + ", ".join("%s %d" % kv for kv in sorted(by.items(), key=lambda x: -x[1])))


if __name__ == "__main__":
    os.makedirs(TMP, exist_ok=True)
    if "ceu" in sys.argv:
        sky()
        sys.exit()
    hid = build_all()
    hid = hid + [bi for bi in range(len(B)) if W[bi]]
    for d in PARTS:
        fix_winding(d)
    if "malha" in sys.argv:
        o = np.cumsum([0] + [len(d["p"]) for d in PARTS])
        bk = [i for i, d in enumerate(PARTS) if d["kind"] == 0 and d["bake"]]
        np.savez(TMP + "/lvl%02d.npz" % LV, p=np.concatenate([PARTS[i]["p"] for i in bk]), n=np.concatenate([PARTS[i]["n"] for i in bk]),
                 f=np.concatenate([PARTS[i]["f"] + k for i, k in zip(bk, np.cumsum([0] + [len(PARTS[i]["p"]) for i in bk[:-1]]))]), sun=SUN,
                 alb=np.concatenate([(PARTS[i]["col"][:, :3] ** 2 * 4) * np.array([[0.55, 0.36, 0.16], [0.16, 0.26, 0.05], [0.46, 0.36, 0.22]])[min(int(PARTS[i]["mat"][0, 0]), 2)] for i in bk]))
    # indirect light: baked when it matches this very mesh, a plain hemisphere otherwise
    luzf = TMP + "/lvl%02d_luz.npz" % LV
    nb = sum(len(d["p"]) for d in PARTS if d["kind"] == 0 and d["bake"])
    L = np.load(luzf)["gi"] if os.path.exists(luzf) else np.zeros((0, 4))
    ok = len(L) == nb and "malha" not in sys.argv
    print("luz calculada:", "sim" if ok else "NÃO (malha mudou: %d x %d)" % (len(L), nb))
    gi, k = [], 0
    for d in PARTS:
        if d["kind"] == 0 and d["bake"]:
            if ok:
                gi.append(L[k:k + len(d["p"])])
                k += len(d["p"])
            else:
                h = d["n"][:, 1:2] * 0.5 + 0.5
                gi.append(np.concatenate([np.sqrt((np.array([0.30, 0.26, 0.24]) * (1 - h) + np.array([0.52, 0.56, 0.80]) * h) / 2), np.ones((len(h), 1))], 1))
        else:
            gi.append(None)
    bp = np.concatenate([d["p"] for d in PARTS if d["kind"] == 0 and d["bake"]])
    bg = np.concatenate([g for g in gi if g is not None])
    tree = cKDTree(bp[::2])
    fl = np.array([0.23, 0.23, 0.29])  # nothing outdoors is black
    bg[:, :3] = np.sqrt(np.sqrt((bg[:, :3] ** 2 * 2) ** 2 + fl ** 2) / 2)
    bg[:, 3] = 0.22 + 0.78 * bg[:, 3]
    k = 0
    for i, d in enumerate(PARTS):
        if gi[i] is not None:
            gi[i] = bg[k:k + len(d["p"])]
            k += len(d["p"])
            if d["name"] in ("chao", "barranco"):  # light sand throws the sky back: shade stays sand, not mud
                gi[i] = np.clip(gi[i] * [1.20, 1.24, 1.30, 1.0], 0, 1)
                gi[i][:, 3] = 0.25 + 0.75 * gi[i][:, 3]
    for i, d in enumerate(PARTS):
        if gi[i] is None:
            j = tree.query(d["p"], k=8)[1]
            a = np.sort(bg[::2][j], axis=1)[:, 4:].mean(1)  # the lit side, not the inside of the rock
            if d["kind"] == 1:  # leaves stand out of the ground: they see more sky
                a[:, :3] = np.clip(a[:, :3] * 1.12, 0, 1)
                a[:, 3] = 0.6 + 0.4 * a[:, 3]
            gi[i] = a
    write(gi, hid)
