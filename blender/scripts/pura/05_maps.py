"""Parte 3b — texturas finais em assets_hd/pura/textures/:
basecolor (4k/2k jpg), normal (4k/2k png), ORM (4k/2k jpg), FX (2k jpg).
Classificação de materiais por texel: cor base + posição 3D (mapa de posição do bake) -> rugosidade/metal/fuzz/clearcoat.
Roda com o Python do Blender (precisa só de numpy/scipy/PIL):  blender -b --factory-startup --python 05_maps.py"""
import sys, os, json, colorsys
sys.path.insert(0, os.path.dirname(__file__))
from puralib import WORK, TEX, TMP, EVID
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
base = Image.open(os.path.join(WORK, 'basecolor_orig.png')).convert('RGB')
base.save(os.path.join(TEX, 'pura_basecolor.jpg'), quality=92, subsampling=0)
base2 = base.resize((2048, 2048), Image.LANCZOS)
base2.save(os.path.join(TEX, 'pura_basecolor_2k.jpg'), quality=92, subsampling=0)
nrm = Image.open(os.path.join(WORK, 'bake_normal_4k.png')).convert('RGB')
nrm.save(os.path.join(TEX, 'pura_normal.png'), optimize=True)
nrm.resize((2048, 2048), Image.LANCZOS).save(os.path.join(TEX, 'pura_normal_2k.png'), optimize=True)

N = 2048
EYE_R = 0.039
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
    'fur':         (1, 0.72, 0.0, 0.60, 0.00, (255, 150, 60)),
    'skin':        (2, 0.50, 0.0, 0.10, 0.00, (255, 170, 170)),     # interior das orelhas, almofadas
    'vest':        (3, 0.50, 0.0, 0.05, 0.12, (150, 60, 200)),      # jaqueta roxa (couro sintético)
    'vest_trim':   (4, 0.55, 0.0, 0.10, 0.05, (240, 200, 40)),      # frisos dourados
    'leather':     (5, 0.58, 0.0, 0.00, 0.04, (60, 60, 90)),        # luvas, cinto
    'pants':       (6, 0.82, 0.0, 0.22, 0.00, (40, 80, 200)),       # calça de tecido escuro
    'rubber':      (7, 0.62, 0.0, 0.00, 0.00, (255, 100, 180)),     # almofadas rosa das luvas
    'boot':        (8, 0.56, 0.0, 0.00, 0.06, (110, 110, 160)),
    'sole':        (9, 0.90, 0.0, 0.00, 0.00, (30, 30, 30)),
    'metal':       (10, 0.35, 1.0, 0.00, 0.00, (0, 255, 255)),
    'eye':         (11, 0.08, 0.0, 0.00, 1.00, (0, 255, 0)),
    'teeth':       (12, 0.25, 0.0, 0.00, 0.40, (255, 255, 255)),
    'nose':        (13, 0.25, 0.0, 0.00, 0.60, (120, 60, 30)),      # focinho úmido + interior da boca
    'claw':        (14, 0.32, 0.0, 0.00, 0.30, (200, 200, 120)),
}
cid = {k: v_[0] for k, v_ in CLASSES.items()}
cls = np.zeros((N, N), np.uint8)

dark = v < 0.27
white = (s < 0.18) & (v > 0.62)
grey = (s < 0.22) & (v >= 0.22) & (v <= 0.68)
purple = (h > 245) & (h < 305) & (s > 0.25) & (v > 0.18)
gold = (h > 36) & (h < 58) & (s > 0.42) & (v > 0.45)
pink = ((h > 310) | (h < 12)) & (s > 0.12) & (s < 0.55) & (v > 0.62)
redm = ((h > 330) | (h < 18)) & (s > 0.30) & (v > 0.25) & (v < 0.85)

# distância ao eixo da cauda e dos braços (polilinhas medidas na malha)
TAIL_C = np.array(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pura_measures.json')))['tail_centerline'])
ARM_C = np.array([[0.15, 0.07, 0.585], [0.225, 0.092, 0.497], [0.305, 0.058, 0.415]])


def poly_dist(P, C):
    out = np.full(P.shape[:2], 1e9, np.float32)
    for a_, b_ in zip(C[:-1], C[1:]):
        ab = b_ - a_
        t = np.clip(((P - a_) @ ab) / float(ab @ ab), 0, 1)
        out = np.minimum(out, np.linalg.norm(P - (a_ + t[..., None] * ab), axis=2))
    return out


d_tail = poly_dist(pos, TAIL_C)
pa = pos.copy(); pa[..., 0] = np.abs(pa[..., 0])
d_arm = poly_dist(pa, ARM_C)
tail_zone = (d_tail < 0.050) & (y > 0.112) & (z < 0.375) & ~((z > 0.30) & (y < 0.135) & (np.abs(x) > 0.045))
hand_zone = (ax > 0.262) & (z < 0.435) & (z > 0.21) & (y < 0.13) & ~tail_zone
boot_zone = (z < 0.135) & ~tail_zone
head_zone = ((z > 0.71) | ((z > 0.60) & ~purple & ~gold & ~((ax > 0.125) & (z < 0.655))) | ((z > 0.555) & (y < -0.075) & (ax < 0.13) & ~purple & ~gold))
low_zone = (z < 0.375) & ~tail_zone & ~hand_zone & ~boot_zone & ~head_zone
torso_zone = ~head_zone & ~hand_zone & ~boot_zone & ~tail_zone & ~low_zone

# padrão: pelo
cls[:] = cid['fur']
# tronco: jaqueta + frisos; pelo nos braços e na abertura do peito
arm_fur = (d_arm < 0.085) & (ax > 0.128)
chest_fur = (ax < 0.085) & (y < 0.02)
vestish = torso_zone & ~arm_fur & ~chest_fur
cls[vestish] = cid['vest']
cls[torso_zone & purple] = cid['vest']
cls[torso_zone & gold] = cid['vest_trim']
cls[torso_zone & chest_fur & grey & (ax > 0.035) & (v < 0.6)] = cid['metal']          # zíper
cls[torso_zone & (z < 0.398) & dark] = cid['leather']                                  # cinto
cls[torso_zone & (z < 0.398) & grey & (ax < 0.035) & (y < 0)] = cid['metal']
# calça, cinto, fivela
cls[low_zone] = cid['pants']
belt = low_zone & (z > 0.352)
cls[belt & ~gold] = cid['leather']
cls[belt & gold] = cid['vest_trim']
cls[belt & grey & (ax < 0.04) & (y < 0) & (v > 0.3)] = cid['metal']
# mãos
cls[hand_zone] = cid['fur']
cls[hand_zone & dark] = cid['leather']
cls[hand_zone & (s < 0.35) & (v < 0.42)] = cid['leather']
cls[hand_zone & gold & (z > 0.37)] = cid['vest_trim']
cls[hand_zone & pink & (z > 0.30)] = cid['rubber']
cls[hand_zone & (z < 0.262) & (s < 0.42) & (v > 0.6)] = cid['claw']
# botas
cls[boot_zone] = cid['boot']
cls[boot_zone & gold] = cid['vest_trim']
cls[boot_zone & grey & (v > 0.45)] = cid['metal']
cls[(z < 0.035) & (gn[..., 2] < -0.3) & ~tail_zone] = cid['sole']
cls[(z < 0.016) & ~tail_zone] = cid['sole']
# cauda
cls[tail_zone] = cid['fur']
# cabeça
cls[head_zone] = cid['fur']
ear_in = head_zone & (z > 0.80) & (ax > 0.085) & (y < 0.0) & pink
cls[ear_in] = cid['skin']
face_front = head_zone & (y < -0.07)
eyes = {}
for side, sg in (('l', 1), ('r', -1)):
    win = face_front & ((x * sg - 0.057) ** 2 + (z - 0.755) ** 2 < 0.034 ** 2) & (y < -0.09)
    m = win & white & valid
    eyes[side] = pos[m].mean(0) if m.any() else None
    if eyes[side] is not None:
        eyes[side][0] = 0.060 * sg; eyes[side][2] = 0.757          # centro medido na vista frontal; y vem da malha
print('eye centers', eyes)
for side, c in eyes.items():
    if c is None:
        continue
    sg = 1 if side == 'l' else -1
    rr = np.sqrt((x - c[0]) ** 2 + (z - c[2]) ** 2)
    orange = (h > 8) & (h < 34) & (s > 0.55) & (v > 0.55)
    cls[face_front & (rr < EYE_R) & (y < c[1] + 0.03) & ~orange & ~((s > 0.12) & (s < 0.4) & (v > 0.7) & (rr > EYE_R * 0.7))] = cid['eye']
nose = face_front & (ax < 0.034) & (z > 0.668) & (z < 0.712) & (y < -0.185) & (v < 0.5)
cls[nose] = cid['nose']
mouth_zone = face_front & (ax < 0.075) & (z > 0.598) & (z < 0.665) & (y < -0.11)
mouth = mouth_zone & redm & ~((h > 14) & (s > 0.55))
mouth = ndi.binary_opening(mouth, iterations=1)
cls[mouth] = cid['nose']
near_mouth = ndi.binary_dilation(mouth, iterations=10)
teeth = mouth_zone & near_mouth & (s < 0.2) & (v > 0.72)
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
for k in ('eye', 'teeth', 'metal', 'claw', 'nose'):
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
# pelo: listras escuras um pouco mais lisas/brilhantes não; mantém fosco

# suaviza fronteiras 1px
sm = lambda a: ndi.gaussian_filter(a, 0.8)
rough, metal, fuzz, coat = np.clip(sm(rough), 0.04, 1), np.clip(sm(metal), 0, 1), np.clip(sm(fuzz), 0, 1), np.clip(sm(coat), 0, 1)
ao_m = np.clip(ndi.gaussian_filter(ao, 0.7), 0, 1) ** 1.6       # AO moderado
orm = np.stack([ao_m, rough, metal], 2)
orm_i = Image.fromarray((orm * 255 + 0.5).astype(np.uint8))
orm_i.save(os.path.join(TEX, 'pura_orm_2k.jpg'), quality=92, subsampling=0)
orm_i.resize((4096, 4096), Image.BICUBIC).save(os.path.join(TEX, 'pura_orm.jpg'), quality=92, subsampling=0)
fx = np.stack([fuzz, coat, np.zeros_like(fuzz)], 2)
Image.fromarray((fx * 255 + 0.5).astype(np.uint8)).save(os.path.join(TEX, 'pura_fx.jpg'), quality=92, subsampling=0)
Image.fromarray(dbg[cls]).save(os.path.join(WORK, 'material_classes_2k.png'))
area = {k: float(((cls == i) & valid).sum() / valid.sum()) for k, (i, *_) in CLASSES.items()}
json.dump({'classes': {k: {'id': c[0], 'roughness': c[1], 'metallic': c[2], 'fuzz': c[3], 'clearcoat': c[4], 'uv_area_share': round(area[k], 4)} for k, c in CLASSES.items()},
           'eye_centers': {k: (None if c is None else [float(t) for t in c]) for k, c in eyes.items()}},
          open(os.path.join(WORK, 'material_classes.json'), 'w'), indent=1)
print('AREA', area)
