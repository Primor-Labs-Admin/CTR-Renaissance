#!/usr/bin/env python3
# Aku Aku, Uka Uka e a nave grande do Oxide com os modelos do usuário.
# Uso: mascaras_nave.py <malhas de glb_malha.py> <pasta REN_CAGEDUMP> <saída (assets_hd/atores)>
import os, sys, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gaiola import *
src, cage, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)

def textura(nome, arq, lado=2048):
    im = cv2.imread(f'{src}/{nome}.png'); im = cv2.resize(im, (lado, lado), interpolation=cv2.INTER_AREA)
    cv2.imwrite(f'{out}/{arq}', im, [cv2.IMWRITE_JPEG_QUALITY, 92])
def ator(nomes, tex, V, T, UV, W, gr, ref, mat):
    v, t, uv, org = soldar_uv(V, T, UV); w = W[org]
    for n in nomes: gravar(f'{out}/{n}.rcg', tex, v, normais(v, t), uv * [1, -1] + [0, 1], t, w, gr, ref, mat); print(n, len(v), len(t), [len(g) for g in gr])
G = lambda m: [(int(i), 1.0) for i in np.nonzero(m)[0]]

def mascara(hd, classico, esc, dy, dz, boca, labio, penas, grupos=None):
    """boca: altura (no modelo) entre os dentes; labio: profundidade a partir da qual a frente é lábio; penas: altura da base das penas"""
    Z = np.load(f'{src}/{hd}.npz'); H, T, UV = Z['v'].astype(float), Z['t'], Z['uv'].astype(float)
    _, _, F, _ = carregar(f'{cage}/{classico}.txt'); f = F[0]
    x, y, z = H.T; W = np.zeros((len(H), 3)); base = y.min()
    q = (y < boca) & (z > labio) | (y < base + .11)                 # queixo: lábio de baixo e barba
    W[:, 1] = q; W[y > penas, 2] = 1; W[:, 0] = 1 - W[:, 1:].sum(1); W = suavizar(W, T, len(H), 6)
    V = H * esc + [0, dy, dz]
    mv = np.max([np.linalg.norm(k - f, axis=1) for k in F], 0)
    fixo = (f[:, 1] > -3) & (f[:, 1] < 9) & (mv < 1.1); qx = (f[:, 1] < -9) & (mv > 2.0) if classico == 'akubig' else (f[:, 1] < -4) & (mv > 1.4)
    pn = f[:, 1] > 11
    if grupos: fixo, qx, pn = grupos(f, mv)
    print(classico, fixo.sum(), qx.sum(), pn.sum())
    textura(hd, hd.lower() + '.jpg'); return V, T, UV, W, [G(fixo), G(qx), G(pn)], f
def conf(n, *a): np.savez(f'{src}/conf_{n}.npz', V=a[0], T=a[1], W=a[3], f=a[5]); return a
a = conf('akubig', *mascara('AkuAku', 'akubig', 48.0, 4.6, 0, -.255, .06, .12)); ator(['akubig'], 'akuaku.jpg', *a, (.62, 0.0))
a = conf('ukabig', *mascara('UkaUka', 'ukabig', 44.0, 2.2, 0, -.165, .05, .40)); ator(['ukabig'], 'ukauka.jpg', *a, (.62, 0.0))

# máscaras da corrida (o item): mesmos modelos, no tamanho das originais; a boca abre com o queixo original
a = conf('akumouth', *mascara('AkuAku', 'akumouth', 88.0, 12.5, -1, -.255, .06, .12, lambda f, m: ((f[:, 1] > -19.5) & (f[:, 1] < 8) & (m < 2), f[:, 1] < -18.5, f[:, 1] > 20))); ator(['akumouth'], 'akuaku.jpg', *a, (.62, 0.0))
a = conf('ukamouth', *mascara('UkaUka', 'ukamouth', 74.0, -1.2, -1, -.165, .05, .40, lambda f, m: (f[:, 1] > 10, f[:, 1] < -14, f[:, 1] > 23))); ator(['ukamouth'], 'ukauka.jpg', *a, (.62, 0.0))

# nave: mesma vista de cima; de lado, a linha central acompanha a original (o modelo veio com o pescoço caído)
Z = np.load(f'{src}/Oxide_Nave_Grande.npz'); H, T, UV = Z['v'].astype(float), Z['t'], Z['uv'].astype(float)
ft_, _, F, _ = carregar(f'{cage}/oxidebigship.txt'); f = F[0]
sx = 393 / np.ptp(H[:, 0]); sz = 361 / np.ptp(H[:, 2]); V = np.stack([(H[:, 0] - (H[:, 0].max() + H[:, 0].min()) / 2) * sx, H[:, 1] * 330, (H[:, 2] - H[:, 2].min()) * sz - 146], 1)
def meio(P, passo=12.):                                          # altura média do casco por quadradinho visto de cima
    k = np.round(np.c_[abs(P[:, 0]), P[:, 2]] / passo).astype(int); u, i = np.unique(k, axis=0, return_inverse=True); i = i.ravel()
    lo = np.full(len(u), 1e9); hi = -lo; np.minimum.at(lo, i, P[:, 1]); np.maximum.at(hi, i, P[:, 1]); return {tuple(q): (l + h) / 2 for q, l, h in zip(u, lo, hi)}
def superficie(P, t):
    r = np.random.default_rng(1); w = r.random((60, len(t), 2)); m = w.sum(2) > 1; w[m] = 1 - w[m]; q = P[t]
    return (q[None, :, 0] + w[..., :1] * (q[:, 1] - q[:, 0]) + w[..., 1:] * (q[:, 2] - q[:, 0])).reshape(-1, 3)
base = lambda x, z: np.stack([np.ones_like(x), x, x * x, z, z * z, x * z, x ** 3, z ** 3, x * x * z, x * z * z], 1)
ma, mb = meio(superficie(f, ft_)), meio(V); com = [k for k in ma if k in mb]; K = np.array(com) * 12. / 200; d = np.array([ma[k] - mb[k] for k in com]); pw = np.ones(len(d)); B = base(K[:, 0], K[:, 1])
for _ in range(20): c = np.linalg.lstsq(B * pw[:, None], d * pw, rcond=None)[0]; pw = np.sqrt(1 / np.maximum(abs(B @ c - d), 1.5))
V[:, 1] += base(np.clip(abs(V[:, 0]) / 200, K[:, 0].min(), K[:, 0].max()), np.clip(V[:, 2] / 200, K[:, 1].min(), K[:, 1].max())) @ c
print('desvio da nave', np.median(abs(B @ c - d)).round(1), len(com))
print('nave', V.min(0).round(), V.max(0).round(), 'original', f.min(0), f.max(0))
textura('Oxide_Nave_Grande', 'nave_oxide.jpg'); a = conf('oxidebigship', V, T, UV, np.ones((len(V), 1)), [G(np.ones(len(f), bool))], f)
ator(['oxidebigship', 'endbigship'], 'nave_oxide.jpg', *a, (.45, .35))
