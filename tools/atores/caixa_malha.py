#!/usr/bin/env python3
# Abertura: malhas da caixa em HD presas ao movimento da caixa clássica (assets_hd/atores/ndi_box_*.rcs).
# Cada face vira uma malha de controle de 25x25 pontos, gravada quadro a quadro a partir do modelo clássico
# (que troca de triangulação no meio da animação); as tábuas HD são desenhadas em (s, t, altura) sobre ela.
# Uso: caixa_malha.py <pasta REN_CAGEDUMP> <pasta de saída>
import os, struct, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gaiola import carregar
cage, out = sys.argv[1:3]; G = 25
g = np.linspace(0, 1, G); S, T = np.meshgrid(g, g)                     # [linha t][coluna s]
# cantos TL, TR, BR, BL de cada face vistos de fora (sinais de x, y, z)
FACES = {'z+': [(-1, 1, 1), (1, 1, 1), (1, -1, 1), (-1, -1, 1)], 'x+': [(1, 1, 1), (1, 1, -1), (1, -1, -1), (1, -1, 1)],
         'z-': [(1, 1, -1), (-1, 1, -1), (-1, -1, -1), (1, -1, -1)], 'x-': [(-1, 1, -1), (-1, 1, 1), (-1, -1, 1), (-1, -1, -1)],
         'y+': [(-1, 1, -1), (1, 1, -1), (1, 1, 1), (-1, 1, 1)], 'y-': [(-1, -1, 1), (1, -1, 1), (1, -1, -1), (-1, -1, -1)]}
def ler(n):
    t, c, F, K = carregar(f'{cage}/ndi_box_{n}.txt'); return t, np.asarray(F)
def area(V, t): return np.linalg.norm(np.cross(V[t[:, 1]] - V[t[:, 0]], V[t[:, 2]] - V[t[:, 0]]), axis=1) / 2

# ------------------------------------------------------------------ malhas em (s, t, altura)
class Malha:
    def __init__(s): s.v, s.i, s.n = [], [], 0
    def quad(s, face, st, h, n, uv, cor):
        """grade [a][b] de pontos; uv no atlas; normal local (s, t, h)"""
        A, B = h.shape; k = np.arange(A * B).reshape(A, B) + s.n
        n = np.broadcast_to(n, st.shape[:2] + (3,)).reshape(-1, 3)
        s.v.append(np.concatenate([np.full((A * B, 1), face, float), st.reshape(-1, 2), h.reshape(-1, 1), n, uv.reshape(-1, 2), np.broadcast_to(cor, (A * B, 4)).astype(float)], 1))
        q = np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4); s.i += [q[:, [0, 2, 1]], q[:, [0, 3, 2]]]; s.n += A * B
    def ripa(s, face, c, comp, larg, ang, h0, h1, uvf, bis=.5 / 128, vira=False, passo=1 / 26, cor=(0, 0, 0, 0), esc=(1., 1.)):
        """ripa sólida: tampo com bisel e quatro lados. medidas em fração da face; h0 base, h1 tampo; esc = tamanho da face / 128"""
        a = np.radians(ang); X = np.array([np.cos(a), np.sin(a)]); Y = np.array([-np.sin(a), np.cos(a)]); sg = -1. if vira else 1.
        na, nb = max(2, int(np.ceil(comp / passo)) + 1), max(2, int(np.ceil(larg / passo)) + 1)
        def P(u, w): return (np.asarray(c) + (u[..., None] * X + w[..., None] * Y)) / np.asarray(esc)
        def N(nx, ny, nh): return np.array([nx * X[0] + ny * Y[0], nx * X[1] + ny * Y[1], nh * sg]) / np.sqrt(nx * nx + ny * ny + nh * nh)
        L, M = comp / 2, larg / 2
        def faixa(U, W, H, n, q=.014):
            st = P(U, W); s.quad(face, st, H * sg, n, uvf(P(np.clip(U, q - L, L - q), np.clip(W, q - M, M - q))), cor)
        la, lb = np.linspace(-L + bis, L - bis, na), np.linspace(-M + bis, M - bis, nb); hb = h1 - bis * 128 * .7
        W, U = np.meshgrid(lb, la, indexing='ij'); faixa(U, W, np.full(U.shape, h1), N(0, 0, 1), .002)
        for q in (-1, 1):
            U = np.stack([la, np.linspace(-L, L, na)]); W = np.stack([np.full(na, q * (M - bis)), np.full(na, q * M)]); faixa(U, W, np.stack([np.full(na, h1), np.full(na, hb)]), N(0, q * .7, .7))
            U = np.stack([np.linspace(-L, L, na)] * 2); W = np.full((2, na), q * M); faixa(U, W, np.stack([np.full(na, hb), np.full(na, h0)]), N(0, q, 0))
            W = np.stack([lb, np.linspace(-M, M, nb)]); U = np.stack([np.full(nb, q * (L - bis)), np.full(nb, q * L)]); faixa(U, W, np.stack([np.full(nb, h1), np.full(nb, hb)]), N(q * .7, 0, .7))
            W = np.stack([np.linspace(-M, M, nb)] * 2); U = np.full((2, nb), q * L); faixa(U, W, np.stack([np.full(nb, hb), np.full(nb, h0)]), N(q, 0, 0))
    def painel(s, face, h, uvf, n=26, vira=False, cor=(0, 0, 0, 0), m=0.):
        a = np.linspace(m, 1 - m, n); x, y = np.meshgrid(a, a); st = np.stack([x, y], -1); s.quad(face, st, np.full(x.shape, float(h)), np.array([0, 0, -1. if vira else 1.]), uvf(st), cor)
    def prego(s, face, c, r, h, uvf, vira=False, esc=(1., 1.)):
        sg = -1. if vira else 1.; al = np.radians([0, 28, 56, 84]); az = np.linspace(0, 2 * np.pi, 15); A, Z = np.meshgrid(al, az, indexing='ij')
        d = np.stack([np.sin(A) * np.cos(Z), np.sin(A) * np.sin(Z)], -1); st = (np.asarray(c) + d * r) / np.asarray(esc); s.quad(face, st, (h + np.cos(A) * r * 128 * .55) * sg, np.concatenate([d, np.cos(A)[..., None] * sg], -1), uvf(st), (0, 0, 0, 0))
    def gravar(s, nome, quadros, manter=0, mat=(.7, 0.), textura='#caixa'):
        v, i = np.concatenate(s.v), np.concatenate(s.i).ravel(); Q = np.stack(quadros, 1) if isinstance(quadros, list) else quadros         # [quadro][face][t][s][3]
        with open(f'{out}/{nome}.rcs', 'wb') as f:
            f.write(b'RCS1' + textura.encode().ljust(32, b'\0') + struct.pack('<6I2f', len(v), len(i), Q.shape[1], G, Q.shape[0], manter, *mat))
            r = np.zeros(len(v), [('f', '<u4'), ('p', '<f4', 3), ('n', '<f4', 3), ('uv', '<f4', 2), ('c', 'u1', 4)])
            r['f'] = v[:, 0]; r['p'] = v[:, 1:4]; r['n'] = v[:, 4:7]; r['uv'] = v[:, 7:9]; r['c'] = v[:, 9:13]; f.write(r.tobytes()); f.write(i.astype('<u4').tobytes())
            f.write(np.clip(np.round(Q * 32), -32767, 32767).astype('<i2').tobytes())
        print(nome, len(v), 'vértices', len(i) // 3, 'triângulos', Q.shape[0], 'quadros')
def atlas(x, y, w, h): return lambda st: np.stack([(x + st[..., 0] * w) / 4096, (y + st[..., 1] * h) / 3072], -1)
LAT, QUA, TAM = atlas(0, 0, 2048, 2048), atlas(2048, 0, 2048, 2048), atlas(0, 2048, 2048, 896)
def lateral(m, f):
    F = .125; m.painel(f, -5, LAT)
    m.ripa(f, (.5, .5), 1.2, .122, 45, -5, -2.4, LAT); m.ripa(f, (.5, .5), 1.2, .122, -45, -5, -1.6, LAT)
    for x in (F / 2, 1 - F / 2): m.ripa(f, (x, .5), 1 - 2 * F, F, 90, -5, -.25, LAT)
    for y in (F / 2, 1 - F / 2): m.ripa(f, (.5, y), 1, F, 0, -5, 0, LAT)
    for x in (F / 2, 1 - F / 2):
        for y in (F / 2, 1 - F / 2): m.prego(f, (x, y), .0165, 0, LAT)
    m.ripa(f, (1060 / 2048, 1440 / 2048), 1006 / 2048, 124 / 2048, 8, -1.8, .3, LAT); m.ripa(f, (1040 / 2048, 985 / 2048), 1690 / 2048, 240 / 2048, -9, -1.8, 1.1, LAT)
def quadrada(m, f, fundo=-2.4, cor=(0, 0, 0, 0), vira=False):
    F = 236 / 2048; m.painel(f, fundo * (-1 if vira else 1), QUA, vira=vira, cor=cor)
    if cor[3]: return
    for x in (F / 2, 1 - F / 2): m.ripa(f, (x, .5), 1 - 2 * F, F, 90, fundo, -.15, QUA, vira=vira)
    m.ripa(f, (.5, .5), 1 - 2 * F, 220 / 2048, 90, fundo, -1, QUA, vira=vira)
    for y in (F / 2, 1 - F / 2): m.ripa(f, (.5, y), 1, F, 0, fundo, 0, QUA, vira=vira)
    for x in (F / 2, 1 - F / 2):
        for y in (F / 2, 1 - F / 2): m.prego(f, (x, y), .0165, 0, QUA, vira=vira)
def tampa(m, f, dentro=None):
    """tampa 1 x 0,4375 (em lados da caixa), nas duas faces; dentro = cor acesa da face interna"""
    e = (1., 896 / 2048); F = 200 / 2048; H = e[1]
    for vira in (False, True):
        if vira and dentro is not None: m.painel(f, -1.3, TAM, n=8, vira=True, cor=dentro); continue
        m.painel(f, .2 if not vira else -.2, TAM, vira=vira)
        for y in (F / 2, H - F / 2): m.ripa(f, (.5, y), 1, F, 0, -.1, 1.2, TAM, vira=vira, esc=e)
        for x in (F / 2, 1 - F / 2): m.ripa(f, (x, H / 2), H, F, 90, -.1, 1.3, TAM, vira=vira, esc=e)
        for x in (F / 2, 1 - F / 2):
            for y in (F / 2, H - F / 2): m.prego(f, (x, y), .0137, 1.3, TAM, vira=vira, esc=e)

# ------------------------------------------------------------------ movimento
def raios(P, n, V, t):
    """altura ao longo de n (n comum a todos) em que cada ponto P encontra a superfície; nan = não encontra"""
    a, b, c = V[t[:, 0]], V[t[:, 1]], V[t[:, 2]]; e1, e2 = b - a, c - a; N = np.cross(e1, e2); d = N @ n; k = np.abs(d) > 1e-4 * np.linalg.norm(N, axis=1) + 1e-9; a, e1, e2, d = a[k], e1[k], e2[k], d[k]
    if not k.any(): return np.full(len(P), np.nan)
    q = P[:, None] - a[None]; h = -np.einsum('ijk,jk->ij', q, np.cross(e1, e2)) / d; x = q + h[..., None] * n
    M = np.cross(e1, e2); mm = (M * M).sum(1); u = np.einsum('ijk,jk->ij', np.cross(x, e2[None]), M) / mm; v = np.einsum('ijk,jk->ij', np.cross(e1[None], x), M) / mm
    ok = (u > -.004) & (v > -.004) & (u + v < 1.004) & (np.abs(h) < 70); h = np.where(ok, h, np.nan)
    return np.where(ok.any(1), np.nanmax(np.where(ok, h, -1e9), 1), np.nan)                                                                   # a superfície de fora
def cantos_de(F, t):
    """8 cantos do cubo por quadro, seguidos pelo índice do vértice no quadro 0"""
    r = F[0]; lo, hi = r.min(0), r.max(0); C = {}
    for s in {c for f in FACES.values() for c in f}:
        alvo = np.where(np.array(s) > 0, hi, lo); i = np.nonzero(np.linalg.norm(r - alvo, axis=1) < 3)[0]; C[s] = F[:, i].mean(1)
    return C
def quadro_face(C, f, k): return np.array([C[s][k] for s in FACES[f]])
def bilinear(q): return q[0] * ((1 - S) * (1 - T))[..., None] + q[1] * (S * (1 - T))[..., None] + q[2] * (S * T)[..., None] + q[3] * ((1 - S) * T)[..., None]
def solto(F, C, f, partes):
    """face que incha: projeta a malha de controle, na normal da face, sobre os triângulos vivos dela em cada quadro"""
    R = []; falhas = 0
    for k in range(F):
        q = quadro_face(C, f, k); P = bilinear(q); n = np.cross(q[3] - q[0], q[1] - q[0]); n /= np.linalg.norm(n); dentro = P * .997 + P.mean((0, 1)) * .003; H = np.full((G * G,), np.nan)
        for V, t in partes(k):
            h = raios(dentro.reshape(-1, 3), n, V, t); H = np.fmax(H, h)
        m = np.isnan(H); falhas += m.sum(); H[m] = 0; H = H.reshape(G, G); R.append(P + H[..., None] * n)
    print('   face', f, 'pontos sem encontro', falhas, 'de', F * G * G); return np.array(R)
def seguido(F, t, uv):
    """superfície cujos vértices têm (s,t) fixos: interpola pelo índice"""
    R = np.zeros((len(F), G * G, 3)); feito = np.zeros(G * G, bool); p = np.stack([S.ravel(), T.ravel()], 1); melhor = np.full(G * G, -1e9)
    for q in t:
        a, b, c = uv[q]; M = np.array([b - a, c - a]).T
        if abs(np.linalg.det(M)) < 1e-6: continue
        w = np.linalg.solve(M, (p - a).T).T; w = np.concatenate([1 - w.sum(1, keepdims=True), w], 1); folga = w.min(1); m = folga > melhor
        R[:, m] = np.einsum('ij,kjl->kil', w[m], F[:, q]); melhor[m] = folga[m]
    print('   pior folga', melhor.min().round(3)); return R.reshape(len(F), G, G, 3)
def uv_no_quadro(V, q):
    """(s,t) de cada vértice numa face plana de cantos q"""
    X, Y = q[1] - q[0], q[3] - q[0]; return np.stack([(V - q[0]) @ X / (X @ X), (V - q[0]) @ Y / (Y @ Y)], 1)
def triangulos_da_face(V, t, q, tol=3.):
    n = np.cross(q[3] - q[0], q[1] - q[0]); n /= np.linalg.norm(n); d = np.abs((V - q[0]) @ n) < tol; return t[d[t].all(1) & (area(V, t) > .5)]

# caixa inteira, girando
t, F = ler('box_01'); C = cantos_de(F, t); m = Malha(); Q = []
for i, f in enumerate(FACES):
    if f == 'y+': m.painel(i, -1, QUA, n=4, cor=(200, 250, 255, 160))
    elif f == 'y-': quadrada(m, i)
    else: lateral(m, i)
    q = quadro_face(C, f, 0); tt = triangulos_da_face(F[0], t, q)
    Q.append(seguido(F, tt, uv_no_quadro(F[0], q)) if len(tt) else np.array([bilinear(quadro_face(C, f, k)) for k in range(len(F))]))   # a original não tem fundo
m.gravar('ndi_box_box_01', Q)

# caixa golpeada por dentro: quatro peças clássicas viram uma
ta, Fa = ler('box_02A'); C = cantos_de(Fa, ta); t2, F2 = ler('box_02'); tf, Ff = ler('box_02_'); tb, Fb = ler('box_02_b'); m = Malha(); Q = []; vivo0 = area(F2[0], t2) > .5
B = np.nonzero(~vivo0)[0]; grupos = [B[i:i + 38] for i in range(0, len(B), 38)]
def centro(k, f): return quadro_face(C, f, k).mean(0)
dono = []
for gr in grupos:
    ks = [k for k in range(len(F2)) if area(F2[k], t2[gr]).sum() > 4000]; votos = [min(('x+', 'x-', 'z-', 'y+'), key=lambda f: np.linalg.norm(F2[k][t2[gr]].mean((0, 1)) - centro(k, f))) for k in ks]
    dono.append(max(set(votos), key=votos.count)); print('   grupo', len(gr), 'face', dono[-1], votos.count(dono[-1]), 'de', len(votos), 'quadros')
for i, f in enumerate(FACES):
    if f[0] == 'y': quadrada(m, i)
    else: lateral(m, i)
    q0 = quadro_face(C, f, 0)
    if f == 'z+': partes = lambda k: [(Ff[k], tf[area(Ff[k], tf) > .3])]
    elif f == 'y-': partes = lambda k: [(Fb[k], tb[area(Fb[k], tb) > .3])]
    else:
        tt = np.concatenate([triangulos_da_face(F2[0], t2, q0)] + [t2[gr] for gr, d in zip(grupos, dono) if d == f]); partes = lambda k, tt=tt: [(F2[k], tt[area(F2[k], tt) > .3])]
    Q.append(solto(len(F2), C, f, partes))
m.gravar('ndi_box_box_02', Q)
for n in ('box_02A', 'box_02_', 'box_02_b'): open(f'{out}/ndi_box_{n}.rcs', 'wb').write(b'RCS0')                       # desenhadas junto com a box_02

# caixa que se abre por baixo
t, F = ler('box_03'); r = F[0]; m = Malha(); Q = []
def quad4(ids): return np.array([r[i] for i in ids])
sentido = lambda q: q if np.cross(q[3] - q[0], q[1] - q[0]) @ (q.mean(0) - r[8:].mean(0)) > 0 else q[[1, 0, 3, 2]]
for i, (faixa, tipo) in enumerate(((range(22, 30), 'l'), (range(30, 38), 'l'), (range(38, 46), 'l'), (range(46, 54), 'l'), (range(14, 22), 'q'), (range(6, 14), 'q'), (range(0, 6), 'luz'))):
    k0 = 20 if tipo == 'luz' else 0; V = F[k0]; tt = t[list(faixa)]; ids = np.unique(tt); p = V[ids]
    if tipo == 'l':
        y1, y0 = p[:, 1].max(), p[:, 1].min(); a = p[p[:, 1] > y1 - 1]; d = a - a.mean(0); e = a[np.argmax(np.linalg.norm(d, axis=1))]; o = 2 * a.mean(0) - e; b = np.array([0, y1 - y0, 0]); q = sentido(np.array([e, o, o - b, e - b])); lateral(m, i)
    else:
        d = p - p.mean(0); e = p[np.argmax(np.linalg.norm(d, axis=1))] - p.mean(0); up = 1. if tipo == 'q' and i == 4 else -1.; e2 = np.cross([0, 1., 0], e); c = p.mean(0); q = np.array([c + e, c + e2, c - e, c - e2]); n = np.cross(q[3] - q[0], q[1] - q[0])
        if n[1] * up < 0: q = q[[1, 0, 3, 2]]
        if tipo == 'luz': m.painel(i, 0, QUA, n=4, cor=(255, 250, 225, 160))
        else: quadrada(m, i)
    Q.append(seguido(F, tt, uv_no_quadro(V, q)))
m.gravar('ndi_box_box_03', Q)

# tampas de cima (uma por lado) e as quatro de baixo
for n in ('lid', 'lidb', 'lidc', 'lidd'):
    t, F = ler(n); r = F[0]; hi = r[:, 1].max(); lo = r[:, 1].min(); a = r[r[:, 1] > hi - 1]; b = r[r[:, 1] < lo + 1]; d = a - a.mean(0); e = a[np.argmax(np.linalg.norm(d, axis=1))]; o = 2 * a.mean(0) - e; w = b.mean(0) - a.mean(0)
    q = np.array([e, o, o + w, e + w])
    if np.cross(q[3] - q[0], q[1] - q[0])[1] < 0: q = q[[1, 0, 3, 2]]                                                     # frente = lado de cima
    uv = uv_no_quadro(r, q); print(n, 'uv', uv.min(0).round(2), uv.max(0).round(2)); m = Malha(); tampa(m, 0); m.gravar(f'ndi_box_{n}', [seguido(F, t, uv)])
t, F = ler('lid2'); m = Malha(); Q = []
for i in range(4):
    a, b, c, d = t[8 + 2 * i][0], t[8 + 2 * i][1], t[8 + 2 * i][2], t[9 + 2 * i][2]; r = F[0]
    if i == 3: a, c, b, d = a, b, c, d
    if np.cross(r[b] - r[a], r[c] - r[a])[1] > 0: a, b, c, d = c, d, a, b                                              # frente = lado de fora (baixo)
    uv = np.zeros((len(r), 2)); uv[[a, c, b, d]] = [(0, 0), (1, 0), (0, 1), (1, 1)]; tampa(m, i); Q.append(seguido(F, np.array([[a, b, c], [b, c, d]]), uv))
m.gravar('ndi_box_lid2', Q, manter=1)
