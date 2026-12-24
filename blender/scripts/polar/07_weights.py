"""Parte 4b — pesos de skin.
1) bone heat do Blender no LOD0 (a malha soldada é fechada/manifold, então o heat funciona) só com os ossos do corpo;
2) correções por script: cabeça rígida, orelhas/cabelo/sobrancelhas, dedos sem vazamento, tênis, cinto, simetria esquerda/direita;
3) suavização, limite de 4 influências, normalização; 4) transferência para LOD1..3 e MASTER.
Entrada: blender/polar_rig.blend  Saída: blender/polar_skinned.blend"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from polarlib import *
from rigtools import *
from PIL import Image

open_blend(os.path.join(BLEND_DIR, 'polar_rig.blend'))
rig = bpy.data.objects['polar_rig']
ORDER = list(rig['joint_order'])
BI = {n: i for i, n in enumerate(ORDER)}
lod0 = bpy.data.objects['polar_LOD0']
arm = rig.data
H = {n: np.array(arm.bones[n].head_local) for n in ORDER}
T = {n: np.array(arm.bones[n].tail_local) for n in ORDER}

SH_LAM = float(os.environ.get('SH_LAM', 60)); SH_RAD = float(os.environ.get('SH_RAD', 0.11))
# ---------- 1) heat só com ossos do corpo
NOHEAT = ['root', 'hair', 'jaw', 'ear_l', 'ear_r', 'brow_l', 'brow_r', 'grip_l', 'grip_r']
for n in NOHEAT:
    arm.bones[n].use_deform = False
activate(lod0); rig.select_set(True); bpy.context.view_layer.objects.active = rig
r = bpy.ops.object.parent_set(type='ARMATURE_AUTO')
W = get_weights(lod0, ORDER).astype(np.float64)
for n in NOHEAT:
    arm.bones[n].use_deform = True
print('heat', r, 'sem peso:', int((W.sum(1) < 1e-6).sum()))
assert (W.sum(1) > 1e-6).all(), 'bone heat falhou'
W /= W.sum(1, keepdims=True)

co, tv, tl, uv = tri_arrays(lod0.data)
co = co.astype(np.float64)
E = mesh_edges(lod0.data)
nv = len(co)
x, y, z = co[:, 0], co[:, 1], co[:, 2]; ax = np.abs(x)
# classes de material por vértice
cls = np.asarray(Image.open(os.path.join(WORK, 'material_classes_2k.png')).convert('RGB')).astype(int)
lv = mesh_arrays(lod0.data)[1]
vuv = np.zeros((nv, 2)); vuv[lv] = uv
px = np.clip((vuv[:, 0] * 2048).astype(int), 0, 2047); py = np.clip(((1 - vuv[:, 1]) * 2048).astype(int), 0, 2047)
vc = cls[py, px]
is_cls = lambda rgb: np.abs(vc - np.array(rgb)).sum(1) < 30
c_fur = is_cls((255, 170, 170)) | is_cls((160, 30, 30)); c_eye = is_cls((0, 255, 0)); c_teeth = is_cls((255, 255, 255)); c_metal = is_cls((0, 255, 255))
c_nose = is_cls((90, 0, 90)); c_mouth = is_cls((200, 0, 100)); c_skin = is_cls((255, 100, 180))
c_vest = is_cls((235, 235, 235)) | is_cls((240, 200, 40))
hand_zone_all = hand_zone(co)
head_all = head_zone(co) & ~hand_zone_all


def col(n):
    return W[:, BI[n]]


def renorm_keep(keep_cols, target_sum):
    """Reescala as colunas NÃO listadas para que a soma total seja 1, mantendo as listadas."""
    mask = np.ones(len(ORDER), bool); mask[keep_cols] = False
    rest = W[:, mask].sum(1)
    f = np.where(rest > 1e-9, (1 - target_sum) / np.maximum(rest, 1e-9), 0)
    W[:, mask] *= f[:, None]


# ---------- 2a) esquerda/direita: nada do lado oposto em braços/pernas
for n in ORDER:
    if n.endswith('_l'):
        W[x < -0.012, BI[n]] = 0
    elif n.endswith('_r'):
        W[x > 0.012, BI[n]] = 0
# pernas não influenciam acima do cinto; canela/pé não sobem além do joelho
for s in ('_l', '_r'):
    for n in ('thigh', 'shin', 'foot', 'toe'):
        W[z > 0.40, BI[n + s]] = 0
    for n in ('foot', 'toe'):
        W[z > 0.17, BI[n + s]] = 0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2b) cabeça rígida (pelo da cabeça, olhos, focinho, boca, orelhas); pescoço curto escondido pela gola
hw = col('head').copy()
core = head_all & (c_fur | c_eye | c_teeth | c_nose | c_mouth | c_skin) & (z > 0.655 + 0.45 * (y + 0.03))
core |= (z > 0.74)
hs = smoothstep(0.30, 0.70, hw)
hs[core] = 1.0
tmp = hs[:, None].copy()
tmp = laplacian_smooth(tmp, E, iters=8, lam=0.5, lock=core)
hs = np.maximum(tmp[:, 0], 0)
hs[~core & (z < 0.56)] = 0
hs[hand_zone_all] = 0
W[:, BI['head']] = hs
renorm_keep([BI['head']], hs)

# ---------- 2c) orelhas, tufo, sobrancelhas, mandíbula (subdividem o peso da cabeça)
headw = col('head').copy()
for s, sg in (('_l', 1), ('_r', -1)):
    ea = H['ear' + s]; ed = T['ear' + s] - ea; el_ = np.linalg.norm(ed); ed = ed / el_
    te = (co - ea) @ ed
    ew = smoothstep(-0.022, 0.020, te) * (x * sg > 0.075) * (z > 0.815)
    W[:, BI['ear' + s]] = ew * headw
    ba = np.array([0.028 * sg, -0.078, 0.812]); bb = np.array([0.102 * sg, -0.058, 0.818])
    t2, d2 = seg_param(co, ba, bb)
    R = 0.030
    bw = np.where(d2 < R, (1 - (d2 / R) ** 2) ** 2, 0) * smoothstep(0.790, 0.803, z) * (y < -0.01) * 0.9
    bw *= (x * sg > 0.006)
    W[:, BI['brow' + s]] = bw * headw
hz = smoothstep(0.884, 0.905, z) * smoothstep(0.062, 0.040, ax) * (y < 0.09)
W[:, BI['hair']] = hz * headw
# mandíbula: lábio inferior + queixo + língua/dentes de baixo. Linha da boca medida no modelo (sobe para os cantos).
JAW_Z = float(os.environ.get('JAW_Z', 0.668))
mouth_line = JAW_Z + 0.10 * np.clip(-0.105 - y, -0.06, 0.03) * 0
jw = smoothstep(mouth_line + 0.004, mouth_line - 0.008, z) * smoothstep(-0.028, -0.062, y) * smoothstep(0.085, 0.055, ax) * smoothstep(0.605, 0.625, z)
W[:, BI['jaw']] = jw * headw * float(os.environ.get('JAW_W', 1.0))
sub = W[:, [BI[n] for n in ('ear_l', 'ear_r', 'brow_l', 'brow_r', 'hair', 'jaw')]].sum(1)
over = sub > headw + 1e-9
for n in ('ear_l', 'ear_r', 'brow_l', 'brow_r', 'hair', 'jaw'):
    W[over, BI[n]] *= (headw[over] / np.maximum(sub[over], 1e-9))
sub = np.minimum(sub, headw)
W[:, BI['head']] = headw - sub

# ---------- 2d) patas: 3 dedos grossos (mistura suave pela largura da mão) + polegar
FING = FINGERS
NF = len(FING)
DIGLAB = {}
for s, sg in (('_l', 1), ('_r', -1)):
    hm = json.load(open(os.path.join(WORK, f'hand_measure{s}.json')))
    wv, lv_, cen = np.array(hm['w']), np.array(hm['l']), np.array(hm['cen'])
    zone = hand_zone_all & (x * sg > 0)
    hand_dir = T['hand' + s] - H['hand' + s]; hand_len = np.linalg.norm(hand_dir); hand_dir /= hand_len
    along = (co - H['hand' + s]) @ hand_dir
    knuck = np.mean([H[f + '1' + s] for f in FING], axis=0)
    uk = (co - knuck) @ lv_
    pw = (co - cen) @ wv
    bw_ = (hm['w1'] - hm['w0']) / NF
    centers = [hm['w1'] - bw_ * (i + 0.5) for i in range(NF)]
    # polegar
    ta, tb = H['thumb1' + s], T['thumb2' + s]
    tt, td = seg_param(co, ta, tb)
    thumb = zone & (td < 0.032) & (tt > -0.30) & (x * sg < 0.318) & (z < 0.372) & (y < 0.075)
    finger = zone & ~thumb & (uk > -0.014)
    hand_cols = [BI[f + i + s] for f in FING + ('thumb',) for i in '12']
    W[np.ix_(np.nonzero(zone)[0], hand_cols)] = 0
    idx = np.nonzero(finger)[0]
    hat = np.stack([np.clip(1 - np.abs(pw[idx] - c) / bw_, 0, 1) for c in centers], 1)
    hat[pw[idx] >= centers[0], 0] = 1; hat[pw[idx] <= centers[-1], NF - 1] = 1
    hat = hat ** 2.0                                     # dedos bem separados: transição mais estreita entre eles
    hat /= hat.sum(1, keepdims=True)
    L1 = np.mean([np.linalg.norm(T[f + '1' + s] - H[f + '1' + s]) for f in FING])
    w_f = smoothstep(-0.012, 0.012, uk[idx]); w_2 = smoothstep(L1 - 0.010, L1 + 0.010, uk[idx])
    W[idx] = 0
    W[idx, BI['hand' + s]] = 1 - w_f
    for k, f in enumerate(FING):
        W[idx, BI[f + '1' + s]] = hat[:, k] * w_f * (1 - w_2)
        W[idx, BI[f + '2' + s]] = hat[:, k] * w_f * w_2
    idx = np.nonzero(thumb)[0]
    Lt = np.linalg.norm(tb - ta); L1t = np.linalg.norm(T['thumb1' + s] - ta)
    u = tt[idx] * Lt
    w_f = smoothstep(-0.014, 0.010, u); w_2 = smoothstep(L1t - 0.008, L1t + 0.008, u)
    W[idx] = 0
    W[idx, BI['hand' + s]] = 1 - w_f; W[idx, BI['thumb1' + s]] = w_f * (1 - w_2); W[idx, BI['thumb2' + s]] = w_f * w_2
    # palma/luva: mão + antebraço (heat), sem dedos nem outros ossos
    palm = zone & ~finger & ~thumb
    idx = np.nonzero(palm)[0]
    keep = [BI['hand' + s], BI['forearm' + s]]
    oth = np.ones(len(ORDER), bool); oth[keep] = False
    W[np.ix_(idx, np.nonzero(oth)[0])] = 0
    W[idx, BI['hand' + s]] += 1e-6
    fa = smoothstep(-0.005, 0.03, along[idx])
    W[idx, BI['forearm' + s]] *= (1 - fa)
    DIGLAB[s] = finger | thumb
    np.save(os.path.join(TMP, f'digit_lab{s}.npy'), np.where(finger | thumb, 0, -1))
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2e) tênis: parte baixa rígida no pé/ponta
for s, sg in (('_l', 1), ('_r', -1)):
    side = x * sg > 0
    low = side & (z < 0.072)
    fd = T['foot' + s] - H['foot' + s]; fd[2] = 0; fd /= np.linalg.norm(fd)
    u = (co - T['foot' + s]) @ fd                      # >0 = à frente da articulação dos dedos do pé
    tw = smoothstep(-0.018, 0.022, u)
    blend = smoothstep(0.072, 0.042, z)                # 1 em baixo
    idx = np.nonzero(low)[0]
    rigid = np.zeros((len(idx), len(ORDER)))
    rigid[:, BI['toe' + s]] = tw[idx]; rigid[:, BI['foot' + s]] = 1 - tw[idx]
    W[idx] = W[idx] * (1 - blend[idx, None]) + rigid * blend[idx, None]
    W[side & (z < 0.10), BI['thigh' + s]] = 0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2f) colete: fica no tronco; o braço puxa pouco a cava (o colete não é manga)
VEST_ARM = float(os.environ.get('VEST_ARM', 0.35))
vest = c_vest & ~head_all & ~hand_zone_all & (z > 0.38)
for s in ('_l', '_r'):
    for n in ('upperarm', 'forearm'):
        W[vest, BI[n + s]] *= VEST_ARM
skirt = np.zeros(nv, bool)
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 3) suavização geral (corpo), preservando máscaras rígidas
lock = np.zeros(nv, bool)
lock |= core
for s in ('_l', '_r'):
    lock |= np.load(os.path.join(TMP, f'digit_lab{s}.npy')) >= 0
lock |= (z < 0.045)
W = laplacian_smooth(W, E, iters=3, lam=0.5, lock=lock)
Ws = laplacian_smooth(W, E, iters=4, lam=0.5)          # dedos/polegar: suaviza as transições das falanges
for s in ('_l', '_r'):
    W[DIGLAB[s]] = Ws[DIGLAB[s]]
# ombros/axilas e virilha: transição mais larga por difusão implícita (reduz o estrangulamento ao levar os braços à frente / sentar)
for s, sg in (('_l', 1), ('_r', -1)):
    d_sh = np.linalg.norm(co - H['upperarm' + s], axis=1)
    W = implicit_smooth(W, E, SH_LAM, (d_sh < SH_RAD) & ~core)
    d_hp = np.linalg.norm(co - H['thigh' + s], axis=1)
    W = implicit_smooth(W, E, 25.0, (d_hp < 0.085) & ~skirt)
W[:, BI['root']] = 0; W[:, BI['grip_l']] = 0; W[:, BI['grip_r']] = 0
W = limit_normalize(W.astype(np.float32), 4)
np.save(os.path.join(TMP, 'W_lod0.npy'), W)

# ---------- 4) aplica e transfere
t0 = time.time()
rep = {}
for name in ['polar_LOD0', 'polar_LOD1', 'polar_LOD2', 'polar_LOD3', 'polar_MASTER']:
    ob = bpy.data.objects[name]
    Wt = W if ob is lod0 else limit_normalize(transfer_weights(lod0, W, ob), 4)
    set_weights(ob, ORDER, Wt)
    for m in list(ob.modifiers):
        ob.modifiers.remove(m)
    md = ob.modifiers.new('Armature', 'ARMATURE'); md.object = rig
    ob.parent = rig; ob.matrix_parent_inverse = Matrix.Identity(4)
    infl = (Wt > 0).sum(1)
    rep[name] = {'verts': int(len(Wt)), 'max_influences': int(infl.max()), 'mean_influences': float(infl.mean()),
                 'min_weight_sum': float(Wt.sum(1).min()), 'max_weight_sum': float(Wt.sum(1).max()),
                 'bones_used': int((Wt.sum(0) > 0).sum())}
    print(name, rep[name], round(time.time() - t0, 1), flush=True)
json.dump(rep, open(os.path.join(WORK, 'weights_report.json'), 'w'), indent=1)
save_blend(os.path.join(BLEND_DIR, 'polar_skinned.blend'))
