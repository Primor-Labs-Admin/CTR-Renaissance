"""Comparação visual MASTER x LODs (texturizado, vários ângulos + close-ups de rosto e mão + wireframe).
Uso: ... 03b_lod_compare.py -- [arquivo.blend] [sufixo]"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from puralib import *
a = args()
blend = a[0] if a else os.path.join(BLEND_DIR, 'pura_lods.blend')
suf = a[1] if len(a) > 1 else ''
open_blend(blend)
names = ['pura_MASTER'] + [f'pura_{l}' for l in LODS]
obs = [bpy.data.objects[n] for n in names]
setup_render((640, 720)); add_lights()
shots = [('front', (0, 0.05, 0.46), 3.0, 0, 5, 85), ('fl', (0, 0.05, 0.46), 3.0, 45, 15, 85), ('back', (0, 0.05, 0.46), 3.0, 200, 10, 85),
         ('face', (0, -0.05, 0.74), 1.9, 25, 5, 100), ('hand', (0.34, 0.03, 0.31), 1.0, 30, 0, 100), ('feet', (0, 0.0, 0.1), 1.6, 30, 20, 100), ('tail', (0.1, 0.18, 0.2), 1.8, 160, 15, 100)]
cams = [view_cam(n, c, d, az, el, lens=l) for n, c, d, az, el, l in shots]
rows = []
for o in obs:
    for p in obs:
        p.hide_render = p is not o
    for (n, *_), cam in zip(shots, cams):
        f = f'{TMP}/lodcmp_{o.name}_{n}.png'; render_to(f, cam); rows.append(f)
labels = [f'{o.name} {tri_count(o)}t {s[0]}' for o in obs for s in shots]
montage(rows, f'{EVID}/03_lod_compare{suf}.jpg', cols=len(shots), labels=labels)
# wireframe (workbench não disponível headless em todos os sistemas: usa modificador wireframe barato)
rows = []
wm = bpy.data.materials.new('wire'); wm.use_nodes = True
wm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0, 0, 0, 1)
for o in obs[1:]:
    for p in obs:
        p.hide_render = p is not o
    m = o.modifiers.new('w', 'WIREFRAME'); m.thickness = 0.0006; m.use_replace = False; m.material_offset = 1
    o.data.materials.append(wm)
    for (n, *_), cam in list(zip(shots, cams))[1:5:1]:
        f = f'{TMP}/lodwire_{o.name}_{n}.png'; render_to(f, cam); rows.append(f)
    o.modifiers.remove(m); o.data.materials.pop(index=1)
montage(rows, f'{EVID}/03_lod_wire{suf}.jpg', cols=4)
