#!/usr/bin/env python3
# Abertura (caixa): pilotos e karts HD no lugar dos karts simples que saem da caixa.
# O kart HD inteiro (o mesmo da corrida) segue o chassi clássico; a cabeça segue a direção da cabeça clássica.
# Uso: pilotos_caixa.py <pasta REN_CAGEDUMP> <assets_hd/atores>
import os, struct, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gaiola import *
cage, out = sys.argv[1:3]
rng = np.random.default_rng(1)
def grupo(r, F, livre, tol, sementes):
    """maior conjunto de vértices que se move como um corpo rígido"""
    melhor = np.zeros(0, int)
    for i in sementes:
        d = np.linalg.norm(r - r[i], axis=1); d[~livre] = 1e9; s = np.argsort(d)[:10]
        for _ in range(5):
            e = np.zeros(len(r))
            for f in F: R, q = rigido(r[s], f[s]); e += ((r @ R.T + q - f) ** 2).sum(1)
            m = (np.sqrt(e / len(F)) < tol) & livre
            if m.sum() < 6: break
            s = np.nonzero(m)[0]
        if len(s) > len(melhor): melhor = s
    return melhor
#        quadro em que a cabeça olha para a frente do kart; no último quadro o chassi está nivelado
for nome, conj, frente in (('crash', 0, 40), ('cortex', 1, 48), ('tiny', 2, 54), ('coco', 3, 22)):
    t, c, F, K = carregar(f'{cage}/ndi_box_{nome}.txt'); ref = F[-1]; FS = F[::3]; tudo = np.ones(len(ref), bool)
    ch = grupo(ref, FS, tudo, 1.8, rng.integers(len(ref), size=60)); livre = tudo.copy(); livre[ch] = False
    h = F[frente]; alto = np.nonzero(livre & (h[:, 1] > np.quantile(h[:, 1], .80)))[0]
    cab = grupo(h, FS, livre & (h[:, 1] > 52), 3.0, rng.choice(alto, min(len(alto), 24)))
    tras = ref[ch][ref[ch][:, 1] > 45][:, 2].mean()
    print(nome, 'chassi', len(ch), 'cabeça', len(cab), 'escapes em z', tras.round())
    giro = np.diag([-1., 1, -1]) if tras > 0 else np.eye(3)      # no kart da corrida a frente é +Z
    with open(f'{out}/ndi_box_{nome}.rck', 'wb') as f:
        f.write(b'RCK1' + struct.pack('<4I', conj, len(ref), len(ch), len(cab)))
        for g, p in ((ch, ref), (cab, h)):
            for i in g: f.write(struct.pack('<If3f', i, 1.0, *(giro @ p[i])))
    for k in range(0, len(F), 8):
        Rc, _ = rigido(ref[ch] @ giro.T, F[k][ch]); Rh, _ = rigido(h[cab] @ giro.T, F[k][cab]); d = Rc.T @ Rh @ np.array([0, 0, 1.])
        print('   quadro', k, 'cabeça vira', np.degrees(np.arctan2(d[0], d[2])).round(), 'sobe', np.degrees(np.arcsin(d[1])).round())
