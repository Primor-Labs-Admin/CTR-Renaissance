#!/usr/bin/env python3
# Bocas que abrem: máscaras (Aku Aku, Uka Uka) e garotas do pódio (abrir e fazer bico para o beijo).
# Corta a malha HD na linha dos lábios/dentes, põe o interior da boca e grava ossos que deslizam conforme a distância
# entre grupos de vértices da boca (ou mão e boca) do modelo clássico -> RCG3 (source/renaissance/ren_cage.c).
# Uso: boca.py <atores de entrada (RCG1)> <modelos.pkl de poses_originais/disco.py> <saída> [ator...]
import os, sys, pickle, struct, numpy as np, cv2
ENT, PKL, SAI = sys.argv[1:4]
VT = np.dtype([('p', '<f4', 3), ('n', '<f4', 3), ('uv', '<f4', 2), ('j', 'u1', 4), ('w', '<f4', 4)]); BT = np.dtype([('v', '<u4'), ('w', '<f4'), ('r', '<f4', 3)])
M = pickle.load(open(PKL, 'rb'))
FORCA = 3.0                                                        # cada osso desliza 3x e pesa até 1/3: três movimentos somam sem passar de 1
def le(p):
    b = open(p, 'rb').read(); assert b[:4] == b'RCG1', p
    h = np.frombuffer(b, '<u4', 4, 36); o = 60; V = np.frombuffer(b, VT, h[0], o).copy(); o += 52 * h[0]; I = np.frombuffer(b, '<u4', h[1], o).astype(int).reshape(-1, 3); o += 4 * h[1]; B = []
    for _ in range(h[2]): n = int(np.frombuffer(b, '<u4', 1, o)[0]); o += 4; B.append(np.frombuffer(b, BT, n, o).copy()); o += 20 * n
    return V, I, B, b[4:36].split(b'\0')[0].decode(), np.frombuffer(b, '<f4', 2, 52), int(h[3])
def suave(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def classico(n): l = M[n][0][2][0]; return l, l['anim'][0][2].astype(float)

def cortar(P, A, T, g, dentro):
    """Divide os triângulos `dentro` cruzados por g=0. A: atributos por vértice. Devolve também o lado (-1 baixo, 1 cima) dos vértices."""
    g = np.where(abs(g) < 1e-3, 1e-3, g); s = g[T] > 0; cruza = dentro & (s.any(1) != s.all(1)); Pn, An, lado, mapa, novos = [], [], [], {}, []
    n0 = len(P)
    def ponto(i, j, l):
        if tuple(P[i]) > tuple(P[j]): i, j = j, i
        k = (i, j, l)
        if k not in mapa: t = g[i] / (g[i] - g[j]); mapa[k] = n0 + len(Pn); Pn.append(P[i] + t * (P[j] - P[i])); An.append(A[i] + t * (A[j] - A[i])); lado.append(l)
        return mapa[k]
    for t in T[cruza]:
        q = [bool(g[i] > 0) for i in t]; k = [i for i in range(3) if q.count(q[i]) == 1][0]; a, b, c = t[k], t[(k + 1) % 3], t[(k + 2) % 3]; l = 1 if q[k] else -1
        novos += [(a, ponto(a, b, l), ponto(a, c, l)), (ponto(a, b, -l), b, c), (ponto(a, b, -l), c, ponto(a, c, -l))]
    lado = np.r_[np.where(g > 0, 1, -1), np.array(lado, int)]
    return np.r_[P, np.array(Pn).reshape(-1, 3)], np.r_[A, np.array(An).reshape(-1, A.shape[1])], np.r_[T[~cruza], np.array(novos, int).reshape(-1, 3)], lado, n0

def malha(linhas):
    """tiras entre fileiras de pontos com o mesmo número de colunas"""
    n = len(linhas[0]); V = np.concatenate(linhas); T = []
    for r in range(len(linhas) - 1):
        for c in range(n - 1): k = r * n + c; T += [(k, k + n, k + 1), (k + 1, k + n, k + n + 1)]
    return V, np.array(T)
def normais(V, T):
    N = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); O = np.zeros_like(V)
    for k in range(3): np.add.at(O, T[:, k], N)
    return O / np.maximum(np.linalg.norm(O, axis=1, keepdims=True), 1e-12)
def cores_livres(tex, uvs, cores):
    """quadradinhos lisos em lugares sem uso da textura"""
    im = cv2.imread(f'{ENT}/{tex}'); L = im.shape[0]; S = 1024; f = L // S; m = np.zeros((S, S), np.uint8)
    for q in (uvs * S).astype(np.int32): cv2.fillConvexPoly(m, q, 255)
    m = cv2.copyMakeBorder(cv2.dilate(m, np.ones((3, 3))), 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=255); uv = []
    for c in cores:
        d = cv2.distanceTransform(255 - m, cv2.DIST_L2, 5); y, x = np.unravel_index(d.argmax(), d.shape); r = int(min(d.max() * .7, 9)); assert r >= 2, (tex, d.max())
        cv2.rectangle(im, ((x - 1 - r) * f, (y - 1 - r) * f), ((x - 1 + r) * f, (y - 1 + r) * f), tuple(float(z) for z in c[::-1]), -1); cv2.rectangle(m, (x - r, y - r), (x + r, y + r), 255, -1); uv.append(((x - .5) / S, (y - .5) / S))
    cv2.imwrite(f'{SAI}/{tex}', im, [cv2.IMWRITE_JPEG_QUALITY, 93]); return uv

def rosto():
    """quadro do rosto das garotas (garotas.py)"""
    l, F = classico('tawna1'); r = F[12]; t = l['tri']; k = l['col'][:, :3]; c = np.stack([k & 255, (k >> 8) & 255, (k >> 16) & 255], -1).mean(1); m = (c.min(1) > 150) & (r[t][:, :, 1].mean(1) > 145); o = r[np.unique(t[m])]
    lat = np.linalg.svd(o - o.mean(0))[2][0]; lat *= np.sign(lat[0]); N = np.zeros(3)
    for q in t[m]: v = np.cross(r[q[1]] - r[q[0]], r[q[2]] - r[q[0]]); N += v * np.sign(v[2])
    N /= np.linalg.norm(N); N[1] = -.10; N -= lat * (N @ lat); N /= np.linalg.norm(N); return np.stack([lat, np.cross(N, lat), N], 1)

def fazer(n):
    V, T, B, tex, mat, nv = le(f'{ENT}/{n}.rcg'); c = CONF[n]; R, o = c['R'], c['o']; e = c.get('e', 1.); P = (V['p'].astype(float) - o) @ R / e   # medidas da linha dos lábios valem para e=1
    im_ = cv2.imread(f'{ENT}/{tex}'); s_ = im_.shape[0]; q_ = np.clip((V['uv'] * s_).astype(int), 0, s_ - 1); CLARO[0] = im_[q_[:, 1], q_[:, 0]].max(1) > 75          # cabelo preto fica como estava
    uvs = V['uv'][T].astype(float); X, Y = np.array(c['linha'], float).T; w = c['w']; nb = len(B); W = np.zeros((len(V), nb)); np.add.at(W, (np.arange(len(V))[:, None], V['j']), V['w']); lin = lambda x: np.interp(x, X, Y)
    A = np.c_[V['n'], V['uv'], W]; g = P[:, 1] - lin(P[:, 0]); g = np.where(abs(g) < 2e-3, 2e-3, g); perto = (abs(P[:, 0]) < w + 1) & (abs(g) < 2.5) & c['frente'](P)
    P, A, T, lado, n0 = cortar(P, A, T, g, perto[T].all(1) & (abs(P[T][:, :, 0]).min(1) < w))
    g = P[:, 1] - lin(P[:, 0]); g = np.where(abs(g) < 2e-3, 2e-3, g); g[n0:] = lado[n0:] * 1e-4; W = A[:, 5:]; mov = c['pesos'](P, g, W, w)                                  # {osso: peso 0..1}
    # superfície na linha da boca
    fr = np.arange(n0, len(P)); xs = np.linspace(-w, w, 41); zs = np.array([np.median(P[fr, 2][np.argsort(abs(P[fr, 0] - x))[:7]]) for x in xs]); zm = np.convolve(np.r_[[zs[0]] * 3, zs, [zs[-1]] * 3], np.ones(7) / 7, 'valid'); zs = zm if c.get('liso') else np.minimum(zs, zm)
    arco = np.sqrt(np.clip(1 - (xs / w) ** 2, 0, 1)); d = c['fundo']; L = lin(xs); PV, PT, PC, PS = [], [], [], []
    def junta(v, t, cor, s): PT.append(t + sum(map(len, PV))); PV.append(v); PC.extend([cor] * len(v)); PS.extend(np.broadcast_to(s, len(v)))
    f = lambda dy, dz, k=1.: np.stack([xs * k, L + dy, zs + dz], 1); re = c['recuo']; k = len(xs); la = c.get('larga', 1.12)
    v, t = malha([f(re * arco, -re), f(.5 * re + .8 * arco, -.45 * d, la), f(.8 * arco, -d, min(la, 1.)), f(0 * arco, -d * 1.05, min(la, 1.)), f(-.8 * arco, -d, min(la, 1.)), f(-.5 * re - .8 * arco, -.45 * d, la), f(-re * arco, -re)])
    junta(v, t, 0, np.r_[np.ones(2 * k), np.full(k, .8), np.zeros(k), np.full(k, -.85), -np.ones(2 * k)])
    t = np.r_[t, [(c_, c_ + r * k, c_ + (r + 1) * k) for c_ in (0, k - 1) for r in range(1, 6)]]; PT[0] = t   # fecha os lados
    # língua (no queixo)
    a, b = np.meshgrid(np.linspace(0, 2 * np.pi, 17), np.linspace(.02, np.pi - .02, 9)); lx, ly, lz = c['lingua']; m0 = 20
    tv = np.stack([lx * np.sin(b) * np.cos(a), L[m0] - ly * .9 + ly * np.cos(b), zs[m0] - lz * 1.45 - re + lz * np.sin(b) * np.sin(a)], -1).reshape(-1, 3); tv[:, 1] += np.interp(tv[:, 0], xs, L) - L[m0]
    junta(tv, malha(list(tv.reshape(9, 17, 3)))[1], 1, -1.)
    if c.get('dentes'):                                            # fileira de cima, atrás do lábio
        h, rc = c['dentes']; b_ = np.stack([xs, L, zs], 1)[abs(xs) < c['meio'] * w]; v, t = malha([b_ + [0, h + .25, -rc - .25], b_ + [0, h, -rc], b_ + [0, -.45, -rc], b_ + [0, -.4, -rc - .35], b_ + [0, h, -rc - .5]]); junta(v, t, 2, 1.)
    PV, PT, PS = np.concatenate(PV), np.concatenate(PT), np.array(PS, float); uv = np.array(cores_livres(tex, uvs, c['cores']))[PC]; mp = c['dentro'](PV, PS, w); d_ = np.array(PC) == 2
    if d_.any(): mp = {k: np.where(d_, float(k == 'dentes'), v) for k, v in mp.items()}   # os dentes sobem no beijo e não acompanham os lábios
    if 'bico_b' in mp: mp['bico_b'] = np.where(np.array(PC) == 1, 0, mp['bico_b'])
    PP = np.r_[P, PV]; N = np.r_[A[:, :3] @ R, normais(PV, PT)]; Wt = np.r_[W, np.eye(nb)[np.full(len(PV), c['cabeca'])]]; UV = np.r_[A[:, 3:5], uv]; T = np.r_[T, PT + len(P)]
    nomes = list(c['ossos']); mm = {k: np.r_[mov[k], mp[k]] / FORCA for k in nomes}; soma = sum(mm.values()); assert soma.max() <= 1.0001, soma.max()
    Wt = np.c_[Wt * (1 - soma)[:, None], np.stack([mm[k] for k in nomes], 1)]; J = np.argsort(-Wt, 1)[:, :4]; w4 = np.take_along_axis(Wt, J, 1); w4[:, 0] += 1 - w4.sum(1)   # o que não coube nos quatro volta para o maior
    O = np.zeros(len(PP), VT); O['p'] = PP * e @ R.T + o; N = N @ R.T; O['n'] = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); O['uv'] = UV; O['j'] = J; O['w'] = w4
    b = b'RCG3' + tex.encode().ljust(32, b'\0') + struct.pack('<4I2f', len(O), T.size, nb + len(nomes), nv, *mat) + O.tobytes() + T.astype('<u4').tobytes()
    for q in B: b += struct.pack('<I', len(q)) + q.tobytes()
    b += struct.pack('<I', 0) * len(nomes) + struct.pack('<I', len(nomes))
    for i, k in enumerate(nomes):
        (ga, gb, d0, d1), des = c['ossos'][k]; b += struct.pack('<4I5f', nb + i, c['cabeca'], len(ga), len(gb), d0, d1, *(R @ (np.array(des, float) * e * FORCA))) + np.array(ga, '<u4').tobytes() + np.array(gb, '<u4').tobytes()
    open(f'{SAI}/{n}.rcg', 'wb').write(b); print(n, len(V), '->', len(O), 'vértices;', len(T), 'triângulos; corte', len(fr), 'ossos', nb, '+', len(nomes), flush=True)

CONF = {}; CLARO = [None]
# ---- máscaras: medidas em unidades do akubig/ukabig; o akumouth/ukamouth (item da corrida) é o mesmo modelo em outra escala
def mascara(n, esc, dy, dz, escg, dyg, linha, w, lados, baixo, abre, sinal):
    k = esc / escg; o = np.array([0, dy - dyg * k, dz])
    def pesos(P, g, W, w):
        x, y, z = P.T; velho = W[:, 1].copy(); W[:, 0] += W[:, 1]; W[:, 1] = 0; ax = abs(x)
        q = (g < 0).astype(float); rampa = 1 - suave(y, *lados); m = suave(ax, w - .25, w + .45); boca = q * (1 - m) + rampa * m                # dentes e lábios inteiros; os cantos esticam
        zf = np.maximum(suave(z, 1.2, 2.2), (z > .3) * (1 - suave(ax, w, w + .5))); fio = (1 - suave(y, baixo - 1.8, baixo - .3)) * (1 - suave(ax, 5, 8.5)); r = np.where(y > baixo, zf * boca + (1 - zf) * np.where(y < baixo + 2, velho, 0), np.maximum.reduce([velho, zf, fio])); r *= 1 - suave(y, lados[1] - .2, lados[1] + .6) * (g > 0)
        return {'queixo': np.clip(r, 0, 1)}
    dentro = lambda P, s, w: {'queixo': np.clip(-s, 0, 1)}
    CONF[n] = dict(R=np.eye(3), o=o, e=k, linha=linha, w=w, frente=lambda P: P[:, 2] > .5, pesos=pesos, dentro=dentro, fundo=3.2, recuo=.12, lingua=(1.9, .55, 1.3), cores=[(38, 9, 8), (150, 40, 38)], cabeca=0, ossos={'queixo': (sinal, (0, -abre, -.15 * abre))})
AKU = [(-4.95, -8.3), (-4.3, -8.35), (-3.2, -8.45), (-2.6, -8.62), (-1, -8.6), (0, -8.6), (1.2, -8.55), (2.6, -8.5), (3.4, -8.4), (4.3, -8.2), (4.95, -8.2)]
UKA = [(-4.6, -7.2), (-3.9, -7.2), (-3.5, -7.5), (-3., -7.85), (-2.45, -7.5), (-1.9, -7.2), (-1.35, -7.6), (0, -7.6), (1.35, -7.6), (1.9, -7.2), (2.45, -7.5), (3., -7.85), (3.5, -7.5), (3.9, -7.2), (4.6, -7.2)]
def pares(n, cima, baixo):
    F = classico(n)[1]; d = np.linalg.norm(F[:, cima].mean(1) - F[:, baixo].mean(1), axis=1); print(n, cima, baixo, 'abertura original por quadro', d.round(1)); return cima, baixo, float(d[:2].max()), float(d.max())
def extremos(n):
    """lábio de cima e de baixo do modelo pequeno: os vértices do meio da boca que mais se afastam"""
    F = classico(n)[1]; f = F[0]; m = np.nonzero((abs(f[:, 0]) < 9) & (f[:, 1] < -5))[0]; d = F[6][m, 1] - f[m, 1]; return [int(i) for i in m[d >= d.max() - .3]], [int(i) for i in m[d <= d.min() + .3]]
mascara('akubig', 48., 4.6, 0, 48., 4.6, AKU, 4.75, (-10.2, -7.2), -10.6, 7.4, pares('akubig', [10, 47, 58], [38, 60]))
mascara('ukabig', 44., 2.2, 0, 44., 2.2, UKA, 4.5, (-9.0, -6.2), -9.6, 6.0, pares('ukabig', [79, 135], [66, 239]))
mascara('akumouth', 88., 12.5, -1, 48., 4.6, AKU, 4.75, (-10.2, -7.2), -10.6, 7.4, pares('akumouth', *extremos('akumouth')))
mascara('ukamouth', 74., -1.2, -1, 44., 2.2, UKA, 4.5, (-9.0, -6.2), -9.6, 6.0, pares('ukamouth', *extremos('ukamouth')))
# ---- garotas
RO = rosto(); LINHA = {'tawna1': [(-5.2, -6.3), (-4.5, -6.85), (-4, -7.1), (-3, -7.4), (-2, -7.65), (-1, -7.8), (0, -7.85), (1, -7.8), (2, -7.65), (3, -7.35), (4, -6.85), (5, -6.1)],
    'tawna2': [(-5, -4.3), (-4, -5.05), (-3, -5.55), (-2, -5.7), (-1, -5.72), (0, -5.72), (1, -5.7), (2, -5.65), (3, -5.4), (4, -4.6), (5, -3.7)],
    'tawna3': [(-4.6, .9), (-4, .5), (-3, 0), (-2, -.25), (-1, -.45), (0, -.55), (1, -.5), (2, -.35), (3, -.05), (4, .4), (5, 1.)],
    'tawna4': [(-4.7, -3.), (-4, -3.6), (-3, -4.3), (-2, -4.6), (-1, -4.65), (0, -4.65), (1, -4.65), (2, -4.5), (3, -4.3), (4, -3.6), (4.8, -2.9)]}
# no beijo para a câmera: quanto o queixo desce e quanto os cantos entram (a verde abre bem a boca; as outras fazem o bico redondo)
BEIJO = {'tawna1': (4.4, .9), 'tawna2': (2.3, 2.0), 'tawna3': (2.5, 2.0), 'tawna4': (2.4, 2.0)}
ABRE = {'tawna1': (5.6, 9.5), 'tawna2': (5.3, 6.1), 'tawna3': (5.55, 6.2), 'tawna4': (4.65, 5.3)}   # distância entre os lábios clássicos: fechada, aberta
def garota(n):
    l, F = classico(n); r = F[12]; perto = lambda S, d: [int(i) for i in np.nonzero(np.min([np.linalg.norm(r - p, axis=1) for p in np.array(S, float)], 0) < d)[0]]
    cima = perto([(-22.5, 156.6, 13.5), (-24, 156.6, 12)], 1.8); baixo = perto([(-21.5, 154.4, 7.9), (-23.5, 153.3, 7.9)], 1.2); mao = [int(i) for i in le(f'{ENT}/{n}.rcg')[2][5]['v']][:32]
    fala = (cima, baixo, *ABRE[n]); beijo = (mao, cima, 30., 17.); zl = [0.]                        # o bico acompanha a mão que vai aos lábios
    def campos(x, g, z, w, lado):
        ax = abs(x) / w; A = np.sqrt(np.clip(1 - ax ** 2, 0, 1)); C = 1 - suave(ax, .9, 1.9)
        q = np.clip(-g, 0, None); fr = suave(z, zl[0] - 11, zl[0] - 4); s = suave(q, .3, 3.5); J = np.where(lado < 0, (1 - s) * A + s * (1 - suave(ax, .8, 2.0)), 0) * fr
        b = np.exp(-(g / 1.9) ** 2) * fr; S = np.where(lado > 0, A * np.exp(-np.clip(g, 0, None) / 1.1), 0) * fr
        lat = np.where(ax < 1, ax, C) * np.exp(-(g / 2.6) ** 2) * fr
        return {'queixo': J, 'sobe': S, 'bico_b': np.where(lado < 0, A * b, 0), 'bico_c': np.where(lado > 0, A * b, 0), 'canto_d': np.where(x < 0, lat, 0), 'canto_e': np.where(x >= 0, lat, 0)}
    def pesos(P, g, W, w):
        zl[0] = P[(abs(P[:, 0]) < 1) & (abs(g) < .5) & (P[:, 2] > 5), 2].max(); firme = (suave(P[:, 2], zl[0] - 14, zl[0] - 9) * suave(P[:, 0], -5, -3.2) * (1 - suave(P[:, 0], 5.5, 8)) if n == 'tawna3' else suave(P[:, 2], zl[0] - 10, zl[0] - 5)) * (1 - suave(-g, 5.5, 8)) * (W[:, :3].sum(1) > .5); firme = np.where(np.r_[CLARO[0], np.ones(len(P) - len(CLARO[0]), bool)], firme, 0); W *= (1 - firme)[:, None]; W[:, 2] += firme; cab = suave(W[:, 2], .5, 1); return {k: v * cab for k, v in campos(P[:, 0], g, P[:, 2], w, np.where(g > 0, 1, -1)).items()} | {'dentes': np.zeros(len(P))}
    def dentro(P, s, w):
        c = campos(P[:, 0], np.where(s > 0, .05, -.05), np.full(len(P), zl[0]), w, np.where(s > 0, 1, -1)); r = {k: v * abs(s) for k, v in c.items()}; r['dentes'] = np.zeros(len(P)); return r
    CONF[n] = dict(R=RO, o=np.array([-20., 160, 0]), linha=LINHA[n], w=4.4, frente=lambda P: P[:, 2] > 8, pesos=pesos, dentro=dentro, fundo=3.4, larga=.62, recuo=.18, liso=1, lingua=(2.0, .55, 2.0), dentes=(.9, .85), cores=[(52, 12, 18), (196, 74, 84), (240, 236, 224)], cabeca=2,
        meio=.62 if n == 'tawna1' else .42, ossos={'queixo': (fala, (0, -BEIJO[n][0], .5 * BEIJO[n][1] - .7)), 'sobe': (fala, (0, .5, .5 * BEIJO[n][1])), 'bico_b': (beijo, (0, -.75, 2.2)), 'bico_c': (beijo, (0, .2, 2.3)),
              'canto_d': (fala, (BEIJO[n][1], -.45 * BEIJO[n][1], .5)), 'canto_e': (fala, (-BEIJO[n][1], -.45 * BEIJO[n][1], .5)), 'dentes': (beijo, (0, 1.3, -.2))})
for n in LINHA: garota(n)
for n in (sys.argv[4:] or CONF): fazer(n)
