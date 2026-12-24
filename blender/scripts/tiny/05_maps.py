"""Parte 3b — texturas finais em assets_hd/tiny/textures/:
basecolor (4k/2k jpg), normal (4k/2k png), ORM (4k/2k jpg), FX (2k jpg).
Classificação de materiais por texel: cor base + posição 3D (mapa de posição do bake) -> rugosidade/metal/fuzz/clearcoat.
Roda com o Python do Blender (precisa só de numpy/scipy/PIL):  blender -b --factory-startup --python 05_maps.py"""
import sys, os, json, colorsys
sys.path.insert(0, os.path.dirname(__file__))
from tinylib import WORK, TEX, TMP, EVID
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
base = Image.open(os.path.join(WORK, 'basecolor_orig.png')).convert('RGB')
base.save(os.path.join(TEX, 'tiny_basecolor.jpg'), quality=92, subsampling=0)
base2 = base.resize((2048, 2048), Image.LANCZOS)
base2.save(os.path.join(TEX, 'tiny_basecolor_2k.jpg'), quality=92, subsampling=0)
nrm = Image.open(os.path.join(WORK, 'bake_normal_4k.png')).convert('RGB')
nrm.save(os.path.join(TEX, 'tiny_normal.png'), optimize=True)
nrm.resize((2048, 2048), Image.LANCZOS).save(os.path.join(TEX, 'tiny_normal_2k.png'), optimize=True)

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
    'fur':          (1, 0.75, 0.0, 1.00, 0.0, (255, 140, 0)),
    'fur_short':    (2, 0.70, 0.0, 0.85, 0.0, (240, 200, 140)),
    'hand':         (3, 0.62, 0.0, 0.45, 0.0, (255, 170, 170)),
    'cloth':        (4, 0.80, 0.0, 0.30, 0.0, (60, 200, 60)),
    'denim':        (5, 0.85, 0.0, 0.50, 0.0, (40, 80, 200)),
    'leather':      (6, 0.52, 0.0, 0.03, 0.0, (120, 70, 30)),
    'metal':        (7, 0.38, 1.0, 0.00, 0.0, (0, 255, 255)),
    'pauldron':     (8, 0.50, 0.0, 0.03, 0.0, (200, 0, 100)),
    'pauldron_metal': (9, 0.36, 1.0, 0.00, 0.0, (100, 0, 200)),
    'boot':         (10, 0.60, 0.0, 0.05, 0.0, (110, 110, 160)),
    'sole':         (11, 0.90, 0.0, 0.00, 0.0, (30, 30, 30)),
    'kneepad':      (12, 0.45, 0.0, 0.00, 0.15, (200, 200, 200)),
    'claw':         (13, 0.28, 0.0, 0.00, 0.50, (90, 60, 40)),
    'eye':          (14, 0.08, 0.0, 0.00, 1.00, (0, 255, 0)),
    'nose':         (15, 0.20, 0.0, 0.00, 0.60, (255, 0, 255)),
    'teeth':        (16, 0.30, 0.0, 0.00, 0.30, (255, 255, 255)),
    'mouth':        (17, 0.25, 0.0, 0.00, 0.60, (160, 30, 30)),
}
cid = {k: v_[0] for k, v_ in CLASSES.items()}
cls = np.zeros((N, N), np.uint8)

orange = (h > 6) & (h < 36) & (s > 0.58) & (v > 0.42)                 # pelo laranja
cream = (h > 15) & (h < 55) & (s > 0.10) & (s <= 0.50) & (v > 0.58)   # pelo creme (focinho/peito/palmas)
grey = (s < 0.24) & (v > 0.22)                                        # metal / borracha
blue = (h > 185) & (h < 260) & (s > 0.18)
green = (h > 55) & (h < 170) & (s > 0.22)
yellow = (h > 36) & (h <= 62) & (s > 0.30) & (v > 0.45)
brown = ~orange & ~cream & ~grey & ~blue & ~green & ((h < 45) | (h > 335)) & (v < 0.62)
white = (s < 0.22) & (v > 0.62)

hand_zone = (ax > 0.27) & (z < 0.405)
boot_zone = (z < 0.150) & ~hand_zone
head_zone = (z > 0.635) & (ax < 0.135) & (y < 0.075)
head_zone |= (z > 0.83) & (ax < 0.14)
bracer_zone = (ax > 0.22) & (z >= 0.385) & (z < 0.545) & ~hand_zone
shoulder_zone = (ax > 0.105) & (z > 0.655) & ~head_zone
torso_zone = (ax < 0.215) & (z >= 0.435) & (z <= 0.735) & ~head_zone & ~(shoulder_zone & (z > 0.70))
belt_zone = (ax < 0.125) & (z >= 0.385) & (z < 0.440)
shorts_zone = (ax < 0.175) & (z >= 0.215) & (z < 0.430) & ~hand_zone
knee_zone = (ax < 0.16) & (z > 0.185) & (z < 0.295) & (y < 0.075) & ~hand_zone

# 1) padrão: pelo
cls[:] = cid['fur']
cls[cream] = cid['fur_short']
# tronco: regata, alças/arnês
cls[torso_zone & (green | yellow)] = cid['cloth']
cls[torso_zone & brown & (v < 0.50)] = cid['leather']
cls[torso_zone & grey & (ax > 0.10)] = cid['metal']
# shorts, coldres, cinto, joelheiras
cls[shorts_zone & (blue | (s < 0.30))] = cid['denim']
cls[shorts_zone & brown] = cid['leather']
cls[knee_zone & grey & ~blue] = cid['kneepad']
cls[belt_zone & brown] = cid['leather']
cls[belt_zone & grey & (v > 0.40) & (ax < 0.045) & (y < 0.03)] = cid['metal']
# braçadeiras
cls[bracer_zone & ~orange & ~cream] = cid['leather']
cls[bracer_zone & grey] = cid['metal']
cls[bracer_zone & yellow & (s > 0.35)] = cid['metal']          # argola de latão
# ombreiras
cls[shoulder_zone & ~orange & ~cream & ~green & ~yellow] = cid['pauldron']
cls[shoulder_zone & grey] = cid['pauldron_metal']
# mãos
cls[hand_zone] = cid['hand']
cls[hand_zone & (v < 0.36) & (z < 0.305)] = cid['claw']
# botas
cls[boot_zone] = cid['boot']
cls[boot_zone & brown & (s > 0.30)] = cid['leather']
cls[boot_zone & orange] = cid['fur']
cls[(z < 0.028) & (gn[..., 2] < -0.3) & ~hand_zone] = cid['sole']
cls[(z < 0.012) & ~hand_zone] = cid['sole']
# cabeça
iris = head_zone & (h > 50) & (h < 110) & (s > 0.35) & (v > 0.45) & (z > 0.77) & (z < 0.83) & (y < -0.05) & valid
eyes = {}
for side, m in (('l', iris & (x > 0)), ('r', iris & (x < 0))):
    eyes[side] = pos[m].mean(0) if m.any() else None
print('iris centers', eyes, int(iris.sum()))
eye_r = 0.017
for side, c in eyes.items():
    if c is None:
        continue
    dd = np.linalg.norm(pos - c, axis=2)
    cls[(dd < eye_r) & head_zone & (white | ((h > 40) & (h < 110) & (s > 0.2)) | (v < 0.22))] = cid['eye']
nose = head_zone & (y < -0.165) & (v < 0.40) & (z > 0.725) & (z < 0.80) & (ax < 0.035)
cls[nose] = cid['nose']
mouth_zone = head_zone & (z > 0.655) & (z < 0.745) & (y < -0.045) & (ax < 0.075)
cls[mouth_zone & ((h < 12) | (h > 330)) & (s > 0.35) & (v < 0.55)] = cid['mouth']
cls[mouth_zone & (s < 0.26) & (v > 0.60)] = cid['teeth']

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
for k in ('eye', 'teeth', 'nose', 'metal', 'claw'):
    cls_f[cls == cid[k]] = cid[k]
    cls_f[(cls_f == cid[k]) & (cls != cid[k])] = cls[(cls_f == cid[k]) & (cls != cid[k])]
cls = cls_f
# dilatação: texels fora das ilhas recebem a classe/AO do texel válido mais próximo
idx = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
cls = cls[idx[0], idx[1]]
ao = ao[idx[0], idx[1]]

lut = np.zeros((32, 4), np.float32); dbg = np.zeros((32, 3), np.uint8)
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
orm_i.save(os.path.join(TEX, 'tiny_orm_2k.jpg'), quality=92, subsampling=0)
orm_i.resize((4096, 4096), Image.BICUBIC).save(os.path.join(TEX, 'tiny_orm.jpg'), quality=92, subsampling=0)
fx = np.stack([fuzz, coat, np.zeros_like(fuzz)], 2)
Image.fromarray((fx * 255 + 0.5).astype(np.uint8)).save(os.path.join(TEX, 'tiny_fx.jpg'), quality=92, subsampling=0)
Image.fromarray(dbg[cls]).save(os.path.join(WORK, 'material_classes_2k.png'))
area = {k: float(((cls == i) & valid).sum() / valid.sum()) for k, (i, *_) in CLASSES.items()}
json.dump({'classes': {k: {'id': c[0], 'roughness': c[1], 'metallic': c[2], 'fuzz': c[3], 'clearcoat': c[4], 'uv_area_share': round(area[k], 4)} for k, c in CLASSES.items()},
           'eye_centers': {k: (None if c is None else [float(t) for t in c]) for k, c in eyes.items()}},
          open(os.path.join(WORK, 'material_classes.json'), 'w'), indent=1)
print('AREA', area)
