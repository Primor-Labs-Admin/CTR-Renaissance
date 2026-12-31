#!/usr/bin/env python3
"""Entrega 5 — Reconstrução temática das 4 áreas restantes da Aventura (lvl25, lvl27, lvl28, lvl29).

Para cada hub (preservando backup cena.bin.orig):
  - Esculpe paredões com tema específico e costura ancorada no chão (via esculpir.py);
  - Elimina o vazio preto com plano contínuo em 360° até o horizonte (lago/rio/mar gelado/vale crepuscular);
  - Gera 8 montanhas/ilhas temáticas ao redor do horizonte;
  - Posiciona props 3D (palmeiras, bananeiras, rochas, torres medievais) fora da área dirigível e dos portais.

Uso: python3 tools/cenario/hubs_aventura.py [25 27 28 29]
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
CENAS = ROOT / 'assets_hd/cenarios'
SIMPLE_DTYPE = np.dtype([('p', '<f4', 3), ('n', '<f4', 3), ('c', 'u1', 4)])

HUB_CONFIG = {
    25: dict(  # Gem Stone Valley: vale verdejante com lago e floresta
        nome='Gem Stone Valley',
        tema='selva',
        base_y=-260.0,
        base_pm=1,
        base_cols=[(0.08, 0.42, 0.56), (0.07, 0.38, 0.54), (0.06, 0.32, 0.48), (0.08, 0.28, 0.42)],
        mtn_low=(0.24, 0.50, 0.18),
        mtn_mid=(0.16, 0.42, 0.14),
        mtn_high=(0.40, 0.38, 0.34),
        mtn_dist=(22000, 32000),
        mtn_height=(3800, 6200),
        hill_y=(1050.0, 3200.0),
        road_y=850.0,
        props=[('palmeira', 0.45, (2000, 3000)), ('bananeira', 0.55, (1400, 2100))],
        n_trees=32,
        n_rocks=16,
        n_towers=0,
    ),
    27: dict(  # The Lost Ruins: selva fechada, ruínas e rio
        nome='The Lost Ruins',
        tema='selva',
        base_y=-240.0,
        base_pm=1,
        base_cols=[(0.06, 0.34, 0.32), (0.05, 0.30, 0.30), (0.05, 0.24, 0.26), (0.06, 0.22, 0.24)],
        mtn_low=(0.18, 0.40, 0.14),
        mtn_mid=(0.11, 0.32, 0.10),
        mtn_high=(0.36, 0.32, 0.24),
        mtn_dist=(23000, 33000),
        mtn_height=(4200, 6800),
        hill_y=(1400.0, 3200.0),
        road_y=1200.0,
        props=[('palmeira', 0.55, (2200, 3300)), ('bananeira', 0.45, (1500, 2200))],
        n_trees=38,
        n_rocks=18,
        n_towers=0,
    ),
    28: dict(  # Glacier Park: lago congelado e picos nevados
        nome='Glacier Park',
        tema='neve',
        base_y=-520.0,
        base_pm=1,
        base_cols=[(0.56, 0.74, 0.88), (0.44, 0.64, 0.82), (0.34, 0.52, 0.74), (0.28, 0.44, 0.66)],
        mtn_low=(0.76, 0.86, 0.94),
        mtn_mid=(0.86, 0.93, 0.98),
        mtn_high=(0.48, 0.58, 0.70),
        mtn_dist=(23000, 34000),
        mtn_height=(5200, 8200),
        hill_y=(850.0, 2900.0),
        road_y=700.0,
        props=[],
        n_trees=0,
        n_rocks=0,
        n_towers=0,
    ),
    29: dict(  # Citadel City: cidade de castelo ao entardecer com torres e muralhas
        nome='Citadel City',
        tema='castelo',
        base_y=-1560.0,
        base_pm=0,
        base_cols=[(0.12, 0.11, 0.18), (0.15, 0.13, 0.22), (0.18, 0.14, 0.24), (0.22, 0.16, 0.26)],
        mtn_low=(0.18, 0.16, 0.22),
        mtn_mid=(0.24, 0.20, 0.28),
        mtn_high=(0.30, 0.24, 0.34),
        mtn_dist=(22000, 32000),
        mtn_height=(4800, 7600),
        hill_y=(700.0, 2400.0),
        road_y=650.0,
        props=[],
        n_trees=0,
        n_rocks=18,
        n_towers=12,
    ),
}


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
    return (name, np.array([
        m[0, 0], m[0, 1], m[0, 2], x,
        m[1, 0], m[1, 1], m[1, 2], y,
        m[2, 0], m[2, 1], m[2, 2], z,
    ], dtype=np.float32))


def fbm2(n, scale, seed, octaves=4):
    r = np.random.default_rng(seed)
    acc = np.zeros((n, n), dtype=np.float64)
    amp = 1.0
    for o in range(octaves):
        g = r.standard_normal((n, n))
        acc += amp * gaussian_filter(g, max(scale / (2 ** o), 0.6), mode='wrap')
        amp *= 0.5
    return acc / (acc.std() + 1e-9)


def build_base_plane(cx, cz, base_y, cols, pm):
    segs = 64
    radii = [0.0, 10000.0, 22000.0, 48000.0, 98000.0]
    verts = [((cx, base_y, cz), (0.0, 1.0, 0.0), pack_rgba(cols[0], pm))]
    nr = len(radii) - 1
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        for ri in range(1, len(radii)):
            r = radii[ri]
            col = cols[min(ri, len(cols) - 1)]
            verts.append(((cx + r * ca, base_y, cz + r * sa), (0.0, 1.0, 0.0), pack_rgba(col, pm)))
    idx = []
    for k in range(segs):
        k2 = (k + 1) % segs
        idx.append((0, 1 + k2 * nr, 1 + k * nr))
        for ri in range(nr - 1):
            p0 = 1 + k * nr + ri
            p1 = 1 + k * nr + ri + 1
            p2 = 1 + k2 * nr + ri + 1
            p3 = 1 + k2 * nr + ri
            idx.append((p0, p2, p1))
            idx.append((p0, p3, p2))
    return (np.array(verts, dtype=SIMPLE_DTYPE), np.array(idx, dtype='<u4'), 0, None)


def build_horizon_mountains(cx, cz, cfg, rng, new_inst):
    out = []
    N = 40
    n_mtns = 8
    d_min, d_max = cfg['mtn_dist']
    h_min, h_max = cfg['mtn_height']
    base_y = cfg['base_y']

    for k in range(n_mtns):
        ang = (2.0 * math.pi * k / n_mtns) + rng.uniform(-0.14, 0.14)
        dist = rng.uniform(d_min, d_max)
        rad = rng.uniform(5500.0, 8200.0)
        height = rng.uniform(h_min, h_max)
        icx = cx + math.cos(ang) * dist
        icz = cz + math.sin(ang) * dist
        ext = rad * 1.35

        u = np.linspace(-1.0, 1.0, N)
        U, W = np.meshgrid(u, u)
        rr = np.sqrt(U * U + W * W)
        warp = fbm2(N, 5, 500 + k * 7, 3) * 0.18
        shape = np.clip(1.0 - (rr + warp) / 0.82, 0.0, 1.0)
        ridge = 0.52 + 0.48 * np.tanh(fbm2(N, 7, 600 + k * 11, 4))
        detail = fbm2(N, 3, 700 + k * 13, 3)
        hgt = height * (shape ** 1.5) * ridge + 220.0 * detail * shape - 260.0 * (1.0 - np.clip(shape * 4.5, 0.0, 1.0))
        ys = base_y + hgt
        xs = icx + U * ext
        zs = icz + W * ext
        gzz, gxx = np.gradient(hgt, 2.0 * ext / (N - 1))
        slope = np.sqrt(gxx * gxx + gzz * gzz)
        nrm = np.stack([-gxx, np.ones_like(hgt), -gzz], axis=-1)
        nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)

        t_h = np.clip(hgt / max(height * 0.7, 1.0), 0.0, 1.0)[..., None]
        rock_w = np.clip((slope - 0.65) / 0.45, 0.0, 1.0)[..., None]
        col = np.array(cfg['mtn_low']) * (1.0 - t_h) + np.array(cfg['mtn_mid']) * t_h
        col = col * (1.0 - rock_w) + np.array(cfg['mtn_high']) * rock_w

        v_arr = np.empty(N * N, dtype=SIMPLE_DTYPE)
        v_arr['p'] = np.stack([xs, ys, zs], axis=-1).reshape(-1, 3).astype(np.float32)
        v_arr['n'] = nrm.reshape(-1, 3).astype(np.float32)
        v_arr['c'][:, :3] = np.clip(col.reshape(-1, 3) * 255.0, 0, 255).astype(np.uint8)
        v_arr['c'][:, 3] = 32

        idx = []
        for j in range(N - 1):
            for i in range(N - 1):
                if max(hgt[j, i], hgt[j + 1, i], hgt[j, i + 1], hgt[j + 1, i + 1]) < -140.0:
                    continue
                a0, b0, c0, d0 = j * N + i, j * N + i + 1, (j + 1) * N + i + 1, (j + 1) * N + i
                idx.append((a0, c0, b0))
                idx.append((a0, d0, c0))
        out.append((v_arr, np.array(idx, dtype='<u4'), 0, None))

        # Torres silhuetadas nos picos distantes de Citadel City
        if cfg['n_towers'] > 0 and k % 2 == 0:
            pk = np.unravel_index(np.argmax(hgt), hgt.shape)
            new_inst.append(make_inst('torre', float(xs[pk]), float(ys[pk]) - 120.0, float(zs[pk]),
                                      rng.uniform(2200.0, 3200.0), rng.uniform(0, 6.28), 0.0))
    return out


def populate_props(base_mesh, existing_inst, cfg, rng, new_inst):
    v0 = base_mesh[0]
    p, n = v0['p'], v0['n']
    road_pts = p[(n[:, 1] > 0.72) & (p[:, 1] < cfg['road_y'])][::8]
    portal_pts = np.array([[m[3], m[7], m[11]] for _, m in existing_inst], dtype=np.float32)

    def safe(x, z, min_d=950.0):
        if len(road_pts):
            d2 = (road_pts[:, 0] - x) ** 2 + (road_pts[:, 2] - z) ** 2
            if d2.min() < min_d * min_d:
                return False
        if len(portal_pts):
            d2 = (portal_pts[:, 0] - x) ** 2 + (portal_pts[:, 2] - z) ** 2
            if d2.min() < 1250.0 ** 2:
                return False
        return True

    ymin, ymax = cfg['hill_y']
    hill_pts = p[(n[:, 1] > 0.62) & (p[:, 1] > ymin) & (p[:, 1] < ymax)]
    order = rng.permutation(len(hill_pts))

    placed = []
    if cfg['n_trees'] > 0 and cfg['props']:
        for idx in order:
            if len(placed) >= cfg['n_trees']:
                break
            x, y, z = float(hill_pts[idx, 0]), float(hill_pts[idx, 1]), float(hill_pts[idx, 2])
            if not safe(x, z, 900.0) or any(math.hypot(x - ox, z - oz) < 1200.0 for ox, oz in placed):
                continue
            placed.append((x, z))
            r = rng.random()
            acc = 0.0
            for pname, prob, (s0, s1) in cfg['props']:
                acc += prob
                if r <= acc:
                    new_inst.append(make_inst(pname, x, y - 35.0, z, rng.uniform(s0, s1), rng.uniform(0, 6.28), rng.uniform(-0.12, 0.12)))
                    break

    # Torres ao redor das muralhas de Citadel City
    if cfg['n_towers'] > 0:
        placed_t = []
        for idx in order:
            if len(placed_t) >= cfg['n_towers'] // 2:
                break
            x, y, z = float(hill_pts[idx, 0]), float(hill_pts[idx, 1]), float(hill_pts[idx, 2])
            if not safe(x, z, 1500.0) or any(math.hypot(x - ox, z - oz) < 2800.0 for ox, oz in placed_t):
                continue
            placed_t.append((x, z))
            new_inst.append(make_inst('torre', x, y - 80.0, z, rng.uniform(1800.0, 2600.0), rng.uniform(0, 6.28), 0.0))

    # Rochas ao redor do perímetro externo
    cx = float(0.5 * (p[:, 0].min() + p[:, 0].max()))
    cz = float(0.5 * (p[:, 2].min() + p[:, 2].max()))
    rad_out = max(p[:, 0].max() - p[:, 0].min(), p[:, 2].max() - p[:, 2].min()) * 0.56
    for k in range(cfg['n_rocks']):
        ang = 2.0 * math.pi * k / max(cfg['n_rocks'], 1) + rng.uniform(-0.12, 0.12)
        dist = rng.uniform(rad_out * 0.92, rad_out * 1.22)
        rx, rz = cx + math.cos(ang) * dist, cz + math.sin(ang) * dist
        if safe(rx, rz, 1400.0):
            sz = rng.uniform(1200.0, 2400.0)
            new_inst.append(make_inst('rocha', rx, cfg['base_y'] - 0.18 * sz, rz, sz, rng.uniform(0, 6.28), rng.uniform(-0.2, 0.2)))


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


def process_hub(lvl):
    cfg = HUB_CONFIG[lvl]
    lvl_dir = CENAS / f'lvl{lvl:02d}'
    cena_path = lvl_dir / 'cena.bin'
    orig_path = lvl_dir / 'cena.bin.orig'
    if not orig_path.exists():
        shutil.copy2(cena_path, orig_path)

    raw, ms, inst, oi, (nm, ni, nh) = le(str(orig_path))
    hidden_tail = raw[oi + ni * 80:]
    rng = np.random.default_rng(1000 + lvl * 37)

    sc_cfg = TEMAS[cfg['tema']]
    out_meshes = []
    sculpted = 0
    for v, idx, fl, mat in ms:
        if fl & 2:
            v2, sc = sculpt_mesh(v, idx, sc_cfg, strength=1.0)
            sculpted += sc
        else:
            v2 = v
        out_meshes.append((v2, idx, fl, mat))

    p0 = out_meshes[0][0]['p']
    cx = float(0.5 * (p0[:, 0].min() + p0[:, 0].max()))
    cz = float(0.5 * (p0[:, 2].min() + p0[:, 2].max()))

    out_meshes.append(build_base_plane(cx, cz, cfg['base_y'], cfg['base_cols'], cfg['base_pm']))
    new_inst = list(inst)
    out_meshes.extend(build_horizon_mountains(cx, cz, cfg, rng, new_inst))
    populate_props(out_meshes[0], inst, cfg, rng, new_inst)

    write_rsc1(cena_path, out_meshes, new_inst, hidden_tail, nh)
    print(f"lvl{lvl:02d} ({cfg['nome']}): {len(out_meshes)} malhas ({sculpted} verts esculpidos), "
          f"{len(new_inst)} instâncias ({len(inst)} portais + {len(new_inst) - len(inst)} props)")


def main():
    lvls = [int(a) for a in sys.argv[1:]] if len(sys.argv) > 1 else [25, 27, 28, 29]
    for lvl in lvls:
        process_hub(lvl)


if __name__ == '__main__':
    main()
