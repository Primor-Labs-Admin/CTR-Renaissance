#!/usr/bin/env python3
"""Etapa 08 (python do sistema: numpy + cv2 + PIL): monta as texturas finais em assets_hd/kart01/textures/.
  kart01_basecolor.jpg (+_2k)  cor original com preenchimento (padding) fora das cartas de UV
  kart01_normal.png   (+_2k)   normal tangente OpenGL (+Y) do bake MASTER->LOD0
  kart01_orm.jpg      (+_2k)   R = AO moderado, G = rugosidade, B = metálico
  kart01_fx.jpg (2k)           R = sheen/fuzz, G = clearcoat, B = 0
A fonte não tem dados PBR: rugosidade/metálico/clearcoat/sheen vêm de uma classificação por texel
(peça + posição no espaço do kart + cor) descrita em CLASSES; a tabela vai para working/material_classes.json.
"""
import os, sys, json, struct
import numpy as np, cv2
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kartcfg import ROOT, NAME, KART_ID, LEGACY, WORK, TEX, METAL, PAINT, SRC_GLB as SRC
os.makedirs(TEX, exist_ok=True)

# id: (nome, rugosidade, metálico, clearcoat, sheen)
CLASSES = {
    0: ('vazio', 0.60, 0.0, 0.0, 0.0),
    1: ('pintura automotiva (carenagens azul/amarelo, faixas, numero)', 0.34, 0.20, 1.0, 0.0),
    2: ('aro pintado (rodas, azul)', 0.30, 0.50, 1.0, 0.0),
    3: ('metal claro polido/escovado (escapes, blower, borda do aro)', 0.36, 0.90, 0.0, 0.0),
    4: ('metal fundido (motor, pecas cinza)', 0.52, 0.90, 0.0, 0.0),
    5: ('metal escuro pintado (tubos do chassi, suspensao, motor escuro)', 0.45, 0.70, 0.0, 0.0),
    6: ('metal pintado vermelho (molas, bracos)', 0.40, 0.60, 0.3, 0.0),
    7: ('borracha (pneus)', 0.90, 0.00, 0.0, 0.0),
    8: ('plastico (acabamentos escuros, assoalho, cubo do volante)', 0.60, 0.00, 0.0, 0.0),
    9: ('vinil/couro (banco)', 0.55, 0.00, 0.0, 0.35),
    10: ('vidro/lente (mostradores, lentes)', 0.06, 0.00, 1.0, 0.0),
    11: ('borracha da pega (aro do volante)', 0.78, 0.00, 0.0, 0.10),
}
for _k, _m in METAL.items(): CLASSES[_k] = CLASSES[_k][:2] + (_m,) + CLASSES[_k][3:]
if not LEGACY:
    CLASSES[1] = ('pintura automotiva (carenagens, faixas, numero)',) + CLASSES[1][1:]
    CLASSES[2] = ('aro pintado (rodas)',) + CLASSES[2][1:]
    CLASSES[6] = ('metal pintado colorido fora das carenagens (molas, bracos)',) + CLASSES[6][1:]

flip = lambda a: np.ascontiguousarray(a[::-1])          # bake: linha 0 = v0 -> imagem: linha 0 = v1
N = flip(np.load(os.path.join(WORK, 'bake_normal.npy')).astype(np.float32))
AO = flip(np.load(os.path.join(WORK, 'bake_ao.npy')).astype(np.float32))
POS = flip(np.load(os.path.join(WORK, 'bake_pos.npy')))
PART = flip(np.load(os.path.join(WORK, 'bake_part.npy')))
RES = PART.shape[0]
rig = json.load(open(os.path.join(WORK, 'rig_measure.json')))
base = np.asarray(Image.open(os.path.join(WORK, 'basecolor_orig.png')).convert('RGB'))
assert base.shape[0] == RES, (base.shape, RES)
cov = PART > 0


def dilate_fill(img, mask, iters):
    """Preenche para fora da máscara com a média dos vizinhos válidos (padding das ilhas de UV)."""
    img = img.astype(np.float32).copy(); m = mask.astype(np.float32).copy()
    if img.ndim == 2: img = img[..., None]
    img *= m[..., None]
    for _ in range(iters):
        bm = cv2.blur(m, (3, 3)); bi = cv2.blur(img, (3, 3))
        if bi.ndim == 2: bi = bi[..., None]
        new = (m == 0) & (bm > 1e-6)
        img[new] = bi[new] / bm[new][:, None]; m[new] = 1
    return img, m > 0


def mblur(a, mask, sigma):
    """Gaussiano normalizado restrito à máscara (não sangra entre cartas e fundo)."""
    m = mask.astype(np.float32); k = 0
    num = cv2.GaussianBlur(a.astype(np.float32) * (m if a.ndim == 2 else m[..., None]), (k, k), sigma)
    den = cv2.GaussianBlur(m, (k, k), sigma)
    den = np.maximum(den, 1e-6)
    return num / (den if a.ndim == 2 else den[..., None])


# ------------------------------------------------------------------ cobertura do MASTER (triângulos de UV do GLB original)
with open(SRC, 'rb') as f:
    f.read(12); clen, _ = struct.unpack('<II', f.read(8)); js = json.loads(f.read(clen)); blen, _ = struct.unpack('<II', f.read(8)); binb = f.read(blen)
def acc(i, dt, ncomp):
    a = js['accessors'][i]; bv = js['bufferViews'][a['bufferView']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    return np.frombuffer(binb, dt, a['count'] * ncomp, off).reshape(-1, ncomp) if ncomp > 1 else np.frombuffer(binb, dt, a['count'], off)
prim = js['meshes'][0]['primitives'][0]
idx = acc(prim['indices'], np.uint32, 1).reshape(-1, 3); uv0 = acc(prim['attributes']['TEXCOORD_0'], np.float32, 2)
SH = 4
pts = np.round(uv0[idx] * RES * (1 << SH)).astype(np.int32)             # glTF: v cresce para baixo = linha da imagem
mcov = np.zeros((RES, RES), np.uint8)
for i in range(0, len(pts), 20000):
    cv2.fillPoly(mcov, list(pts[i:i + 20000]), 255, lineType=cv2.LINE_8, shift=SH)
mcov = mcov > 0
print('cobertura: master %.1f%%  lod0 %.1f%%  lod0 fora do master %.2f%%' % (mcov.mean() * 100, cov.mean() * 100, (cov & ~mcov).mean() * 100))

# ------------------------------------------------------------------ basecolor
bfill, _ = dilate_fill(base, mcov | cov, 16)
bc = np.clip(bfill + 0.5, 0, 255).astype(np.uint8)
valid = mcov | cov
bc[valid] = base[valid]
Image.fromarray(bc).save(os.path.join(TEX, f'{NAME}_basecolor.jpg'), quality=92, subsampling=0)
Image.fromarray(bc).resize((RES // 2, RES // 2), Image.LANCZOS).save(os.path.join(TEX, f'{NAME}_basecolor_2k.jpg'), quality=92, subsampling=0)

# ------------------------------------------------------------------ normal
nf, _ = dilate_fill(N, cov, 16)
bg = ~(_)
nf[bg] = (0, 0, 1)
nf /= np.maximum(np.linalg.norm(nf, axis=-1, keepdims=True), 1e-6)
def enc_n(n): return np.clip(np.round((n * 0.5 + 0.5) * 255), 0, 255).astype(np.uint8)
Image.fromarray(enc_n(nf)).save(os.path.join(TEX, f'{NAME}_normal.png'), optimize=True)
n2 = cv2.resize(nf, (RES // 2, RES // 2), interpolation=cv2.INTER_AREA); n2 /= np.maximum(np.linalg.norm(n2, axis=-1, keepdims=True), 1e-6)
Image.fromarray(enc_n(n2)).save(os.path.join(TEX, f'{NAME}_normal_2k.png'), optimize=True)
ang = np.degrees(np.arccos(np.clip(N[cov][:, 2], -1, 1)))
print('normal: desvio médio em relação à normal do LOD0 %.2f°, p99 %.1f°' % (ang.mean(), np.percentile(ang, 99)))

# ------------------------------------------------------------------ classificação de materiais
hsv = cv2.cvtColor(base, cv2.COLOR_RGB2HSV).astype(np.float32)
H = hsv[..., 0] * 2.0; S = hsv[..., 1] / 255.0; V = hsv[..., 2] / 255.0
# cor suavizada (a textura da fonte é JPEG ruidoso): classifica sobre uma versão levemente borrada
bs = mblur(base.astype(np.float32), valid, 1.5).astype(np.uint8)
hs = cv2.cvtColor(bs, cv2.COLOR_RGB2HSV).astype(np.float32); H = hs[..., 0] * 2.0; S = hs[..., 1] / 255.0; V = hs[..., 2] / 255.0
blue = (H > 195) & (H < 255) & (S > 0.33) & (V > 0.14)
yellow = (H > 32) & (H < 68) & (S > 0.33) & (V > 0.45)
red = ((H < 22) | (H > 335)) & (S > 0.40) & (V > 0.22)
white = (S < 0.20) & (V > 0.72)
lgray = (S < 0.25) & (V > 0.50) & ~white
mgray = (S < 0.28) & (V > 0.28) & (V <= 0.50)
dark = (V <= 0.28)
X, Y, Z = POS[..., 0], POS[..., 1], POS[..., 2]
cls = np.zeros((RES, RES), np.uint8)
body = PART == 1; sw = PART == 6; wheel = (PART >= 2) & (PART <= 5)

geo_paint = geo_glass = None
if not LEGACY:
    # --- karts novos: a cor da pintura muda de kart para kart, o desenho não.
    # (1) mapa 3D de onde o kart01 tem carenagem pintada / lente (kart01_prior.npz, ver make_paint_prior.py)
    pr = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kart01_prior.npz'))
    def sample(grid):
        g = grid.astype(np.float32); ijk = np.floor((POS - pr['lo']) / float(pr['vox'])).astype(np.int32)
        ok = ((ijk >= 0) & (ijk < np.array(g.shape))).all(-1); ijk[~ok] = 0
        return np.where(ok, g[ijk[..., 0], ijk[..., 1], ijk[..., 2]], 0.0)
    geo_paint = sample(pr['paint']); geo_glass = sample(pr['glass'])
    # (2) matizes da pintura: os dominantes entre os texels coloridos do corpo que caem nas carenagens
    chroma = (S > 0.33) & (V > 0.16)
    hb = np.bincount((H[body & chroma & (geo_paint > 0.5)] // 12).astype(int) % 30, minlength=30).astype(np.float64)
    hb /= max(hb.sum(), 1); bins = np.nonzero(hb > 0.05)[0]
    bins = sorted(set(PAINT.get('hue_bins', bins.tolist())))
    print('matizes da pintura (faixas de 12°):', [(int(b) * 12, round(float(hb[b]), 3)) for b in bins])
    hbin = (H // 12).astype(int) % 30
    painthue = chroma & (np.isin(hbin, bins) | np.isin((hbin + 1) % 30, bins) | np.isin((hbin - 1) % 30, bins))
    red_is_paint = bool(np.isin([0, 1, 28, 29], bins).any())
    paintcol = painthue & body & ((geo_paint > 0.12) | ~red)      # vermelho longe das carenagens = molas/braços
    blue = paintcol; yellow = np.zeros_like(blue)                 # (as regras abaixo usam blue|yellow como "cor de pintura")
    wheelcol = chroma & ~((H > 20) & (H < 50) & (S < 0.5) & (V < 0.3))   # aro pintado: qualquer cor viva (menos poeira parda escura)
else:
    wheelcol = blue
# densidade de pintura na vizinhança (em UV): decide se branco/vermelho/cinza pertencem a um painel pintado
paintcol = (blue | yellow) & body
pd = mblur(paintcol.astype(np.float32), cov, RES / 4096 * 22)

# --- corpo
seat = rig['seat']; zc = seat['seat_plane_z']; bp = seat['backrest_point']; bn = seat['back_normal']
dist_back = (Y - bp[1]) * (-bn[1]) * -1 + 0  # placeholder substituído abaixo
# distância assinada ao plano do encosto (normal aponta para o piloto)
dist_back = (Y - bp[1]) * bn[1] + (Z - bp[2]) * bn[2]
cushion = (np.abs(X) < 0.21) & (Y > seat['cushion_front_y'] - 0.05) & (Y < seat['cushion_back_y'] + 0.08) & (Z > zc - 0.10) & (Z < zc + 0.07)
backrest = (np.abs(X) < 0.21) & (np.abs(dist_back) < 0.075) & (Z > zc - 0.02) & (Z < seat['backrest_top_z'] + 0.06) & (Y > seat['cushion_back_y'] - 0.06)
seat_zone = body & (cushion | backrest) & ~blue & ~yellow & (S < 0.35) & (V < 0.5)
if not LEGACY:   # banco pode ser de couro colorido (marrom): vale tudo que é escuro e está fora das carenagens
    seat_zone = body & (cushion | backrest) & ~paintcol & (V < 0.5) & ((S < 0.35) | (geo_paint < 0.3))
    if PAINT.get('seat_any_color'): seat_zone |= body & (cushion | backrest) & (geo_paint < 0.15) & (V < 0.62)
floor = body & (Z < 0.142)

c = np.zeros_like(cls)
inpaint = pd > 0.30
c[body] = 5                                             # padrão do corpo: metal escuro (tubos, suspensão)
c[body & mgray] = 4
c[body & (lgray | white)] = 3
c[body & red] = 6
c[body & dark & floor] = 8
c[body & dark & inpaint] = 8                            # grelhas/aberturas escuras dentro das carenagens
c[body & mgray & inpaint] = 10                          # mostradores e lentes embutidos nas carenagens
c[body & lgray & inpaint] = 10
c[body & (white | red) & inpaint] = 1                   # número, contornos e faixas vermelhas da pintura
c[body & (blue | yellow)] = 1
# lentes/mostradores são manchas compactas: linhas finas cinzentas nas bordas das faixas voltam a ser pintura
g = (c == 10).astype(np.uint8)
g_open = cv2.morphologyEx(g, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
g_keep = cv2.dilate(g_open, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) & g
c[(g == 1) & (g_keep == 0)] = 1
if not LEGACY:
    gp = geo_paint > 0.55
    c[body & (white | lgray) & gp & (geo_glass < 0.08) & (c != 1)] = 1      # painéis/faixas brancos da pintura
    if PAINT.get('dark_paint'): c[body & dark & (geo_paint > 0.70) & ~floor] = 1   # pintura preta brilhante
    c[(c == 10) & (geo_glass < 0.05)] = 1                                   # lente só onde o desenho tem lente
c[seat_zone] = 9

# --- rodas: raio em torno do eixo decide pneu x aro
wstats = {}
for pid, k in ((2, 'fl'), (3, 'fr'), (4, 'rl'), (5, 'rr')):
    w = rig['wheels'][k]; m = PART == pid
    r = np.hypot(Y - w['center'][1], Z - w['center'][2])
    rb = r[m & wheelcol]
    rim_r = float(np.percentile(rb, 99.0)) if len(rb) > 100 else 0.6 * w['radius']
    rim_r = min(max(rim_r, PAINT.get('rim_min_ratio', 0.45) * w['radius']), 0.72 * w['radius'])
    lip_r = rim_r * 1.07                                 # borda clara do aro logo acima do azul
    wstats[k] = {'rim_radius': rim_r, 'rim_ratio': rim_r / w['radius']}
    tire = m & (r > lip_r)
    c[m] = 5                                            # cubo / freio: metal escuro
    c[m & (r <= lip_r) & (lgray | white | mgray)] = 3   # borda polida do aro e parafusos claros
    c[m & (r <= lip_r) & wheelcol] = 2
    if LEGACY: c[m & (r <= lip_r) & red] = 6
    c[tire] = 7
    c[m & (r > rim_r) & (r <= lip_r) & dark] = 7
print('rodas (raio do aro):', wstats)

# --- volante: aro = pega emborrachada; raios e cubo = plástico
S_ = rig['steering_wheel']; cc_ = np.array(S_['center']); ax_ = np.array(S_['axis'])
d = POS - cc_; t = d @ ax_; rr = np.linalg.norm(d - t[..., None] * ax_, axis=-1)
c[sw] = 8
c[sw & (rr > S_['radius'] - S_['tube_radius'] * 1.25)] = 11
cls = c
# limpa pontos isolados: filtro de maioria aproximado (mediana 5x5 por classe dominante)
onehot_best = np.zeros((RES, RES), np.float32); out = cls.copy()
for k in CLASSES:
    if k == 0: continue
    f = cv2.blur((cls == k).astype(np.float32), (5, 5))
    upd = f > onehot_best; out[upd & cov] = k; onehot_best = np.maximum(onehot_best, f)
cls = np.where(cov, out, 0).astype(np.uint8)
np.save(os.path.join(WORK, 'material_class.npy'), cls)

tot = cov.sum(); table = []
for k, (name, ro, me, ccv, sh) in CLASSES.items():
    if k == 0: continue
    table.append({'id': k, 'classe': name, 'rugosidade': ro, 'metalico': me, 'clearcoat': ccv, 'sheen': sh, 'texels_pct': round(float((cls == k).sum() / tot * 100), 2)})
json.dump({'classes': table, 'wheels': wstats}, open(os.path.join(WORK, 'material_classes.json'), 'w'), indent=1, ensure_ascii=False)
for t_ in table: print(t_)

lut = np.zeros((256, 4), np.float32)
for k, (name, ro, me, ccv, sh) in CLASSES.items(): lut[k] = (ro, me, ccv, sh)
P = lut[cls]
# micro-variação de rugosidade a partir do detalhe da cor (riscos/sujeira ficam um pouco mais foscos)
lum = base.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32) / 255.0
hp = lum - mblur(lum, valid, 6.0)
rough = np.clip(P[..., 0] + np.clip(-hp * 0.9, -0.06, 0.10) * (P[..., 0] < 0.8), 0.04, 1.0)
P[..., 0] = rough
P = mblur(P, cov, 1.2)                                  # suaviza as fronteiras entre classes
Pf, okm = dilate_fill(P, cov, 24)
Pf[~okm] = lut[0]

# AO moderado: tira o ruído (dentro das cartas) e comprime o contraste (a cor já traz sombreamento da fonte)
ao = mblur(np.clip(AO, 0, 1), cov, 1.6)
ao = 0.30 + 0.70 * np.power(ao, 0.85)
aof, okm2 = dilate_fill(ao, cov, 24); aof = aof[..., 0]; aof[~okm2] = 1.0

orm = np.dstack([aof, Pf[..., 0], Pf[..., 1]])
orm8 = np.clip(np.round(orm * 255), 0, 255).astype(np.uint8)
Image.fromarray(orm8).save(os.path.join(TEX, f'{NAME}_orm.jpg'), quality=92, subsampling=0)
Image.fromarray(orm8).resize((RES // 2, RES // 2), Image.LANCZOS).save(os.path.join(TEX, f'{NAME}_orm_2k.jpg'), quality=92, subsampling=0)
fx = np.dstack([Pf[..., 3], Pf[..., 2], np.zeros((RES, RES), np.float32)])
fx8 = np.clip(np.round(fx * 255), 0, 255).astype(np.uint8)
Image.fromarray(fx8).resize((2048, 2048), Image.LANCZOS).save(os.path.join(TEX, f'{NAME}_fx.jpg'), quality=92, subsampling=0)

# prévia da classificação (cores falsas) para conferência
pal = np.array([[0, 0, 0], [40, 90, 255], [0, 200, 255], [240, 240, 240], [150, 150, 150], [70, 70, 90], [230, 40, 40], [30, 30, 30], [120, 80, 40], [200, 0, 200], [0, 255, 120], [255, 160, 0]], np.uint8)
Image.fromarray(pal[cls]).save(os.path.join(WORK, 'material_class_preview.png'))
print('ok')
