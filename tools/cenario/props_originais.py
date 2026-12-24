#!/usr/bin/env python3
# CTR Renaissance - original props of the project (own design, own shapes, colours and symbols),
# written as .rpm (see source/renaissance/ren_scene.c): glTF axes (+Y up), metres, colour and
# material per vertex. They take the place of game objects only in the HD picture.
#
#   python3 tools/cenario/props_originais.py <out_dir> [name ...]
import math, struct, sys, os
import numpy as np

PM_MATTE, PM_COAT, PM_METAL, PM_SHEEN, PM_GLOW = 0, 1, 2, 3, 4


class Mesh:
    def __init__(self):
        self.groups = {}  # two_sided -> (verts, idx)

    def _g(self, two):
        return self.groups.setdefault(two, ([], []))

    def tri_list(self, P, N, C, idx, two=False):
        verts, ind = self._g(two)
        base = len(verts)
        for p, n, c in zip(P, N, C):
            verts.append((tuple(p), tuple(n), c))
        ind += [base + i for i in idx]

    def write(self, path):
        with open(path, "wb") as f:
            f.write(b"RPM1")
            f.write(struct.pack("<I", len(self.groups)))
            for two, (verts, idx) in sorted(self.groups.items()):
                f.write(struct.pack("<III", len(verts), len(idx), 1 if two else 0))
                buf = bytearray()
                for p, n, c in verts:
                    buf += struct.pack("<6f4B", *p, *n, *c)
                f.write(buf)
                f.write(np.array(idx, np.uint32).tobytes())

    def tris(self):
        return sum(len(i) // 3 for _, i in self.groups.values())


def col(rgb, pm):
    return (int(np.clip(rgb[0], 0, 1) * 255), int(np.clip(rgb[1], 0, 1) * 255), int(np.clip(rgb[2], 0, 1) * 255), (pm + 1) * 32)


def smooth_normals(P, idx):
    N = np.zeros_like(P)
    for t in range(0, len(idx), 3):
        a, b, c = idx[t:t + 3]
        n = np.cross(P[b] - P[a], P[c] - P[a])
        N[a] += n
        N[b] += n
        N[c] += n
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)


def grid(m, F, nu, nv, colour_fn, two=False, wrap_u=True):
    """F(u, v) -> point; u in [0,1) around, v in [0,1] along."""
    us = nu if wrap_u else nu + 1
    P = np.array([F(i / nu, j / nv) for j in range(nv + 1) for i in range(us)], float)
    idx = []
    for j in range(nv):
        for i in range(nu):
            i2 = (i + 1) % us if wrap_u else i + 1
            a, b, c, d = j * us + i, j * us + i2, (j + 1) * us + i2, (j + 1) * us + i
            idx += [a, b, c, a, c, d]
    N = smooth_normals(P, idx)
    C = [colour_fn(i % us / nu, (i // us) / nv, P[i]) for i in range(len(P))]
    m.tri_list(P, N, C, idx, two)


def lathe(m, profile, seg, colour_fn, offset=(0, 0, 0), two=False):
    """profile: [(radius, y)] from bottom to top (outward normals for CCW seen from outside)."""
    pr = np.array(profile, float)
    L = np.concatenate([[0], np.cumsum(np.hypot(np.diff(pr[:, 0]), np.diff(pr[:, 1])))])
    L /= max(L[-1], 1e-9)
    ox, oy, oz = offset

    def F(u, v):
        k = np.interp(v, L, np.arange(len(pr)))
        r = np.interp(k, np.arange(len(pr)), pr[:, 0])
        y = np.interp(k, np.arange(len(pr)), pr[:, 1])
        a = -2 * math.pi * u
        return (ox + r * math.cos(a), oy + y, oz + r * math.sin(a))

    grid(m, F, seg, len(profile) * 3, colour_fn, two)


def ellipsoid(m, c, r, colour_fn, seg=20, noise=0.0, seed=0):
    rng = np.random.default_rng(seed)
    bumps = rng.normal(size=(6, 3))

    def F(u, v):
        th = -2 * math.pi * u
        ph = math.pi * (v - 0.5)
        d = np.array([math.cos(ph) * math.cos(th), math.sin(ph), math.cos(ph) * math.sin(th)])
        k = 1.0 + noise * sum(math.sin(3.1 * np.dot(d, b) + i) for i, b in enumerate(bumps)) / 6.0
        return tuple(np.array(c) + d * np.array(r) * k)

    grid(m, F, seg, seg // 2, colour_fn)


def torus(m, c, R, r, colour_fn, seg=40, seg2=10):
    def F(u, v):
        a = -2 * math.pi * u
        b = 2 * math.pi * v
        return (c[0] + (R + r * math.cos(b)) * math.cos(a), c[1] + r * math.sin(b), c[2] + (R + r * math.cos(b)) * math.sin(a))

    P = np.array([F(i / seg, j / seg2) for j in range(seg2) for i in range(seg)])
    idx = []
    for j in range(seg2):
        for i in range(seg):
            a, b, cc, d = j * seg + i, j * seg + (i + 1) % seg, ((j + 1) % seg2) * seg + (i + 1) % seg, ((j + 1) % seg2) * seg + i
            idx += [a, cc, b, a, d, cc]
    N = smooth_normals(P, idx)
    m.tri_list(P, N, [colour_fn(0, 0, p) for p in P], idx)


def flat_poly(m, pts2, origin, ex, ey, colour, two=False):
    """Fan of a star-shaped 2D outline drawn on the plane origin + x*ex + y*ey (normal = ex x ey)."""
    ex, ey = np.array(ex, float), np.array(ey, float)
    n = np.cross(ex, ey)
    n /= np.linalg.norm(n)
    P = [np.array(origin, float)] + [np.array(origin) + x * ex + y * ey for x, y in pts2]
    idx = []
    k = len(pts2)
    for i in range(k):
        idx += [0, 1 + i, 1 + (i + 1) % k]
    m.tri_list(P, [n] * len(P), [colour] * len(P), idx, two)


def box(m, c, s, colour):
    c = np.array(c, float)
    s = np.array(s, float) / 2
    faces = [((1, 0, 0), (0, 0, -1), (0, 1, 0)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)), ((0, 1, 0), (1, 0, 0), (0, 0, -1)),
             ((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (-1, 0, 0), (0, 1, 0))]
    for n, u, v in faces:
        n, u, v = np.array(n), np.array(u), np.array(v)
        ctr = c + n * s
        P = [ctr + (-u - v) * s, ctr + (u - v) * s, ctr + (u + v) * s, ctr + (-u + v) * s]
        m.tri_list(P, [n] * 4, [colour] * 4, [0, 1, 2, 0, 2, 3])


def rose(points=8, r_out=1.0, r_in=0.32, r_mid=0.62):
    pts = []
    for k in range(points * 2):
        a = math.pi * k / points + math.pi / 2
        r = (r_out if k % 4 == 0 else r_mid) if k % 2 == 0 else r_in
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


# ---------------------------------------------------------------- item capsule
def capsula_item():
    m = Mesh()
    teal = np.array((0.05, 0.62, 0.66))
    brass = (0.86, 0.66, 0.30)
    H, R = 1.0, 0.40
    prof = [(0.0, 0.0), (0.22, 0.02), (0.34, 0.07), (R, 0.16), (R, H - 0.16), (0.34, H - 0.07), (0.22, H - 0.02), (0.0, H)]

    def glass(u, v, p):
        k = 0.85 + 0.15 * math.cos(p[1] * 9.0)
        return col(teal * k, PM_COAT)

    lathe(m, prof, 40, glass)
    for y in (0.16, H - 0.16):
        torus(m, (0, y, 0), R + 0.005, 0.035, lambda u, v, p: col(brass, PM_METAL))
    torus(m, (0, H / 2, 0), R + 0.004, 0.022, lambda u, v, p: col(brass, PM_METAL))
    # caps
    lathe(m, [(0.0, H - 0.005), (0.16, H - 0.005), (0.12, H + 0.05), (0.0, H + 0.06)], 24, lambda u, v, p: col(brass, PM_METAL))
    lathe(m, [(0.0, -0.06), (0.12, -0.05), (0.16, 0.005), (0.0, 0.005)], 24, lambda u, v, p: col(brass, PM_METAL))
    # compass-rose inlays on four sides (warm glow)
    for k in range(4):
        a = k * math.pi / 2
        nrm = np.array((math.cos(a), 0, math.sin(a)))
        ex = np.array((-math.sin(a), 0, math.cos(a)))
        flat_poly(m, rose(8, 0.17, 0.035, 0.09), nrm * (R + 0.012) + np.array((0, H / 2 + 0.13, 0)), -ex, (0, 1, 0), col((1.0, 0.88, 0.55), PM_GLOW))
        flat_poly(m, rose(8, 0.17, 0.035, 0.09), nrm * (R + 0.012) + np.array((0, H / 2 - 0.13, 0)), -ex, (0, 1, 0), col((1.0, 0.88, 0.55), PM_GLOW))
    return m


# ---------------------------------------------------------------- fruit basket
def cesto_frutas():
    m = Mesh()
    straw = np.array((0.78, 0.60, 0.33))
    dark = np.array((0.50, 0.35, 0.18))
    prof = [(0.0, 0.0), (0.30, 0.0), (0.36, 0.05), (0.44, 0.42), (0.46, 0.50), (0.42, 0.50), (0.40, 0.44), (0.32, 0.08), (0.0, 0.08)]

    def weave(u, v, p):
        a = math.atan2(p[2], p[0])
        k = (math.sin(a * 24) * math.sin(p[1] * 60)) > 0
        return col(straw if k else dark * 1.25, PM_MATTE)

    lathe(m, prof, 48, weave)
    torus(m, (0, 0.50, 0), 0.445, 0.03, lambda u, v, p: col(dark, PM_MATTE))
    # handle
    for k in range(18):
        a0, a1 = math.pi * k / 18, math.pi * (k + 1) / 18
        c0 = np.array((0.42 * math.cos(a0), 0.50 + 0.38 * math.sin(a0), 0))
        c1 = np.array((0.42 * math.cos(a1), 0.50 + 0.38 * math.sin(a1), 0))
        box(m, (c0 + c1) / 2, (abs(c1[0] - c0[0]) + 0.04, abs(c1[1] - c0[1]) + 0.04, 0.05), col(dark, PM_MATTE))
    rng = np.random.default_rng(5)
    fruits = [(0, 0.55, 0), (0.17, 0.52, 0.08), (-0.15, 0.52, 0.11), (0.05, 0.52, -0.18), (-0.12, 0.53, -0.12), (0.06, 0.66, 0.04)]
    for i, c in enumerate(fruits):
        tone = np.array((1.0, 0.42 + 0.12 * rng.random(), 0.08))
        ellipsoid(m, c, (0.12, 0.11, 0.12), lambda u, v, p, t=tone: col(t * (0.8 + 0.2 * v), PM_SHEEN), seg=16)
        flat_poly(m, [(0, 0), (0.05, 0.02), (0.09, 0.0), (0.05, -0.02)], np.array(c) + (0, 0.105, 0), (1, 0, 0), (0, 0, 1), col((0.20, 0.55, 0.15), PM_MATTE), two=True)
    return m


PROPS = {"capsula_item": capsula_item, "cesto_frutas": cesto_frutas}


# ---------------------------------------------------------------- two-masted schooner (own design)
def escuna():
    """Length along +X (bow at +X), 30 m; waterline at y = 0; deck about 2.2 m up."""
    m = Mesh()
    L, B, D = 30.0, 7.0, 3.6
    green = np.array((0.09, 0.36, 0.30))
    cream = np.array((0.93, 0.88, 0.74))
    bottom = np.array((0.36, 0.17, 0.10))
    wood = np.array((0.55, 0.38, 0.22))
    deck_y = 2.2

    def half_w(t):  # t in [0,1] stern -> bow
        return B / 2 * (1.0 - (2 * t - 1.2) ** 4 if t > 0.6 else 1.0 - 0.35 * (0.6 - t) ** 2 / 0.36)

    def hull(u, v):
        t = v
        x = -L / 2 + t * L
        w = max(half_w(t), 0.02)
        keel = -1.4 * (1.0 - (2 * t - 1) ** 6) + 0.6 * t ** 3
        a = math.pi * u  # 0 = port deck edge, 1 = starboard deck edge, through the keel
        ysh = math.sin(a) ** 0.8
        y = deck_y + 0.5 * t ** 2 - (deck_y - keel + 0.5 * t ** 2) * ysh
        z = -w * math.cos(a) * (0.55 + 0.45 * (1 - ysh) ** 0.5) if True else 0
        return (x, y, z)

    def hull_col(u, v, p):
        if p[1] < 0.15:
            return col(bottom, PM_MATTE)
        if p[1] > deck_y + 0.5 * v ** 2 - 0.45:
            return col(cream, PM_COAT)
        return col(green * (0.9 + 0.1 * math.sin(p[0] * 2.0)), PM_COAT)

    grid(m, hull, 24, 60, hull_col, two=True, wrap_u=False)
    # deck
    pts = []
    for k in range(41):
        t = k / 40
        pts.append((-L / 2 + t * L, -max(half_w(t), 0.02) * 0.97))
    for k in range(40, -1, -1):
        t = k / 40
        pts.append((-L / 2 + t * L, max(half_w(t), 0.02) * 0.97))
    P = [np.array((x, deck_y - 0.05 + 0.5 * ((x + L / 2) / L) ** 2, z)) for x, z in pts]
    ctr = np.mean(P, axis=0)
    idx = []
    for i in range(len(P)):
        idx += [0, 1 + (i + 1) % len(P), 1 + i]
    m.tri_list([ctr] + P, [(0, 1, 0)] * (len(P) + 1), [col(wood, PM_MATTE)] * (len(P) + 1), idx)
    # cabin
    box(m, (-8.5, deck_y + 0.8, 0), (5.0, 1.6, 3.6), col(cream * 0.95, PM_MATTE))
    box(m, (-8.5, deck_y + 1.65, 0), (5.4, 0.12, 4.0), col(wood * 0.8, PM_MATTE))
    # masts, booms, gaffs, sails
    for mx, h in ((-3.5, 24.0), (6.0, 21.0)):
        lathe(m, [(0.32, deck_y), (0.28, deck_y + h * 0.5), (0.16, deck_y + h), (0.0, deck_y + h + 0.1)], 12, lambda u, v, p: col(wood, PM_MATTE), offset=(mx, 0, 0))
        boom_y, gaff_y = deck_y + 2.2, deck_y + h * 0.72
        box(m, (mx - 4.6, boom_y, 0), (9.0, 0.25, 0.25), col(wood * 0.9, PM_MATTE))
        box(m, (mx - 3.6, gaff_y + 1.4, 0), (7.4, 0.2, 0.2), col(wood * 0.9, PM_MATTE))
        # gaff sail: quad from the mast to the boom end and the gaff end, slightly curved
        def sail(u, v, mx=mx, boom_y=boom_y, gaff_y=gaff_y):
            x0 = mx - 0.3
            x1 = mx - 9.0 + (1.6 * v)
            y_low = boom_y + 0.15
            y_up = gaff_y + v * 0.0 + 2.6 * u
            x = x0 + (x1 - x0) * u
            y = y_low + (y_up - y_low) * v
            z = 0.55 * math.sin(math.pi * u) * math.sin(math.pi * v)
            return (x, y, z)

        def sail_col(u, v, p):
            seam = 0.94 + 0.06 * (math.sin(p[0] * 4.2) > 0.85)
            return col(np.array((0.96, 0.93, 0.84)) * seam, PM_SHEEN)

        grid(m, sail, 12, 12, sail_col, two=True, wrap_u=False)
    # bowsprit and jib
    box(m, (L / 2 + 3.0, deck_y + 0.9, 0), (7.0, 0.22, 0.22), col(wood, PM_MATTE))
    a, b, c = np.array((L / 2 + 6.3, deck_y + 1.0, 0)), np.array((6.2, deck_y + 19.0, 0)), np.array((L / 2 - 0.5, deck_y + 2.6, 0))
    def jib(u, v):
        q = a + (b - a) * v
        r = a + (c - a) * v
        return tuple(q + (r - q) * u + np.array((0, 0, 0.4 * math.sin(math.pi * u) * math.sin(math.pi * v))))
    grid(m, jib, 8, 10, lambda u, v, p: col((0.96, 0.93, 0.84), PM_SHEEN), two=True, wrap_u=False)
    # flag with a gull, at the top of the main mast
    fx0, fy0 = -3.5, deck_y + 24.0 - 2.4
    def flag(u, v):
        return (fx0 - 3.4 * u, fy0 + 2.2 * v, 0.25 * math.sin(u * 5.0))

    def flag_col(u, v, p):
        x, y = u * 2 - 1, v * 2 - 1
        wing = abs(y - 0.25 - 0.55 * (abs(x) - 0.35) ** 2 * (1 if abs(x) > 0.05 else 0) + 0.35 * math.exp(-x * x * 18)) < 0.11 and abs(x) < 0.75
        return col((0.97, 0.97, 0.94), PM_MATTE) if wing else col((0.06, 0.52, 0.56), PM_MATTE)

    grid(m, flag, 24, 14, flag_col, two=True, wrap_u=False)
    return m


# ---------------------------------------------------------------- stone marker with shells (own design)
def marco_pedra(seed=1):
    """1.0 tall, base at y = 0: stacked flat stones with a moss cap and shell inlays."""
    m = Mesh()
    rng = np.random.default_rng(seed)
    y = 0.0
    stones = [(0.36, 0.16), (0.30, 0.15), (0.26, 0.15), (0.20, 0.13), (0.14, 0.12)]
    for k, (r, h) in enumerate(stones):
        cy = y + h * 0.5
        tone = np.array((0.58, 0.55, 0.50)) * rng.uniform(0.85, 1.1)

        def stone_col(u, v, p, tone=tone, top=(k == len(stones) - 1)):
            moss = top and v > 0.55
            c = np.array((0.30, 0.45, 0.20)) if moss else tone * (0.85 + 0.15 * math.sin(p[0] * 40 + p[2] * 31))
            return col(c, PM_MATTE)

        ellipsoid(m, (rng.uniform(-0.03, 0.03), cy, rng.uniform(-0.03, 0.03)), (r, h * 0.62, r * rng.uniform(0.85, 1.0)), stone_col, seg=22, noise=0.18, seed=seed * 10 + k)
        for s_ in range(3 if k < 3 else 1):
            a = rng.uniform(0, 2 * math.pi)
            pos = (math.cos(a) * r * 0.93, cy + rng.uniform(-0.02, 0.03), math.sin(a) * r * 0.93)
            shell = np.array((0.98, 0.86, 0.80)) if rng.random() < 0.6 else np.array((0.97, 0.95, 0.90))
            ellipsoid(m, pos, (0.035, 0.028, 0.035), lambda u, v, p, c=shell: col(c, PM_SHEEN), seg=10)
        y += h * 1.05
    return m


PROPS.update({"escuna": escuna, "marco_pedra": marco_pedra})

if __name__ == "__main__":
    out = sys.argv[1]
    names = sys.argv[2:] or list(PROPS)
    os.makedirs(out, exist_ok=True)
    for n in names:
        mesh = PROPS[n]()
        mesh.write(os.path.join(out, n + ".rpm"))
        print(n, mesh.tris(), "triangles")
