#!/usr/bin/env python3
# Abertura: Crash em alta definição dormindo na grama, de barriga para cima, com os olhos fechados.
# Uso: crash_dormindo.py <crash_view.npz> <pasta REN_CAGEDUMP> <assets_hd> [prova=<pasta>]
import os, sys, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gaiola import *
npz, cage, hd, *resto = sys.argv[1:]; out = hd + '/atores'; A = lambda *p: np.array(p, float)
Z = np.load(npz); M = lambda p: np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1)
H, T, UV, W0, J = M(Z['v']), Z['t'], Z['uv'].astype(float), Z['w'], M(Z['bones']); nome = [str(n) for n in Z['names']]; pai = Z['par']; IX = {n: i for i, n in enumerate(nome)}
_, _, F, _ = carregar(cage + '/crashsleep.txt'); f = F[0]
E = 225.; R0 = np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]]); O = J[IX['pelvis']][0]; C = A(275, 24, 203); X = {}
for n in ('root', 'pelvis', 'spine', 'chest', 'neck', 'head'): X[n] = (R0, O, C)
ap = lambda n, p: X[n][0] @ ((p - X[n][1]) * E) + X[n][2]
def osso(n, d):
    """osso na direção d, preso à ponta do osso de cima"""
    a = J[IX[n]][0]; p = nome[pai[IX[n]]]; d = d / np.linalg.norm(d); X[n] = (girar(R0 @ (J[IX[n]][1] - a), d) @ R0, a, ap(p, a))
def gz(g): c, s = np.cos(np.radians(g)), np.sin(np.radians(g)); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])
for l, s in (('l', 1), ('r', -1)):
    X['clavicle_' + l] = X['chest']; osso('upperarm_' + l, A(s, -.06, .10 * s)); osso('forearm_' + l, A(s, -.03, .16)); osso('hand_' + l, A(s, .02, .12))
    osso('thigh_' + l, A(.62 * s, .02, .80)); osso('shin_' + l, A(.40 * s, -.10, .92)); X['foot_' + l] = (gz(-24 * s) @ R0, J[IX['foot_' + l]][0], ap('shin_' + l, J[IX['foot_' + l]][0]))
for n in nome:
    if n not in X: X[n] = X[nome[pai[IX[n]]]]
V = sum(W0[:, i:i + 1] * (((H - X[n][1]) * E) @ X[n][0].T + X[n][2]) for i, n in enumerate(nome))
# ---------------------------------------------------------------- grupos: respiração (peito), cabeça e o resto parado
mv = np.max([np.linalg.norm(k - f, axis=1) for k in F], 0); z = f[:, 2]; dx = f[:, 0] - 275; ad = abs(dx)
print('nova', V.min(0).round(), V.max(0).round(), 'original', f.min(0).round(), f.max(0).round())
G = {'pelvis': (z > 185) & (z < 235) & (ad < 45), 'chest': (z > 95) & (z < 185) & (ad < 45) & (f[:, 1] < 30), 'head': (z < 90) & (ad < 40) & (f[:, 1] > 25)}
for l, s in (('l', 1), ('r', -1)): G['arm_' + l] = (dx * s > 70) & (z < 170); G['leg_' + l] = (dx * s > 42) & (z > 235)
print({k: (int(m.sum()), mv[m].max().round(1)) for k, m in G.items()}); nomes = list(G)
def dono(n): return 'head' if n in ('neck', 'head', 'hair') or n[:3] in ('bro', 'ear') else 'arm' + n[-2:] if n[:5] in ('upper', 'forea', 'hand_', 'grip_', 'index', 'middl', 'ring1', 'ring2', 'thumb') else 'leg' + n[-2:] if n[:4] in ('thig', 'shin', 'foot', 'toe_') else 'pelvis' if n in ('root', 'pelvis') else 'chest'
W = np.zeros((len(H), len(G)))
for i, n in enumerate(nome): W[:, nomes.index(dono(n))] += W0[:, i]
# ---------------------------------------------------------------- pálpebras: a altura de cada ponto do olho vem do próprio modelo
tex = cv2.imread(hd + '/crash/textures/crash_basecolor_toon_2k.jpg'); N = tex.shape[0]; hsv = cv2.cvtColor(tex, cv2.COLOR_BGR2HSV); q = UV * [N, -N] + [0, N]
alt = np.full((N, N), np.nan, np.float32); face = (H[T][:, :, 1].min(1) > 1.05) & (H[T][:, :, 2].mean(1) > -.05)
for p, h in zip(q[face], H[T[face]][:, :, 1]):
    lo, hi = np.floor(p.min(0)).astype(int), np.ceil(p.max(0)).astype(int) + 1; gx, gy = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1])); d = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (p[1, 1] - p[0, 1])
    if abs(d) < 1e-9: continue
    b = ((gx - p[0, 0]) * (p[2, 1] - p[0, 1]) - (gy - p[0, 1]) * (p[2, 0] - p[0, 0])) / d; c = ((gy - p[0, 1]) * (p[1, 0] - p[0, 0]) - (gx - p[0, 0]) * (p[1, 1] - p[0, 1])) / d; m = (b > -.1) & (c > -.1) & (b + c < 1.1) & (gx >= 0) & (gy >= 0) & (gx < N) & (gy < N)
    alt[gy[m], gx[m]] = (h[0] + b * (h[1] - h[0]) + c * (h[2] - h[0]))[m]
novo = tex.astype(np.float32)
for cx, cy in ((605, 85), (390, 675)):
    cx, cy = cx * N // 900, cy * N // 900; r = int(N * .042); jan = np.zeros((N, N), np.uint8); cv2.circle(jan, (cx, cy), r, 1, -1)
    olho = ((hsv[..., 1] < 90) & (hsv[..., 2] > 60) | (hsv[..., 0] > 28) & (hsv[..., 0] < 90) & (hsv[..., 1] > 60)).astype(np.uint8) & jan; nn, lb, st, _ = cv2.connectedComponentsWithStats(olho); k = 1 + st[1:, 4].argmax(); pts = np.argwhere(lb == k)[:, ::-1]
    hull = cv2.convexHull(pts.astype(np.int32)); m = np.zeros((N, N), np.uint8); cv2.fillConvexPoly(m, hull, 1); m = cv2.dilate(m, np.ones((9, 9), np.uint8)); anel = (cv2.dilate(m, np.ones((25, 25), np.uint8)) > 0) & (m == 0) & (hsv[..., 0] < 16) & (hsv[..., 1] > 180)
    cor = np.median(tex[anel], 0); h = np.where(np.isnan(alt), np.nanmedian(alt[m > 0]), alt); lo, hi = np.nanpercentile(alt[m > 0], [2, 98]); u = (h - lo) / (hi - lo); print('olho', cx, cy, st[k, 4], lo.round(3), hi.round(3), cor)
    pal = cor * (.86 + .26 * np.clip(u, 0, 1))[..., None]; linha = np.exp(-((u - .27) / .055) ** 2)[..., None]; pal = pal * (1 - linha * .88); s = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 2)[..., None]; novo = novo * (1 - s) + pal * s
cv2.imwrite(out + '/crash_dormindo.jpg', novo, [cv2.IMWRITE_JPEG_QUALITY, 93])
v, t, uv, org = soldar_uv(V, T, UV); w = W[org]; w /= w.sum(1, keepdims=True); gr = [[(int(i), 1.) for i in np.nonzero(G[n])[0]] for n in nomes]
gravar(out + '/crashsleep.rcg', 'crash_dormindo.jpg', v, normais(v, t), uv * [1, -1] + [0, 1], t, w, gr, f, (.7, 0.)); print('crashsleep', len(v), len(t))
for p in [a[6:] for a in resto if a[:6] == 'prova=']:
    cv2.imwrite(p + '/crash_dormindo.png', novo)
    for k in (0, 7): np.savez(f'{p}/crashsleep_{k}.npz', v=animar(v, w, gr, f, F[k]), t=t, uv=uv[t])
