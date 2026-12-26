#!/usr/bin/env python3
# Portas das garagens: a chapa do Portao_Chefe (moldura e ripas) com o emblema de cada chefe em relevo no centro.
# Uso: portao_chefe.py <pasta com Portao_Chefe_HD_MASTER.jpeg e EMBLEMA_*.jpeg> <modelos.pkl> <assets_hd/atores>
import os, sys, pickle, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import gaiola as G
src, pk, out = sys.argv[1:4]; N = 2048; M = pickle.load(open(pk, 'rb'))
g = cv2.imread(f'{src}/Portao_Chefe_HD_MASTER.jpeg').astype(np.float32); e = g.shape[0] / 900; c = lambda v: int(round(v * e))
R = np.clip((c(205) - np.arange(c(205))) / c(45), 0, 1)[:, None, None]
# as lanternas invadem os cantos de cima da moldura: o trecho de baixo, virado, ocupa o lugar
for a, b in ((80, 166), (734, 820)): g[c(205):c(205) + c(205), c(a):c(b)] = g[c(622):c(622) + c(205), c(a):c(b)][::-1] * R + g[c(205):c(205) + c(205), c(a):c(b)] * (1 - R)
k = c(40); g[c(205):c(205) + k, c(80):c(820)] = g[c(788):c(788) + k, c(80):c(820)][::-1]; g[c(205):c(205) + k, c(395):c(505)] = g[c(205):c(205) + k, c(280):c(280) + c(505) - c(395)]      # a travessa de cima repete a de baixo, sem a argola
# as ripas continuam por trás do emblema, no lugar do círculo e da argola
t = g[:, c(200):c(243)]; w = t.shape[1]; faixa = np.concatenate([t, t[:, ::-1]] * 8, 1)
for y0, y1, x0, x1 in ((252, 734, 243, 657), (735, 786, 395, 505)): g[c(y0):c(y1), c(x0):c(x1)] = cv2.GaussianBlur(faixa[c(y0):c(y1), :c(x1) - c(x0)], (0, 0), .8)
g[c(786):c(850), c(395):c(505)] = g[c(786):c(850), c(280):c(280) + c(505) - c(395)]
p = g[c(205):c(830), c(82):c(818)]; L = np.linspace(0, p.shape[0] - 1, N).astype(np.float32); base = cv2.remap(p, np.tile(np.linspace(0, p.shape[1] - 1, N).astype(np.float32), (N, 1)), np.tile(L[:, None], (1, N)), cv2.INTER_LANCZOS4); base = np.clip(base * 1.12, 0, 255)


def recorte(f):
    p = cv2.imread(f); h, w = p.shape[:2]; q = np.pad(cv2.GaussianBlur(p, (0, 0), 1.2), ((2, 2), (2, 2), (0, 0)), constant_values=255); m = np.zeros((h + 6, w + 6), np.uint8)
    cv2.floodFill(q, m, (0, 0), 0, (14,) * 3, (14,) * 3, 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8)); a = 255 - m[3:-3, 3:-3]
    n, lab, st, _ = cv2.connectedComponentsWithStats((a > 0).astype(np.uint8)); a = ((lab == 1 + st[1:, 4].argmax()) * 255).astype(np.uint8)
    a = cv2.GaussianBlur(cv2.erode(a, np.ones((5, 5), np.uint8)), (0, 0), 1.3); y, x = np.nonzero(a > 128); return p[y.min():y.max() + 1, x.min():x.max() + 1], a[y.min():y.max() + 1, x.min():x.max() + 1]


K = 128; Y, X = np.mgrid[0:K + 1, 0:K + 1] / K; T = np.array([t for i in range(K) for j in range(K) for a in (i * (K + 1) + j,) for t in ((a, a + K + 1, a + 1), (a + 1, a + K + 1, a + K + 2))])
for quem, porta in (('Komodo_Joe', 'joegarage'), ('Ripper_Roo', 'roogarage'), ('Papu_Papu', 'papugarage'), ('Pinstripe', 'pingarage'), ('Oxide', 'oxidegarage')):
    p, a = recorte(f'{src}/EMBLEMA_{quem}.jpeg'); s = .765 * N / max(p.shape[:2]); p, a = (cv2.resize(i, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) for i in (p, a)); h, w = a.shape; oy, ox = (N - h) // 2, (N - w) // 2
    A = np.zeros((N, N), np.float32); A[oy:oy + h, ox:ox + w] = a / 255.; P = np.zeros((N, N, 3), np.float32); P[oy:oy + h, ox:ox + w] = p
    im = base * (1 - .55 * np.roll(cv2.GaussianBlur(A, (0, 0), 20), (18, 10), (0, 1)))[..., None]; im = im * (1 - A[..., None]) + P * A[..., None]
    f = f'{out}/{porta}'; [os.remove(x) for x in (f + '.jpg', f + '.rcg') if os.path.islink(x)]; cv2.imwrite(f + '.jpg', np.clip(im, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
    b = np.minimum(np.minimum(X, 1 - X), np.minimum(Y, 1 - Y)); B = cv2.resize(cv2.GaussianBlur(A, (0, 0), 6), (K + 1, K + 1), interpolation=cv2.INTER_AREA)
    z = np.maximum(16. * (b < .1), 26. * np.clip(B * 1.6 - .3, 0, 1)); z[[0, -1]] = 0; z[:, [0, -1]] = 0
    Q = M[porta][0][2][0]['anim'][0][2][0]; lo, hi = Q.min(0), Q.max(0); V = np.stack([lo[0] + X * (hi[0] - lo[0]), hi[1] - Y * (hi[1] - lo[1]), z], -1).reshape(-1, 3); UV = np.stack([X, Y], -1).reshape(-1, 2)
    G.gravar(f + '.rcg', porta + '.jpg', V, G.normais(V, T), UV, T, np.ones((len(V), 1)), [[(int(i), 1.) for i in np.linspace(0, len(Q) - 1, 60).astype(int)]], Q, (.55, .15)); print(porta, V.min(0), V.max(0))
