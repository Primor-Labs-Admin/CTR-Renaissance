#!/usr/bin/env python3
# Nave pequena do Oxide (final do jogo), Oxide na corrida e as cabeças dele nos finais, com os modelos do usuário.
# Uso: oxide_nave.py <malhas de glb_malha.py (Oxide_Kart)> <conf.npz de oxide.py> <pasta REN_CAGEDUMP> <assets_hd/atores> [prova=<pasta>]
import os, sys, struct, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy.spatial import cKDTree
from gaiola import *
src, conf, cage, out, *resto = sys.argv[1:]; prova = [a[6:] for a in resto if a.startswith('prova=')]
G = lambda m: [(int(i), 1.0) for i in np.nonzero(m)[0]]

# ---------------------------------------------------------------- casco
Z = np.load(f'{src}/Oxide_Kart.npz'); H, T, UV = Z['v'].astype(float), Z['t'], Z['uv'].astype(float)
im = cv2.imread(f'{src}/Oxide_Kart.png'); im = cv2.resize(im, (2048, 2048), interpolation=cv2.INTER_AREA); N = 2048
# altura de cada ponto da textura: o topo da traseira volta a ser verde como no original, o marrom fica só embaixo
alt = np.full((N, N), -9., np.float32); y0 = H[:, 1].min()
m = H[T][:, :, 1].mean(1); px = np.round(UV * [N, -N] + [0, N]).astype(np.int32)
for q, h in zip(px, m): cv2.fillConvexPoly(alt, q, float(h)); cv2.polylines(alt, [q], True, float(h), 2)
hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV); h_, s_, v_ = [hsv[..., i].astype(np.float32) for i in range(3)]
marrom = (h_ < 18) & (s_ > 90); verde = (h_ > 35) & (h_ < 60) & (s_ > 80)
ref = np.median(hsv[verde], axis=0); corte = y0 + .075
muda = cv2.GaussianBlur((marrom & (alt > corte)).astype(np.float32), (0, 0), 1.2)[..., None]
novo = hsv.astype(np.float32).copy(); novo[..., 0] = ref[0]; novo[..., 1] = ref[1]; novo[..., 2] = np.clip(v_ * ref[2] / max(np.median(v_[marrom]), 1), 0, 235)
im2 = im * (1 - muda) + cv2.cvtColor(novo.astype(np.uint8), cv2.COLOR_HSV2BGR) * muda
# canos: cromado azulado com faixa de reflexo
cinza = (s_ < 45) & (v_ > 95) & (alt > y0 + .20)
cromo = np.clip((v_ / 255) ** 1.5 * 1.35, 0, 1)[..., None] * np.array([255, 236, 215]); k = cv2.GaussianBlur(cinza.astype(np.float32), (0, 0), 1)[..., None]
im2 = im2 * (1 - k) + cromo * k
# verde do original, mais vivo
vivo = cv2.cvtColor(np.clip(im2, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32); vv = (vivo[..., 0] > 30) & (vivo[..., 0] < 65) & (vivo[..., 1] > 60)
vivo[..., 1] = np.where(vv, np.clip(vivo[..., 1] * 1.4, 0, 225), vivo[..., 1]); vivo[..., 0] = np.where(vv, np.clip(vivo[..., 0] + 4, 0, 179), vivo[..., 0])
im2 = cv2.cvtColor(vivo.astype(np.uint8), cv2.COLOR_HSV2BGR)
# canto livre da textura para o vidro
mk = np.zeros((1024, 1024), np.uint8)
for q in (px // 2): cv2.fillConvexPoly(mk, q, 255)
mk = cv2.dilate(mk, np.ones((3, 3), np.uint8)); mk[:2] = mk[-2:] = 255; mk[:, :2] = mk[:, -2:] = 255   # longe da borda
dt = cv2.distanceTransform(255 - mk, cv2.DIST_L2, 5); cy, cx = np.unravel_index(dt.argmax(), dt.shape); rr = int(dt.max() * .6); print('livre', cx, cy, rr)
g = np.linspace(1, 0, rr * 4)[:, None, None]; vidro = np.array([46, 22, 12]) + (np.array([235, 170, 110]) - [46, 22, 12]) * np.clip((g - .55) / .45, 0, 1) ** 2
im2[cy * 2 - rr * 2:cy * 2 + rr * 2, cx * 2 - rr * 2:cx * 2 + rr * 2] = vidro
cv2.imwrite(f'{out}/nave_oxide_p.jpg', im2, [cv2.IMWRITE_JPEG_QUALITY, 92]); cv2.imwrite(f'{src}/nave_p.png', im2)
def casco(zf): return np.stack([(H[:, 0] - (H[:, 0].max() + H[:, 0].min()) / 2) * 241, (H[:, 1] - y0) * 185, (H[:, 2] - H[:, 2].max()) * 258 + zf], 1)


def cupula(f, tri, cor):
    """Vidro escuro no lugar do original: meia elipse lisa com o mesmo tamanho."""
    a = 40; b = 14; c, r = np.array([0, 34, 2.]), np.array([68, 74, 84.]); v = []; uv = []
    for j in range(b + 1):
        e = np.pi / 2 * j / b
        for i in range(a): t = 2 * np.pi * i / a; v.append(c + r * [np.cos(e) * np.cos(t), np.sin(e), np.cos(e) * np.sin(t)]); uv.append([cx / 1024, 1 - (cy + rr * .9 * (1 - 2 * j / b)) / 1024])
    t = []
    for j in range(b):
        for i in range(a): p, q, s, u = j * a + i, j * a + (i + 1) % a, (j + 1) * a + i, (j + 1) * a + (i + 1) % a; t += [(p, s, q), (q, s, u)]
    return np.array(v), np.array(t), np.array(uv)


def salvar(nome, tex, partes, W, gr, ref, mat, F=None, quadros=()):
    V, N_, U, TT, b = [], [], [], [], 0
    for v, t, uv in partes:
        n = normais(v, t); V.append(v); N_.append(n); U.append(uv * [1, -1] + [0, 1]); TT.append(t + b); b += len(v)
    V, N_, U, TT = map(np.concatenate, (V, N_, U, TT)); gravar(f'{out}/{nome}.rcg', tex, V, N_, U, TT, W, gr, ref, mat); print(nome, len(V), len(TT), [len(q) for q in gr])
    for p in prova:
        for k in quadros: np.savez(f'{p}/{nome}_{k}.npz', v=animar(V, W, gr, ref, F[k]), t=TT, uv=(U * [1, -1] + [0, 1])[TT])


for nome, giro in (('oxidelilship', 1), ('endlilship', -1)):
    t_, c_, F, _ = carregar(f'{cage}/{nome}.txt'); f = F[0]; v, t, uv, _ = soldar_uv(casco(108.), T, UV); dv, dt_, du = cupula(f, t_, c_); R = np.array([giro, 1, giro])
    salvar(nome, 'nave_oxide_p.jpg', [(v * R, t, uv), (dv * R, dt_, du)], np.ones((len(v) + len(dv), 1)), [G(np.ones(len(f), bool))], f, (.38, .25), F, [0])

# ---------------------------------------------------------------- corrida: casco e Oxide, uma textura só (lado a lado)
t_, c_, F, K = carregar(f'{cage}/oxide.txt'); r = F[10]; C = np.load(conf); y, z = r[:, 1], r[:, 2]
ox_t = cv2.resize(cv2.imread(os.path.dirname(conf) + '/out/oxide.jpg'), (2048, 2048), interpolation=cv2.INTER_AREA); cv2.imwrite(f'{out}/oxide_corrida.jpg', np.hstack([im2, ox_t]), [cv2.IMWRITE_JPEG_QUALITY, 92])
if prova: cv2.imwrite(f'{src}/oxide_corrida.png', np.hstack([im2, ox_t]))
nave = (y < 58) | ((z < -48) & (y < 118) & (abs(r[:, 0]) > 36)); cab = (y > 100) & ~nave & ((z > -45) | (y > 125)); corpo = ~nave & ~cab
h0 = C['introoxidehead_v']; a, b = h0.min(0), h0.max(0); s = .36
def leva(p): return np.stack([(p[:, 2] - 17) * s, (p[:, 1] - 338) * s + 100, -(p[:, 0] + 106) * s - 24], 1)
G3 = np.array([[0, 0, 1.], [0, 1, 0], [-1, 0, 0]])
partes, Ws = [], []; v, t, uv, _ = soldar_uv(casco(124.), T, UV); partes.append((v, t, uv * [.5, 1])); Ws.append(np.tile([1., 0, 0], (len(v), 1)))
for q in ('introoxidehead', 'introoxidebody'):
    v, t, uv, w = (C[f'{q}_v'], C[f'{q}_t'], C[f'{q}_u'], C[f'{q}_w'])
    p = leva(v); uv = uv * [1, -1] + [0, 1]
    if q.endswith('head'): W = np.tile([0, 0, 1.], (len(v), 1))
    else:
        j = rampa = np.clip((p[:, 1] - 74) / 24, 0, 1); j = j * j * (3 - 2 * j); br = w[:, 2:].sum(1); mao = np.clip((p[:, 2] - 2) / 30, 0, 1) * br
        p[:, 1] += 6 * mao; j = j * (1 - br); W = np.stack([mao * .8, 1 - j - mao * .8, j], 1); W = np.maximum(W, 0); W /= W.sum(1, keepdims=True)
    partes.append((p, t, uv * [.5, 1] + [.5, 0])); Ws.append(W)
print('grupos', nave.sum(), corpo.sum(), cab.sum(), 'cabeça', r[cab].min(0).round(), r[cab].max(0).round(), 'nova', partes[1][0].min(0).round(), partes[1][0].max(0).round())
salvar('oxide', 'oxide_corrida.jpg', partes, np.concatenate(Ws), [G(nave), G(corpo), G(cab)], r, (.45, .1), F, [0, 10, 20])

# ---------------------------------------------------------------- finais: a cabeça já feita para a abertura, com os grupos desta malha
d = open(f'{out}/introoxidehead.rcg', 'rb').read(); nv, ni, ng, nr = struct.unpack('<4I', d[36:52]); fim = 60 + nv * 52 + ni * 4; print('cabeça', nv, ni, ng, nr, len(d))
gr, p = [], fim
for _ in range(ng):
    n, = struct.unpack('<I', d[p:p + 4]); p += 4; gr.append([struct.unpack('<If3f', d[p + 20 * i:p + 20 * i + 20])[0] for i in range(n)]); p += 20 * n
assert p == len(d), (p, len(d))
_, _, IF, _ = carregar(f'{cage}/introoxidehead.txt'); f0 = IF[0]
for nome in ('noxidehead02', 'noxidehead04'):
    _, _, NF, NK = carregar(f'{cage}/{nome}.txt')
    # mesma cabeça, outra ordem de vértices: acha o quadro e o encaixe em que as duas malhas coincidem, e passa os grupos pelos pontos mais próximos
    best = (1e9,)
    for k in range(0, len(NF), 3):
        q = NF[k]; R, t = np.eye(3), q.mean(0) - f0.mean(0)
        for _ in range(12):
            p_ = f0 @ R.T + t; dist, i = cKDTree(q).query(p_); m = dist <= np.quantile(dist, .8); R, t = rigido(f0[m], q[i[m]])
        dist, i = cKDTree(q).query(f0 @ R.T + t)
        if np.median(dist) < best[0]: best = (np.median(dist), k, R, t)
    _, k, R, t = best; q0 = (NF[k] - t) @ R; dist, viz = cKDTree(f0).query(q0); dono = -np.ones(len(f0), int)
    for i, q in enumerate(gr): dono[q] = i
    gs = [[j for j in range(len(q0)) if dono[viz[j]] == i and dist[j] < 9] for i in range(len(gr))]; gs = [q if len(q) >= 4 else gs[0] for q in gs]
    print(nome, 'quadro', k, 'distância', round(best[0], 2), [len(q) for q in gs])
    corpo_ = b''.join(struct.pack('<I', len(q)) + b''.join(struct.pack('<If3f', i, 1.0, *q0[i]) for i in q) for q in gs)
    open(f'{out}/{nome}.rcg', 'wb').write(d[:48] + struct.pack('<I', len(q0)) + d[52:fim] + corpo_)
