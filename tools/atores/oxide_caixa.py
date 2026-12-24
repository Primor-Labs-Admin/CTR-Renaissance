#!/usr/bin/env python3
# Abertura (caixa): o Oxide HD do usuário sentado na nave original que sai da caixa. A nave continua a do jogo
# (não há nave HD); só os triângulos do Oxide simples são escondidos, e a nave recorta o Oxide HD pela profundidade.
# Uso: oxide_caixa.py <conf.npz de oxide.py> <pasta REN_CAGEDUMP> <introoxidehead.txt> <assets_hd/atores>
import os, struct, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gaiola import *
conf, cage, intro, out = sys.argv[1:5]; Z = np.load(conf); rng = np.random.default_rng(2)
t, c, F, K = carregar(f'{cage}/ndi_box_oxide.txt'); r = F[30]; FS = F[::4]
def grupo(livre, tol, N=80):
    best = np.zeros(0, int); L = np.nonzero(livre)[0]
    for i in rng.choice(L, min(N, len(L)), replace=False):
        d = np.linalg.norm(r - r[i], axis=1); d[~livre] = 1e9; s = np.argsort(d)[:10]
        for _ in range(6):
            e = np.zeros(len(r))
            for f in FS: R, q = rigido(r[s], f[s]); e += ((r @ R.T + q - f) ** 2).sum(1)
            m = (np.sqrt(e / len(FS)) < tol) & livre
            if m.sum() < 6: break
            s = np.nonzero(m)[0]
        if len(s) > len(best): best = s
    return best
nave = grupo(np.ones(len(r), bool), 2.5); livre = np.ones(len(r), bool); livre[nave] = False; cabeca = grupo(livre & (r[:, 1] > 125), 3.5)
print('nave', len(nave), 'cabeça', len(cabeca), r[cabeca].min(0).round(), r[cabeca].max(0).round())
e = np.zeros(len(r))
for f in F[::3]: R, q = rigido(r[nave], f[nave]); e = np.maximum(e, np.linalg.norm(r @ R.T + q - f, axis=1))
m = r[t].mean(1); x, y, z = abs(m[:, 0]), m[:, 1], m[:, 2]; ee = e[t].mean(1); cr, cg, cb = c.T
cano = (x > 48) & (z < -112)
ox = (((ee > 7) & (y > 112)) | ((y > 122) & (z < -24) & (z > -165) & (x < 85)) | ((cb > cg * 1.4) & (cr > cg * 1.2) & (x < 48) & (y > 95)) |
      ((x > 55) & (y > 100) & (z > -60) & (z < 12) & (((cg > 140) & (cb < 135) & (cr > 140)) | (cb > cr * 1.4)))) & ~cano
print('triângulos do Oxide simples', ox.sum(), 'de', len(t))
# semelhança: cena da nave (frente -X, meio Z=17) -> cena da caixa (frente +Z)
h0 = carregar(intro)[2][0]; a, b = h0.min(0), h0.max(0); A, B = r[cabeca].min(0), r[cabeca].max(0); s = .34
def leva(p): return np.stack([(p[:, 2] - 17) * s + (A[0] + B[0]) / 2, (p[:, 1] - (a[1] + b[1]) / 2) * s + (A[1] + B[1]) / 2 - 2, -(p[:, 0] - (a[0] + b[0]) / 2) * s + (A[2] + B[2]) / 2], 1)
G3 = np.array([[0, 0, 1.], [0, 1, 0], [-1, 0, 0]])
V, N, UV, T, W = [], [], [], [], []; base = 0
for k in ('introoxidehead', 'introoxidebody'):
    v, n, uv, tt, w = (Z[f'{k}_{q}'] for q in 'vnutw'); p = leva(v); n = n @ G3.T
    if k.endswith('head'): j = np.ones(len(v))
    else:
        j = np.clip((v[:, 1] - 225) / 110, 0, 1); j = j * j * (3 - 2 * j)
        lado = np.sign(v[:, 2] - 17); br = w[:, 2:].sum(1); lat = np.clip((abs(v[:, 2] - 17) - 45) / 90, 0, 1)      # braços: mãos na borda da nave
        pr = np.clip((-v[:, 0] - 92) / 216, 0, 1) * br; alvo = np.stack([lado * 30 * pr, 24 * np.sin(np.minimum(pr, 1) * np.pi / 2), 4 * pr], 1); p = p + alvo; j = j * (1 - br * np.clip(pr * 3, 0, 1))
    V.append(p); N.append(n); UV.append(uv); T.append(tt + base); W.append(np.stack([1 - j, j], 1)); base += len(v)
# recorte: os triângulos da nave, só na profundidade, primeiro da lista
tn = t[~ox]; mv = r[tn].reshape(-1, 3); fora = np.zeros_like(mv); fora[:, 1] = 1
V.append(mv); N.append(fora); UV.append(np.zeros((len(mv), 2))); T.insert(0, np.arange(len(mv)).reshape(-1, 3) + base); W.append(np.tile([1., 0], (len(mv), 1)))
V, N, UV, T, W = (np.concatenate(q) for q in (V, N, UV, T, W)); print('Oxide HD', V[:base].min(0).round(), V[:base].max(0).round())
gr = [[(int(i), 1.0) for i in nave], [(int(i), 1.0) for i in cabeca]]
p = f'{out}/ndi_box_oxide.rcg'; gravar(p, 'oxide.jpg', V, N, UV, T, W, gr, r, (0.55, 0.0))
d = bytearray(open(p, 'rb').read()); d[:4] = b'RCG2'; d += struct.pack('<2I', len(mv), len(t)) + ox.astype(np.uint8).tobytes(); open(p, 'wb').write(d)
