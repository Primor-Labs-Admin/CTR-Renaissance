#!/usr/bin/env python3
# Tela-título: Crash em alta definição abraçado ao troféu, os dois seguindo a animação original.
# Uso: titulo.py <crash_view.npz> <pasta REN_CAGEDUMP> <assets_hd> <pasta de conferência>
import os, sys, pickle
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gaiola import *
npz, cage, hd, conf = sys.argv[1:5]; out = hd + '/atores'
A = lambda *p: np.array(p, float)
Z = np.load(npz); M = lambda p: np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1)   # Blender -> +Y cima, +Z frente
H, T0, UV0, W0 = M(Z['v']), Z['t'], Z['uv'].astype(float), Z['w']; J = M(Z['bones']); nome = [str(n) for n in Z['names']]; pai = Z['par']; IX = {n: i for i, n in enumerate(nome)}
ct, cc, cF, _ = carregar(cage + '/introcrash.txt'); ref = cF[-1]
E = 87.0
for l in 'lr':                                          # a palma segue a mão (no modelo, metade dela seguia o antebraço)
    f, h = IX['forearm_' + l], IX['hand_' + l]; u = J[f][1] - J[f][0]; u /= np.linalg.norm(u); q = np.clip(((H - J[h][0]) @ u + .05) / .07, 0, 1); q = q * q * (3 - 2 * q)
    passa = W0[:, f] * q; W0[:, f] -= passa; W0[:, h] += passa
# ------------------------------------------------ pose de referência (último quadro da animação: abraçando o troféu)
X = {}                                                  # osso -> (matriz 3x3, ponto no modelo, ponto na cena)
def liga(n, a, b, s=E, R=None):
    p, q = J[IX[n]]; u = (q - p) / np.linalg.norm(q - p); a, b = A(*a), A(*b); k = np.linalg.norm(b - a) / np.linalg.norm(q - p)
    r = girar(q - p, b - a) if R is None else R
    X[n] = (r @ (s * (np.eye(3) - np.outer(u, u)) + k * np.outer(u, u)), p, a)
def aplica(n, p): m, o, d = X[n]; return m @ (p - o) + d
def base(f, up):                                        # eixos: frente f, cima up
    f = f / np.linalg.norm(f); up = up - f * (up @ f); up /= np.linalg.norm(up); return np.stack([np.cross(up, f), up, f], 1)
quadril, meio, peito, pesc = (-4, 41, 7), (-6, 54, 8), (-9, 68, 11), (-10, 85, 13)
gira = lambda f: base(A(*f), A(0, 1, 0))
def tronco(n, a, b, f):
    R = girar(A(0, 1, 0), A(*b) - A(*a)) @ gira(f); liga(n, a, b, 92, R)
    p, q = J[IX[n]]; X[n] = (R @ np.diag([92, np.linalg.norm(A(*b) - A(*a)) / np.linalg.norm(q - p), 92.]), p, A(*a))
tronco('pelvis', quadril, (-4, 47, 7), (.05, 0, 1)); tronco('spine', (-4, 48, 7), peito, (.1, 0, 1)); tronco('chest', peito, pesc, (.15, 0, 1))
X['root'] = X['pelvis']
# cabeça: rígida, pelos pontos das orelhas, sobrancelhas e nariz
y = H[:, 1]; nz = H[(abs(H[:, 0]) < .06) & (y > 1.0) & (y < 1.35)]; nariz = nz[nz[:, 2].argmax()]
P = np.stack([J[IX['ear_l']][1], J[IX['ear_r']][1], (J[IX['brow_l']][0] + J[IX['brow_r']][0]) / 2, nariz]); Q = np.array([[12, 119, 20], [-40, 106, 34], [-4, 99, 40], [6, 78, 50.]])
R, _ = rigido(P, Q, A(1, 1, 1, 1.5)); Eh = 90.0; o = J[IX['head']][0]; X['head'] = (R * Eh, P.mean(0), Q.mean(0) + A(0, 0, -2))
print('nariz', nariz, 'na cena', aplica('head', nariz), 'pescoço', aplica('head', o))
liga('neck', pesc, aplica('head', o), 92)
def dedos(l, R, p, a, curva):
    """dedos: seguem a mão e fecham em volta do eixo da palma"""
    s = 1 if l == 'l' else -1
    for d in ('index', 'middle', 'ring', 'thumb'):
        ant = 'hand_' + l
        for k in ('1', '2'):
            n = d + k + '_' + l; g = curva[0 if d != 'thumb' else 2] if k == '1' else curva[1 if d != 'thumb' else 3]
            m, _, _ = X[ant]; eixo = R[:, 1] * s if d != 'thumb' else R[:, 2] * s
            K = np.cross(np.eye(3), eixo) * -1; rot = np.eye(3) + np.sin(g) * K + (1 - np.cos(g)) * K @ K
            X[n] = (rot @ m, J[IX[n]][0], aplica(ant, J[IX[n]][0])); ant = n
def braco(l, ombro, cot, pulso, fr, pol, curva, sm):
    X['clavicle_' + l] = X['chest']; liga('clavicle_' + l, X['chest'][0] @ (J[IX['clavicle_' + l]][0] - X['chest'][1]) + X['chest'][2], ombro, 92)
    liga('upperarm_' + l, ombro, cot, 96); liga('forearm_' + l, cot, pulso, 98)
    h, tdir = J[IX['hand_' + l]], J[IX['thumb2_' + l]][1] - J[IX['thumb1_' + l]][0]
    R = base(A(*fr), A(*pol)) @ base(h[1] - h[0], tdir).T
    # a torção da mão é repartida pelo braço, senão o pulso afina
    ax = A(*pulso) - A(*cot); ax /= np.linalg.norm(ax); pp = lambda q: (lambda k: k / np.linalg.norm(k))(q - ax * (q @ ax))
    t1, t2 = pp(X['forearm_' + l][0] @ tdir), pp(R @ tdir); ang = np.arctan2(np.cross(t1, t2) @ ax, t1 @ t2); print('torção', l, np.degrees(ang).round())
    def torce(n, eixo, g):
        K = np.array([[0, -eixo[2], eixo[1]], [eixo[2], 0, -eixo[0]], [-eixo[1], eixo[0], 0]]); X[n] = ((np.eye(3) + np.sin(g) * K + (1 - np.cos(g)) * K @ K) @ X[n][0], X[n][1], X[n][2])
    torce('forearm_' + l, ax, ang * .72); up_ = A(*cot) - A(*ombro); torce('upperarm_' + l, up_ / np.linalg.norm(up_), ang * .36)
    X['hand_' + l] = (R * sm, h[0], A(*pulso)); X['grip_' + l] = X['hand_' + l]
    dedos(l, base(A(*fr), A(*pol)), h[0], A(*pulso), curva)
braco('l', (4, 82, 14), (21, 80, 13), (37, 76, 23), (.10, .05, 1), (.05, 1, 0), (.75, .8, .1, .2), 92)
braco('r', (-24, 81, 14), (-25, 58, 27), (-3, 50, 36), (1, -.05, .02), (0, 1, .15), (.45, .5, .1, .2), 92)
def perna(l, a, b, c, d, e): liga('thigh_' + l, a, b, 92); liga('shin_' + l, b, c, 92); liga('foot_' + l, c, d, 88); liga('toe_' + l, d, e, 88)
perna('l', (3, 40, 7), (8, 26, 9), (10, 11, 1), (10, 2, 3), (11, -5, 12)); perna('r', (-11, 40, 7), (-15, 26, 9), (-15, 10, 1), (-14, 1, 3), (-15, -6, 12))
for l, s in (('l', 1), ('r', -1)):                       # sobrancelhas menos bravas
    m, _, _ = X['head']; g = np.radians(-17 * s); rz = np.array([[np.cos(g), -np.sin(g), 0], [np.sin(g), np.cos(g), 0], [0, 0, 1]]); o_ = J[IX['brow_' + l]][0]
    X['brow_' + l] = (m @ rz, o_, aplica('head', o_ + A(0, .018, 0)))
for n in nome:
    if n not in X: X[n] = X[nome[pai[IX[n]]]]
V = sum(W0[:, i:i + 1] * ((H - X[n][1]) @ X[n][0].T + X[n][2]) for i, n in enumerate(nome))
# ------------------------------------------------ ossos do jogo e grupos de vértices clássicos
G = ['pelvis', 'chest', 'head', 'brow_l', 'brow_r', 'ear_l', 'ear_r', 'hair'] + [a + b for b in ('_l', '_r') for a in ('upperarm', 'forearm', 'hand', 'thigh', 'shin', 'foot')]
def dono(n):
    while n not in G:
        if n == 'spine': return 'chest'
        if n == 'root': return 'pelvis'
        n = nome[pai[IX[n]]]
    return n
W = np.zeros((len(H), len(G)))
for i, n in enumerate(nome): W[:, G.index(dono(n))] += W0[:, i]
sp = nome.index('spine'); W[:, G.index('chest')] -= .5 * W0[:, sp]; W[:, G.index('pelvis')] += .5 * W0[:, sp]
r, g, b = cc.T; p = ref; esp = -np.ones(len(p), int)
def marca(tris, n, cond):
    v = np.unique(ct[tris]); v = v[cond[v]]; esp[v] = G.index(n)
marca((r > 90) & (g < 30) & (b < 30), 'hair', (p[:, 1] > 104) & (abs(p[:, 0] + 7) < 11) & (p[:, 2] > 24))
marca((r < 80) & (g < 45) & (b < 20), 'brow_l', (p[:, 1] > 96) & (p[:, 0] > -3) & (p[:, 2] > 34) & (p[:, 1] < 106)); marca((r < 80) & (g < 45) & (b < 20), 'brow_r', (p[:, 1] > 96) & (p[:, 0] <= -3) & (p[:, 2] > 34) & (p[:, 1] < 107))
esp[(p[:, 1] > 100) & (p[:, 0] < -21)] = G.index('ear_r'); esp[(p[:, 1] > 103) & (p[:, 0] > 2) & (p[:, 2] < 34) & (esp < 0)] = G.index('ear_l')
seg = {n: (aplica(n, J[IX[n]][0]), aplica(n, J[IX[n]][1])) for n in G}; seg['chest'] = (A(*peito), A(*pesc)); seg['foot_l'] = (A(10, 10, 0), A(10, -5, -8)); seg['foot_r'] = (A(-15, 10, 0), A(-14, -6, -8))
seg['hand_l'] = (A(33, 80, 27), A(39, 78, 38)); seg['hand_r'] = (A(10, 50, 30), A(22, 48, 25)); seg['forearm_r'] = (A(-20, 57, 31), A(2, 50, 30)); seg['upperarm_r'] = (A(-25, 82, 16), A(-22, 60, 30))
prin = [i for i, n in enumerate(G) if n not in ('hair', 'brow_l', 'brow_r', 'ear_l', 'ear_r')]
D = np.stack([dist_seg(p, *seg[n]) for n in G], 1); D[:, G.index('head')] = np.linalg.norm((p - A(-6, 88, 32)) / A(20, 22, 18), axis=1) * 9; D[:, [i for i in range(len(G)) if i not in prin]] = 1e9
own = D.argmin(1); livre = esp < 0; own[~livre] = esp[~livre]; FS = cF[::4]
for it in range(12):                                     # reparte pelos movimentos: cada vértice fica com o osso que melhor o explica
    err = np.full((len(p), len(G)), 1e9)
    for i in prin:
        m = own == i
        if m.sum() < 4: continue
        e = np.zeros(len(p))
        for f in FS: Ri, ti = rigido(ref[m], f[m]); e += np.minimum(((ref @ Ri.T + ti - f) ** 2).sum(1), 60)
        err[:, i] = np.sqrt(e / len(FS)) + .12 * D[:, i]
    novo = err.argmin(1); novo[~livre] = esp[~livre]; muda = (novo != own).sum(); own = novo
    if not muda: break
gr = [[(int(q), 1.0) for q in np.nonzero(own == i)[0]] for i in range(len(G))]; print({n: len(q) for n, q in zip(G, gr)}, 'voltas', it)
v, t, uv, org = soldar_uv(V, T0, UV0); w = np.maximum(W[org], 0); w /= w.sum(1, keepdims=True); uv = uv * [1, -1] + [0, 1]
def sel4(w): k = np.argsort(-w, 1)[:, :4]; z = np.zeros_like(w); np.put_along_axis(z, k, np.take_along_axis(w, k, 1), 1); return z / z.sum(1, keepdims=True)
w = sel4(w); gravar(out + '/introcrash.rcg', '@crash', v, normais(v, t), uv, t, w, gr, ref); print('crash', len(v), len(t))

# ------------------------------------------------ troféu, no quadro 0 (em pé)
tt, tc, tF, tk = carregar(cage + '/introtrophy.txt'); t0 = tF[0]; C = A(.2, 0, 3.3)
def torno(prof, n=72):
    from scipy.interpolate import PchipInterpolator
    prof = np.array(prof, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]; q = np.linspace(0, s[-1], 260)
    R_, Y_ = PchipInterpolator(s, prof[:, 0])(q), PchipInterpolator(s, prof[:, 1])(q); a = np.arange(n) * 2 * np.pi / n
    P = np.stack([R_[:, None] * np.cos(a), np.repeat(Y_[:, None], n, 1), R_[:, None] * np.sin(a)], -1).reshape(-1, 3); F = []
    for j in range(len(q) - 1):
        i = np.arange(n); k = (i + 1) % n; F += [np.stack([j * n + i, (j + 1) * n + i, j * n + k], 1), np.stack([j * n + k, (j + 1) * n + i, (j + 1) * n + k], 1)]
    return P, np.concatenate(F)
def tubo(pts, raio, n=18):
    from scipy.interpolate import splprep, splev
    k, _ = splprep(np.array(pts, float).T, s=0); q = np.linspace(0, 1, 110); c = np.stack(splev(q, k), 1); d = np.stack(splev(q, k, der=1), 1); d /= np.linalg.norm(d, axis=1, keepdims=True)
    zz = np.tile(A(0, 0, 1), (len(c), 1)); xx = np.cross(d, zz); a = np.arange(n) * 2 * np.pi / n; rr = raio(q)
    P = (c[:, None] + rr[:, None, None] * (np.cos(a)[None, :, None] * xx[:, None] + 1.25 * np.sin(a)[None, :, None] * zz[:, None])).reshape(-1, 3); F = []
    for j in range(len(c) - 1):
        i = np.arange(n); k_ = (i + 1) % n; F += [np.stack([j * n + i, j * n + k_, (j + 1) * n + i], 1), np.stack([j * n + k_, (j + 1) * n + k_, (j + 1) * n + i], 1)]
    return P, np.concatenate(F)
pecas = [torno([(0, 111), (9.2, 111), (9.6, 111.6), (9.5, 112.4), (8.2, 113.0), (5.4, 114.6), (4.0, 116.6), (3.7, 117.8), (4.7, 118.6), (4.7, 119.4), (4.2, 120), (6.2, 121.8), (10.2, 125), (13.9, 129.4), (16.4, 135), (17.2, 140.8),
                (16.5, 145.4), (14.9, 148.6), (15.2, 149.2), (15.0, 149.9), (13.9, 150.4), (10.4, 152.6), (7.6, 155.0), (6.1, 158.2), (5.6, 161.8), (5.7, 164.8), (6.6, 167.4), (9.0, 169.8), (9.5, 170.6), (9.2, 171.3), (7.0, 172.1), (3.0, 173.0), (1.5, 174.6), (1.1, 176.4),
                (2.0, 177.2), (9.2, 177.4), (9.6, 178.0), (9.2, 178.6), (0, 178.7)])]
for s in (1, -1):
    pecas.append(tubo([(s * a, y_, 0) for a, y_ in ((5.0, 156.5), (9.2, 159.2), (13.0, 164.4), (14.6, 169.2), (18.2, 172.6), (22.4, 168.4), (24.0, 160.5), (23.4, 152), (20.6, 144.5), (15.6, 137.6))], lambda q: 1.15 + .55 * np.sin(np.pi * q)))
k = trimesh.load(hd + '/kart01/runtime/kart01_lod1.glb').to_geometry(); k = trimesh.Trimesh(k.vertices, k.faces, process=True); KV = np.array(k.vertices) * 9.6 + A(0, 178.6, 0); pecas.append((KV, np.array(k.faces)))
TV, TT, n0 = [], [], 0
for q, f in pecas: TV.append(q + C); TT.append(f + n0); n0 += len(q)
TV, TT = np.concatenate(TV), np.concatenate(TT)
corpo = [i for i in range(len(t0)) if t0[i, 1] < 176]
im = np.full((8, 8, 3), (96, 196, 255), np.uint8); cv2.imwrite(out + '/ouro.png', im)
gravar(out + '/introtrophy.rcg', 'ouro.png', TV, normais(TV, TT), np.full((len(TV), 2), .5), TT, np.ones((len(TV), 1)), [[(i, 1.0) for i in corpo]], t0, (.24, 1.0)); print('troféu', len(TV), len(TT))
pickle.dump(dict(v=v, t=t, uv=uv, w=w, gr=gr, ref=ref, tv=TV, tt=TT, tg=[[(i, 1.0) for i in corpo]], t0=t0), open(conf + '/titulo.pkl', 'wb'))
