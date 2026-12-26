#!/usr/bin/env python3
# Ícones dos itens no placar com as imagens do usuário (fundo branco). icones_itens.py <imagens> <icones.png de base> <saída> <texturas de caixa (assets_hd/atores)>
import sys, cv2, numpy as np
src, base, out, tex = sys.argv[1:5]; A = cv2.imread(base, -1); N = 256; S = 1024
def recorta(n, vazado=False):
    p = cv2.imread(f'{src}/{n}_HD_MASTER.jpeg'); h, w = p.shape[:2]; q = np.pad(p, ((2, 2), (2, 2), (0, 0)), constant_values=255); m = np.zeros((h + 6, w + 6), np.uint8)
    cv2.floodFill(q, m, (0, 0), 0, (16,) * 3, (16,) * 3, 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8)); a = 255 - m[3:-3, 3:-3]
    k, lab, st, _ = cv2.connectedComponentsWithStats((a > 0).astype(np.uint8)); a = ((lab == 1 + st[1:, 4].argmax()) * 255).astype(np.uint8); 
    if vazado:                                                          # branco preso entre as peças também é fundo
        k, lab, st, _ = cv2.connectedComponentsWithStats((p.min(-1) > 246).astype(np.uint8))
        for i in range(1, k): a[lab == i] = 0 if st[i, 4] > 900 else a[lab == i]
    a = cv2.erode(a, np.ones((5, 5), np.uint8))
    y, x = np.nonzero(a); s = slice(y.min(), y.max() + 1), slice(x.min(), x.max() + 1); return np.dstack([p[s], a[s]])
def cubo(arq):
    """a caixa vista de quina, com as três faces"""
    t = cv2.imread(f'{tex}/{arq}'); n = t.shape[0]; o = np.zeros((S, S, 4), np.uint8); q = np.float32([[0, 0], [n, 0], [n, n], [0, n]])
    C = dict(a=(40, 260), b=(590, 380), c=(590, 1000), d=(70, 830), e=(980, 230), f=(940, 800), g=(440, 130))
    for f, l in (('gebа'.replace('а', 'a'), 1.12), ('abcd', 1.), ('befc', .74)):
        M = cv2.getPerspectiveTransform(q, np.float32([C[k] for k in f])); i = cv2.warpPerspective(t, M, (S, S), flags=cv2.INTER_AREA); m = cv2.warpPerspective(np.full((n, n), 255, np.uint8), M, (S, S))
        o[m > 127] = np.dstack([np.clip(i * l, 0, 255).astype(np.uint8), m])[m > 127]
    return o
def junta(im, lugares):
    o = np.zeros((S, S, 4), np.uint8); h, w = im.shape[:2]
    for x, y, t in lugares:
        s = t / max(h, w); j = contorno(cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), 12); a, b = j.shape[:2]; r = o[y:y + a, x:x + b]; j = j[:r.shape[0], :r.shape[1]]
        k = j[..., 3:] / 255.; o[y:y + a, x:x + b] = np.dstack([r[..., :3] * (1 - k) + j[..., :3] * k, np.maximum(r[..., 3], j[..., 3])])
    return o
def contorno(im, g):
    im = np.pad(im, ((g + 2,) * 2, (g + 2,) * 2, (0, 0))); a = im[..., 3]; f = cv2.GaussianBlur(cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * g + 1,) * 2)), (0, 0), 1.5); k = a[..., None] / 255.
    return np.dstack([im[..., :3] * k + np.array([42, 20, 14]) * (1 - k), f]).astype(np.uint8)
def poe(c, im, g=22, giro=0):
    if giro:
        h, w = im.shape[:2]; d = int(np.hypot(h, w)) + 4; im = np.pad(im, (((d - h) // 2,) * 2, ((d - w) // 2,) * 2, (0, 0))); M = cv2.getRotationMatrix2D((im.shape[1] / 2, im.shape[0] / 2), giro, 1); im = cv2.warpAffine(im, M, im.shape[1::-1])
        y, x = np.nonzero(im[..., 3]); im = im[y.min():y.max() + 1, x.min():x.max() + 1]
    s = (S - 2 * g) / max(im.shape[:2]); im = contorno(cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), g); h, w = im.shape[:2]
    q = np.zeros((max(h, w), max(h, w), 4), np.float32); y, x = (len(q) - h) // 2, (len(q) - w) // 2; q[y:y + h, x:x + w] = im
    al = q[..., 3:] / 255; q[..., :3] *= al; q = cv2.resize(q, (244, 244), interpolation=cv2.INTER_AREA); a = q[..., 3:] / 255; q[..., :3] /= np.maximum(a, 1e-3)
    r = np.zeros((N, N, 4), np.uint8); r[6:250, 6:250] = np.clip(q, 0, 255); A[c // 8 * N:c // 8 * N + N, c % 8 * N:c % 8 * N + N] = r
def rubro(im):
    h = cv2.cvtColor(im[..., :3], cv2.COLOR_BGR2HSV); m = (h[..., 0] > 38) & (h[..., 0] < 95) & (h[..., 1] > 25); h[..., 0] = np.where(m, 2, h[..., 0]); return np.dstack([cv2.cvtColor(h, cv2.COLOR_HSV2BGR), im[..., 3]])
b, m, f = recorta('Bomba'), recorta('Missil')[:, ::-1], recorta('Frasco_Pocao')
poe(1, recorta('Fruta_Wumpa')); poe(3, cubo('item_caixa_tempo1.jpg')); poe(10, recorta('Garrafa_Turbo')); poe(11, b); poe(12, m, giro=38); poe(13, cubo('item_caixa_tnt.jpg')); poe(14, f)
poe(17, recorta('Relogio_NTropy', True)); poe(18, recorta('Orbe_Choque', True)); poe(19, junta(b, [(20, 10, 520), (500, 10, 520), (250, 440, 560)]), 8); poe(20, junta(m, [(20, 0, 700), (300, 260, 700), (20, 540, 700)]), 8, 30)
def ouro(im): return np.dstack([np.clip(im[..., :3] * np.array([1.15, 1.34, 1.4]), 0, 255).astype(np.uint8), im[..., 3]])
poe(7, ouro(recorta('Trofeu', True))); poe(8, ouro(recorta('Chave_Chefe')), giro=-38); poe(9, recorta('Reliquia', True))
poe(22, recorta('Super_Motor', True)); poe(23, cubo('item_caixa_nitro.jpg')); poe(24, rubro(f)); 
i = cv2.imread(f'{src}/ICONE_Invisibilidade.png', -1); a = np.where(i[..., 3] < 40, 0, i[..., 3]).astype(np.uint8); y, x = np.nonzero(a > 128); i = np.dstack([i[..., :3], a])[y.min():y.max() + 1, x.min():x.max() + 1]; poe(21, i)   # kart que some
poe(6, recorta('Cristal')); cv2.imwrite(out, A)
