"""Parte 3b — texturas finais em assets_hd/cortex/textures/:
basecolor (4k/2k jpg), normal (4k/2k png), ORM (4k/2k jpg), FX (2k jpg).
Classificação de materiais por texel: cor base + posição 3D (mapa de posição do bake) -> rugosidade/metal/fuzz/clearcoat.
Roda com o Python do Blender (precisa só de numpy/scipy/PIL):  blender -b --factory-startup --python 05_maps.py"""
import sys, os, json, colorsys
sys.path.insert(0, os.path.dirname(__file__))
from cortexlib import WORK, TEX, TMP, EVID
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
base = Image.open(os.path.join(WORK, 'basecolor_orig.png')).convert('RGB')
base.save(os.path.join(TEX, 'cortex_basecolor.jpg'), quality=92, subsampling=0)
base2 = base.resize((2048, 2048), Image.LANCZOS)
base2.save(os.path.join(TEX, 'cortex_basecolor_2k.jpg'), quality=92, subsampling=0)
nrm = Image.open(os.path.join(WORK, 'bake_normal_4k.png')).convert('RGB')
nrm.save(os.path.join(TEX, 'cortex_normal.png'), optimize=True)
nrm.resize((2048, 2048), Image.LANCZOS).save(os.path.join(TEX, 'cortex_normal_2k.png'), optimize=True)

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
    'skin':        (1, 0.50, 0.0, 0.10, 0.00, (255, 170, 170)),
    'hair':        (2, 0.45, 0.0, 0.55, 0.00, (160, 30, 30)),
    'coat':        (3, 0.75, 0.0, 0.35, 0.00, (235, 235, 235)),
    'coat_trim':   (4, 0.60, 0.0, 0.15, 0.00, (240, 200, 40)),
    'leather':     (5, 0.42, 0.0, 0.00, 0.15, (60, 60, 90)),
    'shirt':       (6, 0.70, 0.0, 0.20, 0.00, (40, 80, 200)),
    'glove_pad':   (7, 0.50, 0.0, 0.00, 0.10, (255, 140, 0)),
    'boot':        (8, 0.48, 0.0, 0.00, 0.10, (110, 110, 160)),
    'sole':        (9, 0.90, 0.0, 0.00, 0.00, (30, 30, 30)),
    'metal':       (10, 0.35, 1.0, 0.00, 0.00, (0, 255, 255)),
    'eye':         (11, 0.08, 0.0, 0.00, 1.00, (0, 255, 0)),
    'teeth':       (12, 0.25, 0.0, 0.00, 0.40, (255, 255, 255)),
}
cid = {k: v_[0] for k, v_ in CLASSES.items()}
cls = np.zeros((N, N), np.uint8)

dark = v < 0.27
white = (s < 0.22) & (v > 0.55)
grey = (s < 0.22) & (v >= 0.2) & (v <= 0.6)
yellow = (h > 30) & (h < 62) & (s > 0.4) & (v > 0.4)
red = ((h < 14) | (h > 340)) & (s > 0.45) & (v > 0.3)
skin_tone = (h > 14) & (h < 58) & (s > 0.2) & (v > 0.42)
brown = (h < 32) & (s > 0.25) & (v > 0.12) & (v < 0.5)

hand_zone = (ax > 0.215) & (z < 0.345)
boot_zone = (z < 0.20) & ~hand_zone
lowface = (z > 0.50) & (z <= 0.615) & (y < -0.03) & (ax < 0.075) & (dark | skin_tone | ((s < 0.25) & (v > 0.5) & (ax < 0.045) & (z > 0.53) & (z < 0.59)))   # barba, queixo, dentes
head_zone = ((z > 0.615) & ~((y > 0.05) & (z < 0.66) & (s < 0.25) & (v > 0.5))) | lowface
body_zone = ~head_zone & ~hand_zone & ~boot_zone
inner_zone = body_zone & (ax < 0.075) & (y < 0.06) & (z > 0.36)          # camisa/colete escuro sob o jaleco aberto

# corpo: padrão = tecido do jaleco
cls[:] = cid['coat']
cls[body_zone & (yellow | red)] = cid['coat_trim']
cls[body_zone & dark] = cid['leather']                                   # calça, cinto, tiras
cls[inner_zone & dark] = cid['shirt']
buckle = body_zone & (z > 0.385) & (z < 0.455) & (ax < 0.04) & (y < 0.03) & yellow
cls[buckle] = cid['metal']
cls[body_zone & grey & (z > 0.385) & (z < 0.455) & (y < 0.03) & (ax < 0.13) & (v < 0.5)] = cid['metal']       # fivelas das tiras
cls[inner_zone & grey & (ax < 0.012) & (v > 0.3)] = cid['metal']         # zíper
# mãos
cls[hand_zone] = cid['leather']
cls[hand_zone & (yellow | red)] = cid['glove_pad']
cls[hand_zone & brown & ~dark] = cid['skin']
# botas
cls[boot_zone] = cid['boot']
cls[boot_zone & (z >= 0.13) & ~dark] = cid['coat']                      # barra do jaleco
cls[boot_zone & (z >= 0.13) & dark] = cid['leather']
cls[boot_zone & (z < 0.13) & grey & (v > 0.4)] = cid['metal']            # fivelas das botas
cls[(z < 0.03) & (gn[..., 2] < -0.3)] = cid['sole']
cls[(z < 0.012)] = cid['sole']
# cabeça
cls[head_zone] = cid['skin']
cls[head_zone & (v < 0.30)] = cid['hair']
cls[head_zone & (s < 0.25) & (v < 0.5) & (v >= 0.2) & (y > 0.02)] = cid['hair']        # reflexos claros do cabelo
nplate = head_zone & (ax < 0.058) & (y < -0.08) & (z > 0.672) & (z < 0.775) & (s < 0.28) & (v < 0.66) & (v > 0.18)
cls[nplate] = cid['metal']
face_front = head_zone & (y < -0.03) & (ax < 0.115)
eyes = {}
eye_m = face_front & white & (z > 0.595) & (z < 0.65) & (ax > 0.018) & (ax < 0.085)
for side, m in (('l', eye_m & (x > 0)), ('r', eye_m & (x < 0))):
    eyes[side] = pos[m & valid].mean(0) if (m & valid).any() else None
print('eye centers', eyes)
eye_r = 0.027
for side, c in eyes.items():
    if c is None:
        continue
    dd = np.linalg.norm(pos - c, axis=2)
    cls[(dd < eye_r) & face_front & (z < 0.652) & (white | ((dd < 0.017) & ~skin_tone))] = cid['eye']
teeth = face_front & (s < 0.25) & (v > 0.5) & (z > 0.53) & (z < 0.59) & (ax < 0.05)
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
for k in ('eye', 'teeth', 'metal'):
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
orm_i.save(os.path.join(TEX, 'cortex_orm_2k.jpg'), quality=92, subsampling=0)
orm_i.resize((4096, 4096), Image.BICUBIC).save(os.path.join(TEX, 'cortex_orm.jpg'), quality=92, subsampling=0)
fx = np.stack([fuzz, coat, np.zeros_like(fuzz)], 2)
Image.fromarray((fx * 255 + 0.5).astype(np.uint8)).save(os.path.join(TEX, 'cortex_fx.jpg'), quality=92, subsampling=0)
Image.fromarray(dbg[cls]).save(os.path.join(WORK, 'material_classes_2k.png'))
area = {k: float(((cls == i) & valid).sum() / valid.sum()) for k, (i, *_) in CLASSES.items()}
json.dump({'classes': {k: {'id': c[0], 'roughness': c[1], 'metallic': c[2], 'fuzz': c[3], 'clearcoat': c[4], 'uv_area_share': round(area[k], 4)} for k, c in CLASSES.items()},
           'eye_centers': {k: (None if c is None else [float(t) for t in c]) for k, c in eyes.items()}},
          open(os.path.join(WORK, 'material_classes.json'), 'w'), indent=1)
print('AREA', area)
