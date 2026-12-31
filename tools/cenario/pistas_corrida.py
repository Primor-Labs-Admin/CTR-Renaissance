#!/usr/bin/env python3
"""Entrega 6 — Reconstrução temática das 17 pistas de corrida (lvl00..lvl17, exceto lvl03).

Para cada pista (preservando backup cena.bin.orig para reexecução idempotente):
  - Aplica escultura estratificada watertight e AO procedural nos paredões (via esculpir.py);
  - Nas pistas abertas, elimina o vazio preto do horizonte com plano contínuo em 360° abaixo
    da pista e anel de 8–10 montanhas/mesas/picos temáticos além do perímetro da corrida;
  - Posiciona props 3D temáticos (palmeiras, bananeiras, rochas, torres) estritamente fora
    da área dirigível (com margem generosa em XZ contra qualquer superfície de pista).

Uso: python3 tools/cenario/pistas_corrida.py [0 1 2 ...]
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

TRACK_CONFIG = {
    0: dict(  # Dingo Canyon: cânion árido com mesas estratificadas no horizonte
        nome='Dingo Canyon',
        tema='deserto',
        strength=1.0,
        open_air=True,
        base_y_offset=-360.0,
        base_pm=0,
        base_cols=[(0.56, 0.31, 0.16), (0.50, 0.27, 0.14), (0.44, 0.24, 0.14), (0.40, 0.24, 0.17)],
        mtn_low=(0.64, 0.34, 0.17),
        mtn_mid=(0.74, 0.42, 0.21),
        mtn_high=(0.48, 0.24, 0.13),
        mtn_extra_dist=(13000.0, 22000.0),
        mtn_height=(4800.0, 7800.0),
        mtn_flat_top=0.72,  # mesas planas de cânion
        props=[],
        n_trees=0,
        n_rocks=24,
        n_towers=0,
    ),
    1: dict(  # Dragon Mines: mina subterrânea
        nome='Dragon Mines',
        tema='mina',
        strength=0.9,
        open_air=False,
    ),
    2: dict(  # Blizzard Bluff: vilarejo nevado e lago congelado
        nome='Blizzard Bluff',
        tema='neve',
        strength=0.95,
        open_air=True,
        base_y_offset=-320.0,
        base_pm=1,
        base_cols=[(0.62, 0.78, 0.90), (0.50, 0.68, 0.84), (0.40, 0.58, 0.78), (0.34, 0.50, 0.72)],
        mtn_low=(0.78, 0.88, 0.95),
        mtn_mid=(0.88, 0.94, 0.99),
        mtn_high=(0.50, 0.60, 0.72),
        mtn_extra_dist=(14000.0, 24000.0),
        mtn_height=(5800.0, 9200.0),
        mtn_flat_top=1.0,
        props=[],
        n_trees=0,
        n_rocks=18,
        n_towers=0,
    ),
    4: dict(  # Tiger Temple: templo na selva tropical
        nome='Tiger Temple',
        tema='selva',
        strength=0.85,
        open_air=True,
        base_y_offset=-380.0,
        base_pm=0,
        base_cols=[(0.12, 0.28, 0.11), (0.10, 0.24, 0.10), (0.09, 0.20, 0.10), (0.10, 0.19, 0.12)],
        mtn_low=(0.16, 0.36, 0.13),
        mtn_mid=(0.12, 0.29, 0.10),
        mtn_high=(0.34, 0.30, 0.23),
        mtn_extra_dist=(14000.0, 23000.0),
        mtn_height=(4600.0, 7400.0),
        mtn_flat_top=1.0,
        props=[('palmeira', 0.55, (2200, 3200)), ('bananeira', 0.45, (1500, 2200))],
        n_trees=36,
        n_rocks=18,
        n_towers=0,
    ),
    5: dict(  # Papu's Pyramid: pirâmide asteca na selva
        nome="Papu's Pyramid",
        tema='selva',
        strength=0.90,
        open_air=True,
        base_y_offset=-360.0,
        base_pm=1,
        base_cols=[(0.06, 0.32, 0.28), (0.05, 0.28, 0.26), (0.05, 0.22, 0.24), (0.06, 0.20, 0.22)],
        mtn_low=(0.18, 0.40, 0.14),
        mtn_mid=(0.12, 0.32, 0.11),
        mtn_high=(0.38, 0.33, 0.24),
        mtn_extra_dist=(14000.0, 24000.0),
        mtn_height=(5400.0, 8600.0),
        mtn_flat_top=1.0,
        props=[('palmeira', 0.55, (2300, 3400)), ('bananeira', 0.45, (1600, 2300))],
        n_trees=38,
        n_rocks=20,
        n_towers=0,
    ),
    6: dict(  # Roo's Tubes: túneis submarinos
        nome="Roo's Tubes",
        tema='lab',
        strength=0.55,
        open_air=False,
    ),
    7: dict(  # Hot Air Skyway: pista suspensa acima das nuvens ao pôr do sol
        nome='Hot Air Skyway',
        tema='estadio',
        strength=0.70,
        open_air=True,
        base_y_offset=-8500.0,
        base_pm=0,
        base_cols=[(0.52, 0.34, 0.44), (0.46, 0.30, 0.44), (0.40, 0.28, 0.46), (0.36, 0.26, 0.48)],
        mtn_low=(0.36, 0.24, 0.38),
        mtn_mid=(0.56, 0.34, 0.42),
        mtn_high=(0.76, 0.50, 0.44),
        mtn_extra_dist=(20000.0, 32000.0),
        mtn_height=(9500.0, 14500.0),
        mtn_flat_top=1.0,
        props=[],
        n_trees=0,
        n_rocks=0,
        n_towers=0,
    ),
    8: dict(  # Sewer Speedway: esgotos
        nome='Sewer Speedway',
        tema='lab',
        strength=0.50,
        open_air=False,
    ),
    9: dict(  # Mystery Caves: cavernas vulcânicas
        nome='Mystery Caves',
        tema='mina',
        strength=0.90,
        open_air=False,
    ),
    10: dict(  # Cortex Castle: castelo gótico noturno com torres no horizonte
        nome='Cortex Castle',
        tema='castelo',
        strength=0.90,
        open_air=True,
        base_y_offset=-520.0,
        base_pm=0,
        base_cols=[(0.08, 0.07, 0.14), (0.11, 0.09, 0.18), (0.14, 0.11, 0.21), (0.17, 0.13, 0.23)],
        mtn_low=(0.14, 0.12, 0.20),
        mtn_mid=(0.20, 0.16, 0.26),
        mtn_high=(0.28, 0.22, 0.34),
        mtn_extra_dist=(14000.0, 23000.0),
        mtn_height=(5600.0, 9200.0),
        mtn_flat_top=1.0,
        props=[],
        n_trees=0,
        n_rocks=14,
        n_towers=10,
    ),
    11: dict(  # N. Gin Labs: laboratório futurista
        nome='N. Gin Labs',
        tema='lab',
        strength=0.40,
        open_air=False,
    ),
    12: dict(  # Polar Pass: geleiras árticas sobre mar gelado
        nome='Polar Pass',
        tema='neve',
        strength=0.95,
        open_air=True,
        base_y_offset=-360.0,
        base_pm=1,
        base_cols=[(0.12, 0.44, 0.68), (0.10, 0.38, 0.62), (0.09, 0.32, 0.56), (0.10, 0.28, 0.50)],
        mtn_low=(0.74, 0.86, 0.96),
        mtn_mid=(0.86, 0.94, 1.00),
        mtn_high=(0.44, 0.58, 0.74),
        mtn_extra_dist=(14000.0, 24000.0),
        mtn_height=(6000.0, 9800.0),
        mtn_flat_top=1.0,
        props=[],
        n_trees=0,
        n_rocks=16,
        n_towers=0,
    ),
    13: dict(  # Oxide Station: estação espacial
        nome='Oxide Station',
        tema='lab',
        strength=0.35,
        open_air=False,
    ),
    14: dict(  # Coco Park: parque ensolarado com colinas verdes e lago
        nome='Coco Park',
        tema='selva',
        strength=0.80,
        open_air=True,
        base_y_offset=-380.0,
        base_pm=1,
        base_cols=[(0.10, 0.48, 0.64), (0.09, 0.42, 0.58), (0.08, 0.36, 0.52), (0.10, 0.32, 0.46)],
        mtn_low=(0.28, 0.56, 0.20),
        mtn_mid=(0.20, 0.48, 0.16),
        mtn_high=(0.46, 0.44, 0.38),
        mtn_extra_dist=(14000.0, 24000.0),
        mtn_height=(4200.0, 6800.0),
        mtn_flat_top=1.0,
        props=[('palmeira', 0.45, (2100, 3000)), ('bananeira', 0.55, (1400, 2100))],
        n_trees=34,
        n_rocks=16,
        n_towers=0,
    ),
    15: dict(  # Tiny Arena: estádio de lama no cânion
        nome='Tiny Arena',
        tema='estadio',
        strength=0.75,
        open_air=True,
        base_y_offset=-500.0,
        base_pm=0,
        base_cols=[(0.32, 0.21, 0.14), (0.28, 0.19, 0.13), (0.24, 0.17, 0.13), (0.22, 0.16, 0.14)],
        mtn_low=(0.42, 0.26, 0.16),
        mtn_mid=(0.50, 0.32, 0.19),
        mtn_high=(0.34, 0.22, 0.16),
        mtn_extra_dist=(16000.0, 26000.0),
        mtn_height=(5000.0, 8200.0),
        mtn_flat_top=0.80,
        props=[],
        n_trees=0,
        n_rocks=16,
        n_towers=0,
    ),
    16: dict(  # Slide Coliseum: coliseu ao pôr do sol
        nome='Slide Coliseum',
        tema='estadio',
        strength=0.70,
        open_air=True,
        base_y_offset=-500.0,
        base_pm=0,
        base_cols=[(0.22, 0.26, 0.16), (0.19, 0.23, 0.15), (0.17, 0.20, 0.15), (0.16, 0.18, 0.16)],
        mtn_low=(0.24, 0.34, 0.18),
        mtn_mid=(0.30, 0.36, 0.22),
        mtn_high=(0.40, 0.36, 0.30),
        mtn_extra_dist=(16000.0, 26000.0),
        mtn_height=(4600.0, 7400.0),
        mtn_flat_top=1.0,
        props=[],
        n_trees=0,
        n_rocks=14,
        n_towers=0,
    ),
    17: dict(  # Turbo Track: autódromo costeiro
        nome='Turbo Track',
        tema='estadio',
        strength=0.70,
        open_air=True,
        base_y_offset=-500.0,
        base_pm=1,
        base_cols=[(0.08, 0.44, 0.62), (0.07, 0.38, 0.56), (0.06, 0.32, 0.50), (0.07, 0.28, 0.44)],
        mtn_low=(0.24, 0.46, 0.22),
        mtn_mid=(0.20, 0.38, 0.20),
        mtn_high=(0.44, 0.42, 0.36),
        mtn_extra_dist=(16000.0, 26000.0),
        mtn_height=(4400.0, 7000.0),
        mtn_flat_top=1.0,
        props=[],
        n_trees=0,
        n_rocks=14,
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
    radii = [0.0, 14000.0, 32000.0, 64000.0, 120000.0]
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


def build_horizon_mountains(cx, cz, track_rad, base_y, cfg, rng, new_inst):
    out = []
    N = 40
    n_mtns = 10
    d0, d1 = cfg['mtn_extra_dist']
    h_min, h_max = cfg['mtn_height']
    flat_cap = cfg.get('mtn_flat_top', 1.0)

    for k in range(n_mtns):
        ang = (2.0 * math.pi * k / n_mtns) + rng.uniform(-0.12, 0.12)
        dist = track_rad + rng.uniform(d0, d1)
        rad = rng.uniform(6500.0, 9500.0)
        height = rng.uniform(h_min, h_max)
        icx = cx + math.cos(ang) * dist
        icz = cz + math.sin(ang) * dist
        ext = rad * 1.35

        u = np.linspace(-1.0, 1.0, N)
        U, W = np.meshgrid(u, u)
        rr = np.sqrt(U * U + W * W)
        warp = fbm2(N, 5, 1500 + k * 7, 3) * 0.18
        shape = np.clip(1.0 - (rr + warp) / 0.82, 0.0, 1.0)
        ridge = 0.52 + 0.48 * np.tanh(fbm2(N, 7, 1600 + k * 11, 4))
        detail = fbm2(N, 3, 1700 + k * 13, 3)
        raw_h = height * (shape ** 1.45) * ridge
        if flat_cap < 0.99:
            cap_h = height * flat_cap
            raw_h = np.minimum(raw_h, cap_h + 0.12 * np.maximum(raw_h - cap_h, 0.0))
        hgt = raw_h + 220.0 * detail * shape - 260.0 * (1.0 - np.clip(shape * 4.5, 0.0, 1.0))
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
            new_inst.append(make_inst('torre', float(xs[pk]), float(ys[pk]) - 140.0, float(zs[pk]),
                                      rng.uniform(2600.0, 3800.0), rng.uniform(0, 6.28), 0.0))
    return out


def populate_track_props(meshes, cx, cz, track_rad, base_y, cfg, rng, new_inst):
    # Coleta todos os pontos horizontais da pista para manter folga rigorosa (nunca bloquear traçado)
    all_p = np.concatenate([m[0]['p'] for m in meshes if len(m[0])], axis=0)
    all_n = np.concatenate([m[0]['n'] for m in meshes if len(m[0])], axis=0)

    # Subamostra todos os vértices da pista (em especial áreas dirigíveis/planas)
    step = max(1, len(all_p) // 18000)
    track_pts = all_p[::step]

    def clear_of_track(x, z, min_d=1450.0):
        d2 = (track_pts[:, 0] - x) ** 2 + (track_pts[:, 2] - z) ** 2
        return float(d2.min()) >= min_d * min_d

    # Árvores tropicais nas encostas altas / bordas externas fora da pista
    if cfg.get('n_trees', 0) > 0 and cfg.get('props'):
        # Escolhe pontos elevados/periféricos cuja normal aponte para cima e longe do traçado
        y_hi = float(np.percentile(all_p[:, 1], 65))
        cand = all_p[(all_n[:, 1] > 0.65) & (all_p[:, 1] > y_hi)]
        order = rng.permutation(len(cand))
        placed = []
        for idx in order:
            if len(placed) >= cfg['n_trees']:
                break
            x, y, z = float(cand[idx, 0]), float(cand[idx, 1]), float(cand[idx, 2])
            if any(math.hypot(x - ox, z - oz) < 1500.0 for ox, oz in placed):
                continue
            # Checa se há superfície mais baixa muito próxima (pista embaixo) ou se estamos longe da pista
            d2 = (track_pts[:, 0] - x) ** 2 + (track_pts[:, 2] - z) ** 2
            near = d2 < (1300.0 ** 2)
            if near.any() and (track_pts[near, 1] > y - 350.0).any():
                # Só aceita se estiver realmente no alto/borda externa acima da pista
                if float(np.percentile(track_pts[near, 1], 20)) > y - 500.0:
                    continue
            placed.append((x, z))
            r = rng.random()
            acc = 0.0
            for pname, prob, (s0, s1) in cfg['props']:
                acc += prob
                if r <= acc:
                    new_inst.append(make_inst(pname, x, y - 40.0, z, rng.uniform(s0, s1), rng.uniform(0, 6.28), rng.uniform(-0.12, 0.12)))
                    break

    # Rochas ao redor do perímetro externo (sempre fora da pista)
    n_rocks = cfg.get('n_rocks', 0)
    for k in range(n_rocks):
        ang = 2.0 * math.pi * k / max(n_rocks, 1) + rng.uniform(-0.12, 0.12)
        dist = rng.uniform(track_rad * 1.05, track_rad * 1.38)
        rx, rz = cx + math.cos(ang) * dist, cz + math.sin(ang) * dist
        if clear_of_track(rx, rz, 1800.0):
            sz = rng.uniform(1600.0, 3000.0)
            new_inst.append(make_inst('rocha', rx, base_y - 0.18 * sz, rz, sz, rng.uniform(0, 6.28), rng.uniform(-0.2, 0.2)))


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


def process_track(lvl):
    cfg = TRACK_CONFIG[lvl]
    lvl_dir = CENAS / f'lvl{lvl:02d}'
    cena_path = lvl_dir / 'cena.bin'
    orig_path = lvl_dir / 'cena.bin.orig'
    if not orig_path.exists():
        shutil.copy2(cena_path, orig_path)

    raw, ms, inst, oi, (nm, ni, nh) = le(str(orig_path))
    hidden_tail = raw[oi + ni * 80:]
    rng = np.random.default_rng(2000 + lvl * 53)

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
        track_rad = float(0.5 * math.hypot(all_p[:, 0].max() - all_p[:, 0].min(),
                                           all_p[:, 2].max() - all_p[:, 2].min()))
        base_y = ymin + cfg['base_y_offset']

        out_meshes.append(build_base_plane(cx, cz, base_y, cfg['base_cols'], cfg['base_pm']))
        out_meshes.extend(build_horizon_mountains(cx, cz, track_rad, base_y, cfg, rng, new_inst))
        populate_track_props(out_meshes[:len(ms)], cx, cz, track_rad, base_y, cfg, rng, new_inst)

    write_rsc1(cena_path, out_meshes, new_inst, hidden_tail, nh)
    print(f"lvl{lvl:02d} ({cfg['nome']:15s}): {len(out_meshes):2d} malhas ({sculpted:6d} verts esculpidos), "
          f"{len(new_inst):3d} props")


def main():
    lvls = [int(a) for a in sys.argv[1:]] if len(sys.argv) > 1 else sorted(TRACK_CONFIG.keys())
    for lvl in lvls:
        process_track(lvl)


if __name__ == '__main__':
    main()
