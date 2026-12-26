#!/usr/bin/env python3
# Emblemas das garagens dos chefes (pinturas planas nas portas), com os retratos dos modelos do usuário.
# Uso: portas.py <pasta com retratos 1024: pinstripe papu roo joe oxide .png> <pasta REN_CAGEDUMP> <assets_hd/atores>
import os, sys, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gaiola import *
ret, cage, out = sys.argv[1:4]; N = 1024; Y, X = np.mgrid[0:N, 0:N].astype(np.float32) / (N - 1)
mist = lambda a, b, k: a * (1 - k[..., None]) + np.asarray(b, np.float32) * k[..., None]
suave = lambda d, l=1.5: np.clip(.5 - d * N / (2 * l), 0, 1)
P = {'pingarage': ('pinstripe', (235, 180, 25), (20, 190, 200)), 'papugarage': ('papu', (150, 130, 20), (215, 215, 170)), 'roogarage': ('roo', (225, 195, 140), (215, 90, 200)),
     'joegarage': ('joe', (110, 225, 100), (30, 170, 205)), 'oxidegarage': ('oxide', (95, 200, 255), (14, 40, 62))}
for nome, (quem, aro, fundo) in P.items():
    f = (Y * 13) % 1; im = np.dstack([np.full((N, N), v, np.float32) for v in (176, 178, 190)]) * (.62 + .46 * np.maximum(np.sin(np.pi * np.clip(f * 1.08, 0, 1)), 0) ** .6)[..., None]; im *= (.93 + .07 * np.sin(X * 6 + 1))[..., None]
    if quem == 'oxide':
        cx, cy = .5, .43; d = np.maximum(abs(X - .5), abs(Y - .43)) - .39; im = np.dstack([90 + 80 * Y, 175 + 50 * Y, 245 + 8 * Y]).astype(np.float32)
        for i in range(4):
            q = np.maximum(abs(X - (.14 + .24 * i)), abs(Y - .915)) - .075; im = mist(im, (225, 245, 255), suave(q - .012)); im = mist(im, (60, 145, 205), suave(q))
    else: cx, cy = .5, .5; d = np.hypot(X - .5, Y - .5) - .405
    r = np.hypot(X - cx, Y - cy); im = im * (1 - .45 * np.clip(1 - (d - .055) / .05, 0, 1) * (d > .05))[..., None]
    im = mist(im, (24, 24, 30), suave(d - .062)); an = np.clip(1.15 - abs(d - .028) / .034 * .55, .5, 1.15) * (1.08 - .3 * Y); im = im * (1 - suave(d - .055))[..., None] + (np.array(aro, np.float32) * an[..., None]) * suave(d - .055)[..., None]
    im = mist(im, (24, 24, 30), suave(d - .004)); raio = .5 + .5 * np.sin(np.arctan2(Y - cy, X - cx) * 16); b = np.array(fundo, np.float32) * ((1.2 - 1.3 * r) * (.93 + .12 * (raio > .5)))[..., None]
    k = suave(d + .004); im = im * (1 - k[..., None]) + b * k[..., None]
    p = cv2.cvtColor(cv2.imread(f'{ret}/{quem}.png', -1), cv2.COLOR_BGRA2RGBA).astype(np.float32); L = int(N * .86); p = cv2.resize(p, (L, L), interpolation=cv2.INTER_AREA)
    q = np.zeros((N, N, 4), np.float32); x0 = (N - L) // 2; y0 = int(cy * N - L * .52); a_, b_ = max(y0, 0), min(y0 + L, N); q[a_:b_, x0:x0 + L] = p[a_ - y0:b_ - y0]
    al = q[..., 3] / 255; dentro = np.maximum(k, (Y < cy).astype(np.float32) * 0); al = al * dentro; som = np.roll(cv2.GaussianBlur(al, (0, 0), 16), (14, 12), (0, 1)) * k * .5
    h = cv2.cvtColor(np.clip(q[..., :3], 0, 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32); h[..., 1] = np.clip(h[..., 1] * 1.2, 0, 255); rgb = cv2.cvtColor(h.astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32)
    im = im * (1 - som)[..., None]; im = im * (1 - al)[..., None] + rgb * al[..., None]
    cv2.imwrite(f'{out}/{nome}.jpg', cv2.cvtColor(np.clip(im, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 93])
    _, _, F, _ = carregar(f'{cage}/{nome}.txt'); f = F[0]; lo, hi = f.min(0), f.max(0); z = 0.
    V = np.array([(lo[0], lo[1], z), (hi[0], lo[1], z), (hi[0], hi[1], z), (lo[0], hi[1], z)]); U = np.array([(0, 1.), (1, 1), (1, 0), (0, 0)]); T = np.array([(0, 1, 2), (0, 2, 3)])
    gravar(f'{out}/{nome}.rcg', nome + '.jpg', V, np.tile([0, 0, 1.], (4, 1)), U, T, np.ones((4, 1)), [[(int(i), 1.0) for i in np.linspace(0, len(f) - 1, 60).astype(int)]], f, (.6, 0.)); print(nome)
