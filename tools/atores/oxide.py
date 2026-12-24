#!/usr/bin/env python3
# Oxide da abertura (dentro da nave) com o modelo do usuário.
# Uso: oxide.py <pasta com base.npz/base.png (exportar_malha.py)> <pasta REN_CAGEDUMP> <assets_hd/atores>
import os, sys
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gaiola import *

src, cage, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
Z = np.load(src + '/base.npz'); T0 = Z['t']; UV0 = Z['uv'].astype(float)
H = Z['v'].astype(float)[:, [1, 2, 0]]          # espaço do jogo: frente -X, cima +Y, lado Z
A = np.array
mir = lambda p, s: A([p[0], p[1], s * p[2]], float)
C = 17.0                                        # meio do corpo clássico em Z

# ossos: nome, (a, b) no modelo, (a, b) na cena, escala transversal
B = []
def osso(n, a, b, c, d, s): B.append((n, A(a, float), A(b, float), A(c, float), A(d, float), s))
osso('quadril', (.15, -.20, 0), (.14, -.06, 0), (-8, 108, C), (-52, 218, C), 760)
osso('peito', (.14, -.06, 0), (.15, .095, 0), (-52, 218, C), (-108, 335, C), 760)
for s, n in ((1, 'e'), (-1, 'd')):
    lado = lambda x, y, z: (x, y, C + s * z)
    osso('braco_' + n, mir((.155, .02, .105), s), mir((.18, -.07, .196), s), lado(-92, 290, 62), lado(-118, 222, 104), 760)
    osso('antebraco_' + n, mir((.18, -.07, .196), s), mir((.13, -.155, .27), s), lado(-118, 222, 104), lado(-202, 140, 122), 800)
    osso('mao_' + n, mir((.13, -.155, .27), s), mir((.08, -.26, .33), s), lado(-202, 140, 122), lado(-308, 136, 108), 800)
P = [('i_e', 1, (.11, -.23, .055), (.042, -.31, .088), (.061, -.42, .078), (-.06, -.455, .115), (-25, 104, 70), (-125, 84, 92), (-138, -20, 70), (-222, -44, 88)),
     ('i_d', -1, (.11, -.23, .055), (.042, -.31, .088), (.061, -.42, .078), (-.06, -.455, .115), (-25, 104, -36), (-125, 84, -58), (-138, -20, -36), (-222, -44, -54)),
     ('o_e', 1, (.15, -.23, .08), (.185, -.305, .155), (.209, -.42, .14), (.15, -.455, .22), (5, 104, 90), (-82, 78, 186), (-84, -38, 214), (-160, -58, 290)),
     ('o_d', -1, (.15, -.23, .08), (.185, -.305, .155), (.209, -.42, .14), (.15, -.455, .22), (5, 104, -56), (-82, 78, -152), (-84, -38, -180), (-160, -58, -256))]
for n, s, a, b, c, d, a2, b2, c2, d2 in P:
    osso('coxa_' + n, mir(a, s), mir(b, s), a2, b2, 760); osso('canela_' + n, mir(b, s), mir(c, s), b2, c2, 760); osso('pe_' + n, mir(c, s), mir(d, s), c2, d2, 760)
nome = [b[0] for b in B]; IX = {n: i for i, n in enumerate(nome)}

# ------------------------------------------------ partes
y, z, x = H[:, 0], H[:, 1], H[:, 2]
cabeca = (z > .105) | ((z > .072) & (abs(x) > .088)) | ((y < .062) & (z > -.03) & (abs(x) < .075))
braco = (abs(x) > .100 + .02 * (z > 0)) & (z < .075) & ((z > -.29) | (abs(x) > .27) & (z > -.31)) & ~((abs(x) < .20) & (z < -.20) & ~((y < .145) & (abs(x) > .125) & (z > -.285)))
perna = (z < -.215) & ~braco
W = np.zeros((len(H), len(B)))
D = np.stack([dist_seg(H, b[1], b[2]) for b in B], 1)
def permite(mask, nomes):
    i = [IX[n] for n in nomes]; d = D[np.ix_(mask, i)]; w = np.zeros_like(d); w[np.arange(len(d)), d.argmin(1)] = 1; W[np.ix_(mask, i)] = w
permite(~braco & ~perna, ['quadril', 'peito'])
for n, s in (('e', 1), ('d', -1)):
    permite(braco & (x * s > 0), ['braco_' + n, 'antebraco_' + n, 'mao_' + n])
    permite(perna & (x * s > 0), [k + q + n for k in ('coxa_', 'canela_', 'pe_') for q in ('i_', 'o_')])
W = suavizar(W, T0, len(H), 14)
V = np.zeros_like(H)
for i, (n, a, b, c, d, s) in enumerate(B):
    u = (b - a) / np.linalg.norm(b - a); R = girar(b - a, d - c)
    q = H - a; al = q @ u; st = np.linalg.norm(d - c) / np.linalg.norm(b - a)
    k = np.clip(al, 0, np.linalg.norm(b - a)); al2 = k * st + (al - k) * s     # estica só entre as juntas
    V += W[:, i:i + 1] * (((q - al[:, None] * u) * s + al2[:, None] * u) @ R.T + c)

# ------------------------------------------------ cabeça: rígida, presa ao pescoço, virada como no quadro 0
ht, hc, hF, _ = carregar(cage + '/introoxidehead.txt'); f0 = hF[0]
r, g, b_ = hc.T
verm = np.unique(ht[(r > 95) & (g < 45) & (b_ < 45)]); vz = f0[verm]
l = vz[vz[:, 2] > np.median(vz[:, 2])].mean(0) - vz[vz[:, 2] < np.median(vz[:, 2])].mean(0); l[1] = 0; l /= np.linalg.norm(l)
Ry = np.stack([A([l[2], 0, -l[0]]), A([0, 1, 0]), l], 1)      # colunas: imagem de X, Y, Z
SC = 640.0; pesc = A([.15, .095, 0]); dst = A([-106, 338, C])
VH = (H - pesc) * SC @ Ry.T + dst
BH = ['cranio', 'sobr_e', 'sobr_d', 'focinho', 'labio_c', 'labio_b', 'tranca_e', 'tranca_d']
WH = np.zeros((len(H), 8)); WH[:, 0] = 1
def poe(m, i): WH[m] = 0; WH[m, i] = 1
eixo = A([-.18, -.095]) / np.hypot(.18, .095)
al = (y - (-.02)) * eixo[0] + (z - .115) * eixo[1]           # distância ao longo do focinho
lat = (z - .115) * eixo[0] * -1 + (y + .02) * eixo[1]
fora = cabeca & (z < .165)
poe(fora & (al > .055), 3)
ponta = al[cabeca].max(); anel = cabeca & (al > ponta - .012)
meio = np.median(lat[anel]); raio = np.hypot(lat - meio, x)
s_ = np.clip((al - (ponta - .075)) / .06, 0, 1) * (cabeca & (z < .165)); s_ = s_ * s_ * (3 - 2 * s_) * .42   # a trompa abre menos que a boca original
u_ = np.clip((lat - meio) / .05 * .5 + .5, 0, 1)
labios = np.stack([s_ * u_, s_ * (1 - u_)], 1)
for s, i in ((1, 6), (-1, 7)): poe(cabeca & (x * s > .088) & (z < .19) & (y > .05), i)
for s, i in ((1, 1), (-1, 2)): poe(cabeca & (x * s > .012) & (abs(x) < .10) & (z > .178) & (z < .235) & (y < -.045), i)
WH = suavizar(WH, T0, len(H), 10)
WH *= 1 - labios.sum(1, keepdims=True); WH[:, 4:6] += labios

# ------------------------------------------------ grupos clássicos
def perto(ref, bones, extra=1.0):
    d = np.stack([dist_seg(ref, b[3], b[4]) for b in bones], 1); return d.argmin(1), d
bt, bc, bF, _ = carregar(cage + '/introoxidebody.txt'); b0 = bF[0]
bi = [i for i, n in enumerate(nome) if n[:5] in ('quadr', 'peito', 'braco', 'anteb', 'mao_e', 'mao_d')]
own, _ = perto(b0, [B[i] for i in bi])
gb = []
for k, i in enumerate(bi):
    m = np.nonzero(own == k)[0]
    print(nome[i], len(m)); gb.append([(int(q), 1.0) for q in m])
marrom = np.unique(ht[(r > 1.6 * g) & (r < 95) & (b_ < 30) & (hF[0][ht][:, :, 1].mean(1) > 395)])
lar = np.unique(ht[(r > 1.35 * g) & (b_ < 35) & (hF[0][ht][:, :, 1].max(1) < 395) & (hF[0][ht][:, :, 0].mean(1) > -200)])
px, py = f0[:, 0], f0[:, 1]; lt = (f0 - dst) @ l
def G(m): return [(int(i), 1.0) for i in np.nonzero(m)[0]]
eh = lambda ix: np.isin(np.arange(len(f0)), ix)
cr = (px > -190) & (py > 395) & ~eh(marrom)
foc = (px < -200) & (py < 372) & (py > 300)
boca = (px < -195) & (py <= 292)
# o lábio de baixo é o que desce quando a boca abre, visto do focinho
desce = np.zeros(len(f0))
for q in range(0, len(hF), 7):
    R, t = rigido(f0[foc], hF[q][foc]); desce = np.minimum(desce, (((hF[q] - t) @ R) - f0)[:, 1])
bx = boca & (desce < np.median(desce[boca])); ci = boca & ~bx
gh = [G(cr), G(eh(marrom) & (lt > 0)), G(eh(marrom) & (lt < 0)), G(foc), G(ci), G(bx), G(eh(lar) & (lt > 0)), G(eh(lar) & (lt < 0))]
print({n: len(q) for n, q in zip(BH, gh)})
print('olhos: clássico', vz.mean(0).round(), 'novo', VH[cabeca & (abs(z - .165) < .01) & (y < -.03)].mean(0).round())

# ------------------------------------------------ assento e textura
tex = cv2.imread(src + '/base.png'); N = tex.shape[0]
m = np.zeros((1024, 1024), np.uint8)
for q in (UV0 * [1024, -1024] + [0, 1024]).astype(np.int32): cv2.fillConvexPoly(m, q, 255)
dt = cv2.distanceTransform(255 - cv2.dilate(m, np.ones((3, 3))), cv2.DIST_L2, 5); cy, cx = np.unravel_index(dt.argmax(), dt.shape); rr = int(dt.max() * .6)
print('área livre da textura', cx, cy, rr)
k = N // 1024; cv2.rectangle(tex, ((cx - rr) * k, (cy - rr) * k), ((cx + rr) * k, (cy + rr) * k), (118, 66, 24), -1)
cv2.rectangle(tex, ((cx - rr) * k, (cy + rr // 2) * k), ((cx + rr) * k, (cy + rr) * k), (14, 10, 22), -1)
cv2.imwrite(out + '/oxide.jpg', tex, [cv2.IMWRITE_JPEG_QUALITY, 92])
prof = [(0, 0), (30, 1), (62, 10), (84, 26), (96, 46), (101, 64), (101, 72), (96, 77), (88, 76), (70, 70), (0, 66)]
S = 64; SV = []; ST = []
for j, (rad, h) in enumerate(prof):
    for i in range(S):
        a = 2 * np.pi * i / S; SV.append((-19 + rad * np.cos(a), h, 1 + rad * 1.36 * np.sin(a)))
for j in range(len(prof) - 1):
    for i in range(S):
        a, b, c, d = j * S + i, j * S + (i + 1) % S, (j + 1) * S + i, (j + 1) * S + (i + 1) % S; ST += [(a, c, b), (b, c, d)]
SV = A(SV); ST = A(ST)
if np.einsum('ij,ij->i', np.cross(SV[ST[:, 1]] - SV[ST[:, 0]], SV[ST[:, 2]] - SV[ST[:, 0]]), SV[ST].mean(1) - A([-19, 45, 1])).sum() < 0: ST = ST[:, ::-1]

# ------------------------------------------------ gravação
# por dentro da trompa: escuro
c_ = H[T0].mean(1); al_ = al[T0].mean(1); n_ = np.cross(H[T0[:, 1]] - H[T0[:, 0]], H[T0[:, 2]] - H[T0[:, 0]])
ex = np.stack([(lat[T0].mean(1) - meio) * eixo[1], (lat[T0].mean(1) - meio) * -eixo[0], x[T0].mean(1)], 1)
u_n = n_ / np.maximum(np.linalg.norm(n_, axis=1, keepdims=True), 1e-20); frente = u_n[:, 0] * eixo[0] + u_n[:, 1] * eixo[1]
r_ = raio[T0].mean(1); radial = (u_n * ex).sum(1) / np.maximum(r_, 1e-9)
dentro = cabeca[T0].all(1) & (al_ > ponta - .075) & (al_ < ponta - .010) & (((radial < -.2) & (r_ < .034)) | ((frente > .6) & (r_ < .016)))
print('dentro da trompa', dentro.sum()); UV0[dentro] = [cx / 1024 - 4 / 1024, 1 - (cy + rr * 3 // 4) / 1024]
def parte(V, faces, W, extra=None):
    v, t, uv, org = soldar_uv(V, T0[faces], UV0[faces]); w = W[org]; w = w / np.maximum(w.sum(1, keepdims=True), 1e-9)
    n = normais(v, t)
    if extra is not None:
        ev, et = extra; t = np.r_[t, et + len(v)]; n = np.r_[n, normais(ev, et)]; uv = np.r_[uv, np.tile([cx / 1024 - 4 / 1024, 1 - (cy - rr // 3) / 1024], (len(ev), 1))]
        w = np.r_[w, np.eye(w.shape[1])[np.zeros(len(ev), int)]]; v = np.r_[v, ev]
    uv = uv * [1, -1] + [0, 1]
    return v, n, uv, t, w
ft = lambda m, q=2: m[T0].sum(1) >= q
colar = (z > .045) & (z < .125) & (y > .062) & (abs(x) < .06)
fh = ft(cabeca | colar, 3); fb = ft(~cabeca | colar, 1) & ~ft(perna); fl = ft(perna | ((z < -.17) & ~braco), 1)
partes = {'introoxidehead': (parte(VH, fh, WH), gh, f0),
          'introoxidebody': (parte(V, fb, W[:, bi]), gb, b0),
          'introoxidelegs': (parte(V, fl, np.ones((len(H), 1)), (SV, ST)), None, None)}
lt_, lc_, lF, _ = carregar(cage + '/introoxidelegs.txt'); lg = [(int(i), 1.0) for i in range(len(lF[0]))]
partes['introoxidelegs'] = (partes['introoxidelegs'][0], [lg], lF[0])
# cabeça dos planos abertos: outra malha clássica na mesma pose; grupos pelos vértices mais próximos
st_, sc_, sF, _ = carregar(cage + '/smalloxidehead.txt'); s0 = sF[0]
dd = np.linalg.norm(s0[:, None] - f0[None], axis=2); viz = dd.argmin(1); dono = -np.ones(len(f0), int)
for i, q in enumerate(gh): dono[[a for a, _ in q]] = i
gs = [[(int(j), 1.0) for j in np.nonzero((dono[viz] == i) & (dd.min(1) < 6))[0]] for i in range(8)]
gs = [q if len(q) >= 4 else gs[0] for q in gs]; print('cabeça pequena', [len(q) for q in gs])
partes['smalloxidehead'] = (partes['introoxidehead'][0], gs, s0)
for n, ((v, nn, uv, t, w), gr, ref) in partes.items():
    gravar(f'{out}/{n}.rcg', 'oxide.jpg', v, nn, uv, t, w, gr, ref, (0.55, 0.0)); print(n, len(v), len(t))
np.savez(src + '/conf.npz', **{f'{n}_{k}': q for n, (p, _, _) in partes.items() for k, q in zip('vnutw', p)})
import pickle; pickle.dump({n: (g, r) for n, (_, g, r) in partes.items()}, open(src + '/conf.pkl', 'wb'))
