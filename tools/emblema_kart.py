#!/usr/bin/env python3
"""Número e emblema próprios no bico de um kart derivado (rodar depois de pintar_kart.py). Uso: emblema_kart.py <id>"""
import os, sys, math, cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
D0 = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [D0, os.path.join(D0, '..', 'blender', 'scripts', 'cortex')]
from glbtool import GLB
from pintar_kart import K, A, ROOT
N = {'pinstripe': ('10', 'espada'), 'papu': ('11', 'sol'), 'roo': ('12', 'espiral'), 'joe': ('13', 'sabres'), 'tropy': ('14', 'relogio'), 'penta': ('15', 'neve'), 'fake': ('66', 'olhos')}
S = 4000; X0, Z0, Z1 = .16, .43, .93; W, H = int(2 * X0 * S), int((Z1 - Z0) * S)
def desenho(num, em, c1, c2):
    im = Image.new('RGB', (W, H), c1); d = ImageDraw.Draw(im); cx = W // 2; Yz = lambda z: int((z - Z0) * S)       # visto de frente: z cresce para baixo
    claro = (250, 248, 240); esc = (22, 22, 28)
    d.rectangle([cx - 230, 0, cx + 230, H], fill=c2); d.rectangle([cx - 290, 0, cx - 255, H], fill=c2); d.rectangle([cx + 255, 0, cx + 290, H], fill=c2)
    y = Yz(.625); d.ellipse([cx - 400, y - 400, cx + 400, y + 400], fill=esc); d.ellipse([cx - 365, y - 365, cx + 365, y + 365], fill=claro)
    f = ImageFont.truetype(FONTE, 560); d.text((cx, y), num, font=f, fill=esc, anchor='mm')
    y = Yz(.815); r = 190; t = claro if sum(c2) < 420 else esc
    P = lambda a, q: (cx + q * math.cos(a), y + q * math.sin(a))
    if em == 'espada': d.polygon([(cx, y - r), (cx - r, y + 50), (cx + r, y + 50)], fill=t); d.ellipse([cx - r, y - 40, cx + 10, y + 120], fill=t); d.ellipse([cx - 10, y - 40, cx + r, y + 120], fill=t); d.polygon([(cx, y + 20), (cx - 70, y + r), (cx + 70, y + r)], fill=t)
    if em == 'sol':
        for k in range(10): a = k * math.pi / 5; d.polygon([P(a - .2, 105), P(a, r), P(a + .2, 105)], fill=t)
        d.ellipse([cx - 90, y - 90, cx + 90, y + 90], fill=t)
    if em == 'espiral': d.line([P(a / 20, 8 + a / 20 * 9.5) for a in range(0, 390)], fill=t, width=44, joint='curve')
    if em == 'sabres':
        for s in (1, -1): d.line([(cx - s * 170, y + 170), (cx + s * 60, y - 20), (cx + s * 150, y - 180)], fill=t, width=44, joint='curve'); d.line([(cx - s * 170, y + 70), (cx - s * 70, y + 165)], fill=t, width=36)
    if em == 'relogio': d.ellipse([cx - r, y - r, cx + r, y + r], outline=t, width=40); d.line([(cx, y - 115), (cx, y), (cx + 85, y + 45)], fill=t, width=36, joint='curve')
    if em == 'neve':
        for k in range(6):
            a = k * math.pi / 3; d.line([(cx, y), P(a, r)], fill=t, width=34)
            for s in (.6, -.6): q = P(a, 100); d.line([q, (q[0] + 75 * math.cos(a + s), q[1] + 75 * math.sin(a + s))], fill=t, width=28)
    if em == 'olhos':
        t = (250, 200, 30)
        for s in (1, -1): d.polygon([(cx + s * 30, y + 30), (cx + s * 200, y - 90), (cx + s * 170, y + 60), (cx + s * 80, y + 95)], fill=t)
        d.line([(cx - 160, y + 130), (cx - 80, y + 175), (cx, y + 140), (cx + 80, y + 175), (cx + 160, y + 130)], fill=t, width=30, joint='curve')
    return np.asarray(im)[..., ::-1]
FONTE = next(p for p in (os.popen("fc-match -f '%{file}' 'sans:bold'").read(),) if os.path.exists(p))
def faz(i):
    k = 'kart_' + i; g = GLB(f'{A}/{k}/runtime/{k}_lod0.glb'); n = next(n for n in g.j['nodes'] if n.get('name') == 'body'); p = g.j['meshes'][n['mesh']]['primitives'][0]
    P = g.accessor(p['attributes']['POSITION']) + np.array(n.get('translation', [0, 0, 0])); U = g.accessor(p['attributes']['TEXCOORD_0']); Nn = g.accessor(p['attributes']['NORMAL']); T = g.accessor(p['indices']).reshape(-1, 3).astype(int)
    c = P[T].mean(1); nn = Nn[T].mean(1); T = T[(abs(c[:, 0]) < .2) & (c[:, 2] > .40) & (c[:, 2] < .96) & (nn[:, 1] > .35)]; f = f'{A}/{k}/textures/{k}_basecolor'; im = cv2.imread(f + '.jpg'); R = im.shape[0]; art = desenho(*N[i], *K[i][1:]); n_ = 0
    for t in T:
        q = U[t] * R; x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 2, 0); x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 2, R); X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5); a, b, e = q; d = (b[1] - e[1]) * (a[0] - e[0]) + (e[0] - b[0]) * (a[1] - e[1])
        if abs(d) < 1e-9: continue
        w0 = ((b[1] - e[1]) * (X - e[0]) + (e[0] - b[0]) * (Y - e[1])) / d; w1 = ((e[1] - a[1]) * (X - e[0]) + (a[0] - e[0]) * (Y - e[1])) / d; w2 = 1 - w0 - w1; m = (w0 > -.15) & (w1 > -.15) & (w2 > -.15)
        q3 = w0[..., None] * P[t[0]] + w1[..., None] * P[t[1]] + w2[..., None] * P[t[2]]; x, y, z = q3[..., 0], q3[..., 1], q3[..., 2]
        m &= (abs(x) < .150 - .125 * (z - .45)) & (z > .455) & (z < .885) & (y > .51 - .62 * np.maximum(z - .55, 0) - .75 * np.maximum(.55 - z, 0) - .06)
        u = ((x + X0) * S).astype(int).clip(0, W - 1); v = ((z - Z0) * S).astype(int).clip(0, H - 1); im[y0:y1, x0:x1][m] = art[v, u][m]; n_ += int(m.sum())
    cv2.imwrite(f + '.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 93]); cv2.imwrite(f + '_2k.jpg', cv2.resize(im, (R // 2, R // 2), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 93]); print(k, 'emblema', n_, flush=True); os.system(f'python3 {ROOT}/tools/cartoonize_texture.py {k} --kart')
faz(sys.argv[1])
