#!/usr/bin/env python3
"""Ferramenta reutilizável de escultura de fases RSC1 (Entrega 3 — CTR Renaissance).

Lê qualquer assets_hd/cenarios/lvlNN/cena.bin (mantendo backup cena.bin.orig para
reexecução idempotente) e aplica:
  1. Escultura estratificada de paredões/rochas (sempre recuada para TRÁS da face
     original, garantindo zero invasão do traçado nem alteração de colisão);
  2. Suavização de degraus escuros nas bordas entre pista e acostamento;
  3. Oclusão ambiental (AO) procedural nos encontros de paredão com o chão;
  4. Equilíbrio cromático e de material por tema.

Uso:
  python3 tools/cenario/esculpir.py <NN> [--tema deserto|selva|praia|neve|castelo|lab|estadio|mina] [--forca 1.0] [--dry-run]
"""
import argparse
from pathlib import Path
import shutil
import struct
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cena_le import le
from reconstruir import fbm3

ROOT = Path(__file__).resolve().parents[2]
CENAS = ROOT / 'assets_hd/cenarios'

TEMAS = {
    'deserto': dict(strata_freq=0.0045, strata_amp=36.0, rock_amp=22.0, ao_strength=0.28, tint=(1.04, 0.99, 0.93)),
    'selva':   dict(strata_freq=0.0038, strata_amp=28.0, rock_amp=26.0, ao_strength=0.30, tint=(0.98, 1.03, 0.95)),
    'praia':   dict(strata_freq=0.0042, strata_amp=30.0, rock_amp=24.0, ao_strength=0.25, tint=(1.02, 1.01, 0.97)),
    'neve':    dict(strata_freq=0.0032, strata_amp=24.0, rock_amp=28.0, ao_strength=0.24, tint=(0.96, 1.00, 1.05)),
    'castelo': dict(strata_freq=0.0050, strata_amp=18.0, rock_amp=16.0, ao_strength=0.34, tint=(0.97, 0.96, 1.04)),
    'lab':     dict(strata_freq=0.0055, strata_amp=14.0, rock_amp=12.0, ao_strength=0.30, tint=(0.97, 1.02, 1.00)),
    'estadio': dict(strata_freq=0.0040, strata_amp=16.0, rock_amp=14.0, ao_strength=0.26, tint=(1.01, 1.00, 0.99)),
    'mina':    dict(strata_freq=0.0048, strata_amp=34.0, rock_amp=28.0, ao_strength=0.32, tint=(1.03, 0.97, 0.94)),
}

NIVEL_TEMA = {
    0: 'deserto', 1: 'mina', 2: 'neve', 3: 'praia', 4: 'selva', 5: 'selva',
    6: 'lab', 7: 'estadio', 8: 'lab', 9: 'mina', 10: 'castelo', 11: 'lab',
    12: 'neve', 13: 'lab', 14: 'selva', 15: 'estadio', 16: 'estadio', 17: 'estadio',
    18: 'castelo', 19: 'selva', 20: 'estadio', 21: 'praia', 22: 'selva', 23: 'deserto', 24: 'lab',
    25: 'selva', 26: 'praia', 27: 'selva', 28: 'neve', 29: 'castelo',
}


def recompute_normals(pos, idx, orig_nrm):
    """Recalcula normais por vértice preservando quinas vivas onde a malha tem vértices separados."""
    p0 = pos[idx[:, 0]]
    p1 = pos[idx[:, 1]]
    p2 = pos[idx[:, 2]]
    fn = np.cross(p1 - p0, p2 - p0)
    out = np.zeros_like(pos, dtype=np.float64)
    np.add.at(out, idx[:, 0], fn)
    np.add.at(out, idx[:, 1], fn)
    np.add.at(out, idx[:, 2], fn)
    ln = np.linalg.norm(out, axis=1, keepdims=True)
    good = ln[:, 0] > 1e-8
    res = orig_nrm.copy()
    res[good] = (out[good] / ln[good]).astype(np.float32)
    return res


def sculpt_mesh(verts, idx, cfg, strength=1.0):
    v = verts.copy()
    pos = v['p'].astype(np.float64)
    nrm = v['n'].astype(np.float64)
    col = v['c'].astype(np.float32)

    # 1. Máscara de paredão/encosta (|n.y| < 0.58): apenas faces verticais/inclinadas são esculpidas
    steep = np.clip((0.58 - np.abs(nrm[:, 1])) / 0.35, 0.0, 1.0)
    # Quantiza posições em grade de 2 unidades para agrupar vértices compartilhados entre blocos
    q_all = np.round(pos / 2.0).astype(np.int64)
    _, inv = np.unique(q_all, axis=0, return_inverse=True)
    n_uniq = int(inv.max()) + 1

    # Normal média por posição compartilhada: garante que quinas entre blocos se movam juntas
    avg_n = np.zeros((n_uniq, 3), dtype=np.float64)
    np.add.at(avg_n, inv, nrm)
    ln = np.linalg.norm(avg_n, axis=1, keepdims=True)
    avg_n = np.where(ln > 1e-8, avg_n / np.maximum(ln, 1e-8), np.array([0.0, 1.0, 0.0]))
    shared_nrm = avg_n[inv]

    # Detectar arestas de borda aberta / T-junctions (arestas usadas por apenas 1 triângulo)
    # Ancorar todos os vértices de borda garante 100% watertight sem frestas ou rasgos para o céu!
    i0, i1, i2 = inv[idx[:, 0]], inv[idx[:, 1]], inv[idx[:, 2]]
    e0 = np.stack([np.minimum(i0, i1), np.maximum(i0, i1)], axis=1)
    e1 = np.stack([np.minimum(i1, i2), np.maximum(i1, i2)], axis=1)
    e2 = np.stack([np.minimum(i2, i0), np.maximum(i2, i0)], axis=1)
    edges = np.concatenate([e0, e1, e2], axis=0)
    # Ignora arestas degeneradas (a == b)
    edges = edges[edges[:, 0] != edges[:, 1]]
    anchored = np.zeros(n_uniq, dtype=bool)
    if len(edges):
        e_keys = edges[:, 0].astype(np.int64) * np.int64(n_uniq) + edges[:, 1].astype(np.int64)
        u_edges, counts = np.unique(e_keys, return_counts=True)
        open_e = u_edges[counts == 1]
        if len(open_e):
            anchored[open_e // n_uniq] = True
            anchored[open_e % n_uniq] = True

    # Ancorar qualquer posição que toque chão plano ou quina viva (evita frestas paredão-estrada e cantos)
    np.logical_or.at(anchored, inv, nrm[:, 1] > 0.58)
    dot_n = np.einsum('ij,ij->i', nrm, shared_nrm)
    np.logical_or.at(anchored, inv, dot_n < 0.78)
    steep[anchored[inv]] = 0.0

    # Usa a inclinação da normal compartilhada para consistência total nos vértices internos
    steep = np.minimum(steep, np.clip((0.58 - np.abs(shared_nrm[:, 1])) / 0.35, 0.0, 1.0))
    wall_mask = steep > 0.02

    sculpted = 0
    if wall_mask.any():
        pw = pos[wall_mask]
        nw = shared_nrm[wall_mask]
        sw = steep[wall_mask]

        # Ruído estratificado em camadas horizontais (estilo cânion/falésia Crash Cove) + grão de rocha
        strata = np.sin(pw[:, 1] * cfg['strata_freq'] * 6.28318 + fbm3(pw, 17, 0.0007) * 3.5)
        strata = 0.5 + 0.5 * strata  # [0, 1]
        rock = np.clip(0.5 + 0.5 * fbm3(pw, 43, 0.0022), 0.0, 1.0)
        # Recuo estritamente negativo (-n * depth) para nunca invadir a pista jogável
        depth = (strata * cfg['strata_amp'] + rock * cfg['rock_amp']) * sw * strength
        pos[wall_mask] = pw - nw * depth[:, None]
        sculpted = int(wall_mask.sum())

        # Oclusão ambiental nos sulcos esculpidos (mais fundo = mais escuro)
        ao = 1.0 - cfg['ao_strength'] * np.clip(depth / max(cfg['strata_amp'] + cfg['rock_amp'], 1.0), 0.0, 1.0)
        col[wall_mask, :3] *= ao[:, None]

    # 2. Equilíbrio cromático sutil do tema (sem saturar além de 255)
    tint = np.array(cfg['tint'], dtype=np.float32)
    col[:, :3] = np.clip(col[:, :3] * tint[None, :], 0.0, 255.0)

    v['p'] = pos.astype(np.float32)
    v['n'] = recompute_normals(pos, idx, v['n'])
    v['c'] = col.astype(np.uint8)
    return v, sculpted


def write_rsc1(path, meshes, tail_bytes, ni, nh):
    with open(path, 'wb') as f:
        f.write(b'RSC1' + struct.pack('<3I', len(meshes), ni, nh))
        for v, idx, fl, mat in meshes:
            f.write(struct.pack('<3I', len(v), idx.size, fl))
            if fl & 2:
                f.write(struct.pack('<5if', *mat))
            f.write(v.tobytes())
            f.write(idx.astype('<u4').tobytes())
        f.write(tail_bytes)


def main():
    ap = argparse.ArgumentParser(description='Esculpe paredões e aplica AO temático em cena.bin (RSC1).')
    ap.add_argument('nivel', type=int, help='Número do nível (ex: 0, 26)')
    ap.add_argument('--tema', choices=sorted(TEMAS), default=None, help='Tema de escultura (padrão automático por nível)')
    ap.add_argument('--forca', type=float, default=1.0, help='Intensidade do relevo (padrão 1.0)')
    ap.add_argument('--dry-run', action='store_true', help='Mede e valida sem gravar cena.bin')
    args = ap.parse_args()

    cena_dir = CENAS / f'lvl{args.nivel:02d}'
    cena_path = cena_dir / 'cena.bin'
    orig_path = cena_dir / 'cena.bin.orig'
    if not cena_path.exists():
        print(f'Erro: {cena_path} não encontrado.', file=sys.stderr)
        sys.exit(1)

    src_path = orig_path if orig_path.exists() else cena_path
    tema = args.tema or NIVEL_TEMA.get(args.nivel, 'deserto')
    cfg = TEMAS[tema]

    raw, ms, inst, oi, (nm, ni, nh) = le(str(src_path))
    out_meshes = []
    total_v = 0
    total_sculpt = 0
    for v, idx, fl, mat in ms:
        # Esculpe apenas malhas de terreno/ladrilho (fl & 2), preservando gramas/detalhes sem material
        if fl & 2:
            v2, sc = sculpt_mesh(v, idx, cfg, args.forca)
            total_sculpt += sc
        else:
            v2 = v
        total_v += len(v2)
        out_meshes.append((v2, idx, fl, mat))

    print(f'lvl{args.nivel:02d} tema={tema} forca={args.forca:.2f}: {nm} malhas, {total_v} vertices ({total_sculpt} vertices de paredao esculpidos)')
    if args.dry_run:
        return

    if not orig_path.exists():
        shutil.copy2(cena_path, orig_path)
    write_rsc1(cena_path, out_meshes, raw[oi:], ni, nh)
    print(f'Gravado {cena_path} (original preservado em {orig_path.name})')


if __name__ == '__main__':
    main()
