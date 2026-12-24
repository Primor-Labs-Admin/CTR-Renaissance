"""Vistas ortográficas com grade (0.05) do MASTER para medir articulações. Uso: 02c_measure.py"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from dingolib import *
from PIL import Image, ImageDraw
open_blend(os.path.join(BLEND_DIR, 'dingo_master.blend'))
ob = bpy.data.objects['dingo_MASTER']
setup_render((1200, 1200)); add_lights()
SH = [  # nome, centro, az, el, escala orto, eixos (h, v) e sinais
    ('front', (0, 0, 0.47), 0, 0, 1.0, 'x', 'z'), ('left', (0, 0.05, 0.47), 90, 0, 1.0, 'y', 'z'), ('top', (0, 0.05, 0.47), 0, 89.99, 1.0, 'x', 'y'), ('back', (0, 0, 0.47), 180, 0, 1.0, 'x', 'z'),
    ('head_front', (0, 0, 0.75), 0, 0, 0.45, 'x', 'z'), ('head_left', (0, -0.08, 0.75), 90, 0, 0.45, 'y', 'z'), ('handL_front', (0.34, 0.03, 0.30), 0, 0, 0.3, 'x', 'z'), ('handL_left', (0.34, 0.03, 0.30), 90, 0, 0.3, 'y', 'z'),
    ('handL_top', (0.34, 0.03, 0.30), 0, 89.99, 0.3, 'x', 'y'), ('handL_bottom', (0.34, 0.03, 0.30), 0, -89.99, 0.3, 'x', 'y'), ('tail_top', (0.15, 0.2, 0.2), 0, 89.99, 0.6, 'x', 'y'), ('tail_back', (0.15, 0.2, 0.2), 180, 0, 0.6, 'x', 'z'),
    ('mouth', (0, -0.2, 0.70), 30, -10, 0.25, None, None), ('mouth_low', (0, -0.2, 0.70), 0, -45, 0.25, None, None), ('legs_front', (0, 0, 0.2), 0, 0, 0.5, 'x', 'z'), ('legs_left', (0, 0.05, 0.2), 90, 0, 0.5, 'y', 'z')]
ps = []
for n, c, az, el, osc, hx, vx in SH:
    cam = view_cam(n, c, 5, az, el, ortho=osc)
    p = f'{TMP}/meas_{n}.png'; render_to(p, cam)
    if hx:
        im = Image.open(p).convert('RGB'); dr = ImageDraw.Draw(im)
        ci = {'x': 0, 'y': 1, 'z': 2}
        hc, vc = c[ci[hx]], c[ci[vx]]
        hs = 1
        if n in ('back', 'tail_back'): hs = -1          # visto de trás: +x à esquerda da imagem
        if hx == 'y': hs = -1 if az == 90 else 1        # câmera em +X olhando -X: +y à esquerda? (direita da câmera = +Y)
        if hx == 'y' and az == 90: hs = 1
        vs = 1
        if vx == 'y': vs = 1 if el > 0 else -1          # topo: cima da imagem = +Y (trás)
        step = 0.05 if osc > 0.5 else 0.02
        import math as _m
        for k in range(-40, 41):
            val = round(k * step, 3)
            px_ = 600 + hs * (val - hc) / osc * 1200
            if 0 <= px_ < 1200:
                dr.line([(px_, 0), (px_, 1200)], fill=(255, 255, 0) if k % 2 == 0 else (120, 120, 0), width=1)
                if k % 2 == 0: dr.text((px_ + 2, 2), f'{hx}{val:g}', fill=(255, 255, 255))
            py_ = 600 - vs * (val - vc) / osc * 1200
            if 0 <= py_ < 1200:
                dr.line([(0, py_), (1200, py_)], fill=(0, 255, 255) if k % 2 == 0 else (0, 120, 120), width=1)
                if k % 2 == 0: dr.text((2, py_ + 2), f'{vx}{val:g}', fill=(255, 255, 255))
        im.save(p)
    ps.append(p)
for i in range(0, len(ps), 4):
    montage(ps[i:i + 4], f'{EVID}/02_medidas_{i // 4}.jpg', cols=2, labels=[s[0] for s in SH[i:i + 4]])
