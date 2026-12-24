#!/usr/bin/env python3
# CTR Renaissance - reconstrução HD de qualquer pista a partir dos ladrilhos dela mesma.
#
# Uso: ladrilhos.py <NN> [--so-malha]     gera assets_hd/cenarios/lvlNN/{tiles/,cena.bin}
#
# 1. Texturas: cada textura da pista (a versão de perto, montada das 4x4 peças do jogo; REN_LEVEL_EXPORT)
#    é ampliada, e dela saem relevo (normal) e rugosidade. Um material PBR próprio (areia, grama, rocha,
#    madeira, pedra, neve) entra por cima só como detalhe fino, escolhido pela cor do ladrilho.
# 2. Malha: mesmos blocos, mesmos cantos de textura (rotação/espelho do jogo). Encostas naturais ganham
#    curvatura e relevo para TRÁS da face; pista e construções ficam onde estavam. Normais suaves com quina.
# 3. A luz pintada nos vértices pelo jogo continua mandando no clima da pista.
# Água, ladrilhos translúcidos ou animados e blocos invisíveis ficam com o desenho original.
import json, os, struct, subprocess, sys, tempfile, shutil
import numpy as np
import cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reconstruir import fbm3, GRID, SUB

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SIZE = 512
MATS = ("areia", "grama", "rocha", "madeira", "pedra", "neve")
NATURAL = {0, 1, 2, 5}
VERT = [("p", "<f4", 3), ("n", "<f4", 3), ("c", "u1", 4), ("u", "<f4", 2), ("t", "<f4", 4), ("s", "u1", 4)]
# R226.scratchInitTable: which corner of the face each uv corner goes to (rotation / mirror codes)
TABLE = (0x18100800, 0x80900818, 0x00081018, 0x98881000, 0x98081000, 0x00881018, 0x80100818, 0x18900800, 0x10081898, 0x88881810, 0x18180810, 0x90980888,
         0x90180888, 0x18980810, 0x88081810, 0x10881898, 0x08181090, 0x98981008, 0x10101808, 0x88901898, 0x88101898, 0x10901808, 0x98181008, 0x08981090)
FACE = ((0x00, 0x50, 0x64, 0x78), (0x50, 0x14, 0x78, 0x8c), (0x64, 0x78, 0x28, 0xa0), (0x78, 0x8c, 0xa0, 0x3c))
SHIFT = (8, 13, 18, 23)


def corners(dlow, f):
    """{slot (0..8) of the block: (u, v)} of face f; 3 slots when the face is a single triangle."""
    sel = (0x00506478, 0x5014788c, 0x647828a0, 0x788ca03c)[f]
    i = (dlow >> SHIFT[f]) & 0x1f
    w = TABLE[i] if i < len(TABLE) else TABLE[0]
    out = {}
    for v in range(4):
        s = ((sel >> ((w >> ((3 - v) * 8)) & 0x1f)) & 0xff) // 0x14
        if v == 3 and w & 0x80:
            out.setdefault(s, None)
            continue
        c = v ^ (1 if w & 0x00800000 else 0)  # mirrored
        out[s] = (c & 1, c >> 1)
    return {s: (c if c is not None else (1, 1)) for s, c in out.items()}


ARRANGE = ((4, 4), (4, 2), (2, 4), (4, 1), (1, 4), (2, 2))


def read_tiles(path):
    """[(flags, RGBA)]: the detailed arrangement of pieces when it matches the plain texture, else the plain one."""
    b = open(path, "rb").read()
    o, T = 0, []

    def image():
        nonlocal o
        w, h = struct.unpack_from("<2I", b, o)
        im = np.frombuffer(b, np.uint8, w * h * 4, o + 8).reshape(h, w, 4)
        o += 8 + w * h * 4
        return im

    def small(im):
        return cv2.resize(im.astype(np.float32), (16, 16), interpolation=cv2.INTER_AREA if min(im.shape[:2]) >= 16 else cv2.INTER_LINEAR)
    while o < len(b):
        _, f = struct.unpack_from("<2I", b, o)
        o += 8
        near = image()
        best = near
        if f & 1:
            ps = [image() for _ in range(16)]
            ref = small(near)
            err = 26.0  # worse than this = the pieces belong to something else
            for cw, ch in ARRANGE:
                k = ps[:cw * ch]
                w, h = max(q.shape[1] for q in k), max(q.shape[0] for q in k)
                if w * cw > 256 or h * ch > 256 or w * cw < near.shape[1]:
                    continue
                k = [q if q.shape[:2] == (h, w) else cv2.resize(q, (w, h), interpolation=cv2.INTER_NEAREST) for q in k]
                im = np.vstack([np.hstack(k[r * cw:(r + 1) * cw]) for r in range(ch)])
                e = float(np.sqrt(((small(im) - ref) ** 2).mean()))
                if e < err:
                    err, best = e, im
        T.append((f, best))
    return T


def usable(t):
    f, a = t
    return not (f & 6) and a.shape[0] <= 256 and a.shape[1] <= 256


def material(a):
    """(detail material, strength) from the colours of a tile."""
    op = a[..., 3] > 0
    if op.sum() < 8:
        return 4, 0.0
    hsv = cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2HSV)[op].astype(float)
    hue, sat, val = hsv[:, 0] * 2, hsv[:, 1] / 255, hsv[:, 2] / 255
    snow = (sat < 0.22) & (val > 0.72)
    grass = ~snow & (hue > 60) & (hue < 165) & (sat > 0.25)
    sand = ~grass & (hue >= 20) & (hue <= 52) & (sat >= 0.35) & (sat < 0.9) & (val > 0.55)
    wood = ~grass & ~sand & (hue <= 40) & (sat >= 0.45)
    n = len(hue)
    s = {5: snow.sum() / n, 1: grass.sum() / n, 0: sand.sum() / n, 3: wood.sum() / n}
    k = max(s, key=s.get)
    if s[k] < 0.5:
        m = np.median(sat)
        return (4, 0.2) if m > 0.55 else (2, 0.6) if m > 0.15 else (4, 0.6)  # painted things: hardly any grain
    if k == 3:  # brown: boards have long straight seams, earth and rock do not
        g = cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2GRAY).astype(np.float32)
        r, c = g.mean(1), g.mean(0)
        seams = max(np.abs(np.diff(r)).max(), np.abs(np.diff(c)).max()) / (g.std() + 4)
        return (3, 0.7) if seams > 0.55 else (2, 0.8)
    return k, 0.8


def make_tiles(T, out, log):
    """Writes out/NNN_b.(jpg|png) (colour, alpha when cut out) and NNN_n.jpg (normal xy, roughness)."""
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    esr = os.path.join(ROOT, "local_data/realesrgan/realesrgan-ncnn-vulkan")
    tin, tout = tempfile.mkdtemp(), tempfile.mkdtemp()
    P = 8
    for i, t in enumerate(T):
        if not usable(t):
            continue
        a = t[1]
        rgb = a[..., 2::-1].copy()
        hole = a[..., 3] == 0
        if hole.any() and not hole.all():  # spread the colour under the cut-out, so its edge has no dark rim
            _, lab = cv2.distanceTransformWithLabels(hole.astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
            lut = np.zeros((lab.max() + 1, 3), np.uint8)
            lut[lab[~hole]] = rgb[~hole]
            rgb = lut[lab]
        cv2.imwrite("%s/%03d.png" % (tin, i), cv2.copyMakeBorder(rgb, P, P, P, P, cv2.BORDER_REFLECT_101 if min(a.shape[:2]) > P else cv2.BORDER_REPLICATE))
    subprocess.run([os.path.join(ROOT, "tools/gpu_livre.sh")])
    subprocess.run([esr, "-i", tin, "-o", tout, "-n", "realesrgan-x4plus", "-s", "4", "-f", "png"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    n = 0
    for i, t in enumerate(T):
        up = cv2.imread("%s/%03d.png" % (tout, i)) if usable(t) else None
        if up is None:
            continue
        a = t[1]
        h, w = a.shape[:2]
        up = up[P * 4:(P + h) * 4, P * 4:(P + w) * 4].astype(np.float32)
        src = cv2.resize(cv2.imread("%s/%03d.png" % (tin, i))[P:P + h, P:P + w], (w * 4, h * 4), interpolation=cv2.INTER_CUBIC).astype(np.float32)
        up += cv2.GaussianBlur(src, (0, 0), 6) - cv2.GaussianBlur(up, (0, 0), 6)
        up = np.clip(cv2.resize(up, (SIZE, SIZE), interpolation=cv2.INTER_AREA if w * 4 > SIZE else cv2.INTER_CUBIC), 0, 255)
        hole = a[..., 3] == 0
        if hole.any():
            al = cv2.GaussianBlur(cv2.resize((~hole).astype(np.float32) * 255, (SIZE, SIZE), interpolation=cv2.INTER_CUBIC), (0, 0), 512 / max(w, h) * 0.6)
            cv2.imwrite("%s/%03d_b.png" % (out, i), np.dstack([up, np.clip((al - 127) * 3 + 127, 0, 255)]).astype(np.uint8))
        else:
            cv2.imwrite("%s/%03d_b.jpg" % (out, i), up.astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 93])
        # relief: brightness at two scales (dark seams and cracks go in)
        g = cv2.cvtColor(up.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
        b1 = cv2.GaussianBlur(g, (0, 0), 1.2, borderType=cv2.BORDER_REPLICATE)
        b2 = cv2.GaussianBlur(g, (0, 0), 4, borderType=cv2.BORDER_REPLICATE)
        b3 = cv2.GaussianBlur(g, (0, 0), 24, borderType=cv2.BORDER_REPLICATE)
        H = np.tanh((b1 - b2) * 5) * 1.2 + np.tanh((b2 - b3) * 4) * 4.0
        gx = cv2.Sobel(H, cv2.CV_32F, 1, 0, ksize=3, borderType=cv2.BORDER_REPLICATE) / 8 * 2.6
        gy = cv2.Sobel(H, cv2.CV_32F, 0, 1, ksize=3, borderType=cv2.BORDER_REPLICATE) / 8 * 2.6
        L = np.sqrt(gx ** 2 + gy ** 2 + 1)
        mat, _ = material(a)
        rough = {0: 0.88, 1: 0.86, 2: 0.80, 3: 0.60, 4: 0.55, 5: 0.62}[mat] - 0.25 * np.clip((g - b3) * 2, -0.4, 0.4)
        nm = np.dstack([np.clip(rough, 0.2, 1), -gy / L * 0.5 + 0.5, -gx / L * 0.5 + 0.5])
        cv2.imwrite("%s/%03d_n.jpg" % (out, i), (nm * 255 + 0.5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
        n += 1
    shutil.rmtree(tin)
    shutil.rmtree(tout)
    log("ladrilhos: %d de %d texturas ampliadas" % (n, len(T)))


def crease_normals(pos, faces, cos_lim=0.62):
    """Per face corner normal: average of the faces around the same point within the crease angle."""
    fn = np.cross(pos[faces[:, 1]] - pos[faces[:, 0]], pos[faces[:, 2]] - pos[faces[:, 0]])
    un = fn / (np.linalg.norm(fn, axis=1, keepdims=True) + 1e-9)
    _, weld = np.unique(np.round(pos * 2 + 0.137).astype(np.int64), axis=0, return_inverse=True)
    weld = weld.reshape(-1)
    cw = weld[faces].reshape(-1)
    cf = np.repeat(np.arange(len(faces)), 3)
    order = np.argsort(cw, kind="stable")
    cw, cf = cw[order], cf[order]
    start = np.nonzero(np.r_[True, cw[1:] != cw[:-1]])[0]
    cnt = np.diff(np.r_[start, len(cw)])
    acc = np.zeros((len(cw), 3))
    base = np.repeat(start, cnt)
    num = np.repeat(cnt, cnt)
    for k in range(int(cnt.max())):
        m = np.nonzero(k < num)[0]
        o = cf[base[m] + k]
        ok = np.einsum("ij,ij->i", un[cf[m]], un[o]) > cos_lim
        acc[m[ok]] += fn[o[ok]]
    acc /= np.linalg.norm(acc, axis=1, keepdims=True) + 1e-9
    out = np.zeros_like(acc)
    out[order] = acc
    return out.reshape(-1, 3, 3), weld


def L3(u):
    return np.array([2 * (u - 0.5) * (u - 1), -4 * u * (u - 1), 2 * u * (u - 0.5)])


def L2(u):
    return np.array([1 - 2 * u, 2 * u, 0.0]) if u <= 0.5 else np.array([0.0, 2 - 2 * u, 2 * u - 1])


def build(V, C, blocks, is_water, T, relief=90.0, skip=frozenset(), only=None, log=print):
    """Meshes (cena.bin writer format, material mode 3) and the list of replaced blocks."""
    mats = [material(t[1]) for t in T]
    ok = [usable(t) for t in T]
    chosen, under = [], {}
    for bi, b in enumerate(blocks):
        if is_water[bi] or bi in skip or b["flags"] & 0x8000 or (only is not None and bi not in only):
            continue
        tl = b["tile"]
        if all(t < 0 for t in tl):
            continue
        if any(t >= 0 and not ok[t] for t in tl):
            # an animated face keeps the whole block original; a rebuilt copy goes under it, so no gap
            # opens where the original (coarser near the camera) meets the rebuilt neighbours
            good = [t for t in tl if t >= 0 and ok[t]]
            if good and b["flags"] & 0x1000 and not any(t >= 0 and T[t][0] & 2 for t in tl):
                under[bi] = [t if t >= 0 and ok[t] else good[0] for t in tl]
                chosen.append(bi)
            continue
        chosen.append(bi)
    nat = {}
    for bi in chosen:
        b = blocks[bi]
        w = [mats[t][0] in NATURAL and not (T[t][1][..., 3] == 0).any() for t in under.get(bi, b["tile"]) if t >= 0]
        nat[bi] = all(w) and not b["flags"] & 0x1000
        if nat[bi]:  # a corner is a corner: only gentle bends are rounded
            q = [[np.array(V[b["idx"][GRID[r][c]]], float) for c in range(3)] for r in range(3)]
            for l in [q[r] for r in range(3)] + [[q[r][c] for r in range(3)] for c in range(3)]:
                u, v = l[1] - l[0], l[2] - l[1]
                nu, nv = np.linalg.norm(u), np.linalg.norm(v)
                if nu < 1 or nv < 1 or u @ v < 0.77 * nu * nv or max(nu, nv) > 3 * min(nu, nv):  # (or a triangle in disguise)
                    nat[bi] = False
                    break
    ei = ((0, 4, 1), (2, 8, 3), (0, 5, 2), (1, 7, 3))  # t=0, t=1, s=0, s=1

    def ek(b, e):
        a, m, c = (b["idx"][k] for k in e)
        return (min(a, c), m, max(a, c))
    # an edge is free to curve only between two natural blocks
    stiff, seen = set(), {}
    for bi in range(len(blocks)):
        for e in ei:
            k = ek(blocks[bi], e)
            seen[k] = seen.get(k, 0) + 1
            if not nat.get(bi, False):
                stiff.add(k)
    for k, n in seen.items():
        if n < 2:
            stiff.add(k)
    drive = False

    def detail(t):
        """Grain laid over the tile: rock cracks only on walls, plain fine grain on roads and masonry."""
        m = mats[t][0] if t >= 0 else 0
        return 0 if m in (3, 4) or (m == 2 and drive) else m  # boards already have their own seams
    pos, uv, tint, info, away, faces, two = [], [], [], [], [], [], []
    for bi in chosen:
        b = blocks[bi]
        idx = b["idx"]
        S = 4 if nat[bi] else (2 if b["flags"] & 0x1000 else 1)  # per face
        P = np.array([[V[idx[GRID[r][c]]] for c in range(3)] for r in range(3)], float)
        K = np.array([[C[idx[GRID[r][c]]] for c in range(3)] for r in range(3)], float)
        fl = [ek(b, e) in stiff for e in ei]
        drive = bool(b["flags"] & 0x1000)
        for f in range(4):
            t = under[bi][f] if bi in under else b["tile"][f]
            co = corners(b["dlow"], f)
            slot = {SUB[f][0]: (0, 0), SUB[f][1]: (1, 0), SUB[f][2]: (1, 1), SUB[f][3]: (0, 1)}
            if len(co) < 3:
                continue
            if len(co) == 3:  # single triangle
                keep = [s for s in SUB[f] if s in co]
                base = len(pos)
                for s in keep:
                    i9 = idx[s]
                    pos.append(np.array(V[i9], float))
                    away.append(0.0)
                    tint.append(np.array(C[i9], float))
                    uv.append(np.array(co[s], float))
                    info.append((t if t >= 0 else 255, detail(t), int(mats[t][1] * 255) if t >= 0 else 0, bool(b["flags"] & 0x1000)))
                faces.append((base, base + 1, base + 2))
                two.append(bool(b["dlow"] & 0x80000000))
                continue
            uvc = np.zeros((2, 2, 2))  # [y][x]
            for s, c in co.items():
                x, y = slot[s]
                uvc[y, x] = c
            base = len(pos)
            ox, oy = (f & 1) * 0.5, (f >> 1) * 0.5
            for j in range(S + 1):
                for i in range(S + 1):
                    x, y = i / S, j / S
                    s, q = ox + x * 0.5, oy + y * 0.5
                    lin = np.einsum("r,c,rck->k", L2(q), L2(s), P)
                    if nat[bi]:
                        cur = np.einsum("r,c,rck->k", L3(q), L3(s), P)
                        d = min([1.0] + [m for m, on in zip((q, 1 - q, s, 1 - s), fl) if on] or [1.0])
                        # a stiff edge keeps its two straight halves: its own bend is taken out, fading across the
                        # block (it is zero at the corners, so the other edges, shared with neighbours, do not move)
                        for on, e, wt, u in zip(fl, ei, (1 - q, q, 1 - s, s), (s, s, q, q)):
                            if on:
                                E3 = np.array([V[idx[k]] for k in e], float)
                                cur = cur - wt * ((L3(u) - L2(u)) @ E3)
                        lin = cur
                        lim = min(d * 3, 1.0)
                    else:
                        lim = 0.0
                    pos.append(lin)
                    away.append(lim)
                    tint.append(np.einsum("r,c,rck->k", L2(q), L2(s), K))
                    uv.append(uvc[0, 0] * (1 - x) * (1 - y) + uvc[0, 1] * x * (1 - y) + uvc[1, 0] * (1 - x) * y + uvc[1, 1] * x * y)
                    info.append((t if t >= 0 else 255, detail(t), int(mats[t][1] * 255) if t >= 0 else 0, bool(b["flags"] & 0x1000)))
            for j in range(S):
                for i in range(S):
                    a0 = base + j * (S + 1) + i
                    a1, a2, a3 = a0 + 1, a0 + S + 2, a0 + S + 1
                    for tri in ((a0, a1, a2), (a0, a2, a3)):
                        faces.append(tri)
                        two.append(bool(b["dlow"] & 0x80000000))
    pos, uv, tint, away = np.array(pos), np.array(uv), np.array(tint), np.array(away)
    faces, two = np.array(faces, np.int64), np.array(two)
    info = np.array(info, np.int64)
    area = np.linalg.norm(np.cross(pos[faces[:, 1]] - pos[faces[:, 0]], pos[faces[:, 2]] - pos[faces[:, 0]]), axis=1)
    faces, two = faces[area > 1e-3], two[area > 1e-3]
    # winding convention: the driving surface faces up
    drv = info[faces[:, 0], 3] == 1
    up = np.cross(pos[faces[:, 1]] - pos[faces[:, 0]], pos[faces[:, 2]] - pos[faces[:, 0]])[drv, 1]
    if np.sum(np.sign(up)) < 0:
        faces = faces[:, [0, 2, 1]]
    # relief of the natural slopes: behind the face, zero at stiff edges; same value on welded points
    if relief > 0 and away.max() > 0:
        n0, weld = crease_normals(pos, faces, -2.0)
        vn = np.zeros((weld.max() + 1, 3))
        vn[weld[faces].reshape(-1)] = n0.reshape(-1, 3)
        lim = np.full(weld.max() + 1, 1.0)
        np.minimum.at(lim, weld, away)
        isrock = np.zeros(weld.max() + 1)
        np.maximum.at(isrock, weld, np.where(np.isin(info[:, 1], (2,)), 1.0, 0.45))
        d = np.clip((0.5 + 0.5 * fbm3(pos, 3, 1 / 800.0, 3)) * 0.6 + 0.4 * np.abs(fbm3(pos, 9, 1 / 240.0, 3)), 0, 1.3)
        dw = np.zeros(weld.max() + 1)
        dw[weld] = d
        pos = pos - vn[weld] * (relief * dw * lim * isrock)[weld][:, None]
    nc, _ = crease_normals(pos, faces)
    # split the corners by normal
    fi = faces.reshape(-1)
    nq = np.round(nc.reshape(-1, 3) * 64).astype(np.int64)
    _, first, inv = np.unique(np.c_[fi, nq], axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    src, nrm = fi[first], nc.reshape(-1, 3)[first]
    p = pos[src]  # decals (shadows, skids) stay on top by a depth offset in the shader, not by moving the road
    out = np.zeros(len(src), dtype=VERT)
    out["p"], out["n"], out["u"] = p, nrm, uv[src]
    out["c"][:, :3] = np.clip(tint[src] * 255, 0, 255)
    out["t"][:, 0] = 1
    out["t"][:, 3] = 1
    out["s"][:, :3] = info[src, :3]
    tri = inv.reshape(-1, 3)
    # cut-outs last (they cost the early depth test)
    meshes = []
    for tw in (False, True):
        m = two == tw
        if m.any():
            u, r = np.unique(tri[m], return_inverse=True)
            meshes.append((out[u], r.reshape(-1).astype(np.uint32), 1 if tw else 0, (3, [-1, -1, -1, -1], 1.0)))
    g = grass(pos, uv, tint, info, faces, T, mats)
    if g:
        meshes.append(g)
        log("ladrilhos: %d folhas de grama" % (len(g[0]) // 5))
    log("ladrilhos: %d de %d blocos, %d vértices, %d triângulos" % (len(chosen), len(blocks), len(out), len(tri)))
    return meshes, [bi for bi in chosen if bi not in under]


def grass(pos, uv, tint, info, faces, T, mats, most=24000, blades=6):
    """Tufts of 3D grass where the tile itself is painted green: long on the slopes, short on the driving lawn."""
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(11)
    drv = info[faces[:, 0], 3] == 1
    ok = np.array([m[0] == 1 or (t[1][..., 3] > 0).all() for m, t in zip(mats, T)] + [False])
    green = []
    for f, a in T:
        h = cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2HSV).astype(int)
        green.append((h[..., 0] >= 30) & (h[..., 0] <= 75) & (h[..., 1] > 110) & (h[..., 2] > 35) & (a[..., 3] > 0))
    has = np.array([g.mean() > 0.15 for g in green] + [False]) & ok
    tid = np.where(info[faces[:, 0], 0] == 255, len(T), info[faces[:, 0], 0])
    A, B, C = pos[faces[:, 0]], pos[faces[:, 1]], pos[faces[:, 2]]
    n = np.cross(B - A, C - A)
    area = np.linalg.norm(n, axis=1) / 2
    n = n / (2 * area[:, None] + 1e-9)
    cand = np.nonzero(has[tid] & (n[:, 1] > 0.5) & (area > 1))[0]
    if len(cand) == 0 or not drv.any():
        return None
    road = cKDTree(pos[faces[drv]].reshape(-1, 3))
    d = road.query((A[cand] + B[cand] + C[cand]) / 3)[0]
    dens = area[cand] / 2600.0 * np.where(drv[cand], 0.55, 1.0) * np.clip(1.15 - d / 3200.0, 0, 1)
    want = dens.sum()
    dens *= min(1.0, most * 1.4 / max(want, 1))
    cnt = rng.poisson(dens)
    fi = np.repeat(cand, cnt)
    r1, r2 = np.sqrt(rng.random(len(fi))), rng.random(len(fi))
    w = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], 1)[:, :, None]
    P = (pos[faces[fi]] * w).sum(1)
    U = (uv[faces[fi]] * w).sum(1)
    K = (tint[faces[fi]] * w).sum(1)
    keep, col = np.zeros(len(fi), bool), np.zeros((len(fi), 3))
    for t in np.unique(tid[fi]):
        m = np.nonzero(tid[fi] == t)[0]
        a = T[t][1]
        y = np.clip((U[m, 1] * a.shape[0]).astype(int), 0, a.shape[0] - 1)
        x = np.clip((U[m, 0] * a.shape[1]).astype(int), 0, a.shape[1] - 1)
        keep[m] = green[t][y, x]
        sm = cv2.blur(a[..., :3], (9, 9))
        col[m] = sm[y, x] / 255.0
    m = np.nonzero(keep)[0][:]
    if len(m) < 50:
        return None
    if len(m) > most:
        m = rng.choice(m, most, replace=False)
    P, K, col, fi = P[m], K[m], col[m], fi[m]
    N, short = n[fi], drv[fi]
    lin = col ** 2.2 * np.clip(K * 2, 0, 2) ** 1.8
    nt = len(P)
    q = np.repeat(np.arange(nt), blades)
    ang = rng.random(len(q)) * 2 * np.pi
    rad = rng.random(len(q)) ** 0.5 * np.where(short[q], 24, 22)
    H = np.where(short[q], rng.uniform(7, 14, len(q)), rng.uniform(20, 46, len(q)))
    W = np.where(short[q], 1.6, 2.6) * rng.uniform(0.8, 1.3, len(q))
    dirv = np.stack([np.cos(ang), np.zeros(len(q)), np.sin(ang)], 1)
    side = np.stack([-np.sin(ang), np.zeros(len(q)), np.cos(ang)], 1)
    up = N[q] * 0.35 + np.array([0, 0.65, 0])
    off = dirv * rad[:, None]
    base = P[q] + off - N[q] * (np.einsum("ij,ij->i", off, N[q]) + 4.0)[:, None]
    lean = dirv * (H * rng.uniform(0.15, 0.6, len(q)))[:, None]
    v = [base - side * W[:, None], base + side * W[:, None],
         base + up * (H * 0.6)[:, None] + lean * 0.35 - side * (W * 0.7)[:, None], base + up * (H * 0.6)[:, None] + lean * 0.35 + side * (W * 0.7)[:, None],
         base + up * H[:, None] + lean]
    shade, hh = (0.50, 0.50, 0.95, 0.95, 1.45), (0, 0, 0.6, 0.6, 1.0)
    var = rng.uniform(0.8, 1.2, (len(q), 1)) * np.array([1.0, 1.0, 1.0]) + rng.uniform(-0.08, 0.08, (len(q), 1)) * np.array([1.5, 0, -0.5])
    out = np.zeros((len(q), 5), dtype=VERT)
    for k in range(5):
        out["p"][:, k], out["n"][:, k] = v[k], N[q]
        out["c"][:, k, :3] = np.clip(0.5 * np.clip(lin[q] * var * shade[k], 0, None) ** (1 / 1.8) * 255, 0, 255)
        out["u"][:, k, 1] = hh[k]
    out["t"][..., 0] = out["t"][..., 3] = 1
    out["s"][..., 0], out["s"][..., 3] = 255, 255
    b0 = (np.arange(len(q)) * 5)[:, None]
    ix = (b0 + np.array([0, 1, 3, 0, 3, 2, 2, 3, 4])).reshape(-1).astype(np.uint32)
    return out.reshape(-1), ix, 1, (3, [-1, -1, -1, -1], 1.0)


def load_level(nn):
    d = os.path.join(ROOT, "local_data/levels/lvl%02d" % nn)
    J = json.load(open(d + ".json"))
    rows = np.array([[float(x) for x in l.split()[1:7]] for l in open(d + ".obj") if l.startswith("v ")])
    water = set(J["water"])
    B = J["blocks"]
    return rows[:, :3], rows[:, 3:6], B, [sum(i in water for i in b["idx"]) >= 5 for b in B], read_tiles(d + "_tiles.bin")


def write_mesh(f, m):
    v, idx, flags, mat = m
    f.write(struct.pack("<III", len(v), len(idx), flags | 2) + struct.pack("<i4if", mat[0], *mat[1], mat[2]))
    f.write(v.tobytes() + idx.tobytes())


if __name__ == "__main__":
    nn = int(sys.argv[1])
    V, C, B, W, T = load_level(nn)
    out = os.path.join(ROOT, "assets_hd/cenarios/lvl%02d" % nn)
    os.makedirs(out, exist_ok=True)
    if "--so-malha" not in sys.argv:
        make_tiles(T, out + "/tiles", print)
    M, hid = build(V, C, B, W, T)
    with open(out + "/cena.bin", "wb") as f:
        f.write(b"RSC1" + struct.pack("<III", len(M), 0, len(hid)))
        for m in M:
            write_mesh(f, m)
        f.write(np.array(hid, np.uint32).tobytes())
