#!/usr/bin/env python3
# Portas das garagens com os emblemas do usuário (imagem de fundo branco). Uso: emblemas.py <pasta: joe roo papu pinstripe oxide .jpeg> <assets_hd/atores>
import os, sys, numpy as np, cv2
src, out = sys.argv[1:3]; N = 2048; Y, X = np.mgrid[0:N, 0:N].astype(np.float32) / (N - 1)
for quem, porta in (('joe', 'joegarage'), ('roo', 'roogarage'), ('papu', 'papugarage'), ('pinstripe', 'pingarage'), ('oxide', 'oxidegarage')):
    if not os.path.exists(f'{src}/{quem}.jpeg'): continue
    p = cv2.imread(f'{src}/{quem}.jpeg'); h, w = p.shape[:2]
    # fundo: o branco ligado à borda da imagem (o branco de dentro do desenho fica)
    q = np.pad(cv2.GaussianBlur(p, (0, 0), 1.2), ((2, 2), (2, 2), (0, 0)), constant_values=255); m = np.zeros((h + 6, w + 6), np.uint8)
    cv2.floodFill(q, m, (0, 0), 0, (14,) * 3, (14,) * 3, 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8)); a = 255 - m[3:-3, 3:-3]
    n, lab, st, _ = cv2.connectedComponentsWithStats((a > 0).astype(np.uint8)); a = ((lab == 1 + st[1:, 4].argmax()) * 255).astype(np.uint8)
    a = cv2.GaussianBlur(cv2.erode(a, np.ones((5, 5), np.uint8)), (0, 0), 1.3); y, x = np.nonzero(a > 128); p, a = p[y.min():y.max() + 1, x.min():x.max() + 1], a[y.min():y.max() + 1, x.min():x.max() + 1]
    s = .955 * N / max(p.shape[:2]); p, a = (cv2.resize(i, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) for i in (p, a)); h, w = a.shape; oy, ox = (N - h) // 2, (N - w) // 2
    f = (Y * 13) % 1; im = np.dstack([np.full((N, N), v, np.float32) for v in (190, 178, 176)]) * (.62 + .46 * np.maximum(np.sin(np.pi * np.clip(f * 1.08, 0, 1)), 0) ** .6)[..., None]
    A = np.zeros((N, N), np.float32); A[oy:oy + h, ox:ox + w] = a / 255.; P = np.zeros((N, N, 3), np.float32); P[oy:oy + h, ox:ox + w] = p
    im *= (1 - .5 * np.roll(cv2.GaussianBlur(A, (0, 0), 22), (18, 10), (0, 1)))[..., None]; im = im * (1 - A[..., None]) + P * A[..., None]
    cv2.imwrite(f'{out}/{porta}.jpg', np.clip(im, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 93]); print(porta, 'recorte', round(float(A.mean()), 2))
