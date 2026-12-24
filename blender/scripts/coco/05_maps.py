"""Parte 3b — texturas finais em assets_hd/coco/textures/:
basecolor (4k/2k jpg), normal (4k/2k png), ORM (4k/2k jpg), FX (2k jpg).
Classificação de materiais por texel: cor base + posição 3D (mapa de posição do bake) -> rugosidade/metal/fuzz/clearcoat.
Roda com o Python do Blender (precisa só de numpy/scipy/PIL):  blender -b --factory-startup --python 05_maps.py"""
import sys, os, json, colorsys
sys.path.insert(0, os.path.dirname(__file__))
from cocolib import WORK, TEX, TMP, EVID
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
base = Image.open(os.path.join(WORK, 'basecolor_orig.png')).convert('RGB')
base.save(os.path.join(TEX, 'coco_basecolor.jpg'), quality=92, subsampling=0)
base2 = base.resize((2048, 2048), Image.LANCZOS)
base2.save(os.path.join(TEX, 'coco_basecolor_2k.jpg'), quality=92, subsampling=0)
nrm = Image.open(os.path.join(WORK, 'bake_normal_4k.png')).convert('RGB')
nrm.save(os.path.join(TEX, 'coco_normal.png'), optimize=True)
nrm.resize((2048, 2048), Image.LANCZOS).save(os.path.join(TEX, 'coco_normal_2k.png'), optimize=True)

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
    'skin':        (1, 0.62, 0.0, 0.45, 0.00, (255, 170, 170)),   # pelo curto laranja/creme (rosto, pescoço, braços, dedos)
    'hair':        (2, 0.42, 0.0, 0.35, 0.00, (160, 30, 30)),     # cabelo loiro (rabo de cavalo, franja, mechas)
    'denim':       (3, 0.85, 0.0, 0.30, 0.00, (40, 80, 200)),     # macacão jeans
    'shirt':       (4, 0.80, 0.0, 0.25, 0.00, (235, 235, 235)),   # camiseta de algodão + frisos + punhos de malha
    'leather':     (5, 0.66, 0.0, 0.05, 0.00, (60, 60, 90)),      # luva (couro sintético azul-marinho)
    'pad':         (6, 0.60, 0.0, 0.00, 0.00, (255, 140, 0)),     # almofadas/tira rosa da luva (borracha fosca)
    'canvas':      (7, 0.75, 0.0, 0.20, 0.00, (110, 110, 160)),   # lona do tênis + cadarços
    'rubber':      (8, 0.52, 0.0, 0.00, 0.08, (200, 200, 120)),   # biqueira e lateral da sola (borracha)
    'sole':        (9, 0.90, 0.0, 0.00, 0.00, (30, 30, 30)),
    'metal':       (10, 0.35, 1.0, 0.00, 0.00, (0, 255, 255)),    # fivelas das alças
    'eye':         (11, 0.08, 0.0, 0.00, 1.00, (0, 255, 0)),
    'nose':        (12, 0.28, 0.0, 0.00, 0.45, (255, 255, 255)),  # focinho preto úmido
    'petal':       (13, 0.60, 0.0, 0.10, 0.00, (90, 160, 255)),   # flor e folhas
    'plastic':     (14, 0.32, 0.0, 0.00, 0.35, (200, 0, 200)),    # elástico de bolas do cabelo
}
cid = {k: v_[0] for k, v_ in CLASSES.items()}
cls = np.zeros((N, N), np.uint8)

dark = v < 0.30
white = (s < 0.18) & (v > 0.55)
orange = (h > 8) & (h < 36) & (s > 0.50) & (v > 0.30)
tan = (h > 15) & (h < 50) & (s > 0.15) & (s <= 0.50) & (v > 0.55)
blonde = (h > 34) & (h < 62) & (s > 0.22) & (s < 0.72) & (v > 0.50)
bluish = (h > 180) & (h < 245) & (s > 0.22)
pink = ((h > 300) | (h < 6)) & (s > 0.25) & (v > 0.35)
green = (h > 70) & (h < 160) & (s > 0.25)
gold = (h > 28) & (h < 58) & (s > 0.35) & (v > 0.25) & (v < 0.80)

hand_zone = ((ax - 0.245) * 0.68 + (0.405 - z) * 0.73 > -0.030) & (ax > 0.19)
shoe_zone = (z < 0.165) & ~hand_zone
head_zone = ((z > 0.60) | ((z > 0.555) & (y > 0.10)) | ((z > 0.575) & (y < -0.035)) | ((z > 0.57) & (ax > 0.085) & (ax < 0.17) & blonde)) & ~hand_zone & (ax < 0.19)
body_zone = ~head_zone & ~hand_zone & ~shoe_zone

# corpo: padrão = jeans
cls[:] = cid['denim']
cls[body_zone & (white | ((s < 0.25) & (v > 0.45)))] = cid['shirt']
cls[body_zone & (pink | (bluish & (v > 0.62) & (s < 0.55))) & (((ax > 0.10) & (z > 0.47)) | (z > 0.56))] = cid['shirt']      # frisos das mangas e gola
cls[body_zone & (orange | (tan & (z > 0.565)))] = cid['skin']
cls[body_zone & (ax > 0.155) & (z > 0.38) & ~white & ~pink & ~bluish] = cid['skin']                                        # braços
buckle = body_zone & gold & (z > 0.475) & (z < 0.555) & (y < 0.0) & (ax > 0.025) & (ax < 0.085)
cls[buckle] = cid['metal']
# mãos
cls[hand_zone] = cid['leather']
cls[hand_zone & (orange | tan | ((h > 5) & (h < 40) & (s > 0.3) & (v > 0.45)))] = cid['skin']
cls[hand_zone & pink] = cid['pad']
cls[hand_zone & bluish & (v > 0.55)] = cid['shirt']                      # punho de malha azul-claro
# tênis
cls[shoe_zone] = cid['canvas']
cls[shoe_zone & bluish & (s > 0.30) & (v > 0.33) & (v < 0.75) & (z > 0.105)] = cid['denim']       # barra da calça
cls[shoe_zone & (s < 0.20) & (v > 0.45) & ((z < 0.038) | ((y < -0.045) & (z < 0.085)))] = cid['rubber']
cls[(z < 0.03) & (gn[..., 2] < -0.3)] = cid['sole']
cls[(z < 0.010)] = cid['sole']
# cabeça
cls[head_zone] = cid['skin']
muzzle = (y < -0.055) & (ax < 0.085) & (z < 0.70)
cls[head_zone & blonde & ~muzzle & ~((y < -0.03) & (ax < 0.10) & (z < 0.76) & (z > 0.60) & (x > -0.06))] = cid['hair']
cls[head_zone & (y > 0.128)] = cid['hair']                              # rabo de cavalo (inclui sombras escuras entre as mechas)
cls[head_zone & bluish & (z > 0.79) & (y > -0.03)] = cid['plastic']
flower = head_zone & (x > -0.005) & (x < 0.135) & (y < 0.0) & (z > 0.725) & (z < 0.855) & (bluish | green | ((h > 35) & (h < 65) & (s > 0.55)))
cls[flower] = cid['petal']
eyes = {}
for side, sg in (('l', 1), ('r', -1)):
    c = np.array([0.052 * sg, -0.105, 0.690], np.float32)
    ex = (x - c[0]) / 0.040; ez = (z - c[2]) / 0.043
    inell = (ex * ex + ez * ez < 1.0) & (y < -0.06) & head_zone
    m = inell & (white | ((s < 0.3) & (v > 0.5)) | green | (dark & (ex * ex + ez * ez < 0.75)))
    cls[m] = cid['eye']
    eyes[side] = pos[m & valid].mean(0) if (m & valid).any() else None
print('eye centers', eyes)
cls[head_zone & dark & (ax < 0.022) & (y < -0.118) & (z > 0.60) & (z < 0.665)] = cid['nose']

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
for k in ('eye', 'nose', 'metal'):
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
orm_i.save(os.path.join(TEX, 'coco_orm_2k.jpg'), quality=92, subsampling=0)
orm_i.resize((4096, 4096), Image.BICUBIC).save(os.path.join(TEX, 'coco_orm.jpg'), quality=92, subsampling=0)
fx = np.stack([fuzz, coat, np.zeros_like(fuzz)], 2)
Image.fromarray((fx * 255 + 0.5).astype(np.uint8)).save(os.path.join(TEX, 'coco_fx.jpg'), quality=92, subsampling=0)
Image.fromarray(dbg[cls]).save(os.path.join(WORK, 'material_classes_2k.png'))
area = {k: float(((cls == i) & valid).sum() / valid.sum()) for k, (i, *_) in CLASSES.items()}
json.dump({'classes': {k: {'id': c[0], 'roughness': c[1], 'metallic': c[2], 'fuzz': c[3], 'clearcoat': c[4], 'uv_area_share': round(area[k], 4)} for k, c in CLASSES.items()},
           'eye_centers': {k: (None if c is None else [float(t) for t in c]) for k, c in eyes.items()}},
          open(os.path.join(WORK, 'material_classes.json'), 'w'), indent=1)
print('AREA', area)
