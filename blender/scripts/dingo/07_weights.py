"""Parte 4b — pesos de skin.
1) bone heat do Blender no LOD0 (a malha soldada é fechada/manifold, então o heat funciona) só com os ossos do corpo;
2) correções por script: cabeça rígida, orelhas/cabelo/sobrancelhas, dedos sem vazamento, tênis, cinto, simetria esquerda/direita;
3) suavização, limite de 4 influências, normalização; 4) transferência para LOD1..3 e MASTER.
Entrada: blender/dingo_rig.blend  Saída: blender/dingo_skinned.blend"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from dingolib import *
from rigtools import *
from PIL import Image

open_blend(os.path.join(BLEND_DIR, 'dingo_rig.blend'))
rig = bpy.data.objects['dingo_rig']
ORDER = list(rig['joint_order'])
BI = {n: i for i, n in enumerate(ORDER)}
lod0 = bpy.data.objects['dingo_LOD0']
arm = rig.data
H = {n: np.array(arm.bones[n].head_local) for n in ORDER}
T = {n: np.array(arm.bones[n].tail_local) for n in ORDER}

SH_LAM = float(os.environ.get('SH_LAM', 60)); SH_RAD = float(os.environ.get('SH_RAD', 0.11))
# ---------- 1) heat só com ossos do corpo (inclui a cadeia da cauda)
NOHEAT = ['root', 'jaw', 'ear_l', 'ear_r', 'brow_l', 'brow_r', 'grip_l', 'grip_r']
TAILB = [f'tail_{i + 1}' for i in range(6)]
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
c_brow = is_cls((160, 30, 30))
hand_zone_all = (ax > 0.25) & (z < 0.462) & (y < 0.13)
boot_zone = (z < 0.155) & (y < 0.125) & (ax < 0.21)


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
        W[z > 0.425, BI[n + s]] = 0
    for n in ('foot', 'toe'):
        W[z > 0.17, BI[n + s]] = 0
    for n in ('shin', 'foot', 'toe'):
        W[y > 0.135, BI[n + s]] = 0                      # nada de canela/pé na cauda
    for n in ('upperarm', 'forearm', 'hand'):
        W[(z < 0.40) & ~hand_zone_all, BI[n + s]] = 0    # braços não puxam a calça nem a cauda
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2a'') placas de escamas do ombro: cada placa se move como uma peça só (ombreira), com peso constante
# clavícula/braço — acompanha uma fração do giro do braço sem esticar por dentro (antes virava uma "asa" vista de trás).
PLATE_UP = float(os.environ.get('PLATE_UP', 0.2))
c_croc = is_cls((90, 60, 30))
plate_all = np.zeros(nv, bool)
for s, sg in (('_l', 1), ('_r', -1)):
    pm = (c_croc & (z > 0.565) & (x * sg > 0.135) & ~hand_zone_all).astype(float)
    pm = laplacian_smooth(pm[:, None], E, iters=2, lam=0.5)[:, 0] > 0.5          # tira ruído da classificação
    W[pm] = 0
    W[pm, BI['clavicle' + s]] = 1 - PLATE_UP; W[pm, BI['upperarm' + s]] = PLATE_UP
    plate_all |= pm
print('plate verts', int(plate_all.sum()))

# ---------- 2a') cauda: só os ossos da cauda atrás do corpo; raiz misturada com pelve (heat)
tail_cols = [BI[n] for n in TAILB]
not_tail = (y < 0.085) | (z > 0.435) | hand_zone_all
W[np.ix_(np.nonzero(not_tail)[0], tail_cols)] = 0
pure = smoothstep(0.150, 0.205, y) * (z < 0.41) * ~hand_zone_all        # 1 = só ossos da cauda
tw = W[:, tail_cols].sum(1)
idx = np.nonzero((pure > 0) & (tw > 1e-6))[0]
oth = np.ones(len(ORDER), bool); oth[tail_cols] = False
keep_o = 1 - pure[idx]
so = W[np.ix_(idx, np.nonzero(oth)[0])].sum(1)
W[np.ix_(idx, np.nonzero(oth)[0])] *= keep_o[:, None]
W[np.ix_(idx, tail_cols)] *= ((1 - so * keep_o) / np.maximum(tw[idx], 1e-9))[:, None]
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2b) cabeça rígida (crânio, focinho, mandíbula, orelhas); pescoço grosso fica com o heat suavizado
hw = col('head').copy()
core = ((y < -0.02) & (z > 0.665) & (ax < 0.135)) | (z > 0.785) | ((y < -0.11) & (z > 0.60) & (ax < 0.12))
core &= ~hand_zone_all
hs = smoothstep(0.30, 0.70, hw)
hs[core] = 1.0
tmp = hs[:, None].copy()
tmp = laplacian_smooth(tmp, E, iters=6, lam=0.5, lock=core)
hs = np.maximum(tmp[:, 0], 0)
hs[~core & (z < 0.585)] = 0
W[:, BI['head']] = hs
renorm_keep([BI['head']], hs)

# ---------- 2c) orelhas, sobrancelhas e mandíbula (subdividem o peso da cabeça)
headw = col('head').copy()
for s, sg in (('_l', 1), ('_r', -1)):
    t2, d2 = seg_param(co, H['ear' + s], T['ear' + s])
    ew = smoothstep(-0.05, 0.30, t2) * (d2 < 0.055) * (x * sg > 0.022) * (z > 0.836)
    W[:, BI['ear' + s]] = ew * headw
    bw = (c_brow & (x * sg > 0.004) & (z > 0.775) & (z < 0.85) & (y < -0.09)).astype(float)
    bw = laplacian_smooth(bw[:, None], E, iters=3, lam=0.5)[:, 0] * 0.9
    W[:, BI['brow' + s]] = bw * headw
# mandíbula: função harmônica na malha entre "claramente abaixo" (1) e "claramente acima" (0) da linha da boca.
# Os dentes ficam com o valor da gengiva em que nascem, mesmo quando a ponta cruza a linha.
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import spsolve
JAW_BAND = 0.030
zs = 0.675 + 0.333 * (y + 0.23)                       # linha da boca no perfil (canto -> entre os dentes da frente)
box = (y < -0.03) & (ax < 0.135) & (z > 0.58) & (z < 0.80)
band = box & (np.abs(z - zs) < JAW_BAND)
hj = (box & (z <= zs - JAW_BAND)).astype(np.float64)
A = coo_matrix((np.ones(len(E) * 2), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(nv, nv)).tocsr()
bi_ = np.nonzero(band)[0]; oi_ = np.nonzero(~band)[0]
Lbb = diags(np.asarray(A[bi_].sum(1)).ravel()) - A[bi_][:, bi_]
rhs = A[bi_][:, oi_] @ hj[oi_]
hj[bi_] = np.clip(spsolve(Lbb.tocsc(), rhs), 0, 1)
hj = smoothstep(0.25, 0.75, hj)
fade = smoothstep(0.045, 0.105, -y) * np.where(y > -0.13, smoothstep(0.605, 0.64, z), 1.0)
jw = hj * fade
jw = laplacian_smooth(jw[:, None], E, iters=1, lam=0.5)[:, 0]
W[:, BI['jaw']] = jw * headw
print('jaw verts', int((jw > 0.5).sum()), 'band', int(band.sum()))
sub = W[:, [BI[n] for n in ('ear_l', 'ear_r', 'brow_l', 'brow_r', 'jaw')]].sum(1)
sub = np.minimum(sub, headw)
W[:, BI['head']] = headw - sub

# ---------- 2d) mãos: 3 dedos (mistura suave pela largura da mão) + polegar
FING = ('index', 'middle', 'pinky')
NF = len(FING)
DIGLAB = {}
for s, sg in (('_l', 1), ('_r', -1)):
    hm = json.load(open(os.path.join(WORK, f'hand_measure{s}.json')))
    wv, lv_, cen = np.array(hm['w']), np.array(hm['l']), np.array(hm['cen'])
    zone = (x * sg > 0.25) & (z < 0.462) & (y < 0.13)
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
    thumb = zone & (td < 0.024) & (tt > -0.30) & (x * sg < 0.320) & (z < 0.365)
    finger = zone & ~thumb & (uk > -0.014) & (x * sg > 0.322)
    hand_cols = [BI[f + i + s] for f in FING + ('thumb',) for i in '12']
    W[np.ix_(np.nonzero(zone)[0], hand_cols)] = 0
    idx = np.nonzero(finger)[0]
    hat = np.stack([np.clip(1 - np.abs(pw[idx] - c) / bw_, 0, 1) for c in centers], 1)
    hat[pw[idx] >= centers[0], 0] = 1; hat[pw[idx] <= centers[-1], NF - 1] = 1
    hat /= hat.sum(1, keepdims=True)
    # dedos separados (não colados): afia a mistura para cada dedo dobrar inteiro
    hat = smoothstep(0.30, 0.70, hat); hat /= np.maximum(hat.sum(1, keepdims=True), 1e-9)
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
    side = (x * sg > 0) & boot_zone
    low = side & (z < 0.085)
    fd = T['foot' + s] - H['foot' + s]; fd[2] = 0; fd /= np.linalg.norm(fd)
    u = (co - T['foot' + s]) @ fd                      # >0 = à frente da articulação dos dedos do pé
    tw_ = smoothstep(-0.018, 0.022, u)
    blend = smoothstep(0.085, 0.055, z)                # 1 em baixo
    idx = np.nonzero(low)[0]
    rigid = np.zeros((len(idx), len(ORDER)))
    rigid[:, BI['toe' + s]] = tw_[idx]; rigid[:, BI['foot' + s]] = 1 - tw_[idx]
    W[idx] = W[idx] * (1 - blend[idx, None]) + rigid * blend[idx, None]
    W[side & (z < 0.14), BI['thigh' + s]] = 0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 3) suavização geral (corpo), preservando máscaras rígidas
lock = np.zeros(nv, bool)
lock |= core
for s in ('_l', '_r'):
    lock |= np.load(os.path.join(TMP, f'digit_lab{s}.npy')) >= 0
lock |= (z < 0.050) & boot_zone
lock |= plate_all
W = laplacian_smooth(W, E, iters=3, lam=0.5, lock=lock)
Ws = laplacian_smooth(W, E, iters=4, lam=0.5)          # dedos/polegar: suaviza as transições das falanges
for s in ('_l', '_r'):
    W[DIGLAB[s]] = Ws[DIGLAB[s]]
# cauda: transições largas entre os segmentos (dobra contínua, sem degraus)
tailv = (pure > 0.5)
W = implicit_smooth(W, E, float(os.environ.get('TAIL_LAM', 40)), tailv)
# ombros/axilas e virilha: transição mais larga por difusão implícita (reduz o estrangulamento ao levar os braços à frente / sentar)
for s, sg in (('_l', 1), ('_r', -1)):
    d_sh = np.linalg.norm(co - H['upperarm' + s], axis=1)
    W = implicit_smooth(W, E, SH_LAM, (d_sh < SH_RAD) & ~core & ~plate_all)
    d_hp = np.linalg.norm(co - H['thigh' + s], axis=1)
    W = implicit_smooth(W, E, 25.0, (d_hp < 0.08) & (y < 0.14))
W[:, BI['root']] = 0; W[:, BI['grip_l']] = 0; W[:, BI['grip_r']] = 0
W = limit_normalize(W.astype(np.float32), 4)
np.save(os.path.join(TMP, 'W_lod0.npy'), W)

# ---------- 4) aplica e transfere
t0 = time.time()
rep = {}
for name in ['dingo_LOD0', 'dingo_LOD1', 'dingo_LOD2', 'dingo_LOD3', 'dingo_MASTER']:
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
save_blend(os.path.join(BLEND_DIR, 'dingo_skinned.blend'))
