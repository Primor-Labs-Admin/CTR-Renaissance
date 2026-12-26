#!/usr/bin/env python3
# Garotas do pódio (tawna1..4) com os modelos do usuário e guarda-sol refeito, seguindo a animação original.
# Uso: garotas.py <malhas de glb_malha.py> <pasta REN_CAGEDUMP> <saída (assets_hd/atores)> [tawnaN]
import os, sys, numpy as np, cv2
from scipy.sparse.csgraph import connected_components
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gaiola import *
src, cage, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
QUEM = {'tawna1': 'Podium_Verde', 'tawna2': 'Podium_Azul', 'tawna3': 'Podium_Roxa', 'tawna4': 'Podium_Branca'}
RQ = 12                                                     # quadro de referência: braços abertos
A = lambda *p: np.array(p, float)
# articulações clássicas aproximadas no quadro 12 (chute inicial; o movimento corrige)
P0 = dict(quadril=A(-8, 100, -2), cintura=A(-11, 117, -4), pesc=A(-16, 150, -5), topo=A(-14, 185, -3), omb_d=A(-25, 143, -4), cot_d=A(-54, 134, 2), pul_d=A(-64, 125, 20), mao_d=A(-72, 121, 32),
          omb_e=A(-3, 146, -7), cot_e=A(15, 157, -18), pul_e=A(38, 168, -26), mao_e=A(49, 168, -26), cox_d=A(-17, 97, -2), joe_d=A(-15, 60, 0), tor_d=A(-13, 18, -1), pe_d=A(-14, 3, 10),
          cox_e=A(-1, 97, -4), joe_e=A(7, 62, -5), tor_e=A(10, 18, -2), pe_e=A(14, 3, 10))
OSSOS = [('bacia', 'quadril', 'cintura'), ('peito', 'cintura', 'pesc'), ('cabeca', 'pesc', 'topo')] + [(n + l, a + l, b + l) for l in ('_d', '_e') for n, a, b in
         (('braco', 'omb', 'cot'), ('ante', 'cot', 'pul'), ('mao', 'pul', 'mao'), ('coxa', 'cox', 'joe'), ('canela', 'joe', 'tor'), ('pe', 'tor', 'pe'))]
IX = {n: i for i, (n, _, _) in enumerate(OSSOS)}
PAI = {'peito': 'bacia', 'cabeca': 'peito', **{f + l: p + (l if p in ('braco', 'ante', 'coxa', 'canela') else '') for l in ('_d', '_e') for f, p in (('braco', 'peito'), ('ante', 'braco'), ('mao', 'ante'), ('coxa', 'bacia'), ('canela', 'coxa'), ('pe', 'canela'))}}

def partes(t, F):
    key = np.round(F[::9].transpose(1, 0, 2).reshape(F.shape[1], -1), 1); _, g = np.unique(key, axis=0, return_inverse=True); g = g.ravel(); tt = g[t]; n = g.max() + 1
    k, l = connected_components(coo_matrix((np.ones(2 * len(tt)), (np.r_[tt[:, 0], tt[:, 1]], np.r_[tt[:, 1], tt[:, 2]])), shape=(n, n)), False); return l[g]

def esqueleto(ref, F, corpo):
    """Reparte os vértices clássicos entre os ossos pelo movimento e acha as articulações que melhor ficam paradas entre dois ossos."""
    J = dict(P0); p = ref[corpo]; FS = F[::3][:, corpo]
    for volta in range(10):
        D = np.stack([dist_seg(p, J[a], J[b]) for _, a, b in OSSOS], 1)
        if volta == 0: own = D.argmin(1)
        RT = []; err = np.zeros((len(p), len(OSSOS)))
        for i in range(len(OSSOS)):
            m = own == i
            if m.sum() < 4: m = D[:, i] <= np.sort(D[:, i])[5]
            rt = [rigido(p[m], f[m]) for f in FS]; RT.append(rt)
            err[:, i] = np.sqrt(np.mean([np.minimum(((p @ R.T + t - f) ** 2).sum(1), 400) for (R, t), f in zip(rt, FS)], 0)) + .3 * D[:, i]
        novo = err.argmin(1); muda = (novo != own).sum(); own = novo
        for n, q in PAI.items():                            # ponto que os dois ossos levam ao mesmo lugar, sem fugir do chute
            a = OSSOS[IX[n]][1]; M = [np.sqrt(.08) * np.eye(3)]; b = [np.sqrt(.08) * P0[a]]
            for (R1, t1), (R2, t2) in zip(RT[IX[n]], RT[IX[q]]): M.append((R1 - R2) / np.sqrt(len(FS))); b.append((t2 - t1) / np.sqrt(len(FS)))
            J[a] = np.linalg.lstsq(np.concatenate(M), np.concatenate(b), rcond=None)[0]
        if not muda: break
    for l in ('_d', '_e'):                                  # pontas: até o fim dos vértices do osso
        for n, a, b in (('mao', 'pul', 'mao'), ('pe', 'tor', 'pe')):
            q = p[own == IX[n + l]]; d = np.linalg.norm(q - J[a + l], axis=1); J[b + l] = q[d >= np.quantile(d, .8)].mean(0)
    e = np.sqrt(np.mean([[((p[own == i] @ R.T + t - f[own == i]) ** 2).sum(1).mean() for (R, t), f in zip(RT[i], FS)] for i in range(len(OSSOS))], 1))
    return J, own, e

def juntas_hd(H):
    """Articulações do modelo novo, medidas nas fatias da malha (as quatro têm a mesma pose de braços abertos)."""
    x, y, z = H.T; J = {}; cab = (y > .24); cz = lambda m, k: np.array([(H[m][:, i].min() + H[m][:, i].max()) / 2 for i in range(3)])[k]
    tr = lambda h, larg: cz((abs(y - h) < .012) & (abs(x) < larg) & (z > -.10), 2)
    J['quadril'] = A(0, -.055, tr(-.04, .08)); J['cintura'] = A(0, .045, tr(.05, .06)); J['pesc'] = A(0, .205, -.05); J['topo'] = A(0, .43, -.03)
    for l, s in (('_d', -1), ('_e', 1)):
        ax = lambda q: cz((x * s > .10) & (y < .20) & (z > -.12) & (y > -.14) & (abs((x * s - .075) * .64 - (y - .165) * .77 - q) < .008) , 2)
        J['omb' + l] = A(.078 * s, .160, ax(.06)); J['cot' + l] = A(.148 * s, .070, ax(.115)); J['pul' + l] = A(.212 * s, -.012, ax(.22)); J['mao' + l] = A(.258 * s, -.10, ax(.29))
        fat = lambda h: (lambda m: A((x[m].min() + x[m].max()) / 2, h, (z[m].min() + z[m].max()) / 2))((abs(y - h) < .01) & (x * s > .008) & (abs(x) < .13) & (z > -.10))
        J['cox' + l] = fat(-.15) * A(.85, 0, 1) + A(0, -.085, 0); J['joe' + l] = fat(-.25); J['tor' + l] = fat(-.40); p = (y < -.43) & (x * s > 0); J['pe' + l] = A(x[p].mean(), -.45, np.quantile(z[p], .97))
    return J

def corpo_hd(H, T, Jh, Jc, esc):
    x, y, z = H.T; n = len(H); D = np.stack([dist_seg(H, Jh[a], Jh[b]) for _, a, b in OSSOS], 1); W = np.zeros((n, len(OSSOS)))
    rabo = (y < .07) & (y > -.2) & (z < np.where(y > -.13, -.095, -.085)) & (x > -.03)
    cab = (y > .235) | ((D[:, IX['cabeca']] > .03) & (y > .13) & ((z > .055) | (z < -.105)))
    s = np.sign(x); braco = (abs(x) > .085 + np.clip((.12 - y) * .25, 0, .06)) & (y < .20) & (y > -.14) & ~cab & ~rabo
    braco &= np.minimum(D[:, IX['braco_d']:IX['mao_d'] + 1].min(1), D[:, IX['braco_e']:IX['mao_e'] + 1].min(1)) < .055
    braco |= (abs(x) > .165) & (y < .15) & ~cab & ~rabo       # dedos
    perna = (y < -.10) & ~braco & ~rabo
    def poe(m, nomes):
        i = [IX[q] for q in nomes]; W[np.ix_(m, i)] = np.eye(len(i))[D[np.ix_(m, i)].argmin(1)]
    poe(cab, ['cabeca']); poe(rabo & ~cab, ['bacia']); poe(~cab & ~rabo & ~braco & ~perna, ['bacia', 'peito'])
    for l, k in (('_d', -1), ('_e', 1)):
        poe(braco & (s == k), ['braco' + l, 'ante' + l, 'mao' + l]); poe(perna & ((s == k) | ((s == 0) & (k == 1))), ['coxa' + l, 'canela' + l, 'pe' + l])
    W = suavizar(W, T, n, 9); V = np.zeros_like(H)
    gira = {}
    lado = Jc['omb_e'] - Jc['omb_d']; bl = Jc['cox_e'] - Jc['cox_d']
    def eixos(up, lat): up = up / np.linalg.norm(up); lat = lat - up * (lat @ up); lat /= np.linalg.norm(lat); return np.stack([lat, up, np.cross(lat, up)], 1)
    gira['peito'] = eixos(Jc['pesc'] - Jc['cintura'], lado); gira['bacia'] = eixos(Jc['cintura'] - Jc['quadril'], bl)
    gira['cabeca'] = Jc['_cabeca']
    for i, (nome, a, b) in enumerate(OSSOS):
        ph, qh, pc, qc = Jh[a], Jh[b], Jc[a], Jc[b]; u = (qh - ph) / np.linalg.norm(qh - ph)
        if nome in gira: R = gira[nome]
        else: base = gira['peito'] if nome[:-2] in ('braco', 'ante', 'mao') else gira['bacia']; R = girar(base @ u, qc - pc) @ base
        k = 1.0 if nome == 'cabeca' or nome[:3] in ('mao', 'pe_') else np.linalg.norm(qc - pc) / np.linalg.norm(qh - ph) / esc
        q = H - ph; al = q @ u; L = np.linalg.norm(qh - ph); d = np.clip(al, 0, L); al2 = d * k + al - d
        V += W[:, i:i + 1] * (((q - al[:, None] * u + al2[:, None] * u) * esc) @ R.T + pc)
    return V, W

def guarda_sol(ref, cano, copa, cores_copa):
    """Cabo reto e copa de oito gomos com varetas, nas medidas da original."""
    p = ref[cano]; c = p.mean(0); e = np.linalg.svd(p - c)[2][0]; q = ref[copa]; e = e if (q.mean(0) - c) @ e > 0 else -e
    a = (p - c) @ e; h = (q - c) @ e; r = np.linalg.norm(q - c - h[:, None] * e, axis=1); R = np.quantile(r, .97); topo = h.max(); borda = np.median(h[r > .85 * R]); base = a.min()
    vr = q[r > .85 * R] - c; vr = vr - (vr @ e)[:, None] * e; f1 = vr[0] / np.linalg.norm(vr[0]); f2 = np.cross(e, f1)
    V, T, C = [], [], []
    def junta(v, t, cor): T.append(np.array(t) + sum(map(len, V))); V.append(v); C.extend([cor] * len(t))
    G = 8; NA = 14; NR = 16
    for g in range(G):
        for face, desl in ((0, 0.), (1, -.9)):
            v = []; t = []
            for i in range(NR + 1):
                for j in range(NA + 1):
                    s = i / NR; w = j / NA; ang = 2 * np.pi * (g + w) / G; mei = np.sin(np.pi * w)
                    rr = R * s * (1 - .055 * mei * s * s) ; hh = borda + (topo - borda) * (1 - s ** 1.8) - 2.6 * mei * s * (1 - s) * 2 + 1.5 * mei * s ** 4
                    v.append(c + e * (hh + desl) + rr * (np.cos(ang) * f1 + np.sin(ang) * f2))
            for i in range(NR):
                for j in range(NA):
                    k = i * (NA + 1) + j; q1, q2 = (k, k + NA + 1, k + 1), (k + 1, k + NA + 1, k + NA + 2); t += [q1, q2] if face == 0 else [q1[::-1], q2[::-1]]
            junta(np.array(v), t, g % 2 if face == 0 else 2 + g % 2)
    def tubo(a, b, ra, rb, cor, n=12):
        d = (b - a) / np.linalg.norm(b - a); x_ = np.cross(d, A(.3, .9, .2)); x_ /= np.linalg.norm(x_); y_ = np.cross(d, x_); w = np.arange(n) * 2 * np.pi / n; o = np.cos(w)[:, None] * x_ + np.sin(w)[:, None] * y_
        v = np.r_[a + ra * o, b + rb * o, [a], [b]]; t = []
        for i in range(n): k = (i + 1) % n; t += [(i, k, n + i), (k, n + k, n + i), (k, i, 2 * n), (n + i, n + k, 2 * n + 1)]
        junta(v, t, cor)
    tubo(c + e * base, c + e * (topo + 1), 1.15, 1.0, 4); tubo(c + e * (base - .5), c + e * (base + 9), 1.7, 1.7, 5); tubo(c + e * (topo - .5), c + e * (topo + 7), 1.6, .35, 5)
    for g in range(G):                                       # varetas
        w = 2 * np.pi * g / G; o = np.cos(w) * f1 + np.sin(w) * f2; pr = lambda s: c + e * (borda + (topo - borda) * (1 - s ** 1.8) - 1.3) + o * R * s
        for s in np.arange(0, 1, .125): tubo(pr(s), pr(s + .125), .45, .45, 5, 6)
        tubo(c + e * (topo - 17), pr(.5), .4, .4, 5, 6)
    return np.concatenate(V), np.concatenate(T), np.array(C), (R, topo, borda, base)

def rosto():
    """Para onde a cabeça olha no quadro de referência: olhos (triângulos claros) da tawna1; a animação é a mesma nas quatro."""
    t, c, F, _ = carregar(f'{cage}/tawna1.txt'); r = F[RQ]; m = (c.min(1) > 150) & (r[t][:, :, 1].mean(1) > 145); o = r[np.unique(t[m])]
    lat = np.linalg.svd(o - o.mean(0))[2][0]; lat *= np.sign(lat[0]); N = np.zeros(3)
    for q in t[m]: v = np.cross(r[q[1]] - r[q[0]], r[q[2]] - r[q[0]]); N += v * np.sign(v[2])
    N /= np.linalg.norm(N); N[1] = -.10; N -= lat * (N @ lat); N /= np.linalg.norm(N); return np.stack([lat, np.cross(N, lat), N], 1)
ROSTO = rosto()
for nome, hd in QUEM.items():
    if len(sys.argv) > 4 and nome not in sys.argv[4:]: continue
    t, c, F, _ = carregar(f'{cage}/{nome}.txt'); ref = F[RQ]; lab = partes(t, F)
    cano = copa = None; corpo = np.zeros(len(ref), bool)
    for k in np.unique(lab):
        m = lab == k; b = np.ptp(ref[m], axis=0)
        if b[0] > 160: cano = np.nonzero(m)[0]
        elif b[1] > 150 and ref[m][:, 1].min() > 90: copa = np.nonzero(m)[0]
        else: corpo |= m
    Jc, own, e = esqueleto(ref, F, corpo); ic = np.nonzero(corpo)[0]
    Jc['_cabeca'] = ROSTO
    Z = np.load(f'{src}/{hd}.npz'); H, T, UV = Z['v'].astype(float), Z['t'], Z['uv'].astype(float); Jh = juntas_hd(H); esc = 172.0
    V, W = corpo_hd(H, T, Jh, Jc, esc)
    print(nome, 'ossos', {n: int((own == i).sum()) for n, i in IX.items()}, 'erro', e.round(1).max(), ); print({k: v.round() for k, v in Jc.items() if k[0] != '_'})
    # textura: cores lisas do guarda-sol em quadradinhos livres
    im = cv2.resize(cv2.imread(f'{src}/{hd}.png'), (4096, 4096), interpolation=cv2.INTER_AREA); m = np.zeros((1024, 1024), np.uint8)
    for q in (UV * [1024, -1024] + [0, 1024]).astype(np.int32): cv2.fillConvexPoly(m, q, 255)
    m = cv2.copyMakeBorder(cv2.dilate(m, np.ones((3, 3))), 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=255); tq = np.isin(t[:, 0], copa); cc = c[tq]; claro = cc.max(1) > 60; cc = cc[claro]
    _, g_, ce = cv2.kmeans(cc.astype(np.float32) / 1, 2, None, (3, 50, .1), 5, cv2.KMEANS_PP_CENTERS); ce = ce * np.minimum(1.25, 235 / ce.max(1, keepdims=True)); cores = [ce[0], ce[1], ce[0] * .55, ce[1] * .55, A(228, 226, 220), A(196, 160, 82)]; puv = []
    for q in cores:
        dt = cv2.distanceTransform(255 - m, cv2.DIST_L2, 5); cy, cx = np.unravel_index(dt.argmax(), dt.shape); rr = int(min(dt.max() * .7, 14)); cv2.rectangle(im, ((cx - 1 - rr) * 4, (cy - 1 - rr) * 4), ((cx - 1 + rr) * 4, (cy - 1 + rr) * 4), tuple(float(z) for z in q[::-1]), -1); cv2.rectangle(m, (cx - rr, cy - rr), (cx + rr, cy + rr), 255, -1); puv.append(((cx - 1) / 1024, 1 - (cy - 1) / 1024))
    print('cores', [q.round().tolist() for q in cores], 'folga', rr); cv2.imwrite(f'{out}/{hd.lower()}.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 92])
    PV, PT, PC, med = guarda_sol(ref, cano, copa, None); print('guarda-sol', np.round(med))
    nb = len(OSSOS); W = np.c_[W, np.zeros((len(W), 1))]; v, tt, uv, org = soldar_uv(V, T, UV); w = np.maximum(W[org], 0); w /= w.sum(1, keepdims=True)
    pv, pt, puvs, _ = soldar_uv(PV, PT, np.array(puv)[PC][:, None].repeat(3, 1)); pw = np.zeros((len(pv), nb + 1)); pw[:, nb] = 1
    n = np.r_[normais(v, tt), normais(pv, pt, 1e-6)]
    gr = [[(int(ic[q]), 1.0) for q in np.nonzero(own == i)[0]] for i in range(nb)] + [[(int(q), 1.0) for q in np.r_[cano, copa]]]
    v = np.r_[v, pv]; w = np.r_[w, pw]; tt = np.r_[tt, pt + len(org)]; uv = np.r_[uv, puvs] * [1, -1] + [0, 1]
    gravar(f'{out}/{nome}.rcg', hd.lower() + '.jpg', v, n, uv, tt, w, gr, ref, (.6, 0.0)); print(nome, len(v), len(tt))
    np.savez(f'{src}/conf_{nome}.npz', V=v, T=tt, W=w, uv=uv, ref=ref, g=np.array([(b, i) for b, q in enumerate(gr) for i, _ in q]))
