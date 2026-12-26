#!/usr/bin/env python3
# Bichos das pistas com os modelos do usuário: tatu (armadillo) e planta carnívora (plant),
# tartaruga (turtle), aranha (spider), foca (seal) e urso (bear).
# Uso: bichos.py <malhas de glb_malha.py> <pasta REN_CAGEDUMP> <saída (assets_hd/atores)> [prova=<pasta>] [tatu planta tartaruga aranha foca urso]
import os, sys, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gaiola import *
src, cage, out, *resto = sys.argv[1:]; prova = [a[6:] for a in resto if a.startswith('prova=')]; quais = [a for a in resto if '=' not in a] or ['tatu', 'planta']
G = lambda ids: [(int(i), 1.0) for i in ids]
rampa = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))


def pronto(nome, hd, tex, V, T, UV, W, grupos, ref, F, mat, quadros):
    im = cv2.resize(cv2.imread(f'{src}/{hd}.png'), (2048, 2048), interpolation=cv2.INTER_AREA); cv2.imwrite(f'{out}/{tex}', im, [cv2.IMWRITE_JPEG_QUALITY, 92])
    W = W / W.sum(1, keepdims=True); v, t, uv, org = soldar_uv(V, T, UV)
    gravar(f'{out}/{nome}.rcg', tex, v, normais(v, t), uv * [1, -1] + [0, 1], t, W[org], grupos, ref, mat); print(nome, len(v), len(t), [len(g) for g in grupos])
    for p in prova:
        for k in quadros: np.savez(f'{p}/{nome}_{k}.npz', v=animar(V, W, grupos, ref, F[k]), t=T, uv=UV)


def tatu():
    """Estica no quadro 11 (deitado, com a espinha em S): o corpo é posto sobre essa linha e cortado em fatias; enrolar vira a bola.
    No original a cabeça some dentro da bola (vértices num ponto só): o osso dela encolhe junto (ren_cage.c)."""
    Z = np.load(f'{src}/Tatu.npz'); H, T, UV = Z['v'].astype(float), Z['t'], Z['uv'].astype(float)
    _, _, F, _ = carregar(f'{cage}/armadillo.txt'); f = F[11]
    casco = H[(abs(H[:, 0]) < .30)]; z0, z1 = casco[:, 2].min(), H[:, 2].max()
    x, y, z = (H[:, 0] - np.median(H[:, 0])) * 126, 5 + (H[:, 1] - H[:, 1].min()) * 52, -78 + (H[:, 2] - z0) / (z1 - z0) * 172
    lz, lx = [-109, -67, -33, 0, 35, 55, 76, 98], [50, 22, 7, 0, -6, -13, -20, -34]; g = np.linspace(-109, 98, 240); q = np.interp(g, lz, lx)
    q = np.convolve(np.pad(q, 20, 'edge'), np.ones(41) / 41, 'valid'); d = np.gradient(q, g); m = np.hypot(1, d); c = np.interp(z, g, q); k = np.interp(z, g, d); n = np.interp(z, g, m)
    V = np.stack([c + x / n, y, z - x * k / n], 1)
    rabo = {0, 2, 3, 4, 5, 6, 8, 53}; cab = {49, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 80, 81, 82}
    cortes = [-78, -52, -28, 0, 28, 58]; cent = [-68, -45, -20, 8, 38, 72]; grupos = []
    for a, b in zip(cortes[:-1], cortes[1:]):
        grupos.append(G([i for i in range(len(f)) if a - 9 <= f[i, 2] <= b + 9 and i not in rabo and i not in cab]))
    grupos.append(G(sorted(cab)))
    W = np.stack([np.interp(z, cent, np.eye(len(cent))[i]) for i in range(len(cent))], 1); W = suavizar(W, T, len(V), 4)
    pronto('armadillo', 'Tatu', 'tatu.jpg', V, T, UV, W, grupos, f, F, (.55, 0.0), [0, 3, 11, 20, 25, 34, 37, 40])


def planta():
    Z = np.load(f'{src}/Planta_Carnivora.npz'); H, T, UV = Z['v'].astype(float), Z['t'], Z['uv'].astype(float)
    _, _, F, _ = carregar(f'{cage}/plant.txt'); f = F[0]
    im = cv2.cvtColor(cv2.imread(f'{src}/Planta_Carnivora.png'), cv2.COLOR_BGR2HSV); px = UV.reshape(-1, 2); q = im[np.clip(((1 - px[:, 1]) * im.shape[0]).astype(int), 0, im.shape[0] - 1), np.clip((px[:, 0] * im.shape[1]).astype(int), 0, im.shape[1] - 1)]
    verde = np.zeros(len(H)); np.maximum.at(verde, T.ravel(), ((q[:, 0] > 30) & (q[:, 0] < 60) & (q[:, 1] > 110)).astype(float))
    y = H[:, 1] - H[:, 1].min()
    s = 138.; cab = (y > .42) & (verde < .5); c = (H[cab].min(0) + H[cab].max(0)) / 2
    # talo original (centro das faixas) e a cabeça dele à frente do talo: a parte de cima do modelo acompanha
    V = np.stack([H[:, 0] * s, y * s * .98, (H[:, 2] - c[2]) * s], 1); alto = rampa(y, .05, .50)
    V[:, 2] += 34 * rampa(y, .34, .56) + 14 * rampa(y, .04, .2) * (1 - rampa(y, .34, .56)); V[:, 1] += 2 * alto
    cx = H[:, 0] - c[0]; cy = y - (c[1] - H[:, 1].min()); cz = H[:, 2] - c[2]
    boca = -.035 + .06 * (abs(cx) / .22) ** 2                       # linha entre os dentes (sobe nos cantos)
    frente = rampa(cz, -.12, .06)
    cima = np.where(cy > boca, 1., 0.) * frente + rampa(cy, -.16, .14) * (1 - frente)
    talo = (~cab).astype(float); gola = talo * rampa(y, .30, .37)
    dentro = cab.astype(float)
    f0 = f; grupos = [G(range(35, 59)), G([26, 27, 28, 29, 30, 31, 32, 33, 34]), G([5, 6, 22, 23, 24, 25, 26, 27, 28]),
                      G([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 19, 20, 21, 22, 44, 45, 46, 74]), G([11, 12, 13, 14, 15, 16, 17, 18, 78, 79, 80, 81, 82]), G([59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 75])]
    grupos = [[g for g in gr if g[0] < len(f)] for gr in grupos]
    a, b, d = rampa(y, .05, .16), rampa(y, .16, .28), gola
    W = np.stack([talo * (1 - a), talo * a * (1 - b), talo * b * (1 - d), talo * d * b, dentro * cima, dentro * (1 - cima)], 1)
    W[:, 0] = np.where(W.sum(1) < 1e-6, 1, W[:, 0]); W[:, :4] = suavizar(W[:, :4], T, len(V), 3) * (1 - dentro[:, None]) + W[:, :4] * dentro[:, None]
    pronto('plant', 'Planta_Carnivora', 'planta.jpg', V, T, UV, W, grupos, f, F, (.5, 0.0), [0, 5, 40, 62, 66, 95, 140])


def macio(V, pontos, raio):
    """Peso de cada osso pela distância ao segmento dele."""
    D = np.stack([dist_seg(V, np.array(p, float), np.array(q, float)) for p, q in pontos], 1); return np.exp(-((D - D.min(1, keepdims=True)) / raio) ** 2 * 2)


def tartaruga():
    """Casco e cabeça rígidos, como no original; o pescoço mistura os dois e a ponta das nadadeiras balança com a cabeça."""
    Z = np.load(f'{src}/Tartaruga.npz'); H, T, UV = Z['v'].astype(float), Z['t'], Z['uv'].astype(float)
    _, _, F, _ = carregar(f'{cage}/turtle.txt'); f = F[5]; s = 430.
    a = -np.arctan2(f[[19, 21], 1].mean() - f[[38, 41], 1].mean(), f[[19, 21], 2].mean() - f[[38, 41], 2].mean())
    V = np.stack([H[:, 0] * s, H[:, 1] * s, (H[:, 2] + .15) * s], 1); R = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    V = V @ R.T + [0, 6, -14]
    cab = rampa(H[:, 2], .10, .26) * (1 - rampa(abs(H[:, 0]), .10, .16)); nad = rampa(abs(H[:, 0]), .24, .47) * rampa(H[:, 2], -.12, 0.0) * .45
    w = np.maximum(cab * .45, nad * .8); W = suavizar(np.stack([1 - w, w], 1), T, len(V), 6)
    pronto('turtle', 'Tartaruga', 'tartaruga.jpg', V, T, UV, W, [G(list(range(17, 28)) + list(range(38, 44))), G(sorted(set(range(73)) - set(range(17, 28)) - set(range(38, 50))))], f, F, (.45, 0.0), [0, 3, 5, 8, 10])


def aranha():
    """Abdome, tórax, cabeça e oito pernas de duas partes; as do meio (quatro no modelo novo) seguem as duas do meio do original."""
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    Z = np.load(f'{src}/Aranha.npz'); H, T, UV = Z['v'].astype(float), Z['t'], Z['uv'].astype(float)
    tr, _, F, _ = carregar(f'{cage}/spider.txt'); f = F[0]; s = 255.
    V = H * s + [0, 36 + .228 * s, 7]
    corpo0 = set([0, 1, 2, 12, 13, 14, *range(18, 25), 28, 29, *range(33, 37), *range(43, 55), *range(59, 74), *range(80, 92), *range(55, 59)])
    pes = {(-1, 0): [9, 10, 11], (1, 0): [6, 7, 8], (-1, 1): [40, 41, 42], (1, 1): [15, 16, 17], (-1, 2): [3, 4, 5], (1, 2): [30, 31, 32]}
    torax = [i for i in corpo0 if abs(f[i, 0]) < 22 and f[i, 2] < 50]; cabeca = [i for i in range(119) if abs(f[i, 0]) < 33 and f[i, 2] > 50]
    grupos = [G(list(range(92, 106)) + list(range(111, 119))), G(torax), G(cabeca)]; indice = {}
    for k, pe in pes.items():
        c = f[pe].mean(0); meus = [i for i in corpo0 if f[i, 0] * k[0] > 38 and min(pes, key=lambda q: (q[0] != k[0], abs(f[pes[q]].mean(0)[2] - f[i, 2] + (0 if q[1] else 12)))) == k]
        indice[k] = len(grupos); grupos += [G(meus + torax), G(meus + pe)]
    n = len(V); fora = np.nonzero(abs(H[:, 0]) > .105)[0]; m = np.zeros(n, bool); m[fora] = True
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]]]); e = e[m[e].all(1)]
    l = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), False)[1]
    W = np.zeros((n, len(grupos))); W[:, 0] = 1 - rampa(H[:, 2], -.15, -.09); W[:, 2] = rampa(H[:, 2], .10, .17); W[:, 1] = 1 - W[:, 0] - W[:, 2]; pernas = []
    for q in np.unique(l[fora]):
        i = np.nonzero(l == q)[0]
        if len(i) > 50 and abs(H[i, 0]).max() > .28: pernas.append((np.sign(H[i, 0].mean()), H[i[abs(H[i, 0]).argmax()], 2], i))
    for lado in (-1, 1):
        for ordem, (_, _, i) in enumerate(sorted([p for p in pernas if p[0] == lado], key=lambda p: -p[1])):
            b = indice[(lado, [0, 1, 1, 2][min(ordem, 3)])]; j = i[H[i, 1].argmax()]; kx = abs(H[j, 0]); r = rampa(abs(H[i, 0]), kx - .03, kx + .03); h = rampa(abs(H[i, 0]), .105, .15)
            W[i] *= (1 - h)[:, None]; W[i, b] += h * (1 - r); W[i, b + 1] += h * r
    print('pernas', len(pernas)); W = suavizar(W, T, n, 3)
    pronto('spider', 'Aranha', 'aranha.jpg', V, T, UV, W, grupos, f, F, (.45, 0.0), [0, 2, 4, 6, 8, 12])


def foca():
    Z = np.load(f'{src}/Foca.npz'); H, T, UV = Z['v'].astype(float), Z['t'], Z['uv'].astype(float)
    _, _, F, _ = carregar(f'{cage}/seal.txt'); f = F[0]; s = 155.
    V = np.stack([H[:, 0] * s, (H[:, 1] - H[:, 1].min()) * s * .92 - 2, H[:, 2] * s - 6], 1)
    cab, peito, meio, quadril, rabo = [20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 37, 38], [6, 7, 8, 9, 10, 19, 20, 21, 23], [17, 18, 19, 35, 36, 5, 12, 6, 10], [39, 40, 41, 42, 43, 31, 33], [30, 31, 32, 33, 34]
    W = np.zeros((len(V), 7)); lado = [V[:, 0] > 0, V[:, 0] < 0]
    W[:, :5] = macio(V, [((0, 82, 32), (0, 72, 62)), ((0, 26, 34), (0, 60, 28)), ((0, 18, 12), (0, 20, -8)), ((0, 18, -22), (0, 18, -48)), ((0, 4, -64), (0, 4, -78))], 16)
    W = W / W.sum(1, keepdims=True); frente = rampa(abs(V[:, 0]), 20, 32) * rampa(V[:, 2], -14, 0) * (1 - rampa(V[:, 1], 22, 34))
    W[:, :5] *= (1 - frente)[:, None]; W[:, 5] = frente * lado[0]; W[:, 6] = frente * lado[1]
    pronto('seal', 'Foca', 'foca.jpg', V, T, UV, suavizar(W, T, len(V), 8), [G(cab), G(peito), G(meio), G(quadril), G(rabo), G([0, 1, 2, 3, 4, 5]), G([11, 12, 13, 14, 15, 16])], f, F, (.38, 0.0), [0, 4, 8, 12, 16, 20, 24])


def urso():
    """O original é uma peça parada (deitada na neve): o novo fica no mesmo lugar, com o mesmo comprimento."""
    Z = np.load(f'{src}/Urso_Polar_Gigante.npz'); H, T, UV = Z['v'].astype(float), Z['t'], Z['uv'].astype(float)
    _, _, F, _ = carregar(f'{cage}/bear.txt'); f = F[0]; s = 600.
    V = np.stack([H[:, 0] * s + 60, (H[:, 1] - H[:, 1].min()) * s, H[:, 2] * s + 200], 1)
    pronto('bear', 'Urso_Polar_Gigante', 'urso.jpg', V, T, UV, np.ones((len(V), 1)), [G(range(len(f)))], f, F, (.6, 0.0), [0])


def maquina():
    """Máquina de salvar: a TV é parte do cenário; o modelo novo cobre a peça antiga e a linha verde do jogo continua na tela."""
    Z = np.load(f'{src}/Maquina_Salvar.npz'); H, T, UV = Z['v'].astype(float), Z['t'], Z['uv'].astype(float)
    _, _, F, _ = carregar(f'{cage}/scan.txt'); f = F[0]; y = (H[:, 1] - H[:, 1].min()) / np.ptp(H[:, 1])
    V = np.stack([-np.sign(H[:, 0]) * np.interp(abs(H[:, 0]), [0, .30, .36, .47], [0, 850, 1035, 1135]), y * 1865 - 1112, -(H[:, 2] - H[:, 2].min()) / np.ptp(H[:, 2]) * 590 + 340], 1)
    pronto('scan', 'Maquina_Salvar', 'maquina.jpg', V, T, UV, np.ones((len(V), 1)), [[]], f, F, (.35, 0.0), [])


def torcida():
    """Torcida e caranguejos à beira da pista (renaissance/ren_torcida.c move os braços e as garras). Ossos: 0 corpo, 1 esquerdo, 2 direito."""
    for nome, hd, alt in (('torc_tatu', 'NPC_Tatu_Torcedor', 230.), ('torc_caranguejo', 'Caranguejo', 120.), ('torc_papagaio', 'NPC_Papagaio_Torcedor', 230.), ('torc_pedra', 'Cabeca_Pedra_Gigante', 900.)):
        if not os.path.exists(f'{src}/{hd}.npz'): continue
        Z = np.load(f'{src}/{hd}.npz'); H, T, UV = Z['v'].astype(float), Z['t'], Z['uv'].astype(float); s = alt / np.ptp(H[:, 1]); x = abs(H[:, 0])
        b = rampa(x, .22, .28) * rampa(H[:, 1], -.13, -.07) if 'caranguejo' in nome else rampa(x, .155, .205) * rampa(H[:, 1], -.24, -.20) * (1 - rampa(H[:, 1], .14, .18)) * rampa(H[:, 2], -.10, -.06)
        if nome == 'torc_pedra': b = b * 0
        W = suavizar(np.stack([1 - b, b * (H[:, 0] > 0), b * (H[:, 0] < 0)], 1), T, len(H), 3)
        V = np.stack([H[:, 0], H[:, 1] - H[:, 1].min(), H[:, 2]], 1) * s; ref = np.zeros((1, 3))
        pronto(nome, hd, nome + '.jpg', V, T, UV, W, [[], [], []], ref, [ref], (.6, 0.0), [])


def marcos():
    """Marcos das áreas da Aventura, presos ao modelo da máquina de salvar de cada área (scan_<nível>.rcg): mamute (28) e gárgulas (29).
    Textura: máquina na metade esquerda, marco na direita. Lugares em unidades do modelo da máquina: (x, y, z, giro, altura)."""
    M = np.load(f'{src}/Maquina_Salvar.npz'); H = M['v'].astype(float); y = (H[:, 1] - H[:, 1].min()) / np.ptp(H[:, 1]); _, _, F, _ = carregar(f'{cage}/scan.txt')
    base = np.stack([-np.sign(H[:, 0]) * np.interp(abs(H[:, 0]), [0, .30, .36, .47], [0, 850, 1035, 1135]), y * 1865 - 1112, -(H[:, 2] - H[:, 2].min()) / np.ptp(H[:, 2]) * 590 + 340], 1)
    for nivel, hd, lugares in LUGARES:
        if not os.path.exists(f'{src}/{hd}.npz'): continue
        Z = np.load(f'{src}/{hd}.npz'); G0 = Z['v'].astype(float); V = [base]; T = [M['t']]; U = [M['uv'].astype(float) * [.5, 1]]; n = len(base)
        for (x, yy, z, giro, alt) in lugares:
            s = alt / np.ptp(G0[:, 1]); a = np.radians(giro); X, Zz = G0[:, 0], G0[:, 2]
            V.append(np.stack([(X * np.cos(a) + Zz * np.sin(a)) * s + x, (G0[:, 1] - G0[:, 1].min()) * s + yy, (Zz * np.cos(a) - X * np.sin(a)) * s + z], 1)); T.append(Z['t'] + n); U.append(Z['uv'].astype(float) * [.5, 1] + [.5, 0]); n += len(G0)
        im = np.hstack([cv2.resize(cv2.imread(f'{src}/{q}.png'), (2048, 2048), interpolation=cv2.INTER_AREA) for q in ('Maquina_Salvar', hd)]); cv2.imwrite(f'{out}/marco_{nivel}.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 92])
        V, T, U = np.concatenate(V), np.concatenate(T), np.concatenate(U); v, t, uv, org = soldar_uv(V, T, U)
        gravar(f'{out}/scan_{nivel}.rcg', f'marco_{nivel}.jpg', v, normais(v, t), uv * [1, -1] + [0, 1], t, np.ones((len(v), 1)), [[]], F[0], (.55, 0.0)); print('scan', nivel, len(v), len(t))


LUGARES = [(25, 'Cristais_Gigantes', [(1950, -430, 100, -25, 950), (-1950, -430, 100, 25, 950)]), (28, 'Mamute_Congelado', [(1820, -1112, 380, -40, 1400)]), (29, 'Gargula_Pedra', [(1500, -1112, 420, -20, 950), (-1500, -1112, 420, 20, 950)])]

if 'marcos' in quais: marcos()
if 'tatu' in quais: tatu()
if 'planta' in quais: planta()
if 'tartaruga' in quais: tartaruga()
if 'aranha' in quais: aranha()
if 'foca' in quais: foca()
if 'urso' in quais: urso()
if 'maquina' in quais: maquina()
if 'torcida' in quais: torcida()
