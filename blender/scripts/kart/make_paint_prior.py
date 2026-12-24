#!/usr/bin/env python3
"""Gera kart01_prior.npz: grade de voxels (2 cm, espaço do kart) com a fração de texels do CORPO do kart01 que são
pintura (classe 1) e vidro/lente (classe 10). Os karts novos têm o mesmo desenho: a grade diz ONDE ficam as carenagens
pintadas e as lentes, independentemente da cor da pintura de cada um. Só LÊ assets_hd/kart01/working/.
Uso: python3 make_paint_prior.py   (já foi rodado; o .npz fica versionado junto dos scripts)
"""
import os, numpy as np
from scipy.ndimage import gaussian_filter
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
W = os.path.join(ROOT, 'assets_hd/kart01/working')
flip = lambda a: np.ascontiguousarray(a[::-1])
POS = flip(np.load(os.path.join(W, 'bake_pos.npy'))); PART = flip(np.load(os.path.join(W, 'bake_part.npy'))); CLS = np.load(os.path.join(W, 'material_class.npy'))
LO = np.array([-0.74, -1.14, -0.02]); VOX = 0.02; DIM = (74, 108, 50)
m = PART == 1
ijk = np.floor((POS[m] - LO) / VOX).astype(int); ok = ((ijk >= 0) & (ijk < np.array(DIM))).all(1); ijk = ijk[ok]; c = CLS[m][ok]
lin = np.ravel_multi_index(ijk.T, DIM)
def grid(sel): return np.bincount(lin[sel], minlength=np.prod(DIM)).reshape(DIM).astype(np.float32)
n_all = grid(np.ones(len(lin), bool)); out = {}
for name, k, sig in (('paint', 1, 1.3), ('glass', 10, 1.0)):
    out[name] = (gaussian_filter(grid(c == k), sig) / (gaussian_filter(n_all, sig) + 1.0)).astype(np.float16)
    print(name, 'voxels > 0.5:', int((out[name] > 0.5).sum()))
np.savez_compressed(os.path.join(os.path.dirname(__file__), 'kart01_prior.npz'), lo=LO, vox=VOX, **out)
