"""Vistas ortográficas do MASTER com grade métrica (unidades nativas) para medir as articulações.
Uso: 02c_measure.py -- [blend] [objeto]   Saída: evidence/pura/02_medidas_*.jpg"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from puralib import *
from PIL import Image, ImageDraw
a = args()
open_blend(a[0] if a else os.path.join(BLEND_DIR, 'pura_master.blend'))
ob = bpy.data.objects[a[1] if len(a) > 1 else 'pura_MASTER']
for o in bpy.context.scene.objects:
    if o.type == 'MESH':
        o.hide_render = o is not ob
setup_render((1600, 1600)); add_lights()
# (nome, centro, az, el, escala orto, eixo horizontal (idx, sinal), eixo vertical (idx, sinal))
V = [('front', (0, 0, 0.47), 0, 0, 1.0, (0, 1), (2, 1)), ('left', (0, 0, 0.47), 90, 0, 1.0, (1, 1), (2, 1)), ('top', (0, 0.02, 0.47), 0, 89.99, 1.0, (0, 1), (1, 1)),
     ('back', (0, 0, 0.47), 180, 0, 1.0, (0, -1), (2, 1)),
     ('handL_front', (0.34, 0.03, 0.29), 0, 0, 0.30, (0, 1), (2, 1)), ('handL_left', (0.34, 0.03, 0.29), 90, 0, 0.30, (1, 1), (2, 1)), ('handL_back', (0.34, 0.03, 0.29), 180, 0, 0.30, (0, -1), (2, 1)),
     ('handL_in', (0.34, 0.03, 0.29), -90, 0, 0.30, (1, -1), (2, 1)), ('handL_bottom', (0.34, 0.03, 0.29), 0, -89.99, 0.30, (0, 1), (1, -1)),
     ('head_front', (0, -0.05, 0.69), 0, 0, 0.60, (0, 1), (2, 1)), ('head_left', (0, 0.0, 0.69), 90, 0, 0.60, (1, 1), (2, 1)), ('legs_front', (0, 0.05, 0.2), 0, 0, 0.5, (0, 1), (2, 1)), ('legs_left', (0, 0.05, 0.2), 90, 0, 0.5, (1, 1), (2, 1)),
     ('tail_top', (0.1, 0.15, 0.2), 0, 89.99, 0.5, (0, 1), (1, 1)), ('tail_back', (0.1, 0.15, 0.2), 180, 0, 0.5, (0, -1), (2, 1)), ('tail_left', (0.1, 0.15, 0.2), 90, 0, 0.5, (1, 1), (2, 1))]
only = a[2].split(',') if len(a) > 2 else None
for n, c, az, el, osc, hx, vx in V:
    if only and n not in only:
        continue
    cam = view_cam(n, c, 5, az, el, ortho=osc)
    p = f'{TMP}/meas_{n}.png'; render_to(p, cam)
    im = Image.open(p).convert('RGB'); d = ImageDraw.Draw(im)
    W = im.width; step = 0.05 if osc > 0.7 else 0.02
    for ax, (idx, sg), horiz in ((0, hx, True), (1, vx, False)):
        c0 = c[idx]
        lo = math.floor((c0 - osc / 2) / step) * step
        v = lo
        while v <= c0 + osc / 2:
            t = ((v - c0) * sg / osc + 0.5)
            px = int(t * W) if horiz else int((1 - t) * W)
            major = abs(round(v / (step * 2)) * step * 2 - v) < 1e-6
            col = (255, 255, 0) if major else (120, 120, 60)
            if horiz:
                d.line([(px, 0), (px, W)], fill=col, width=1)
                if major: d.text((px + 2, 2), f'{"xyz"[idx]}{v:.2f}', fill=(255, 255, 255))
            else:
                d.line([(0, px), (W, px)], fill=col, width=1)
                if major: d.text((2, px + 2), f'{"xyz"[idx]}{v:.2f}', fill=(255, 255, 255))
            v += step
    im.save(f'{EVID}/02_medidas_{n}.jpg', quality=88)
