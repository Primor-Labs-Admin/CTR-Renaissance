"""Parte 4b — pesos de skin.
1) bone heat do Blender no LOD0 (a malha soldada é fechada/manifold, então o heat funciona) só com os ossos do corpo;
2) correções por script: cabeça rígida, orelhas/cabelo/sobrancelhas, dedos sem vazamento, tênis, cinto, simetria esquerda/direita;
3) suavização, limite de 4 influências, normalização; 4) transferência para LOD1..3 e MASTER.
Entrada: blender/pura_rig.blend  Saída: blender/pura_skinned.blend"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from puralib import *
from rigtools import *
from PIL import Image

open_blend(os.path.join(BLEND_DIR, 'pura_rig.blend'))
rig = bpy.data.objects['pura_rig']
ORDER = list(rig['joint_order'])
BI = {n: i for i, n in enumerate(ORDER)}
lod0 = bpy.data.objects['pura_LOD0']
arm = rig.data
H = {n: np.array(arm.bones[n].head_local) for n in ORDER}
T = {n: np.array(arm.bones[n].tail_local) for n in ORDER}

SH_LAM = float(os.environ.get('SH_LAM', 60)); SH_RAD = float(os.environ.get('SH_RAD', 0.11))
# ---------- 1) heat só com ossos do corpo
NOHEAT = ['root', 'hair', 'ear_l', 'ear_r', 'brow_l', 'brow_r', 'grip_l', 'grip_r']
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
c_fur = is_cls((255, 150, 60)); c_skin = is_cls((255, 170, 170)); c_eye = is_cls((0, 255, 0)); c_teeth = is_cls((255, 255, 255)); c_nose = is_cls((120, 60, 30))
c_vest = is_cls((150, 60, 200)) | is_cls((240, 200, 40))
MEAS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pura_measures.json')))
TAILN = [n for n in ORDER if n.startswith('tail_')]
tpts = np.array([H[n] for n in TAILN] + [T[TAILN[-1]]])
tseg = np.linalg.norm(np.diff(tpts, axis=0), axis=1); tcum = np.r_[0, np.cumsum(tseg)]
d_tail = np.full(nv, 1e9); t_tail = np.zeros(nv)
for i in range(len(TAILN)):
    tt_, dd_ = seg_param(co, tpts[i], tpts[i + 1])
    tt_ = np.clip(tt_, -0.5 if i == 0 else 0, 1)
    better = dd_ < d_tail
    d_tail[better] = dd_[better]; t_tail[better] = tcum[i] + tt_[better] * tseg[i]
tail_zone = (d_tail < 0.052) & (y > 0.112) & (z < 0.375) & ~((z > 0.30) & (y < 0.135) & (ax > 0.045))
hand_zone_all = (ax > 0.262) & (z < 0.435) & (z > 0.21) & (y < 0.13) & ~tail_zone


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
        W[z > 0.42, BI[n + s]] = 0
    for n in ('foot', 'toe'):
        W[z > 0.17, BI[n + s]] = 0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2b) cabeça rígida (pelo/olhos/dentes/focinho acima do colarinho)
hw = col('head').copy()
headish = c_fur | c_skin | c_eye | c_teeth | c_nose
core = headish & ((z > 0.655) | ((ax < 0.125) & (z > 0.615)) | ((y < -0.085) & (z > 0.575) & (ax < 0.125)))
core |= (z > 0.71)
core &= ~hand_zone_all
hs = smoothstep(0.30, 0.70, hw)
hs[core] = 1.0
tmp = hs[:, None].copy()
tmp = laplacian_smooth(tmp, E, iters=6, lam=0.5, lock=core)
hs = np.maximum(tmp[:, 0], 0)
hs[~core & (z < 0.545)] = 0
hs[~core & (ax > 0.14) & (z < 0.64)] = 0
W[:, BI['head']] = hs
renorm_keep([BI['head']], hs)

# ---------- 2c) orelhas, tufo, sobrancelhas (subdividem o peso da cabeça)
headw = col('head').copy()
for s, sg in (('_l', 1), ('_r', -1)):
    ea, eb = H['ear' + s], T['ear' + s]
    te, de = seg_param(co, ea, eb)
    ew = smoothstep(-0.10, 0.45, te) * (de < 0.085) * (x * sg > 0.062) * (z > 0.795) * (y > -0.11) * (y < 0.075)
    ew *= smoothstep(0.085, 0.060, de)
    W[:, BI['ear' + s]] = ew * headw
    ba = np.array([0.018 * sg, -0.178, 0.800]); bb = np.array([0.098 * sg, -0.140, 0.806])
    t2, d2 = seg_param(co, ba, bb)
    R = 0.032
    bw = np.where(d2 < R, (1 - (d2 / R) ** 2) ** 2, 0) * smoothstep(0.782, 0.796, z) * (y < -0.08) * 0.85
    bw *= (x * sg > 0.004)
    W[:, BI['brow' + s]] = bw * headw
hz = smoothstep(0.894, 0.912, z) * (ax < 0.05) * (y < 0.06)
W[:, BI['hair']] = hz * headw
sub = W[:, [BI[n] for n in ('ear_l', 'ear_r', 'brow_l', 'brow_r', 'hair')]].sum(1)
sub = np.minimum(sub, headw)
W[:, BI['head']] = headw - sub

# ---------- 2d) patas: 3 dedos (mistura suave pela largura) + polegar
FING = ('index', 'middle', 'ring')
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
    bw_ = (hm['w1'] - hm['w0']) / len(FING)
    centers = [hm['w1'] - bw_ * (i + 0.5) for i in range(len(FING))]
    # polegar
    ta, tb = H['thumb1' + s], T['thumb2' + s]
    tt, td = seg_param(co, ta, tb)
    thumb = zone & (td < 0.028) & (tt > -0.30) & (x * sg < 0.318) & (z < 0.338) & (y < 0.035)
    finger = zone & ~thumb & (uk > -0.012) & (x * sg > 0.318)
    hand_cols = [BI[f + i + s] for f in FING + ('thumb',) for i in '12']
    W[np.ix_(np.nonzero(zone)[0], hand_cols)] = 0
    idx = np.nonzero(finger)[0]
    hat = np.stack([np.clip(1 - np.abs(pw[idx] - c) / bw_, 0, 1) for c in centers], 1)
    hat[pw[idx] >= centers[0], 0] = 1; hat[pw[idx] <= centers[-1], -1] = 1
    # abaixo da luva os dedos são separados: mistura mais nítida perto das pontas
    sharp = smoothstep(0.012, 0.030, uk[idx])[:, None]
    hat = hat ** (1 + 3 * sharp)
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
    w_f = smoothstep(-0.012, 0.010, u); w_2 = smoothstep(L1t - 0.008, L1t + 0.008, u)
    W[idx] = 0
    W[idx, BI['hand' + s]] = 1 - w_f; W[idx, BI['thumb1' + s]] = w_f * (1 - w_2); W[idx, BI['thumb2' + s]] = w_f * w_2
    # palma/luva: mão + antebraço (heat), sem dedos nem outros ossos
    palm = zone & ~finger & ~thumb
    idx = np.nonzero(palm)[0]
    keep = [BI['hand' + s], BI['forearm' + s]]
    oth = np.ones(len(ORDER), bool); oth[keep] = False
    W[np.ix_(idx, np.nonzero(oth)[0])] = 0
    W[idx, BI['hand' + s]] += 1e-6
    fa = smoothstep(0.0, 0.03, along[idx])
    W[idx, BI['forearm' + s]] *= (1 - fa)
    DIGLAB[s] = finger | thumb
    np.save(os.path.join(TMP, f'digit_lab{s}.npy'), np.where(finger | thumb, 0, -1))
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2e) botas: parte baixa rígida no pé/ponta
for s, sg in (('_l', 1), ('_r', -1)):
    side = (x * sg > 0) & ~tail_zone & (y < 0.14)
    low = side & (z < 0.085)
    fd = T['foot' + s] - H['foot' + s]; fd[2] = 0; fd /= np.linalg.norm(fd)
    u = (co - T['foot' + s]) @ fd                      # >0 = à frente da articulação dos dedos do pé
    tw = smoothstep(-0.018, 0.022, u)
    blend = smoothstep(0.085, 0.050, z)                # 1 em baixo
    idx = np.nonzero(low)[0]
    rigid = np.zeros((len(idx), len(ORDER)))
    rigid[:, BI['toe' + s]] = tw[idx]; rigid[:, BI['foot' + s]] = 1 - tw[idx]
    W[idx] = W[idx] * (1 - blend[idx, None]) + rigid * blend[idx, None]
    W[side & (z < 0.13), BI['thigh' + s]] = 0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2f) cauda: cadeia de ossos ao longo do eixo medido; base mistura com a pelve
tail_cols = [BI[n] for n in TAILN]
W[np.ix_(np.nonzero(~tail_zone)[0], tail_cols)] = 0
idx = np.nonzero(tail_zone)[0]
tv_ = t_tail[idx]
Lseg = tseg.mean()
newt = np.zeros((len(idx), len(ORDER)))
BLW = 0.45 * Lseg                                       # meia-largura da mistura entre ossos vizinhos
for i, n in enumerate(TAILN):
    lo = smoothstep(tcum[i] - BLW, tcum[i] + BLW, tv_) if i > 0 else np.ones(len(idx))
    hi = (1 - smoothstep(tcum[i + 1] - BLW, tcum[i + 1] + BLW, tv_)) if i < len(TAILN) - 1 else np.ones(len(idx))
    newt[:, BI[n]] = lo * hi
newt /= np.maximum(newt.sum(1, keepdims=True), 1e-9)
base_b = smoothstep(-0.012, 0.035, tv_)                 # 0 = corpo (pesos do heat sem cauda), 1 = cauda
body = W[idx].copy(); body[:, tail_cols] = 0
for s in ('_l', '_r'):
    for n in ('shin', 'foot', 'toe', 'hand', 'forearm', 'upperarm'):
        body[:, BI[n + s]] = 0
body[:, BI['pelvis']] += 1e-6
body /= body.sum(1, keepdims=True)
W[idx] = body * (1 - base_b[:, None]) + newt * base_b[:, None]
tail_lock = tail_zone & (t_tail > 0.06)
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 3) suavização geral (corpo), preservando máscaras rígidas
lock = np.zeros(nv, bool)
lock |= core
for s in ('_l', '_r'):
    lock |= np.load(os.path.join(TMP, f'digit_lab{s}.npy')) >= 0
lock |= (z < 0.045) & (y < 0.14)
lock |= tail_lock
W = laplacian_smooth(W, E, iters=3, lam=0.5, lock=lock)
Ws = laplacian_smooth(W, E, iters=4, lam=0.5)          # dedos/polegar: suaviza as transições das falanges
for s in ('_l', '_r'):
    W[DIGLAB[s]] = Ws[DIGLAB[s]]
# ombros/axilas e virilha: transição mais larga por difusão implícita (reduz o estrangulamento ao levar os braços à frente / sentar)
for s, sg in (('_l', 1), ('_r', -1)):
    d_sh = np.linalg.norm(co - H['upperarm' + s], axis=1)
    W = implicit_smooth(W, E, SH_LAM, (d_sh < SH_RAD) & ~core & ~tail_zone)
    d_hp = np.linalg.norm(co - H['thigh' + s], axis=1)
    W = implicit_smooth(W, E, 25.0, (d_hp < 0.07) & ~tail_zone)
W[:, BI['root']] = 0; W[:, BI['grip_l']] = 0; W[:, BI['grip_r']] = 0
W = limit_normalize(W.astype(np.float32), 4)
np.save(os.path.join(TMP, 'W_lod0.npy'), W)

# ---------- 4) aplica e transfere
t0 = time.time()
rep = {}
for name in ['pura_LOD0', 'pura_LOD1', 'pura_LOD2', 'pura_LOD3', 'pura_MASTER']:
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
save_blend(os.path.join(BLEND_DIR, 'pura_skinned.blend'))
