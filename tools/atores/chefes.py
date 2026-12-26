#!/usr/bin/env python3
# Cenas dos chefes na garagem (corpo com kart + cabeça que fala): kart e piloto HD da corrida no lugar do corpo;
# a cabeça HD segue a cabeça clássica -> <modelo>.rck (RCK2, renaissance/ren_cage.c).
# Uso: chefes.py <modelos.pkl de poses_originais/disco.py> <assets_hd/atores>
import pickle, struct, sys, numpy as np
M = pickle.load(open(sys.argv[1], 'rb')); out = sys.argv[2]
def quadros(n): return np.concatenate([np.asarray(a[2], float) for a in M[n][0][2][0]['anim']])
def grava(n, conj, tam, F, g, ref):
    g = g[np.linspace(0, len(g) - 1, min(len(g), 200)).astype(int)]
    with open(f'{out}/{n}.rck', 'wb') as f:
        f.write(b'RCK2' + struct.pack('<4If', conj, F.shape[1], len(g), 3, tam))
        for q in (g, g[:3]):
            for i in q: f.write(struct.pack('<If3f', i, 1.0, *ref[i]))
for corpo, conj, cabecas in (('pinstipebody', 8, ('pinstripehead', 'pinstripeheadlo')), ('papubody', 9, ('papuhead', 'papuheadlose')), ('roobody', 10, ('roohead', 'rooheadlose')), ('joebody', 11, ('joehead', 'joeheadlose'))):
    F = quadros(corpo); r = F[0]; parado = np.ptp(F, axis=0).max(1) < 2.5
    roda = parado & (abs(r[:, 0]) > 95) & (r[:, 1] < 125)                      # pneus: o entre-eixos dá o tamanho
    fr, tr = r[roda & (r[:, 2] > 0)][:, 2], r[roda & (r[:, 2] < 0)][:, 2]; zf, zt = (fr.min() + fr.max()) / 2, (tr.min() + tr.max()) / 2
    print(corpo, 'pneus', len(fr), len(tr), 'eixos z', zf.round(), zt.round(), 'chão', r[roda][:, 1].min())
    grava(corpo, conj, zf - zt, F, np.nonzero(parado)[0], r - [0, r[roda][:, 1].min(), (zf + zt) / 2])
    for c in cabecas:
        F = quadros(c); r = F[0]; livre = np.ones(F.shape[1], bool)           # crânio: o maior grupo que se move como um corpo só
        for _ in range(12):
            e = np.zeros(len(r)); m = np.nonzero(livre)[0]
            for f in F[::5]:
                a, b = r[m].mean(0), f[m].mean(0); U, _, V = np.linalg.svd((r[m] - a).T @ (f[m] - b)); R = V.T @ np.diag([1, 1, np.sign(np.linalg.det(V.T @ U.T))]) @ U.T
                e = np.maximum(e, np.linalg.norm((r - a) @ R.T + b - f, axis=1))
            livre = e <= max(np.quantile(e, .35), 1.5)
        g = np.nonzero(livre)[0]; print('  ', c, len(F), 'quadros; crânio', len(g), 'de', len(r), 'folga', e[g].max().round(1)); grava(c, conj, 0.0, F, g, r)
