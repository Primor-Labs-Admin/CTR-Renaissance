# CTR Renaissance - reconstrução HD das superfícies da própria pista (encostas, paredões, chão fora do traçado).
#
# Cada bloco original escolhido vira uma malha densa (8x8 por bloco, interpolação biquadrática da grade 3x3
# do jogo), com relevo próprio empurrado sempre PARA TRÁS da superfície original (longe do traçado), de modo
# que nada visual invade o espaço onde o kart anda e a colisão do jogo continua a mesma. Nas bordas do
# conjunto reconstruído o relevo vai a zero, para colar nos blocos originais que ficam.
# O material de cada ponto vem da textura original do bloco (grama, areia ou rocha) e o sombreado
# original dos vértices vira o tom. Os blocos originais substituídos são escondidos só na placa de vídeo.
import json, os, glob, math, colorsys
import numpy as np
import cv2

SUB = ((0, 4, 6, 5), (4, 1, 7, 6), (5, 6, 8, 2), (6, 7, 3, 8))
# 3x3 grid of a quadblock: GRID[row][col] -> index slot
GRID = ((0, 4, 1), (5, 6, 7), (2, 8, 3))
LAYER = {"areia": 0, "grama": 1, "rocha": 2, "madeira": 3, "pedra": 4, "neve": 5}
# classes measured on the original textures (order of the weight vectors)
CLASSES = ("areia", "grama", "rocha", "pedra", "madeira", "neve")


def _tile(texdirs, name):
    h, x, y, x1, y1 = name.split("_")
    for d in texdirs:
        fs = glob.glob(os.path.join(d, h + "_*.ppm"))
        best = None
        for f in fs:
            p = os.path.basename(f)[:-4].split("_")
            fx, fy, fw, fh = map(int, p[1:5])
            if fx <= int(x) and fy <= int(y) and fx + fw >= int(x1) and fy + fh >= int(y1):
                best = (f, fx, fy)
                break
            if best is None:
                best = (f, fx, fy)
        if best:
            im = cv2.imread(best[0])
            if im is None:
                continue
            ox, oy = int(x) - best[1], int(y) - best[2]
            sub = im[max(oy, 0):max(oy, 0) + int(y1) - int(y) + 1, max(ox, 0):max(ox, 0) + int(x1) - int(x) + 1]
            return sub if sub.size else im
    return None


def classify(texdirs, name, cache):
    """Weights (sand, grass, rock, stone, wood) of one original texture rectangle, or None when it is something else."""
    if name in cache:
        return cache[name]
    w = None
    im = _tile(texdirs, name) if name else None
    if name and im is None:
        w = "missing"
    if im is not None:
        hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV).reshape(-1, 3).astype(float)
        hue, sat, val = hsv[:, 0] * 2, hsv[:, 1] / 255, hsv[:, 2] / 255
        snow = (sat < 0.20) & (val > 0.78)
        grass = ~snow & (hue > 55) & (hue < 160) & (sat > 0.25)
        wood = ~grass & (hue >= 10) & (hue <= 34) & (sat >= 0.85) & (val < 0.64)
        sand = ~grass & ~wood & (hue >= 15) & (hue <= 50) & (sat >= 0.42) & (sat <= 0.86) & (val > 0.45)
        rock = ~snow & ~grass & ~sand & ~wood & (sat < 0.42) & (val > 0.36)
        stone = ~snow & ~grass & ~sand & ~wood & ~rock & (sat < 0.42)
        n = float(len(hue))
        f = np.array([sand.sum(), grass.sum(), rock.sum(), stone.sum(), wood.sum(), snow.sum()]) / n
        # weathered grey boards: muted, mid-dark, with dark seams between planks
        ms, mv, p10 = np.median(sat), np.median(val), np.percentile(val, 10)
        if 30 <= np.median(hue) <= 62 and 0.36 <= ms <= 0.56 and mv < 0.58 and p10 < 0.6 * mv:
            f = np.array([0, 0, 0, 0, 1.0, 0])
        if f.sum() > 0.80:
            w = f / f.sum()
    cache[name] = w
    return w


def _quad_interp(P, s, t):
    """Biquadratic (Lagrange at 0, .5, 1) interpolation of a 3x3 grid P[row][col] (any trailing dims)."""
    def L(u):
        return np.array([2 * (u - 0.5) * (u - 1), -4 * u * (u - 1), 2 * u * (u - 0.5)])
    a, b = L(t), L(s)
    return sum(a[r] * b[c] * P[r][c] for r in range(3) for c in range(3))


def _vnoise3(p, seed, freq):
    """Smooth 3D value noise (vectorised), ~[-1, 1]."""
    q = p * freq
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)

    def h(ix, iy, iz):
        n = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
        n = (n ^ (n >> 13)) * 1274126177
        return ((n & 0xFFFF) / 32767.5) - 1.0
    acc = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                acc = acc + w * h(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz)
    return acc


def fbm3(p, seed, freq, octaves=4):
    acc, a = 0, 1.0
    for o in range(octaves):
        acc = acc + a * _vnoise3(p, seed + o, freq * 2 ** o)
        a *= 0.5
    return acc


def rebuild(V, C, blocks, is_water, skip, texdirs, S=8, relief=140.0, log=print, water_set=frozenset()):
    """Returns (mesh, hidden_blocks). mesh = (verts, idx, flags, mat) for the cena.bin writer."""
    cache = {}
    seabed = set()
    drive_pts = np.array([V[i] for b in blocks if b["flags"] & 0x1000 for i in b["idx"]])
    chosen = []
    for bi, b in enumerate(blocks):
        if is_water[bi] or bi in skip or not (b["flags"] & 0x7000):
            continue
        ws = [classify(texdirs, t, cache) for t in b["tex"]]
        # textures never captured: on the driving surface they are road (sand); elsewhere unknown
        if any(isinstance(w, str) for w in ws):
            # never captured: lying flat it is ground (sand), standing up it is cliff (rock)
            q = V[b["idx"]]
            nn = np.cross(q[3] - q[0], q[1] - q[2])
            flat = abs(nn[1]) > 0.7 * (np.linalg.norm(nn) + 1e-9) or bool(b["flags"] & 0x1000)
            fb = np.array([1.0, 0, 0, 0, 0, 0]) if flat else np.array([0, 0, 1.0, 0, 0, 0])
            ws = [fb if isinstance(w, str) else w for w in ws]
        # subquads without a texture (plain shaded polygons) follow the others in the block, or the
        # block's role: driving surface = sand, wall = rock
        known = [w for w, t in zip(ws, b["tex"]) if w is not None]
        if any(w is None and t for w, t in zip(ws, b["tex"])):
            continue
        q_ = V[b["idx"]]
        nn_ = np.cross(q_[3] - q_[0], q_[1] - q_[2])
        flat_ = abs(nn_[1]) > 0.7 * (np.linalg.norm(nn_) + 1e-9)
        if known:
            fill = np.mean(known, 0)
        elif b["flags"] & 0x8000 and not (b["flags"] & 0x1000):
            continue  # invisible collision
        else:
            fill = np.array([1.0, 0, 0, 0, 0, 0]) if (flat_ or b["flags"] & 0x1000) else np.array([0, 0, 1.0, 0, 0, 0])
            if flat_ and not (b["flags"] & 0x1000) and any(i in water_set for i in b["idx"]):
                seabed.add(bi)  # plain shaded floor under the translucent sea
        ws = [w if w is not None else fill for w in ws]
        chosen.append((bi, np.array(ws)))
    tot = np.sum([ws.sum(0) for _, ws in chosen], 0) if chosen else np.zeros(6)
    cand = [k for k in np.argsort(-tot) if k != 4 and tot[k] > 0][:4]
    while len(cand) < 4:
        cand.append(-1)
    chan = cand  # class index of each splat channel (-1 none)
    log("reconstruir: canais " + ", ".join(CLASSES[k] if k >= 0 else "-" for k in chan))
    wood_blocks = [(bi, ws) for bi, ws in chosen if ws[:, 4].mean() > 0.5]
    chosen = [(bi, ws) for bi, ws in chosen if ws[:, 4].mean() <= 0.5]
    log("reconstruir: %d bloco(s) de terreno/paredão, %d de madeira (de %d)" % (len(chosen), len(wood_blocks), len(blocks)))

    key_of = {}
    pos, splat, tint, onwall, fixed, sunk = [], [], [], [], [], []
    tris = []
    tri_drv = []
    tri_two = []
    edge_count = {}
    tt = np.linspace(0, 1, S + 1)
    for bi, ws in chosen:
        b = blocks[bi]
        idx = b["idx"]
        P = [[V[idx[GRID[r][c]]] for c in range(3)] for r in range(3)]
        Cc = [[C[idx[GRID[r][c]]] for c in range(3)] for r in range(3)]
        # subquad weights at the 4 subquad centres -> bilinear over the block (clamped at the borders)
        W = np.stack([ws[:, k] if k >= 0 else np.zeros(4) for k in chan], 1).reshape(2, 2, 4)  # SUB order; wood: own mesh
        drv = bool(b["flags"] & 0x1000)
        sunk_b = bi in seabed
        ids = np.zeros((S + 1, S + 1), np.int64)
        for r, t in enumerate(tt):
            for c, s in enumerate(tt):
                p = _quad_interp(P, s, t)
                k = (round(p[0] * 2), round(p[1] * 2), round(p[2] * 2))
                vid = key_of.get(k)
                u = np.clip((s - 0.25) * 2, 0, 1)
                v = np.clip((t - 0.25) * 2, 0, 1)
                w = (W[0, 0] * (1 - u) * (1 - v) + W[0, 1] * u * (1 - v) + W[1, 0] * (1 - u) * v + W[1, 1] * u * v)
                if vid is None:
                    vid = len(pos)
                    key_of[k] = vid
                    pos.append(p)
                    splat.append([w])
                    tint.append(_quad_interp(Cc, s, t))
                    onwall.append(bool(b["flags"] & 0x2000))
                    fixed.append(drv)
                    sunk.append(sunk_b)
                else:
                    sunk[vid] = sunk[vid] and sunk_b
                    splat[vid].append(w)
                    onwall[vid] = onwall[vid] or bool(b["flags"] & 0x2000)
                    fixed[vid] = fixed[vid] or drv
                ids[r, c] = vid
        for r in range(S):
            for c in range(S):
                a, bb, cc, d = ids[r, c], ids[r, c + 1], ids[r + 1, c + 1], ids[r + 1, c]
                for t3 in ((a, bb, cc), (a, cc, d)):
                    if len(set(t3)) == 3:
                        tris.append(t3)
                        tri_drv.append(drv)
                        tri_two.append(bool(b["dlow"] & 0x80000000))
                for e in ((a, bb), (bb, cc), (cc, d), (d, a)):
                    e = (min(e), max(e))
                    edge_count[e] = edge_count.get(e, 0) + 1
    pos = np.array(pos)
    tris = np.array(tris, np.int64)
    # the original winding says which side is seen (the game culls the back of single-sided
    # blocks); the convention is taken from the driving surface, which faces up
    fn = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    drv_m = np.array(tri_drv)
    up_votes = np.sum(np.sign(fn[drv_m, 1]))
    flip = np.full(len(tris), up_votes < 0)
    tris[flip] = tris[flip][:, [0, 2, 1]]
    log("reconstruir: convenção de face %s" % ("invertida" if up_votes < 0 else "direta"))
    splat = np.array([np.mean(s, 0) for s in splat])
    tint = np.array(tint)
    onwall = np.array(onwall)
    fixed = np.array(fixed)

    def normals(p):
        n = np.zeros_like(p)
        fn = np.cross(p[tris[:, 1]] - p[tris[:, 0]], p[tris[:, 2]] - p[tris[:, 0]])
        for k in range(3):
            np.add.at(n, tris[:, k], fn)
        return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)

    n0 = normals(pos)
    # boundary of the rebuilt set: relief fades to zero there (glued to the original blocks that stay)
    border = fixed.copy()  # the driving surface itself never moves
    for (a, bb), cnt in edge_count.items():
        if cnt == 1:
            border[a] = border[bb] = True
    adj = [[] for _ in range(len(pos))]
    for (a, bb) in edge_count:
        adj[a].append(bb)
        adj[bb].append(a)
    dist = np.where(border, 0, 99)
    frontier = list(np.nonzero(border)[0])
    for step in range(1, 6):
        nxt = []
        for a in frontier:
            for bb in adj[a]:
                if dist[bb] > step:
                    dist[bb] = step
                    nxt.append(bb)
        frontier = nxt
    fade = np.clip(dist / 5.0, 0, 1) ** 1.5
    # "behind": away from the nearest drivable point
    from scipy.spatial import cKDTree
    tree = cKDTree(drive_pts)
    _, ni = tree.query(pos)
    away = pos - drive_pts[ni]
    sgn = -np.ones(len(pos))  # always behind the visible face
    rockw = sum(splat[:, i] for i, k in enumerate(chan) if k in (2, 3))
    if np.isscalar(rockw):
        rockw = np.zeros(len(pos))
    amp = relief * (0.35 + 0.65 * rockw) * (1.0 + 0.6 * onwall)
    disp = (0.55 + 0.45 * fbm3(pos, 3, 1 / 900.0, 3)) * 0.6 + 0.4 * np.abs(fbm3(pos, 9, 1 / 260.0, 3))
    disp = np.clip(disp, 0, 1.4)
    pos2 = pos + n0 * (sgn * amp * disp * fade)[:, None]
    # the driving surface sits a hair below the original, so the game's decals (shadows, skids) stay on top
    pos2[fixed] -= n0[fixed] * 3.0
    # the sea floor goes well under the driving surface (it was only below it in drawing order)
    sunk = np.array(sunk) & ~fixed
    pos2[sunk] -= n0[sunk] * 40.0
    n2 = normals(pos2)
    # tint: the game's baked vertex light (0.5 = neutral on the PSX), softened
    # only the light level of the baked colour (its hue was the old texture's job), softened
    # the HD light does the shading now: keep only a faint trace of the old baked light (it has
    # hard block-sized edges), smoothed over the welded mesh
    lum = np.clip((np.clip(tint.mean(1), 0, None) / 0.5) ** 0.5, 0.45, 1.1)
    for _ in range(4):
        acc = lum.copy()
        cnt = np.ones(len(lum))
        for (a_, b_) in edge_count:
            acc[a_] += lum[b_]
            acc[b_] += lum[a_]
            cnt[a_] += 1
            cnt[b_] += 1
        lum = acc / cnt
    lum = 0.80 + 0.20 * lum
    tint_c = np.clip(np.repeat(lum[:, None], 3, 1) * 0.95, 0, 1)
    verts = []
    for i in range(len(pos2)):
        w = splat[i]
        sw = tuple(int(round(x * 255)) for x in w[:4])
        c = tint_c[i]
        verts.append(((pos2[i][0], pos2[i][1], pos2[i][2]), n2[i], (int(c[0] * 255), int(c[1] * 255), int(c[2] * 255), 0), (0.0, 0.0), (1.0, 0.0, 0.0, 1.0), sw))
    two = np.array(tri_two)
    matinfo = (1, [LAYER[CLASSES[k]] if k >= 0 else -1 for k in chan], 1.0 / 1400.0)
    mesh = (verts, tris[~two].reshape(-1).tolist(), 0, matinfo)
    mesh2 = (verts, tris[two].reshape(-1).tolist(), 1, matinfo) if two.any() else None
    log("reconstruir: %d vértices, %d triângulos" % (len(verts), len(tris)))
    wmesh = wood_mesh(V, C, blocks, wood_blocks, log)
    return [mesh] + ([mesh2] if mesh2 else []) + ([wmesh] if wmesh else []), [bi for bi, _ in chosen] + [bi for bi, _ in wood_blocks]


def driving_dir(blocks, V):
    """Per drivable block: unit direction of travel in xz (gradient of the checkpoint index around it)."""
    from scipy.spatial import cKDTree
    drv = [bi for bi, b in enumerate(blocks) if b["flags"] & 0x1000]
    cen = np.array([V[blocks[bi]["idx"]].mean(0) for bi in drv])
    cp = np.array([blocks[bi]["checkpoint"] for bi in drv], float)
    ncp = cp.max() + 1
    tree = cKDTree(cen[:, [0, 2]])
    out = {}
    for k, bi in enumerate(drv):
        nb = tree.query_ball_point(cen[k, [0, 2]], 2500.0)
        d = (cp[nb] - cp[k] + ncp / 2) % ncp - ncp / 2
        X = cen[nb][:, [0, 2]] - cen[k, [0, 2]]
        if len(nb) < 3:
            continue
        g, *_ = np.linalg.lstsq(X, d, rcond=None)
        if np.linalg.norm(g) > 1e-9:
            out[bi] = g / np.linalg.norm(g)
    return out


def wood_mesh(V, C, blocks, wood_blocks, log, S=4, scale=1.0 / 700.0):
    """Planks with their own uv: across the track on bridges and docks, horizontal on walls."""
    if not wood_blocks:
        return None
    dirs = driving_dir(blocks, V)
    drive_all = np.array([V[i] for b in blocks if b["flags"] & 0x1000 for i in b["idx"]])
    verts, idx = [], []
    tt = np.linspace(0, 1, S + 1)
    for bi, ws in wood_blocks:
        b = blocks[bi]
        P = [[V[b["idx"][GRID[r][c]]] for c in range(3)] for r in range(3)]
        Cc = [[C[b["idx"][GRID[r][c]]] for c in range(3)] for r in range(3)]
        n = np.cross(P[2][2] - P[0][0], P[0][2] - P[2][0])
        n /= np.linalg.norm(n) + 1e-9
        if (b["flags"] & 0x1000) and n[1] < 0:
            n = -n
        if (b["flags"] & 0x1000) and bi in dirs:
            g = dirs[bi]
            along = np.array([g[0], 0.0, g[1]])
        else:
            along = np.array([0.0, 1.0, 0.0])  # walls: planks stacked upwards
        along = along - n * np.dot(along, n)
        if np.linalg.norm(along) < 1e-3:
            along = np.cross(n, [1.0, 0.0, 0.0])
        along /= np.linalg.norm(along)
        across = np.cross(along, n)
        base = len(verts)
        drv = bool(b["flags"] & 0x1000)
        for t in tt:
            for s_ in tt:
                p = _quad_interp(P, s_, t)
                if drv:
                    p = p - n * 3.0 * (1.0 if n[1] >= 0 else -1.0)
                lum = 0.80 + 0.20 * float(np.clip((max(_quad_interp(Cc, s_, t).mean(), 0.0) / 0.5) ** 0.4, 0.6, 1.1))
                c8 = int(min(lum, 1.0) * 255)
                uv = (float(np.dot(p, across) * scale), float(np.dot(p, along) * scale))
                w = 1.0 if np.dot(np.cross(n, across), along) >= 0 else -1.0
                verts.append(((p[0], p[1], p[2]), n, (c8, c8, c8, 0), uv, (across[0], across[1], across[2], w), (255, 0, 0, 0)))
        # winding that agrees with n
        p00 = np.array(verts[base][0]); p01 = np.array(verts[base + 1][0]); p10 = np.array(verts[base + S + 1][0])
        ok_w = np.dot(np.cross(p01 - p00, p10 - p00), n) < 0
        for r in range(S):
            for c in range(S):
                a = base + r * (S + 1) + c
                if ok_w:
                    idx += [a, a + 1, a + S + 2, a, a + S + 2, a + S + 1]
                else:
                    idx += [a, a + S + 2, a + 1, a, a + S + 1, a + S + 2]
    log("reconstruir: madeira %d vértices" % len(verts))
    return (verts, idx, 1, (2, [LAYER["madeira"], -1, -1, -1], scale))
