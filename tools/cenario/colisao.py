#!/usr/bin/env python3
# Colisão: confere cada objeto sólido que construímos contra a colisão original e a área onde o kart chega.
# alcance(nn): células (20 x 20 unidades, com altura) a que o kart chega a partir da rota, sem atravessar
# as paredes do jogo (blocos com colisão). sobra(...): pontos dos sólidos novos dentro do corpo do kart nessas células.
import json, os, sys
import numpy as np
from scipy import sparse, ndimage
from scipy.spatial import cKDTree
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")); CEL = 20.0
TRI = [(0, 4, 5), (4, 6, 5), (4, 1, 6), (1, 7, 6), (5, 6, 2), (6, 8, 2), (6, 7, 8), (7, 3, 8)]           # os 8 triângulos do bloco (COLL_TestTriangles)
def nivel(nn):
    d = os.path.join(ROOT, "local_data/levels/lvl%02d" % nn); J = json.load(open(d + ".json")); V = np.array([[float(x) for x in l.split()[1:4]] for l in open(d + ".obj") if l.startswith("v ")])
    b = [x for x in J["blocks"] if x["flags"] & 0x3000 and not x["flags"] & 0x10]; idx = np.array([x["idx"] for x in b]); fl = np.array([x["flags"] for x in b]); ids = np.array([J["blocks"].index(x) for x in b]) if len(b) < 0 else np.array([k for k, x in enumerate(J["blocks"]) if x["flags"] & 0x3000 and not x["flags"] & 0x10])
    T = np.concatenate([idx[:, list(t)] for t in TRI]); return V, T, np.tile(fl, 8), np.tile(ids, 8), J
def amostra(P, passo):
    """pontos sobre triângulos [n,3,3] com espaçamento menor que passo; devolve pontos e dono"""
    L = np.stack([np.linalg.norm(P[:, i] - P[:, (i + 1) % 3], axis=1) for i in range(3)], 1).max(1); k = np.clip(np.ceil(L / passo).astype(int), 1, 400); out, dono = [], []
    for n in np.unique(k):
        q = np.nonzero(k == n)[0]; i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1)); m = i + j <= n; w = np.stack([i[m], j[m], n - i[m] - j[m]], 1) / n
        for z in range(0, len(q), 20000): out.append(np.einsum("ab,cbd->cad", w, P[q[z:z + 20000]]).reshape(-1, 3)); dono.append(np.repeat(q[z:z + 20000], len(w)))
    return np.concatenate(out), np.concatenate(dono)
class Alcance:
    def __init__(s, nn, sementes=None):
        V, T, fl, ids, J = nivel(nn); P = V[T]; n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); L = np.linalg.norm(n, axis=1); ok = L > 1e-3; P, fl, n, ids = P[ok], fl[ok], n[ok] / L[ok, None], ids[ok]; ny = np.abs(n[:, 1])
        s.o = P.reshape(-1, 3).min(0) - 200; s.nx, s.nz = (np.ceil((P.reshape(-1, 3).max(0) - s.o) / CEL).astype(int) + 12)[[0, 2]]; s.P, s.ny, s.fl, s.ids = P, ny, fl, ids
        chao = ny > .5; g, dono = amostra(P[chao], 9); w, _ = amostra(P[ny <= .6], 9)
        c = s.cel(g); u, inv = np.unique(np.stack([c, np.round(g[:, 1] / 12).astype(int)], 1), axis=0, return_inverse=True); y = np.bincount(inv.ravel(), g[:, 1]) / np.bincount(inv.ravel())
        o = np.lexsort((y, u[:, 0])); c, y = u[o, 0], y[o]; novo = np.r_[True, (np.diff(c) != 0) | (np.diff(y) > 40)]; k = np.cumsum(novo) - 1; s.c = c[novo]; s.y = np.maximum.reduceat(y, np.nonzero(novo)[0])        # um nó por andar
        ter = np.array([x['terrain'] for x in J['blocks']])[ids[chao]]; dirige = ((fl[chao] & 0x1000) != 0) & ~((ter == 4) & (P[chao][:, :, 1].mean(1) < -60)); s.solo = np.zeros(len(s.c), bool); no = np.searchsorted(s.c, s.cel(g)); q = dirige[dono]
        for a in range(6):                                                                                       # nó dirigível: tem piso do jogo (0x1000) naquela altura
            j = np.minimum(no + a, len(s.c) - 1); m = q & (s.c[j] == s.cel(g)) & (np.abs(s.y[j] - g[:, 1]) < 30); s.solo[j[m]] = True
        s.par = {}; s.altw = (w[:, 1] / CEL).astype(int) if False else np.floor((w[:, 1] - s.o[1]) / CEL).astype(int); H = s.altw.max() + 12; s.H = H; s.W = np.zeros((s.nx * s.nz, H), bool); s.W[s.cel(w), s.altw] = True
        src, dst = [], []; ini = np.searchsorted(s.c, np.arange(s.nx * s.nz)); fim = np.searchsorted(s.c, np.arange(s.nx * s.nz), "right")
        for d in (1, -1, s.nx, -s.nx):
            for a in range(4):                                                                                   # até 4 andares por célula
                alvo = s.c + d; ok = (alvo >= 0) & (alvo < s.nx * s.nz); j = np.where(ok, ini[np.clip(alvo, 0, s.nx * s.nz - 1)] + a, 0); ok &= j < fim[np.clip(alvo, 0, s.nx * s.nz - 1)]; i = np.nonzero(ok)[0]; j = j[i]; sobe = s.y[j] <= s.y[i] + np.where(s.solo[j], 60, 10); sobe &= s.solo[j] | (s.y[j] > -60); i, j = i[sobe], j[sobe]
                topo = np.maximum(s.y[i], s.y[j]); livre = ~(s.parede(s.c[i], topo) | s.parede(s.c[j], topo)); src.append(i[livre]); dst.append(j[livre])
        src, dst = np.concatenate(src), np.concatenate(dst); N = len(s.c); G = sparse.csr_matrix((np.ones(len(src), "i1"), (src, dst)), (N, N))
        rota = np.loadtxt(os.path.join(ROOT, "local_data/levels/lvl%02d_rota.txt" % nn), int)[:, 1:4].astype(float) if sementes is None else sementes; t = cKDTree(s.pos()); d, i = t.query(rota); s.vivo = np.zeros(N, bool); fila = np.unique(i[d < 250]); s.vivo[fila] = True
        while len(fila): v = np.unique(G[fila].indices); fila = v[~s.vivo[v]]; s.vivo[fila] = True
        s.ini, s.fim = ini, fim
    def cel(s, p): q = np.floor((p[:, [0, 2]] - s.o[[0, 2]]) / CEL).astype(int); return np.where((q >= 0).all(1) & (q[:, 0] < s.nx) & (q[:, 1] < s.nz), q[:, 1] * s.nx + q[:, 0], -1)
    def pos(s): return np.stack([(s.c % s.nx + .5) * CEL + s.o[0], s.y, (s.c // s.nx + .5) * CEL + s.o[2]], 1)
    def parede(s, c, y):
        r = np.zeros(len(c), bool)
        for h in (35, 55, 75): r |= s.W[c, np.clip(np.floor((y + h - s.o[1]) / CEL).astype(int), 0, s.H - 1)]
        return r
    def fundo(s):
        """para cada nó vivo, distância (plano) até a célula mais próxima onde o kart não chega à mesma altura"""
        m = np.zeros(s.nx * s.nz, bool); m[s.c[s.vivo]] = True; d = ndimage.distance_transform_edt(m.reshape(s.nz, s.nx)) * CEL
        return d.ravel()
    def dentro(s, p, baixo=30., alto=110.):
        """altura do chão alcançável sob cada ponto que esteja no corpo de um kart ali; nan = fora"""
        c = s.cel(p); r = np.full(len(p), np.nan)
        for a in range(4):
            j = s.ini[np.maximum(c, 0)] + a; ok = (c >= 0) & (j < s.fim[np.maximum(c, 0)]); j = np.where(ok, j, 0); h = p[:, 1] - s.y[j]; ok &= s.vivo[j] & (h > baixo) & (h < alto); r[ok] = s.y[j[ok]]
        return r

# ---------------------------------------------------------------- ajuste do que construímos
FOLGA = 20.0                                                                                                    # quanto um sólido pode passar da parede original (o centro do kart para a 25 dela)
OBJETOS = ("pedras", "pedras_praia", "pedras_mar", "seixos", "palmeira", "cerca", "concha")                        # uma peça = um objeto: anda inteiro
class Conferidor:
    def __init__(s, nn):
        s.A = A = Alcance(nn); w, _ = amostra(A.P[(A.ny <= .6) | ((A.fl & 0x1000) == 0)], 10); s.w = w; s.t = cKDTree(w); s.F, ix = ndimage.distance_transform_edt(s.vivos(), return_indices=True); s.F *= CEL; s.ix = ix
    def vivos(s): m = np.zeros(s.A.nx * s.A.nz, bool); m[s.A.c[s.A.vivo]] = True; return m.reshape(s.A.nz, s.A.nx)
    def invade(s, p, baixo=30., alto=110.):
        """quanto cada ponto passa da parede original para dentro da área do kart, e o vetor plano de volta até ela"""
        g = s.A.dentro(p, baixo, alto); m = np.nonzero(~np.isnan(g))[0]; d = np.zeros(len(p)); v = np.zeros((len(p), 3))
        if len(m):
            q = p[m]; dw, i = s.t.query(q, workers=4); vw = s.w[i] - q; c = s.A.cel(q); f = s.F.ravel()[c]; iz, ixx = s.ix[0].ravel()[c], s.ix[1].ravel()[c]
            vf = np.stack([(ixx + .5) * CEL + s.A.o[0] - q[:, 0], 0 * f, (iz + .5) * CEL + s.A.o[2] - q[:, 2]], 1); u = f < dw; d[m] = np.where(u, f, dw); v[m] = np.where(u[:, None], vf, vw)
        v[:, 1] = 0; return d, v
def colunas(C, base, out, inv, maximo=900.):
    """barrancos: até onde cada coluna da borda pode avançar sem entrar num chão mais baixo onde o kart anda"""
    cap = np.full(len(base), maximo); A = C.A
    for t in np.arange(maximo, -71, -10.):
        q = base + out * t; c = A.cel(q); vivo = np.zeros(len(q), bool)
        for a in range(4): j = A.ini[np.maximum(c, 0)] + a; ok = (c >= 0) & (j < A.fim[np.maximum(c, 0)]); j = np.where(ok, j, 0); h = base[:, 1] - A.y[j]; vivo |= ok & A.vivo[j] & (h > 35) & (h < 800)
        cap[vivo] = t - 30
    cap = np.maximum(cap, -70); L = np.linalg.norm(base[inv[:, 0]] - base[inv[:, 1]], axis=1) * .6
    for _ in range(60): a = cap.copy(); np.minimum.at(a, inv[:, 0], cap[inv[:, 1]] + L); np.minimum.at(a, inv[:, 1], cap[inv[:, 0]] + L); cap = a
    return cap
def ajustar(C, partes, movido=None):
    """recua o que invade a área do kart; devolve a lista do que precisa de colisor. Só posições mudam (a luz calculada por vértice continua valendo)."""
    colisor, n, m0, falta = [], 0, 0., 0
    for k, d in enumerate(partes):
        if d["kind"] != 0: continue
        nome = d["name"]
        if nome in OBJETOS:
            p0 = d["p"].astype(float); p = p0.copy(); tam = np.ptp(p0, 0)[[0, 2]].max()
            L = 8. if nome == "cerca" else 14.                                                                      # o centro do kart encosta a 25 da parede
            for _ in range(30):
                e, v = C.invade(amostra(p[d["f"]], 14)[0]); i = np.argmax(e)
                if e[i] <= L + 2: break
                p = p + v[i] / (np.linalg.norm(v[i]) + 1e-6) * (e[i] - L + 2)
            anda = np.linalg.norm((p - p0)[0])
            if e[i] <= FOLGA and anda < max(150, tam): 
                if anda: d["p"] = p.astype(np.float32); n += 1; m0 = max(m0, anda)
            else: colisor.append(k)
        elif nome in ("rocha", "topo", "pe"):
            p = d["p"].astype(float); f = d["f"]; tot = np.zeros_like(p)
            for _ in range(4):
                e, v = C.invade(p); r = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-6) * np.maximum(e - FOLGA + 4, 0)[:, None]; ruim = e > FOLGA
                if not ruim.any(): break
                dv = r.copy()
                for _ in range(10):                                                                         # a vizinhança acompanha, sem degrau
                    s0 = np.zeros_like(dv); c0 = np.zeros(len(p))
                    for a, b in ((0, 1), (1, 2), (2, 0)): np.add.at(s0, f[:, a], dv[f[:, b]]); np.add.at(s0, f[:, b], dv[f[:, a]]); np.add.at(c0, f[:, a], 1); np.add.at(c0, f[:, b], 1)
                    dv = np.where(ruim[:, None], r, s0 / np.maximum(c0, 1)[:, None])
                p = p + dv; tot += dv; falta = ruim.sum()
            d["p"] = p.astype(np.float32); print("colisão: %s, %d vértices recuados, máx %.0f" % (nome, (np.linalg.norm(tot, axis=1) > 1).sum(), np.linalg.norm(tot, axis=1).max()))
        elif nome == "barranco":                                                                                    # encosta alta: a borda de cima fica presa à rocha, a de baixo (enterrada) recua
            p = d["p"].astype(float); f = d["f"]; tot = np.zeros(len(p)); vivo = C.A.vivo; C.A.vivo = vivo & C.A.solo      # só onde há piso dirigível
            for _ in range(6):
                q, dono = amostra(p[f], 14); e, v = C.invade(q); r = np.nonzero(e > FOLGA)[0]
                if not len(r): break
                T = p[f[dono[r]]]; alto, baixo = T[:, :, 1].max(1), T[:, :, 1].min(1); w = np.clip((alto - q[r, 1]) / np.maximum(alto - baixo, 1), .2, 1); passo = v[r] / (np.linalg.norm(v[r], axis=1, keepdims=True) + 1e-6) * ((e[r] - FOLGA + 4) / w)[:, None]
                forca = np.zeros(len(p)); vet = np.zeros_like(p)
                for k3 in range(3):
                    a = f[dono[r], k3]; g = (T[:, k3, 1] < q[r, 1] - 40); n1 = np.linalg.norm(passo, axis=1) * g; o = np.argsort(n1); m = n1[o] > forca[a[o]]; forca[a[o][m]] = n1[o][m]; vet[a[o][m]] = passo[o][m]
                chave = np.round(p / 2).astype(int); _, inv = np.unique(chave, axis=0, return_inverse=True); inv = inv.ravel(); melhor = np.full(inv.max() + 1, -1); o = np.argsort(forca); melhor[inv[o]] = o      # vértices no mesmo ponto andam juntos
                p = p + vet[melhor[inv]]; tot = np.maximum(tot, np.linalg.norm(p - d["p"], axis=1))
            C.A.vivo = vivo
            if tot.max() > 0: d["p"] = p.astype(np.float32); print("colisão: barranco, %d vértices da base recuados, máx %.0f, sobra %d" % ((tot > 1).sum(), tot.max(), len(r)))
    print("colisão: %d objetos recuados até a parede (máx %.0f); %d ficam no caminho do kart e ganham colisor" % (n, m0, len(colisor))); return colisor
def gravar_colisores(C, partes, soltos, arq, nn):
    """colisores.txt: 'x0 z0 x1 z1 raio ybaixo yalto nome' (segmento com raio, em pé). Placas e estacas do cais: já existiam sem colisão no original."""
    L = []; nomes = np.array([d["name"] for d in partes])
    def seg(p, nome):
        """segmento + raio que melhor cobre a planta de um conjunto de pontos à altura do kart"""
        q = p[:, [0, 2]]; c = q.mean(0); _, _, vt = np.linalg.svd(q - c, full_matrices=False); a = (q - c) @ vt[0]; b = (q - c) @ vt[1]; r = max((b.max() - b.min()) / 2, 6); m = c + vt[1] * (b.max() + b.min()) / 2; h = max((a.max() - a.min()) / 2 - r, 0); k = (a.max() + a.min()) / 2; e0, e1 = m + vt[0] * (k - h), m + vt[0] * (k + h)
        L.append("%.0f %.0f %.0f %.0f %.0f %.0f %.0f %s" % (*e0, *e1, r, p[:, 1].min() - 20, p[:, 1].max(), nome))
    for k in soltos: seg(partes[k]["p"].astype(float), nomes[k])
    # placas: juntar as peças de cada uma; vigas do cais: cada poste
    for grupo in ("placa", "viga"):
        ks = np.nonzero(nomes == grupo)[0]; cen = np.array([partes[k]["p"].mean(0) for k in ks]); feito = np.zeros(len(ks), bool)
        for i in range(len(ks)):
            if feito[i]: continue
            if grupo == "viga":
                feito[i] = True; p = partes[ks[i]]["p"].astype(float); f = partes[ks[i]]["f"]; pt, _ = amostra(p[f], 14)
                if np.ptp(p[:, 1]) < 1.5 * np.ptp(p[:, [0, 2]], 0).max(): continue                              # só postes em pé
            else: j = np.linalg.norm((cen - cen[i])[:, [0, 2]], axis=1) < 400; feito |= j; pt = np.concatenate([amostra(partes[k]["p"].astype(float)[partes[k]["f"]], 14)[0] for k in ks[j]])
            e, _ = C.invade(pt, 10., 120.); q = pt[e > FOLGA]
            if len(q) > 20: seg(q, grupo)
    open(arq, "w").write("\n".join(L) + "\n"); print("colisores:", len(L)); print("\n".join("  " + x for x in L)); return L
