"""Parte 3b — texturas finais em assets_hd/polar/textures/:
basecolor (4k/2k jpg), normal (4k/2k png), ORM (4k/2k jpg), FX (2k jpg).
Classificação de materiais por texel: cor base + posição 3D (mapa de posição do bake) -> rugosidade/metal/fuzz/clearcoat.
Roda com o Python do Blender (precisa só de numpy/scipy/PIL):  blender -b --factory-startup --python 05_maps.py"""
import sys, os, json, colorsys
sys.path.insert(0, os.path.dirname(__file__))
from polarlib import WORK, TEX, TMP, EVID
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
base = Image.open(os.path.join(WORK, 'basecolor_orig.png')).convert('RGB')
base.save(os.path.join(TEX, 'polar_basecolor.jpg'), quality=92, subsampling=0)
base2 = base.resize((2048, 2048), Image.LANCZOS)
base2.save(os.path.join(TEX, 'polar_basecolor_2k.jpg'), quality=92, subsampling=0)
nrm = Image.open(os.path.join(WORK, 'bake_normal_4k.png')).convert('RGB')
nrm.save(os.path.join(TEX, 'polar_normal.png'), optimize=True)
nrm.resize((2048, 2048), Image.LANCZOS).save(os.path.join(TEX, 'polar_normal_2k.png'), optimize=True)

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

from polarlib import hand_zone as _hz, head_zone as _hd
CLASSES = {  # nome: (id, rugosidade, metálico, fuzz, clearcoat, cor de depuração)
    'fur':         (1, 0.82, 0.0, 0.75, 0.00, (255, 170, 170)),   # pelo branco (cabeça, braços, peito, dedos)
    'fur_dark':    (2, 0.75, 0.0, 0.55, 0.00, (160, 30, 30)),     # sobrancelhas
    'vest':        (3, 0.56, 0.0, 0.05, 0.03, (235, 235, 235)),   # colete de corrida (couro sintético)
    'vest_trim':   (4, 0.50, 0.0, 0.00, 0.05, (240, 200, 40)),    # faixas vermelhas/amarelas e emblemas
    'glove':       (5, 0.60, 0.0, 0.00, 0.00, (60, 60, 90)),      # luvas de couro
    'denim':       (6, 0.88, 0.0, 0.30, 0.00, (40, 80, 200)),     # calça jeans
    'rubber':      (7, 0.62, 0.0, 0.00, 0.00, (255, 140, 0)),     # frisos rosa (luvas e tênis)
    'shoe':        (8, 0.55, 0.0, 0.00, 0.03, (110, 110, 160)),
    'sole':        (9, 0.90, 0.0, 0.00, 0.00, (30, 30, 30)),
    'metal':       (10, 0.35, 1.0, 0.00, 0.00, (0, 255, 255)),    # zíper, fivela, medalha
    'eye':         (11, 0.08, 0.0, 0.00, 1.00, (0, 255, 0)),
    'teeth':       (12, 0.25, 0.0, 0.00, 0.40, (255, 255, 255)),
    'nose':        (13, 0.22, 0.0, 0.00, 0.60, (90, 0, 90)),      # focinho úmido
    'mouth':       (14, 0.30, 0.0, 0.00, 0.35, (200, 0, 100)),    # língua / interior da boca
    'skin':        (15, 0.55, 0.0, 0.12, 0.00, (255, 100, 180)),  # interior das orelhas, almofadas das patas
    'claw':        (16, 0.30, 0.0, 0.00, 0.30, (120, 80, 0)),
}
cid = {k: v_[0] for k, v_ in CLASSES.items()}
cls = np.zeros((N, N), np.uint8)

dark = v < 0.27
white = (s < 0.24) & (v > 0.50)
grey = (s < 0.20) & (v >= 0.22) & (v <= 0.62)
yellow = (h > 32) & (h < 62) & (s > 0.4) & (v > 0.4)
red = ((h < 14) | (h > 345)) & (s > 0.45) & (v > 0.3)
teal = (h > 165) & (h < 205) & (s > 0.35) & (v > 0.3)
pink = (h > 305) & (h <= 350) & (s > 0.22) & (v > 0.35)
pinkish = ((h > 300) | (h < 22)) & (s > 0.16) & (v > 0.4)
brown = (h > 8) & (h < 50) & (s > 0.2) & (v < 0.5)

P = pos.reshape(-1, 3)
hand_z = _hz(P).reshape(N, N)
head_z = _hd(P).reshape(N, N) & ~hand_z
shoe_zone = (z < 0.125) & ~hand_z
body_zone = ~head_z & ~hand_z & ~shoe_zone
# braço: perto do eixo ombro-pulso
A0 = np.array([0.205, 0.125, 0.558]); A1 = np.array([0.330, 0.092, 0.405])
Pm = np.stack([ax, y, z], -1).reshape(-1, 3)
tt = np.clip(((Pm - A0) @ (A1 - A0)) / ((A1 - A0) @ (A1 - A0)), 0, 1)
d_arm = np.linalg.norm(Pm - (A0 + tt[:, None] * (A1 - A0)), axis=1).reshape(N, N)
arm_zone = body_zone & (d_arm < 0.095) & (ax > 0.185)

# corpo
cls[:] = cid['vest']
cls[body_zone & (z < 0.40)] = cid['denim']
cls[body_zone & (z >= 0.375) & (teal | white)] = cid['vest']
cls[body_zone & (z >= 0.375) & (yellow | red)] = cid['vest_trim']
furw = body_zone & white & ((ax < 0.058) | arm_zone | ((z < 0.425) & (z > 0.36)))
cls[furw] = cid['fur']
cls[arm_zone & ~(teal | red | yellow)] = cid['fur']
cls[body_zone & (z < 0.385) & (grey) & (ax < 0.035) & (y < 0.0) & (z > 0.33)] = cid['metal']       # fivela
cls[body_zone & grey & (v < 0.6) & (ax > 0.04) & (ax < 0.085) & (y < 0.0) & (z > 0.38) & (z < 0.62)] = cid['metal']   # zíper
cls[body_zone & (ax < 0.03) & (y < -0.02) & (z > 0.535) & (z < 0.615) & (h > 25) & (h < 60) & (s > 0.3)] = cid['metal']   # medalha
# mãos
cls[hand_z] = cid['glove']
cls[hand_z & white] = cid['fur']
cls[hand_z & pink] = cid['rubber']
u_tip = ((Pm - np.array([0.330, 0.092, 0.405])) @ np.array([0.39, -0.30, -0.87])).reshape(N, N)     # ao longo dos dedos
cls[hand_z & (u_tip > 0.085) & pinkish & ~white] = cid['skin']                                     # almofadas
cls[hand_z & (u_tip > 0.095) & brown & ~white] = cid['claw']
# tênis
cls[shoe_zone] = cid['shoe']
cls[shoe_zone & pink] = cid['rubber']
cls[(z < 0.035) & (gn[..., 2] < -0.3)] = cid['sole']
cls[(z < 0.020) & ~hand_z] = cid['sole']
# cabeça
cls[head_z] = cid['fur']
cls[head_z & (z > 0.795) & (z < 0.835) & (y < -0.02) & (v < 0.45) & (ax < 0.11)] = cid['fur_dark']
cls[head_z & (z > 0.83) & (ax > 0.085) & pinkish & ~white] = cid['skin']                           # interior das orelhas
cls[head_z & (y < -0.105) & (z > 0.665) & (z < 0.745) & (ax < 0.06) & (v < 0.33)] = cid['nose']
mouth_zone = head_z & (y < -0.035) & (z > 0.625) & (z < 0.682) & (ax < 0.062)
cls[mouth_zone & ((pinkish & (s > 0.25)) | (v < 0.33)) & ~white] = cid['mouth']
cls[mouth_zone & (s < 0.2) & (v > 0.6) & (gn[..., 1] > -0.2) & (ax < 0.045) & (z < 0.672) & (y > -0.125)] = cid['teeth']
eyes = {}
eye_m = head_z & (v < 0.30) & (z > 0.745) & (z < 0.805) & (ax > 0.03) & (ax < 0.095) & (y < -0.03)
for side, m in (('l', eye_m & (x > 0)), ('r', eye_m & (x < 0))):
    eyes[side] = pos[m & valid].mean(0) if (m & valid).any() else None
print('eye centers', eyes)
eye_r = 0.031
for side, c in eyes.items():
    if c is None:
        continue
    dd = np.linalg.norm(pos - c, axis=2)
    cool = (b >= r - 0.035)                      # esclera branco-azulada; o pelo é branco-quente
    cls[(dd < eye_r) & head_z & (y < -0.03) & ((v < 0.45) | (cool & (v > 0.6)) | (dd < 0.014))] = cid['eye']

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
for k in ('eye', 'teeth', 'metal', 'nose', 'claw'):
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
orm_i.save(os.path.join(TEX, 'polar_orm_2k.jpg'), quality=92, subsampling=0)
orm_i.resize((4096, 4096), Image.BICUBIC).save(os.path.join(TEX, 'polar_orm.jpg'), quality=92, subsampling=0)
fx = np.stack([fuzz, coat, np.zeros_like(fuzz)], 2)
Image.fromarray((fx * 255 + 0.5).astype(np.uint8)).save(os.path.join(TEX, 'polar_fx.jpg'), quality=92, subsampling=0)
Image.fromarray(dbg[cls]).save(os.path.join(WORK, 'material_classes_2k.png'))
area = {k: float(((cls == i) & valid).sum() / valid.sum()) for k, (i, *_) in CLASSES.items()}
json.dump({'classes': {k: {'id': c[0], 'roughness': c[1], 'metallic': c[2], 'fuzz': c[3], 'clearcoat': c[4], 'uv_area_share': round(area[k], 4)} for k, c in CLASSES.items()},
           'eye_centers': {k: (None if c is None else [float(t) for t in c]) for k, c in eyes.items()}},
          open(os.path.join(WORK, 'material_classes.json'), 'w'), indent=1)
print('AREA', area)
