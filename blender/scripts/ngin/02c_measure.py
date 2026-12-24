"""Medição: vistas ortográficas do MASTER com grade (unidades nativas) para localizar articulações e zonas."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from nginlib import *
from PIL import Image, ImageDraw
open_blend(os.path.join(BLEND_DIR, 'ngin_master.blend'))
ob = bpy.data.objects['ngin_MASTER']
setup_render((1600, 1600)); add_lights()
a = args()
# nome, centro, az, el, escala orto
shots = [('front', (0, 0, 0.47), 0, 0, 1.0), ('left', (0, 0.04, 0.47), 90, 0, 1.0), ('back', (0, 0, 0.47), 180, 0, 1.0), ('top', (0, 0.04, 0.47), 0, 89.99, 1.0), ('right', (0, 0.04, 0.47), -90, 0, 1.0),
         ('head_front', (-0.03, 0, 0.75), 0, 0, 0.45), ('head_left', (0, 0.02, 0.75), 90, 0, 0.45), ('head_right', (0, 0.02, 0.75), -90, 0, 0.45), ('head_back', (-0.03, 0, 0.75), 180, 0, 0.45), ('head_top', (-0.03, 0.02, 0.75), 0, 89.99, 0.45),
         ('handL_front', (0.31, 0.03, 0.30), 0, 0, 0.3), ('handL_left', (0.31, 0.03, 0.30), 90, 0, 0.3), ('handL_top', (0.31, 0.03, 0.30), 0, 89.99, 0.3), ('handL_bot', (0.31, 0.03, 0.30), 0, -89.99, 0.3),
         ('torso_front', (0, 0, 0.5), 0, 0, 0.5), ('torso_left', (0, 0.04, 0.5), 90, 0, 0.5), ('legs_front', (0, 0, 0.17), 0, 0, 0.45), ('legs_left', (0, 0.02, 0.17), 90, 0, 0.45)]
for n, c, az, el, osc in shots:
    if a and n not in a[0].split(','):
        continue
    cam = view_cam(n, c, 5, az, el, ortho=osc)
    p = f'{TMP}/meas_{n}.png'; render_to(p, cam)
    im = Image.open(p).convert('RGB'); dr = ImageDraw.Draw(im)
    W = im.width; step = 0.05 if osc > 0.6 else 0.02
    # eixos da imagem: h = horizontal (mundo), v = vertical
    if abs(el) > 80:
        hname, vname = 'x', 'y'; h0, v0 = c[0], c[1]; hs = 1 if el > 0 else 1; vs = 1 if el > 0 else -1
    elif az == 0: hname, vname, h0, v0, hs, vs = 'x', 'z', c[0], c[2], 1, 1
    elif az == 180: hname, vname, h0, v0, hs, vs = 'x', 'z', c[0], c[2], -1, 1
    elif az == 90: hname, vname, h0, v0, hs, vs = 'y', 'z', c[1], c[2], 1, 1
    else: hname, vname, h0, v0, hs, vs = 'y', 'z', c[1], c[2], -1, 1
    k = W / osc
    import math as _m
    for i in range(-40, 41):
        hv = round(_m.floor(h0 / step) * step + i * step, 4); px = W / 2 + (hv - h0) * hs * k
        if 0 <= px < W:
            dr.line([(px, 0), (px, W)], fill=(255, 255, 0) if abs(hv) < 1e-6 else (90, 200, 255), width=1); dr.text((px + 2, 2), f'{hname}{hv:.2f}', fill=(255, 255, 255))
        vv = round(_m.floor(v0 / step) * step + i * step, 4); py = W / 2 - (vv - v0) * vs * k
        if 0 <= py < W:
            dr.line([(0, py), (W, py)], fill=(90, 200, 255), width=1); dr.text((2, py + 2), f'{vname}{vv:.2f}', fill=(255, 255, 255))
    im.save(f'{TMP}/measg_{n}.png')
