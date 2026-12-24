"""Parte 3b — texturas finais em assets_hd/crash/textures/:
basecolor (4k/2k jpg), normal (4k/2k png), ORM (4k/2k jpg), FX (2k jpg).
Classificação de materiais por texel: cor base + posição 3D (mapa de posição do bake) -> rugosidade/metal/fuzz/clearcoat.
Roda com o Python do Blender (precisa só de numpy/scipy/PIL):  blender -b --factory-startup --python 05_maps.py"""
import sys, os, json, colorsys
sys.path.insert(0, os.path.dirname(__file__))
from crashlib import WORK, TEX, TMP, EVID
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
base = Image.open(os.path.join(WORK, 'basecolor_orig.png')).convert('RGB')
base.save(os.path.join(TEX, 'crash_basecolor.jpg'), quality=92, subsampling=0)
base2 = base.resize((2048, 2048), Image.LANCZOS)
base2.save(os.path.join(TEX, 'crash_basecolor_2k.jpg'), quality=92, subsampling=0)
nrm = Image.open(os.path.join(WORK, 'bake_normal_4k.png')).convert('RGB')
nrm.save(os.path.join(TEX, 'crash_normal.png'), optimize=True)
nrm.resize((2048, 2048), Image.LANCZOS).save(os.path.join(TEX, 'crash_normal_2k.png'), optimize=True)

N = 2048
rgb = np.asarray(base2).astype(np.float32) / 255
pos = np.load(os.path.join(TMP, 'pos2k.npy'))
gn = np.load(os.path.join(TMP, 'nrm2k.npy'))
ao = np.asarray(Image.open(os.path.join(WORK, 'bake_ao_2k.png')).convert('L')).astype(np.float32) / 255
valid = np.abs(pos).sum(2) > 1e-6
x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
ax = np.abs(x)
mx, mn = rgb.max(2), rgb.min(2)
v = mx
s = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0)
r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
d = np.maximum(mx - mn, 1e-6)
h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
h = np.where(mx - mn < 1e-6, 0, h)

CLASSES = {  # nome: (id, rugosidade, metálico, fuzz, clearcoat, cor de depuração)
    'fur':        (1, 0.75, 0.0, 1.00, 0.0, (255, 140, 0)),
    'fur_short':  (2, 0.70, 0.0, 0.85, 0.0, (240, 200, 140)),
    'hair':       (3, 0.60, 0.0, 0.70, 0.0, (160, 30, 30)),
    'skin':       (4, 0.55, 0.0, 0.15, 0.0, (255, 170, 170)),
    'denim':      (5, 0.85, 0.0, 0.50, 0.0, (40, 80, 200)),
    'vest':       (6, 0.65, 0.0, 0.25, 0.0, (240, 220, 40)),
    'belt':       (7, 0.55, 0.0, 0.00, 0.0, (90, 60, 40)),
    'glove':      (8, 0.50, 0.0, 0.05, 0.0, (70, 70, 110)),
    'sole':       (9, 0.90, 0.0, 0.00, 0.0, (30, 30, 30)),
    'shoe_canvas': (10, 0.65, 0.0, 0.30, 0.0, (110, 110, 160)),
    'shoe_rubber': (11, 0.60, 0.0, 0.00, 0.05, (230, 230, 230)),
    'metal':      (12, 0.35, 1.0, 0.00, 0.0, (0, 255, 255)),
    'eye':        (13, 0.08, 0.0, 0.00, 1.0, (0, 255, 0)),
    'nose':       (14, 0.20, 0.0, 0.00, 0.6, (255, 0, 255)),
    'teeth':      (15, 0.30, 0.0, 0.00, 0.3, (255, 255, 255)),
}
cid = {k: v_[0] for k, v_ in CLASSES.items()}
cls = np.zeros((N, N), np.uint8)

orange = (h > 8) & (h < 42) & (s > 0.5) & (v > 0.35)
tan = (h > 18) & (h < 50) & (s > 0.15) & (s <= 0.5) & (v > 0.55)
bluish = (h > 190) & (h < 260) & (s > 0.2)
greyish = (s < 0.22)
dark = v < 0.3
white = (s < 0.25) & (v > 0.6)
redbrown = ((h < 14) | (h > 335)) & (s > 0.35)

hand_zone = (ax > 0.30) & (z < 0.47) & (z > 0.2)
shoe_zone = z < 0.135
# cabeça: acima do queixo, excluindo a gola do colete nas costas
head_zone = (z > 0.555) & (ax < 0.21) & ~((y > 0.085) & (z < 0.70)) & ~hand_zone
head_zone &= ~((z < 0.60) & (y > 0.03))
torso_zone = (z >= 0.385) & (z < 0.70) & (ax < 0.17) & ~head_zone
belt_zone = (z >= 0.355) & (z < 0.405) & (ax < 0.11)
shorts_zone = (z >= 0.15) & (z < 0.40) & (ax < 0.16)

# 1) padrão: pelo
cls[:] = cid['fur']
# tronco
cls[torso_zone & tan] = cid['fur_short']
vestcol = torso_zone & (bluish | ((h > 35) & (h < 65) & (s > 0.5)) | (redbrown & (s > 0.5) & (v > 0.35)) | ((h > 190) & (h < 260)))
cls[vestcol] = cid['vest']
zipper = torso_zone & greyish & (v > 0.3) & (y < 0.10) & (ax < 0.075) & (z < 0.64)
cls[zipper] = cid['metal']
# shorts / cinto
cls[shorts_zone & (bluish | (greyish & (v < 0.75)))] = cid['denim']
belt = belt_zone & (s < 0.35) & (v < 0.45) & ~((h > 195) & (h < 235) & (s > 0.3))
cls[belt] = cid['belt']
buckle = belt_zone & (ax < 0.035) & (y < 0.085) & greyish & (v > 0.45)
cls[buckle] = cid['metal']
# mãos
cls[hand_zone & ~orange] = cid['glove']
cls[hand_zone & orange] = cid['skin']
# perto do punho, laranja = pelo do antebraço
wrist_fur = hand_zone & orange & (ax < 0.345)
cls[wrist_fur] = cid['fur']
# tênis
cls[shoe_zone] = cid['shoe_canvas']
cls[shoe_zone & (s < 0.3) & (v > 0.5)] = cid['shoe_rubber']
cls[shoe_zone & orange & (z > 0.09)] = cid['fur']
cls[(z < 0.03) & (gn[..., 2] < -0.3)] = cid['sole']
cls[(z < 0.012)] = cid['sole']
# cabeça
cls[head_zone & tan] = cid['fur_short']
muzzle = head_zone & (y < -0.035) & (z < 0.72)
cls[muzzle & (tan | orange)] = cid['skin']
hair = head_zone & redbrown & (v < 0.75) & (z > 0.795) & ~orange
cls[hair] = cid['hair']
cls[head_zone & (z > 0.865) & (ax < 0.075)] = cid['hair']
brow = head_zone & (v < 0.42) & (s > 0.25) & (z > 0.735) & (y < 0.07) & (ax < 0.13)
cls[brow] = cid['hair']
ear_in = head_zone & (ax > 0.085) & (z > 0.76) & (h < 25) & (s > 0.2) & (s < 0.55) & (v > 0.55)
cls[ear_in] = cid['skin']
# olhos: centros a partir dos texels verdes (íris)
iris = head_zone & (h > 60) & (h < 160) & (s > 0.25) & valid
eyes = {}
for side, m in (('l', iris & (x > 0)), ('r', iris & (x < 0))):
    c = pos[m].mean(0) if m.any() else None
    eyes[side] = c
print('iris centers', eyes)
eye_r = 0.034
for side, c in eyes.items():
    if c is None:
        continue
    dd = np.linalg.norm(pos - c, axis=2)
    cand = (dd < eye_r) & head_zone & (white | (h > 60) & (h < 160) | (v < 0.25) | (s < 0.3))
    # crescer a partir da íris só por texels claros/verdes/pretos
    cls[cand] = cid['eye']
nose = head_zone & (y < -0.125) & (v < 0.42) & (z > 0.62)
cls[nose] = cid['nose']
teeth = head_zone & white & (z > 0.585) & (z < 0.70) & (y < 0.03)
for c in eyes.values():
    if c is not None:
        teeth &= np.linalg.norm(pos - c, axis=2) > eye_r + 0.01
cls[teeth] = cid['teeth']

# filtro de maioria 3x3 para tirar ruído de classificação e preencher fora das ilhas
def majority(c, it=1):
    for _ in range(it):
        best = np.zeros_like(c); bestn = np.zeros(c.shape, np.int16)
        for k in np.unique(c):
            n = ndi.uniform_filter((c == k).astype(np.float32), 5)
            m = n > bestn / 1.0
            cnt = (n * 25).astype(np.int16)
            upd = cnt > bestn
            best[upd] = k; bestn[upd] = cnt[upd]
        c = best
    return c


cls_f = majority(cls, 1)
# classes pequenas e nítidas não passam pelo filtro
for k in ('eye', 'teeth', 'nose', 'metal'):
    cls_f[cls == cid[k]] = cid[k]
    cls_f[(cls_f == cid[k]) & (cls != cid[k])] = cls[(cls_f == cid[k]) & (cls != cid[k])]
cls = cls_f
# dilatação: texels fora das ilhas recebem a classe/AO do texel válido mais próximo
idx = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
cls = cls[idx[0], idx[1]]
ao = ao[idx[0], idx[1]]

lut = np.zeros((16, 4), np.float32); dbg = np.zeros((16, 3), np.uint8)
for k, (i, ro, me, fu, cc, col) in CLASSES.items():
    lut[i] = (ro, me, fu, cc); dbg[i] = col
val = lut[cls]
rough, metal, fuzz, coat = [val[..., i] for i in range(4)]
# micro-variação de rugosidade a partir do detalhe da cor (passa-alta da luminância)
lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
hp = lum - ndi.gaussian_filter(lum, 6)
rough = rough - np.clip(hp, -0.15, 0.15) * 0.6 * (1 - metal) * (coat < 0.5)
# metal gasto: rugosidade varia com a luminância
rough = np.where(metal > 0.5, np.clip(0.42 - 0.25 * (lum - 0.5), 0.2, 0.55), rough)
# suaviza fronteiras 1px
sm = lambda a: ndi.gaussian_filter(a, 0.8)
rough, metal, fuzz, coat = np.clip(sm(rough), 0.04, 1), np.clip(sm(metal), 0, 1), np.clip(sm(fuzz), 0, 1), np.clip(sm(coat), 0, 1)
ao_m = np.clip(ndi.gaussian_filter(ao, 0.7), 0, 1) ** 1.6       # AO moderado
orm = np.stack([ao_m, rough, metal], 2)
orm_i = Image.fromarray((orm * 255 + 0.5).astype(np.uint8))
orm_i.save(os.path.join(TEX, 'crash_orm_2k.jpg'), quality=92, subsampling=0)
orm_i.resize((4096, 4096), Image.BICUBIC).save(os.path.join(TEX, 'crash_orm.jpg'), quality=92, subsampling=0)
fx = np.stack([fuzz, coat, np.zeros_like(fuzz)], 2)
Image.fromarray((fx * 255 + 0.5).astype(np.uint8)).save(os.path.join(TEX, 'crash_fx.jpg'), quality=92, subsampling=0)
Image.fromarray(dbg[cls]).save(os.path.join(WORK, 'material_classes_2k.png'))
area = {k: float(((cls == i) & valid).sum() / valid.sum()) for k, (i, *_) in CLASSES.items()}
json.dump({'classes': {k: {'id': c[0], 'roughness': c[1], 'metallic': c[2], 'fuzz': c[3], 'clearcoat': c[4], 'uv_area_share': round(area[k], 4)} for k, c in CLASSES.items()},
           'eye_centers': {k: (None if c is None else [float(t) for t in c]) for k, c in eyes.items()}},
          open(os.path.join(WORK, 'material_classes.json'), 'w'), indent=1)
print('AREA', area)
