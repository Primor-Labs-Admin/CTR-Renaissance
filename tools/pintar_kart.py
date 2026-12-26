#!/usr/bin/env python3
"""Kart exclusivo derivado de um kart existente: mesma malha, pintura nova. Uso: pintar_kart.py <id>|todos [--folha]
A máscara da pintura é o verniz (canal G do _fx); a luminância do desenho original é mantida."""
import os, sys, shutil, cv2, numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); A = os.path.join(ROOT, 'assets_hd')
# id: (kart de origem, cor principal, cor dos detalhes)  RGB
K = {
    'pinstripe': ('cortex', (30, 30, 36), (214, 164, 48)),
    'papu': ('tiny', (232, 132, 20), (112, 40, 150)),
    'roo': ('kart01', (62, 158, 232), (214, 44, 40)),
    'joe': ('dingo', (122, 66, 34), (236, 214, 164)),
    'tropy': ('pura', (18, 84, 88), (206, 138, 66)),
    'penta': ('polar', (26, 40, 104), (246, 146, 32)),
    'fake': ('kart01', (240, 190, 24), (40, 40, 48)),
}
def lab(c): return cv2.cvtColor(np.float32([[c]]) / 255, cv2.COLOR_RGB2Lab)[0, 0]
def faz(i):
    o, c1, c2 = K[i]; src = o if o.startswith('kart') else 'kart_' + o; dst = 'kart_' + i; S, D = os.path.join(A, src), os.path.join(A, dst)
    for sub in ('runtime', 'textures'): os.makedirs(os.path.join(D, sub), exist_ok=True)
    for sub in ('runtime', 'textures'):
        for f in os.listdir(os.path.join(S, sub)):
            if 'view' in f or 'basecolor' in f: continue
            p, q = os.path.join(S, sub, f), os.path.join(D, sub, f.replace(src, dst))
            if f.endswith('.json'): open(q, 'w').write(open(p).read().replace(src, dst))
            elif os.path.isfile(p): shutil.copyfile(p, q)
    im = cv2.cvtColor(cv2.imread(f'{S}/textures/{src}_basecolor.jpg'), cv2.COLOR_BGR2RGB).astype(np.float32) / 255; h, w = im.shape[:2]
    fx = cv2.resize(cv2.imread(f'{S}/textures/{src}_fx.jpg'), (w, h), interpolation=cv2.INTER_LINEAR)[..., 1].astype(np.float32) / 255
    m = np.clip((fx - .35) / .4, 0, 1); hsv = cv2.cvtColor(im, cv2.COLOR_RGB2HSV); H, Sx, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    P = m > .6; cor = P & (Sx > .33) & (V > .15); hist = np.bincount((H[cor] // 10).astype(int) % 36, minlength=36).astype(float); hist = hist + np.roll(hist, 1) + np.roll(hist, -1); hm = hist.argmax() * 10 + 5
    dh = np.abs((H - hm + 180) % 360 - 180); principal = np.clip((42 - dh) / 14, 0, 1) * np.clip((Sx - .16) / .14, 0, 1); escuro = np.clip((.16 - V) / .06, 0, 1)
    L = cv2.cvtColor(im, cv2.COLOR_RGB2Lab); out = L.copy()
    for peso, c in ((principal, c1), (1 - principal, c2)):
        sel = P & (peso > .7) & (escuro < .3); ref = np.median(L[sel][:, 0]) if sel.sum() > 500 else 60.; t = lab(c); dL = (L[..., 0] - ref) * (.75 if t[0] > 30 else .5)
        n = np.dstack([np.clip(t[0] + dL, 2, 98), np.full_like(dL, t[1]), np.full_like(dL, t[2])]); k = np.clip(n[..., :1] / max(t[0], 1), .35, 1.25); n[..., 1:] *= np.minimum(k, 1.1)
        a = (peso * m * (1 - escuro))[..., None]; out = out * (1 - a) + n * a if c is c1 else out * (1 - a) + n * a
    r = np.clip(cv2.cvtColor(out.astype(np.float32), cv2.COLOR_Lab2BGR), 0, 1) * 255
    for suf, s in (('', w), ('_2k', w // 2)): cv2.imwrite(f'{D}/textures/{dst}_basecolor{suf}.jpg', cv2.resize(r, (s, s), interpolation=cv2.INTER_AREA).round().astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 93])
    print(i, 'de', src, 'matiz', hm, 'pintura %.1f%%' % (P.mean() * 100), flush=True); os.system(f'python3 {ROOT}/tools/cartoonize_texture.py {dst} --kart')
if __name__ == '__main__':
    for i in (K if sys.argv[1] == 'todos' else [sys.argv[1]]): faz(i)
