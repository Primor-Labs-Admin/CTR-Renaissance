"""Parte 3b — texturas finais em assets_hd/ngin/textures/:
basecolor (4k/2k jpg), normal (4k/2k png), ORM (4k/2k jpg), FX (2k jpg).
Classificação de materiais por texel: cor base + posição 3D (mapa de posição do bake) -> rugosidade/metal/fuzz/clearcoat.
Roda com o Python do Blender (precisa só de numpy/scipy/PIL):  blender -b --factory-startup --python 05_maps.py"""
import sys, os, json, colorsys
sys.path.insert(0, os.path.dirname(__file__))
from nginlib import WORK, TEX, TMP, EVID, hand_zone, pack_zone, missile_zone, WR_N, EL_N, FOREARM_DIR
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
base = Image.open(os.path.join(WORK, 'basecolor_orig.png')).convert('RGB')
base.save(os.path.join(TEX, 'ngin_basecolor.jpg'), quality=92, subsampling=0)
base2 = base.resize((2048, 2048), Image.LANCZOS)
base2.save(os.path.join(TEX, 'ngin_basecolor_2k.jpg'), quality=92, subsampling=0)
nrm = Image.open(os.path.join(WORK, 'bake_normal_4k.png')).convert('RGB')
nrm.save(os.path.join(TEX, 'ngin_normal.png'), optimize=True)
nrm.resize((2048, 2048), Image.LANCZOS).save(os.path.join(TEX, 'ngin_normal_2k.png'), optimize=True)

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
    'jacket':      (3, 0.80, 0.0, 0.30, 0.00, (235, 235, 235)),
    'jacket_trim': (4, 0.65, 0.0, 0.15, 0.00, (240, 200, 40)),
    'leather':     (5, 0.48, 0.0, 0.00, 0.12, (150, 90, 40)),
    'pants':       (6, 0.68, 0.0, 0.12, 0.00, (40, 80, 200)),
    'rubber':      (7, 0.58, 0.0, 0.00, 0.05, (255, 140, 0)),     # luvas, braçadeiras, mangueiras
    'boot':        (8, 0.50, 0.0, 0.00, 0.10, (110, 110, 160)),
    'sole':        (9, 0.90, 0.0, 0.00, 0.00, (30, 30, 30)),
    'metal':       (10, 0.46, 0.92, 0.00, 0.00, (0, 255, 255)),    # placa da cabeça, míssil, fivelas, conectores (rugosidade varia com o desgaste)
    'eye':         (11, 0.08, 0.0, 0.00, 1.00, (0, 255, 0)),
    'teeth':       (12, 0.25, 0.0, 0.00, 0.40, (255, 255, 255)),
    'paint':       (13, 0.42, 0.55, 0.00, 0.25, (255, 0, 255)),   # metal pintado (aletas vermelhas, faixas amarelo/preto, detalhes)
    'pack':        (14, 0.52, 0.90, 0.00, 0.00, (0, 140, 140)),   # mochila/tanque: chapa fosca e gasta
    'lens':        (15, 0.06, 0.0, 0.00, 1.00, (255, 60, 0)),     # olho vermelho (sem emissivo no formato: só vidro liso)
}
cid = {k: v_[0] for k, v_ in CLASSES.items()}
cls = np.zeros((N, N), np.uint8)
P = pos.reshape(-1, 3).astype(np.float64)
R2 = lambda m: m.reshape(N, N)
hand_z = R2(hand_zone(P, 0.004))
pack_z = R2(pack_zone(P))
miss_z = R2(missile_zone(P))
HC = np.array([0.005, -0.015, 0.640])                    # centro da cabeça
dhead = np.linalg.norm(pos - HC, axis=2)

dark = v < 0.27
white = (s < 0.22) & (v > 0.55)
grey = (s < 0.20) & (v >= 0.18)
yellow = (h > 30) & (h < 62) & (s > 0.4) & (v > 0.4)
red = ((h < 14) | (h > 340)) & (s > 0.5) & (v > 0.35)
skin_tone = ((h < 30) | (h > 330)) & (s > 0.15) & (s < 0.62) & (v > 0.42)
hair_tone = ((h < 24) | (h > 345)) & (s > 0.38) & (v > 0.10) & (v < 0.62)
brown = (h > 12) & (h < 42) & (s > 0.28) & (v > 0.14) & (v < 0.60)

boot_zone = (z < 0.105) & ~hand_z
head_zone = ((dhead < 0.128) & (z > 0.515) & ~pack_z) | ((z > 0.66) & (y < 0.105) & ~pack_z) | miss_z
head_zone &= ~((z < 0.60) & (ax > 0.085) & ~skin_tone)                           # gola alta do casaco ao lado do queixo
head_zone &= ~((z < 0.535) & (y > -0.06))                                        # gorjal/gola sob o queixo
head_zone |= (y < -0.05) & (dhead < 0.17) & (z > 0.497 + 0.9 * np.clip(ax - 0.04, 0, 1)) & (ax < 0.09) & (skin_tone | (z > 0.524))     # queixo/boca inteiros (queixo desce até z~0.50)
# braçadeiras: antebraço entre o cotovelo e o plano do pulso
ua = np.zeros((N, N)); armr = np.full((N, N), 9.0)
for sg in (1, -1):
    e = EL_N * (sg, 1, 1); d_ = FOREARM_DIR * (sg, 1, 1)
    t_ = R2((P - e) @ d_)
    side = (x * sg > 0.20)
    ua = np.where(side, t_, ua)
bracer_zone = (ax > 0.225) & (ua > 0.015) & ~hand_z & ~pack_z & (z > 0.33) & (z < 0.50)
body_zone = ~head_zone & ~hand_z & ~boot_zone & ~pack_z & ~bracer_zone
upper = body_zone & (z >= 0.358)
lower = body_zone & (z < 0.358)

# ---- tronco / casaco
cls[:] = cid['jacket']
cls[upper & (yellow | (red & (s > 0.6)))] = cid['jacket_trim']
cls[upper & brown] = cid['leather']                                               # arreios/alças da mochila
cls[upper & dark] = cid['rubber']                                                 # mangueiras do peito
cls[upper & (s < 0.16) & (v < 0.47) & ~dark] = cid['metal']                             # conectores, gorjal, fivelas das alças, zíper
# ---- cinto e calça
cls[lower] = cid['pants']
cls[lower & brown] = cid['leather']                                               # cinto, tiras das pernas
cls[lower & red] = cid['paint']
cls[lower & grey & (v > 0.42)] = cid['metal']                                     # fivela do cinto, presilhas
# ---- braçadeiras
cls[bracer_zone] = cid['rubber']
cls[bracer_zone & grey & (v > 0.36)] = cid['metal']                               # anel do punho, conectores
cls[bracer_zone & red] = cid['paint']
cls[bracer_zone & white & (ua < 0.03)] = cid['jacket']
# ---- luvas
cls[hand_z] = cid['rubber']
# ---- botas
cls[boot_zone] = cid['boot']
cls[boot_zone & brown & (v > 0.3)] = cid['leather']
cls[boot_zone & red] = cid['paint']
cls[(z < 0.030) & (gn[..., 2] < -0.3)] = cid['sole']
cls[(z < 0.016)] = cid['sole']
# ---- mochila
cls[pack_z] = cid['pack']
cls[pack_z & (red | yellow)] = cid['paint']
cls[pack_z & dark & (s < 0.3) & (v < 0.16)] = cid['rubber']
cls[pack_z & white & (y < 0.125)] = cid['jacket']                                 # casaco encostado na mochila
# ---- cabeça
cls[head_zone] = cid['skin']
cls[head_zone & hair_tone & ~skin_tone] = cid['hair']
cls[head_zone & hair_tone & (z > 0.66) & (x > 0.0)] = cid['hair']
cls[head_zone & (v < 0.30) & (x > 0.005)] = cid['hair']                           # sobrancelha, sombras do cabelo
plate = head_zone & (s < 0.24) & (x < 0.012) & ~((z < 0.60) & (y < -0.08) & (x > -0.055) & (v > 0.5))
cls[plate] = cid['metal']
cls[head_zone & (x < -0.06) & ~skin_tone & ~hair_tone] = cid['metal']
cls[miss_z] = cid['metal']
cls[miss_z & (red | yellow | (v < 0.14))] = cid['paint']
cls[miss_z & hair_tone & (x > -0.02)] = cid['hair']
face_front = head_zone & (y < -0.06)
eyes = {}
eye_m = face_front & white & (z > 0.600) & (z < 0.655) & (x > 0.018) & (x < 0.080)
eyes['l'] = pos[eye_m & valid].mean(0) if (eye_m & valid).any() else None
led_m = face_front & (z > 0.595) & (z < 0.655) & (x < -0.018) & (x > -0.085) & (s > 0.45) & (v > 0.55) & ((h < 60) | (h > 340))
eyes['r_led'] = pos[led_m & valid].mean(0) if (led_m & valid).any() else None
print('eye centers', eyes)
if eyes['l'] is not None:
    dd = np.linalg.norm(pos - eyes['l'], axis=2)
    cls[(dd < 0.030) & face_front & (x > 0.008) & (white | ((dd < 0.014) & ~skin_tone))] = cid['eye']
if eyes['r_led'] is not None:
    dd = np.linalg.norm(pos - eyes['r_led'], axis=2)
    cls[(dd < 0.026) & face_front & ((s > 0.35) & ((h < 62) | (h > 335)) & (v > 0.4))] = cid['lens']
teeth = face_front & (s < 0.30) & (v > 0.5) & (z > 0.530) & (z < 0.590) & (ax < 0.065) & (y < -0.085)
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
for k in ('eye', 'teeth', 'metal', 'lens', 'paint'):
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
# metais: rugosidade variada — chapa clara/polida mais lisa, ferrugem/sujeira (escuro ou saturado) mais áspera
wear = np.clip(0.55 * (0.5 - lum) + 0.9 * np.clip(s - 0.12, 0, 0.4) + 1.6 * np.clip(-hp, 0, 0.12), -0.2, 0.4)
rough = np.where((cls == cid['metal']), np.clip(0.44 + wear, 0.28, 0.80), rough)
rough = np.where((cls == cid['pack']), np.clip(0.50 + wear, 0.30, 0.85), rough)
rough = np.where((cls == cid['paint']), np.clip(0.42 + 0.6 * wear, 0.25, 0.75), rough)
metal = np.where((cls == cid['metal']) | (cls == cid['pack']), np.clip(metal - 1.8 * np.clip(s - 0.25, 0, 0.3), 0.35, 0.95), metal)   # ferrugem = menos metálico
# suaviza fronteiras 1px
sm = lambda a: ndi.gaussian_filter(a, 0.8)
rough, metal, fuzz, coat = np.clip(sm(rough), 0.04, 1), np.clip(sm(metal), 0, 1), np.clip(sm(fuzz), 0, 1), np.clip(sm(coat), 0, 1)
ao_m = np.clip(ndi.gaussian_filter(ao, 0.7), 0, 1) ** 1.6       # AO moderado
orm = np.stack([ao_m, rough, metal], 2)
orm_i = Image.fromarray((orm * 255 + 0.5).astype(np.uint8))
orm_i.save(os.path.join(TEX, 'ngin_orm_2k.jpg'), quality=92, subsampling=0)
orm_i.resize((4096, 4096), Image.BICUBIC).save(os.path.join(TEX, 'ngin_orm.jpg'), quality=92, subsampling=0)
fx = np.stack([fuzz, coat, np.zeros_like(fuzz)], 2)
Image.fromarray((fx * 255 + 0.5).astype(np.uint8)).save(os.path.join(TEX, 'ngin_fx.jpg'), quality=92, subsampling=0)
Image.fromarray(dbg[cls]).save(os.path.join(WORK, 'material_classes_2k.png'))
area = {k: float(((cls == i) & valid).sum() / valid.sum()) for k, (i, *_) in CLASSES.items()}
json.dump({'classes': {k: {'id': c[0], 'roughness': c[1], 'metallic': c[2], 'fuzz': c[3], 'clearcoat': c[4], 'uv_area_share': round(area[k], 4)} for k, c in CLASSES.items()},
           'eye_centers': {k: (None if c is None else [float(t) for t in c]) for k, c in eyes.items()}},
          open(os.path.join(WORK, 'material_classes.json'), 'w'), indent=1)
print('AREA', area)
