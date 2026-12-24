"""Parte 3b — texturas finais em assets_hd/dingo/textures/:
basecolor (4k/2k jpg), normal (4k/2k png), ORM (4k/2k jpg), FX (2k jpg).
Classificação de materiais por texel: cor base + posição 3D (mapa de posição do bake) -> rugosidade/metal/fuzz/clearcoat.
Roda com o Python do Blender (precisa só de numpy/scipy/PIL):  blender -b --factory-startup --python 05_maps.py"""
import sys, os, json, colorsys
sys.path.insert(0, os.path.dirname(__file__))
from dingolib import WORK, TEX, TMP, EVID
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
base = Image.open(os.path.join(WORK, 'basecolor_orig.png')).convert('RGB')
base.save(os.path.join(TEX, 'dingo_basecolor.jpg'), quality=92, subsampling=0)
base2 = base.resize((2048, 2048), Image.LANCZOS)
base2.save(os.path.join(TEX, 'dingo_basecolor_2k.jpg'), quality=92, subsampling=0)
nrm = Image.open(os.path.join(WORK, 'bake_normal_4k.png')).convert('RGB')
nrm.save(os.path.join(TEX, 'dingo_normal.png'), optimize=True)
nrm.resize((2048, 2048), Image.LANCZOS).save(os.path.join(TEX, 'dingo_normal_2k.png'), optimize=True)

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
    'fur':         (1, 0.62, 0.0, 0.55, 0.00, (200, 100, 40)),      # pelo castanho (cabeça, braços, costas)
    'belly':       (2, 0.55, 0.0, 0.30, 0.00, (240, 220, 170)),     # pelo/escamas creme (peito, papo, mandíbula)
    'croc':        (3, 0.48, 0.0, 0.00, 0.05, (90, 60, 30)),        # escamas da cauda e dos ombros
    'leather':     (4, 0.58, 0.0, 0.00, 0.03, (60, 60, 90)),        # colete, cinto, tiras, luvas
    'trim':        (5, 0.62, 0.0, 0.10, 0.00, (240, 200, 40)),      # frisos amarelos/vermelhos, munhequeira
    'fabric':      (6, 0.85, 0.0, 0.30, 0.00, (150, 150, 110)),     # calça cáqui
    'boot':        (7, 0.56, 0.0, 0.00, 0.04, (110, 110, 160)),
    'sole':        (8, 0.92, 0.0, 0.00, 0.00, (30, 30, 30)),        # borracha
    'metal':       (9, 0.35, 1.0, 0.00, 0.00, (0, 255, 255)),
    'eye':         (10, 0.08, 0.0, 0.00, 1.00, (0, 255, 0)),
    'teeth':       (11, 0.25, 0.0, 0.00, 0.40, (255, 255, 255)),
    'nose':        (12, 0.36, 0.0, 0.00, 0.18, (255, 120, 200)),    # focinho úmido + interior da boca
    'claw':        (13, 0.40, 0.0, 0.00, 0.15, (160, 160, 160)),    # unhas
    'hair':        (14, 0.50, 0.0, 0.60, 0.00, (160, 30, 30)),      # sobrancelhas
}
cid = {k: v_[0] for k, v_ in CLASSES.items()}
cls = np.zeros((N, N), np.uint8)

dark = v < 0.27
cream = (s < 0.48) & (v > 0.55) & (h > 20) & (h < 60)
white = (s < 0.22) & (v > 0.60)
grey = (s < 0.24) & (v >= 0.22) & (v <= 0.72)
bluegrey = (h > 170) & (h < 250) & (s > 0.08) & (v > 0.25)
yellow = (h > 34) & (h < 58) & (s > 0.55) & (v > 0.50)
red = ((h < 12) | (h > 345)) & (s > 0.50) & (v > 0.30)
orange = (h > 10) & (h < 34) & (s > 0.45) & (v > 0.30)
olive = (h > 30) & (h < 75) & (s < 0.58) & (v < 0.50)
khaki = (h > 30) & (h < 62) & (s > 0.18) & (s < 0.60) & (v > 0.38)
pink = ((h < 22) | (h > 335)) & (s > 0.15) & (s < 0.50) & (v > 0.50)

hand_zone = (ax > 0.25) & (z < 0.462) & (y < 0.13)
boot_zone = (z < 0.155) & (y < 0.125) & (ax < 0.21)
tail_zone = (y > 0.128) & (z < 0.405) & ~hand_zone
head_zone = (((z > 0.655) & (ax < 0.135) & (y < 0.10)) | (z > 0.76)) & ~hand_zone
legs_zone = (z >= 0.155) & (z < 0.418) & (y <= 0.128) & ~hand_zone & ~tail_zone
legs_zone |= (z < 0.155) & ~boot_zone & ~tail_zone & ~hand_zone
torso_zone = ~hand_zone & ~boot_zone & ~tail_zone & ~head_zone & ~legs_zone

# padrão = pelo
cls[:] = cid['fur']
# tronco e braços: pelo castanho, peito creme, colete de couro, frisos, fivelas
cls[torso_zone & cream & (ax < 0.10) & (y < 0.02)] = cid['belly']
vest = torso_zone & (ax < 0.185) & (olive | dark | ((v < 0.36) & (s < 0.62)))
vest |= torso_zone & (ax < 0.168) & (z > 0.458) & (z < 0.70) & ~(cream & (ax < 0.10) & (y < 0.02)) & ~((ax < 0.075) & (y < -0.02))      # colete: geométrico (o couro gasto tem manchas alaranjadas)
vest &= ~(torso_zone & (z > 0.655) & (ax < 0.10) & (y < 0.0))                                                                          # pescoço à frente fica pelo
cls[vest] = cid['leather']
cls[torso_zone & (ax < 0.185) & (yellow | red) & (z < 0.64)] = cid['trim']
cls[torso_zone & (ax < 0.19) & (bluegrey | (grey & (v > 0.35))) & (y < 0.06)] = cid['metal']      # argolas das tiras, zíper
# escamas dos ombros (placas castanhas em relevo): mesmo material de escama, mais liso que pelo
cls[torso_zone & (ax > 0.15) & (z > 0.585) & orange] = cid['croc']
# calça, cinto, fivela
cls[legs_zone] = cid['fabric']
belt = legs_zone & (z > 0.378) & (z < 0.418) & (dark | ((v < 0.40) & (h < 32)))
cls[belt] = cid['leather']
cls[legs_zone & (z > 0.365) & (z < 0.425) & (ax < 0.035) & (y < -0.05) & (yellow | (khaki & (s > 0.4)) | grey) & ~dark] = cid['metal']
cls[legs_zone & orange & (s > 0.6) & (z > 0.40)] = cid['fur']                              # faixa de barriga acima do cinto
# cauda
cls[tail_zone] = cid['croc']
cls[tail_zone & cream] = cid['belly']
# mãos: luva de couro, munhequeira, dedos de pele, unhas
cls[hand_zone] = cid['leather']
cls[hand_zone & red & (z > 0.385)] = cid['trim']
cls[hand_zone & (z < 0.312) & (orange | (v > 0.33)) & ~dark] = cid['fur']
cls[hand_zone & (z < 0.345) & (ax < 0.318) & (orange | (v > 0.36)) & ~dark] = cid['fur']       # polegar
cls[hand_zone & (z < 0.30) & (s < 0.36) & (v > 0.25) & (v < 0.62)] = cid['claw']
cls[hand_zone & (z > 0.44) & orange] = cid['fur']
# botas
cls[boot_zone] = cid['boot']
cls[boot_zone & yellow] = cid['trim']
cls[boot_zone & (bluegrey | (grey & (v > 0.45))) & (z > 0.045)] = cid['metal']
cls[boot_zone & (z > 0.135) & khaki & ~dark] = cid['fabric']
cls[(z < 0.034) & (gn[..., 2] < -0.3) & ~tail_zone] = cid['sole']
cls[(z < 0.022) & boot_zone] = cid['sole']
# cabeça
cls[head_zone] = cid['fur']
cls[head_zone & cream] = cid['belly']
cls[head_zone & (olive | (dark & (y > -0.02))) & (z < 0.725) & (ax > 0.075) & (y > -0.06)] = cid['leather']        # alças do colete junto ao pescoço
cls[head_zone & (v < 0.30) & (z > 0.775) & (z < 0.845) & (y < -0.09)] = cid['hair']           # sobrancelhas
face_front = head_zone & (y < -0.10)
eyes = {}
eye_m = face_front & white & (z > 0.765) & (z < 0.805) & (ax > 0.015) & (ax < 0.095)
for side, m in (('l', eye_m & (x > 0)), ('r', eye_m & (x < 0))):
    eyes[side] = pos[m & valid].mean(0) if (m & valid).any() else None
print('eye centers', eyes)
eye_r = 0.026
for side, c in eyes.items():
    if c is None:
        continue
    dd = np.linalg.norm(pos - c, axis=2)
    cls[(dd < eye_r) & face_front & (white | ((dd < 0.016) & (z < 0.80)))] = cid['eye']
mouth_zone = head_zone & (y < -0.02) & (z > 0.625) & (z < 0.735) & (ax < 0.10)
cls[mouth_zone & (v < 0.30) & (s > 0.2) & (y < -0.04) & (z < 0.715)] = cid['nose']                           # interior da boca (escuro, úmido)
teeth = mouth_zone & (s < 0.26) & (v > 0.48)
cls[teeth] = cid['teeth']
nose = head_zone & (y < -0.238) & (z > 0.694) & (ax < 0.05)
cls[nose] = cid['nose']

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
for k in ('eye', 'teeth', 'metal', 'claw'):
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
orm_i.save(os.path.join(TEX, 'dingo_orm_2k.jpg'), quality=92, subsampling=0)
orm_i.resize((4096, 4096), Image.BICUBIC).save(os.path.join(TEX, 'dingo_orm.jpg'), quality=92, subsampling=0)
fx = np.stack([fuzz, coat, np.zeros_like(fuzz)], 2)
Image.fromarray((fx * 255 + 0.5).astype(np.uint8)).save(os.path.join(TEX, 'dingo_fx.jpg'), quality=92, subsampling=0)
Image.fromarray(dbg[cls]).save(os.path.join(WORK, 'material_classes_2k.png'))
area = {k: float(((cls == i) & valid).sum() / valid.sum()) for k, (i, *_) in CLASSES.items()}
json.dump({'classes': {k: {'id': c[0], 'roughness': c[1], 'metallic': c[2], 'fuzz': c[3], 'clearcoat': c[4], 'uv_area_share': round(area[k], 4)} for k, c in CLASSES.items()},
           'eye_centers': {k: (None if c is None else [float(t) for t in c]) for k, c in eyes.items()}},
          open(os.path.join(WORK, 'material_classes.json'), 'w'), indent=1)
print('AREA', area)
