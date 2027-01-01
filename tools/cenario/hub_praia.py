#!/usr/bin/env python3
"""Entrega 4 — Reconstrução tropical de N. Sanity Beach (lvl26).

Lê assets_hd/cenarios/lvl26/cena.bin (preservando backup cena.bin.orig) e:
  1. Esculpe os paredões costeiros em camadas estratificadas com AO (via esculpir.py);
  2. Adiciona plano de mar tropical contínuo embaixo e em volta de todo o hub até o
     horizonte (eliminando o vazio preto), com gradiente turquesa->oceano e brilho PBR;
  3. Gera 6 ilhas tropicais esculpidas ao redor do horizonte com areia, vegetação e rocha;
  4. Posiciona palmeiras, bananeiras e rochas costeiras 3D nas bordas elevadas, morros
     e ilhas, mantendo toda a área dirigível e os 5 portais HD completamente livres.

Uso: python3 tools/cenario/hub_praia.py
"""
import math
from pathlib import Path
import shutil
import struct
import sys
import numpy as np
from scipy.ndimage import gaussian_filter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cena_le import le
from esculpir import TEMAS, sculpt_mesh

ROOT = Path(__file__).resolve().parents[2]
LVL_DIR = ROOT / 'assets_hd/cenarios/lvl26'

# Layout de vértice simples (flags=0, sem material splat): pos3, nrm3, rgba8 (pm via alpha)
SIMPLE_DTYPE = np.dtype([('p', '<f4', 3), ('n', '<f4', 3), ('c', 'u1', 4)])


def pack_rgba(rgb, pm=0):
    c = np.clip(rgb, 0.0, 1.0)
    return (int(c[0] * 255), int(c[1] * 255), int(c[2] * 255), (pm + 1) * 32)


def rot_y(yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=np.float32)


def make_inst(name, x, y, z, size, yaw, lean=0.0):
    cl, sl = math.cos(lean), math.sin(lean)
    rl = np.array([[cl, -sl, 0], [sl, cl, 0], [0, 0, 1]], dtype=np.float32)
    m = (rot_y(yaw) @ rl) * float(size)
    mat12 = np.array([
        m[0, 0], m[0, 1], m[0, 2], x,
        m[1, 0], m[1, 1], m[1, 2], y,
        m[2, 0], m[2, 1], m[2, 2], z,
    ], dtype=np.float32)
    return (name, mat12)


def fbm2(n, scale, seed, octaves=4):
    r = np.random.default_rng(seed)
    acc = np.zeros((n, n), dtype=np.float64)
    amp = 1.0
    for o in range(octaves):
        g = r.standard_normal((n, n))
        acc += amp * gaussian_filter(g, max(scale / (2 ** o), 0.6), mode='wrap')
        amp *= 0.5
    return acc / (acc.std() + 1e-9)


def build_ocean_mesh(cx, cz, sea_y=-120.0):
    """Mar tropical em 360° até o horizonte (R=95000) com gradiente turquesa->azul profundo."""
    segs = 64
    radii = [0.0, 6500.0, 12500.0, 20000.0, 36000.0, 62000.0, 95000.0]
    cols = [
        (0.08, 0.52, 0.64),
        (0.07, 0.54, 0.66),
        (0.06, 0.48, 0.64),
        (0.05, 0.39, 0.58),
        (0.04, 0.31, 0.52),
        (0.04, 0.27, 0.49),
        (0.06, 0.29, 0.50),
    ]
    verts = []
    # Centro
    verts.append(((cx, sea_y, cz), (0.0, 1.0, 0.0), pack_rgba(cols[0], pm=1)))
    nr = len(radii) - 1
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        for ri in range(1, len(radii)):
            r = radii[ri]
            verts.append(((cx + r * ca, sea_y, cz + r * sa), (0.0, 1.0, 0.0), pack_rgba(cols[ri], pm=1)))
    idx = []
    for k in range(segs):
        k2 = (k + 1) % segs
        # Triângulo central (CCW visto de +Y)
        a0 = 1 + k * nr
        b0 = 1 + k2 * nr
        idx.append((0, b0, a0))
        for ri in range(nr - 1):
            p0 = 1 + k * nr + ri
            p1 = 1 + k * nr + ri + 1
            p2 = 1 + k2 * nr + ri + 1
            p3 = 1 + k2 * nr + ri
            idx.append((p0, p2, p1))
            idx.append((p0, p3, p2))
    v_arr = np.array(verts, dtype=SIMPLE_DTYPE)
    i_arr = np.array(idx, dtype='<u4')
    return (v_arr, i_arr, 0, None)


def build_islands(cx, cz, sea_y, rng, new_inst):
    """Gera 6 ilhas tropicais ao redor do horizonte de N. Sanity Beach."""
    # (angulo_deg, dist, raio, altura, n_palmeiras)
    specs = [
        (25,  21000, 4800, 2900, 7),
        (85,  24500, 5600, 3400, 8),
        (145, 22000, 5200, 3100, 7),
        (205, 26000, 6200, 3800, 8),
        (270, 23000, 5000, 2800, 6),
        (330, 25000, 5800, 3500, 7),
    ]
    out_meshes = []
    N = 48
    for n_isl, (ang, dist, rad, height, n_palms) in enumerate(specs):
        a = math.radians(ang)
        icx = cx + math.cos(a) * dist
        icz = cz + math.sin(a) * dist
        ext = rad * 1.32
        u = np.linspace(-1.0, 1.0, N)
        U, W = np.meshgrid(u, u)
        rr = np.sqrt(U * U + W * W)
        warp = fbm2(N, 6, 100 + n_isl, 3) * 0.16
        shape = np.clip(1.0 - (rr + warp) / 0.80, 0.0, 1.0)
        ridge = 0.55 + 0.45 * np.tanh(fbm2(N, 8, 200 + n_isl, 4))
        detail = fbm2(N, 3, 300 + n_isl, 3)
        hgt = height * (shape ** 1.55) * ridge + 180.0 * detail * shape
        hgt = np.where(shape > 0.0, hgt + 190.0 * np.clip(shape * 5.0, 0.0, 1.0), hgt) - 320.0 * (1.0 - np.clip(shape * 5.0, 0.0, 1.0))
        ys = sea_y + hgt
        xs = icx + U * ext
        zs = icz + W * ext
        gzz, gxx = np.gradient(hgt, 2.0 * ext / (N - 1))
        slope = np.sqrt(gxx * gxx + gzz * gzz)
        nrm = np.stack([-gxx, np.ones_like(hgt), -gzz], axis=-1)
        nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)

        # Cores tropicais: areia dourada -> grama tropical -> rocha costeira
        t_det = 0.5 + 0.5 * np.tanh(detail)
        c_grass = np.array([0.16, 0.48, 0.14]) * (1.0 - t_det[..., None]) + np.array([0.26, 0.58, 0.18]) * t_det[..., None]
        c_sand = np.array([0.86, 0.75, 0.52])
        c_rock = np.array([0.46, 0.36, 0.28])
        sand_w = np.clip(1.0 - (hgt - 110.0) / 240.0, 0.0, 1.0)[..., None]
        rock_w = np.clip((slope - 0.65) / 0.45, 0.0, 1.0)[..., None]
        col = c_grass * (1.0 - sand_w) + c_sand * sand_w
        col = col * (1.0 - rock_w) + c_rock * rock_w

        v_arr = np.empty(N * N, dtype=SIMPLE_DTYPE)
        v_arr['p'] = np.stack([xs, ys, zs], axis=-1).reshape(-1, 3).astype(np.float32)
        v_arr['n'] = nrm.reshape(-1, 3).astype(np.float32)
        c_u8 = np.clip(col.reshape(-1, 3) * 255.0, 0, 255).astype(np.uint8)
        v_arr['c'][:, :3] = c_u8
        v_arr['c'][:, 3] = 32  # PM_TERRAIN (matte)

        idx = []
        for j in range(N - 1):
            for i in range(N - 1):
                if max(hgt[j, i], hgt[j + 1, i], hgt[j, i + 1], hgt[j + 1, i + 1]) < -160.0:
                    continue
                a0, b0, c0, d0 = j * N + i, j * N + i + 1, (j + 1) * N + i + 1, (j + 1) * N + i
                idx.append((a0, c0, b0))
                idx.append((a0, d0, c0))
        out_meshes.append((v_arr, np.array(idx, dtype='<u4'), 0, None))

        # Palmeiras nas praias e encostas baixas das ilhas
        cand = [(j, i) for j in range(N) for i in range(N) if 140.0 < hgt[j, i] < height * 0.45 and slope[j, i] < 0.45]
        rng.shuffle(cand)
        placed = []
        for j, i in cand:
            if len(placed) >= n_palms:
                break
            px, py, pz = float(xs[j, i]), float(ys[j, i]) - 25.0, float(zs[j, i])
            if all(math.hypot(px - ox, pz - oz) > 1300.0 for ox, oz in placed):
                placed.append((px, pz))
                new_inst.append(make_inst('palmeira', px, py, pz, rng.uniform(2600, 3700), rng.uniform(0, 6.28), rng.uniform(-0.14, 0.14)))
    return out_meshes


def populate_hub_props(base_meshes, existing_inst, sea_y, rng, new_inst):
    """Posiciona palmeiras, bananeiras, rochas costeiras e mirantes tropicais em N. Sanity Beach."""
    v0 = base_meshes[0][0]
    p = v0['p']
    n = v0['n']

    # Área dirigível baixa (y < 460 e plano) + portais existentes: zona de exclusão para não atrapalhar o kart
    road_pts = p[(n[:, 1] > 0.72) & (p[:, 1] < 460.0)][::6]
    portal_pts = np.array([[m[3], m[7], m[11]] for _, m in existing_inst], dtype=np.float32)

    def far_from_road(x, z, min_d=700.0, portal_d=1150.0):
        if len(road_pts):
            d2 = (road_pts[:, 0] - x) ** 2 + (road_pts[:, 2] - z) ** 2
            if d2.min() < min_d * min_d:
                return False
        if len(portal_pts):
            d2 = (portal_pts[:, 0] - x) ** 2 + (portal_pts[:, 2] - z) ** 2
            if d2.min() < portal_d * portal_d:
                return False
        return True

    # 1. Palmeiras e bananeiras em topos de morros, platôs e encostas ao redor de todo o hub
    hill_mask = (n[:, 1] > 0.56) & (p[:, 1] > 260.0) & (p[:, 1] < 2200.0)
    hill_pts = p[hill_mask]
    order = rng.permutation(len(hill_pts))

    placed_trees = []
    for idx in order:
        if len(placed_trees) >= 72:
            break
        x, y, z = float(hill_pts[idx, 0]), float(hill_pts[idx, 1]), float(hill_pts[idx, 2])
        min_r = 660.0 if y > 480.0 else 760.0
        if not far_from_road(x, z, min_d=min_r, portal_d=1150.0):
            continue
        if any(math.hypot(x - ox, z - oz) < 780.0 for ox, oz in placed_trees):
            continue
        placed_trees.append((x, z))
        if rng.random() < 0.58:
            new_inst.append(make_inst('palmeira', x, y - 38.0, z, rng.uniform(2100, 3400), rng.uniform(0, 6.28), rng.uniform(-0.16, 0.16)))
        else:
            new_inst.append(make_inst('bananeira', x, y - 28.0, z, rng.uniform(1350, 2150), rng.uniform(0, 6.28), rng.uniform(-0.10, 0.10)))

    # 2. Aglomerados de rochas e bananeiras nas bordas elevadas próximas às enseadas e paredões
    ledge_mask = (n[:, 1] > 0.45) & (p[:, 1] > 140.0) & (p[:, 1] < 1100.0)
    ledge_pts = p[ledge_mask]
    order_r = rng.permutation(len(ledge_pts))
    placed_rocks = []
    for idx in order_r:
        if len(placed_rocks) >= 30:
            break
        x, y, z = float(ledge_pts[idx, 0]), float(ledge_pts[idx, 1]), float(ledge_pts[idx, 2])
        if not far_from_road(x, z, min_d=580.0, portal_d=1050.0):
            continue
        if any(math.hypot(x - ox, z - oz) < 920.0 for ox, oz in placed_rocks):
            continue
        placed_rocks.append((x, z))
        sz = rng.uniform(620.0, 1280.0)
        new_inst.append(make_inst('rocha', x, y - 0.28 * sz, z, sz, rng.uniform(0, 6.28), rng.uniform(-0.18, 0.18)))

    # 3. 2 torres/mirantes de madeira em pontos altos panorâmicos sobre a praia
    high_mask = (n[:, 1] > 0.72) & (p[:, 1] > 850.0) & (p[:, 1] < 2100.0)
    high_pts = p[high_mask]
    order_t = rng.permutation(len(high_pts))
    placed_towers = []
    for idx in order_t:
        if len(placed_towers) >= 2:
            break
        x, y, z = float(high_pts[idx, 0]), float(high_pts[idx, 1]), float(high_pts[idx, 2])
        if not far_from_road(x, z, min_d=1150.0, portal_d=1500.0):
            continue
        if any(math.hypot(x - ox, z - oz) < 5000.0 for ox, oz in placed_towers):
            continue
        placed_towers.append((x, z))
        new_inst.append(make_inst('torre', x, y - 40.0, z, rng.uniform(1750, 2100), rng.uniform(0, 6.28), 0.0))

    # 4. Rochas costeiras no mar próximo ao contorno da ilha (fora da pista, no nível da água)
    cx = float(0.5 * (p[:, 0].min() + p[:, 0].max()))
    cz = float(0.5 * (p[:, 2].min() + p[:, 2].max()))
    for k in range(22):
        ang = 2.0 * math.pi * k / 22.0 + rng.uniform(-0.12, 0.12)
        dist = rng.uniform(11200.0, 15200.0)
        rx = cx + math.cos(ang) * dist
        rz = cz + math.sin(ang) * dist
        if far_from_road(rx, rz, min_d=1400.0):
            sz = rng.uniform(1100.0, 2300.0)
            new_inst.append(make_inst('rocha', rx, sea_y - 0.22 * sz, rz, sz, rng.uniform(0, 6.28), rng.uniform(-0.2, 0.2)))


def write_rsc1(path, meshes, instances, hidden_tail, nh):
    with open(path, 'wb') as f:
        f.write(b'RSC1' + struct.pack('<3I', len(meshes), len(instances), nh))
        for v, idx, fl, mat in meshes:
            f.write(struct.pack('<3I', len(v), idx.size, fl))
            if fl & 2:
                f.write(struct.pack('<5if', *mat))
            f.write(v.tobytes())
            f.write(idx.astype('<u4').tobytes())
        for name, mat12 in instances:
            nb = name.encode('ascii')[:31]
            f.write(nb + b'\0' * (32 - len(nb)))
            f.write(np.asarray(mat12, dtype='<f4').tobytes())
        f.write(hidden_tail)


def main():
    cena_path = LVL_DIR / 'cena.bin'
    orig_path = LVL_DIR / 'cena.bin.orig'
    if not cena_path.exists():
        print(f'Erro: {cena_path} não encontrado.', file=sys.stderr)
        sys.exit(1)

    if not orig_path.exists():
        shutil.copy2(cena_path, orig_path)

    raw, ms, inst, oi, (nm, ni, nh) = le(str(orig_path))
    hidden_tail = raw[oi + ni * 80:]
    rng = np.random.default_rng(2626)

    # 1. Esculpe paredões costeiros de N. Sanity Beach com tema 'praia'
    cfg = TEMAS['praia']
    out_meshes = []
    sculpted_total = 0
    for v, idx, fl, mat in ms:
        if fl & 2:
            v2, sc = sculpt_mesh(v, idx, cfg, strength=1.0)
            sculpted_total += sc
        else:
            v2 = v
        out_meshes.append((v2, idx, fl, mat))

    # Centro do hub
    p0 = out_meshes[0][0]['p']
    cx = float(0.5 * (p0[:, 0].min() + p0[:, 0].max()))
    cz = float(0.5 * (p0[:, 2].min() + p0[:, 2].max()))
    sea_y = -115.0

    # 2. Mar tropical em 360° até o horizonte (elimina o vazio preto)
    out_meshes.append(build_ocean_mesh(cx, cz, sea_y=sea_y))

    # 3. 6 ilhas tropicais ao redor do horizonte + palmeiras nas ilhas
    new_inst = list(inst)
    out_meshes.extend(build_islands(cx, cz, sea_y, rng, new_inst))

    # 4. Palmeiras, bananeiras e rochas costeiras nas bordas e morros do hub
    populate_hub_props(out_meshes, inst, sea_y, rng, new_inst)

    write_rsc1(cena_path, out_meshes, new_inst, hidden_tail, nh)
    print(f'lvl26 reconstruído: {len(out_meshes)} malhas ({sculpted_total} vértices de paredão esculpidos), '
          f'{len(new_inst)} instâncias ({len(inst)} portais + {len(new_inst) - len(inst)} props tropicais) -> {cena_path}')


if __name__ == '__main__':
    main()
