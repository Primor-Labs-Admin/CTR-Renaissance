#!/usr/bin/env python3
"""Entrega 7 — Reconstrução temática das 7 arenas de batalha (lvl18..lvl24).

Para cada arena (preservando backup cena.bin.orig para reexecução idempotente):
  - Aplica escultura estratificada watertight e AO procedural nos paredões (via esculpir.py);
  - Nas arenas a céu aberto, elimina o vazio preto do horizonte com plano 360° abaixo da
    arena e anel de montanhas/mesas/picos temáticos além do perímetro;
  - Posiciona props 3D temáticos (palmeiras, bananeiras, rochas, torres) estritamente fora
    da área dirigível da arena.

Uso: python3 tools/cenario/arenas_batalha.py [18 19 ...]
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

ARENA_CONFIG = {
    18: dict(  # Skull Rock: cratera gótica/vulcânica ao entardecer
        nome='Skull Rock',
        tema='castelo',
        strength=0.95,
        open_air=True,
        base_y_offset=-460.0,
        base_pm=0,
        base_cols=[(0.10, 0.08, 0.14), (0.13, 0.10, 0.18), (0.16, 0.12, 0.20), (0.19, 0.14, 0.22)],
        mtn_low=(0.16, 0.13, 0.20),
        mtn_mid=(0.24, 0.18, 0.26),
        mtn_high=(0.34, 0.24, 0.30),
        mtn_extra_dist=(12000.0, 21000.0),
        mtn_height=(4800.0, 8200.0),
        mtn_flat_top=1.0,
        props=[],
        n_trees=0,
        n_rocks=18,
        n_towers=8,
    ),
    19: dict(  # Nitro Court: arena tropical com rio e selva ao redor
        nome='Nitro Court',
        tema='selva',
        strength=0.90,
        open_air=True,
        base_y_offset=-360.0,
        base_pm=1,
        base_cols=[(0.07, 0.36, 0.34), (0.06, 0.30, 0.30), (0.06, 0.24, 0.26), (0.07, 0.22, 0.24)],
        mtn_low=(0.18, 0.42, 0.15),
        mtn_mid=(0.13, 0.34, 0.12),
        mtn_high=(0.38, 0.34, 0.26),
        mtn_extra_dist=(12000.0, 21000.0),
        mtn_height=(4200.0, 7000.0),
        mtn_flat_top=1.0,
        props=[('palmeira', 0.55, (2100, 3100)), ('bananeira', 0.45, (1400, 2100))],
        n_trees=28,
        n_rocks=16,
        n_towers=0,
    ),
    20: dict(  # Parking Lot: terraço urbano / estádio ao pôr do sol
        nome='Parking Lot',
        tema='estadio',
        strength=0.65,
        open_air=True,
        base_y_offset=-520.0,
        base_pm=0,
        base_cols=[(0.16, 0.18, 0.22), (0.14, 0.16, 0.20), (0.13, 0.15, 0.20), (0.14, 0.16, 0.22)],
        mtn_low=(0.20, 0.22, 0.28),
        mtn_mid=(0.26, 0.26, 0.34),
        mtn_high=(0.36, 0.32, 0.40),
        mtn_extra_dist=(14000.0, 24000.0),
        mtn_height=(3800.0, 6400.0),
        mtn_flat_top=0.85,
        props=[],
        n_trees=0,
        n_rocks=10,
        n_towers=0,
    ),
    21: dict(  # Rocky Road: estrada rochosa costeira cercada pelo mar
        nome='Rocky Road',
        tema='praia',
        strength=0.95,
        open_air=True,
        base_y_offset=-360.0,
        base_pm=1,
        base_cols=[(0.08, 0.46, 0.64), (0.07, 0.40, 0.58), (0.06, 0.34, 0.52), (0.08, 0.30, 0.46)],
        mtn_low=(0.34, 0.48, 0.22),
        mtn_mid=(0.48, 0.38, 0.24),
        mtn_high=(0.56, 0.44, 0.30),
        mtn_extra_dist=(12000.0, 22000.0),
        mtn_height=(4400.0, 7200.0),
        mtn_flat_top=1.0,
        props=[('palmeira', 0.65, (2100, 3100)), ('bananeira', 0.35, (1400, 2000))],
        n_trees=24,
        n_rocks=20,
        n_towers=0,
    ),
    22: dict(  # Lab Basement: porão subterrâneo fechado
        nome='Lab Basement',
        tema='lab',
        strength=0.45,
        open_air=False,
    ),
    23: dict(  # Rampage Ruins: ruínas no deserto com mesas de cânion
        nome='Rampage Ruins',
        tema='deserto',
        strength=0.95,
        open_air=True,
        base_y_offset=-420.0,
        base_pm=0,
        base_cols=[(0.56, 0.33, 0.18), (0.50, 0.29, 0.16), (0.44, 0.26, 0.15), (0.40, 0.25, 0.18)],
        mtn_low=(0.64, 0.36, 0.19),
        mtn_mid=(0.74, 0.44, 0.23),
        mtn_high=(0.48, 0.26, 0.15),
        mtn_extra_dist=(12000.0, 21000.0),
        mtn_height=(4600.0, 7400.0),
        mtn_flat_top=0.72,
        props=[],
        n_trees=0,
        n_rocks=20,
        n_towers=0,
    ),
    24: dict(  # The North Bowl: bacia ártica cercada por geleiras
        nome='The North Bowl',
        tema='neve',
        strength=0.95,
        open_air=True,
        base_y_offset=-360.0,
        base_pm=1,
        base_cols=[(0.14, 0.46, 0.70), (0.11, 0.40, 0.64), (0.09, 0.34, 0.58), (0.10, 0.30, 0.52)],
        mtn_low=(0.76, 0.88, 0.96),
        mtn_mid=(0.88, 0.95, 1.00),
        mtn_high=(0.46, 0.58, 0.74),
        mtn_extra_dist=(11000.0, 20000.0),
        mtn_height=(5000.0, 8400.0),
        mtn_flat_top=1.0,
        props=[],
        n_trees=0,
        n_rocks=16,
        n_towers=0,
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
    radii = [0.0, 12000.0, 28000.0, 56000.0, 108000.0]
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


def build_horizon_mountains(cx, cz, arena_rad, base_y, cfg, rng, new_inst):
    out = []
    N = 40
    n_mtns = 10
    d0, d1 = cfg['mtn_extra_dist']
    h_min, h_max = cfg['mtn_height']
    flat_cap = cfg.get('mtn_flat_top', 1.0)

    for k in range(n_mtns):
        ang = (2.0 * math.pi * k / n_mtns) + rng.uniform(-0.12, 0.12)
        dist = arena_rad + rng.uniform(d0, d1)
        rad = rng.uniform(5500.0, 8200.0)
        height = rng.uniform(h_min, h_max)
        icx = cx + math.cos(ang) * dist
        icz = cz + math.sin(ang) * dist
        ext = rad * 1.35

        u = np.linspace(-1.0, 1.0, N)
        U, W = np.meshgrid(u, u)
        rr = np.sqrt(U * U + W * W)
        warp = fbm2(N, 5, 2500 + k * 7, 3) * 0.18
        shape = np.clip(1.0 - (rr + warp) / 0.82, 0.0, 1.0)
        ridge = 0.52 + 0.48 * np.tanh(fbm2(N, 7, 2600 + k * 11, 4))
        detail = fbm2(N, 3, 2700 + k * 13, 3)
        raw_h = height * (shape ** 1.45) * ridge
        if flat_cap < 0.99:
            cap_h = height * flat_cap
            raw_h = np.minimum(raw_h, cap_h + 0.12 * np.maximum(raw_h - cap_h, 0.0))
        hgt = raw_h + 200.0 * detail * shape - 240.0 * (1.0 - np.clip(shape * 4.5, 0.0, 1.0))
        ys = base_y + hgt
        xs = icx + U * ext
        zs = icz + W * ext
        gzz, gxx = np.gradient(hgt, 2.0 * ext / (N - 1))
        slope = np.sqrt(gxx * gxx + gzz * gzz)
        nrm = np.stack([-gxx, np.ones_like(hgt), -gzz], axis=-1)
        nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)

        t_h = np.clip(hgt / max(height * 0.7, 1.0), 0.0, 1.0)[..., None]
        rock_w = np.clip((slope - 0.62) / 0.45, 0.0, 1.0)[..., None]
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
                a0, b0, c0, d0i = j * N + i, j * N + i + 1, (j + 1) * N + i + 1, (j + 1) * N + i
                idx.append((a0, c0, b0))
                idx.append((a0, d0i, c0))
        out.append((v_arr, np.array(idx, dtype='<u4'), 0, None))

        if cfg.get('n_towers', 0) > 0 and k % 2 == 0:
            pk = np.unravel_index(np.argmax(hgt), hgt.shape)
            new_inst.append(make_inst('torre', float(xs[pk]), float(ys[pk]) - 120.0, float(zs[pk]),
                                      rng.uniform(2400.0, 3400.0), rng.uniform(0, 6.28), 0.0))
    return out


def populate_arena_props(meshes, cx, cz, arena_rad, base_y, cfg, rng, new_inst):
    all_p = np.concatenate([m[0]['p'] for m in meshes if len(m[0])], axis=0)
    step = max(1, len(all_p) // 12000)
    arena_pts = all_p[::step]

    def clear_of_arena(x, z, min_d=1400.0):
        d2 = (arena_pts[:, 0] - x) ** 2 + (arena_pts[:, 2] - z) ** 2
        return float(d2.min()) >= min_d * min_d

    # Árvores estritamente fora do perímetro externo da arena
    n_trees = cfg.get('n_trees', 0)
    if n_trees > 0 and cfg.get('props'):
        placed = []
        for k in range(n_trees * 3):
            if len(placed) >= n_trees:
                break
            ang = 2.0 * math.pi * k / max(n_trees, 1) + rng.uniform(-0.18, 0.18)
            dist = rng.uniform(arena_rad * 1.06, arena_rad * 1.42)
            x, z = cx + math.cos(ang) * dist, cz + math.sin(ang) * dist
            if not clear_of_arena(x, z, 1500.0) or any(math.hypot(x - ox, z - oz) < 1600.0 for ox, oz in placed):
                continue
            placed.append((x, z))
            r = rng.random()
            acc = 0.0
            for pname, prob, (s0, s1) in cfg['props']:
                acc += prob
                if r <= acc:
                    new_inst.append(make_inst(pname, x, base_y + 120.0, z, rng.uniform(s0, s1), rng.uniform(0, 6.28), rng.uniform(-0.10, 0.10)))
                    break

    # Rochas ao redor do perímetro externo
    n_rocks = cfg.get('n_rocks', 0)
    for k in range(n_rocks):
        ang = 2.0 * math.pi * k / max(n_rocks, 1) + rng.uniform(-0.14, 0.14)
        dist = rng.uniform(arena_rad * 1.08, arena_rad * 1.48)
        rx, rz = cx + math.cos(ang) * dist, cz + math.sin(ang) * dist
        if clear_of_arena(rx, rz, 1600.0):
            sz = rng.uniform(1500.0, 2800.0)
            new_inst.append(make_inst('rocha', rx, base_y - 0.16 * sz, rz, sz, rng.uniform(0, 6.28), rng.uniform(-0.2, 0.2)))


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


def process_arena(lvl):
    cfg = ARENA_CONFIG[lvl]
    lvl_dir = CENAS / f'lvl{lvl:02d}'
    cena_path = lvl_dir / 'cena.bin'
    orig_path = lvl_dir / 'cena.bin.orig'
    if not orig_path.exists():
        shutil.copy2(cena_path, orig_path)

    raw, ms, inst, oi, (nm, ni, nh) = le(str(orig_path))
    hidden_tail = raw[oi + ni * 80:]
    rng = np.random.default_rng(3000 + lvl * 41)

    sc_cfg = TEMAS[cfg['tema']]
    out_meshes = []
    sculpted = 0
    for v, idx, fl, mat in ms:
        if fl & 2:
            v2, sc = sculpt_mesh(v, idx, sc_cfg, strength=cfg['strength'])
            sculpted += sc
        else:
            v2 = v
        out_meshes.append((v2, idx, fl, mat))

    new_inst = list(inst)
    if cfg['open_air'] and out_meshes:
        all_p = np.concatenate([m[0]['p'] for m in out_meshes if len(m[0])], axis=0)
        cx = float(0.5 * (all_p[:, 0].min() + all_p[:, 0].max()))
        cz = float(0.5 * (all_p[:, 2].min() + all_p[:, 2].max()))
        ymin = float(all_p[:, 1].min())
        arena_rad = float(0.5 * math.hypot(all_p[:, 0].max() - all_p[:, 0].min(),
                                           all_p[:, 2].max() - all_p[:, 2].min()))
        base_y = ymin + cfg['base_y_offset']

        out_meshes.append(build_base_plane(cx, cz, base_y, cfg['base_cols'], cfg['base_pm']))
        out_meshes.extend(build_horizon_mountains(cx, cz, arena_rad, base_y, cfg, rng, new_inst))
        populate_arena_props(out_meshes[:len(ms)], cx, cz, arena_rad, base_y, cfg, rng, new_inst)

    write_rsc1(cena_path, out_meshes, new_inst, hidden_tail, nh)
    print(f"lvl{lvl:02d} ({cfg['nome']:15s}): {len(out_meshes):2d} malhas ({sculpted:6d} verts esculpidos), "
          f"{len(new_inst):3d} props")


def main():
    lvls = [int(a) for a in sys.argv[1:]] if len(sys.argv) > 1 else sorted(ARENA_CONFIG.keys())
    for lvl in lvls:
        process_arena(lvl)


if __name__ == '__main__':
    main()
