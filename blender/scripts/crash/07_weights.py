"""Parte 4b — pesos de skin.
1) bone heat do Blender no LOD0 (a malha soldada é fechada/manifold, então o heat funciona) só com os ossos do corpo;
2) correções por script: cabeça rígida, orelhas/cabelo/sobrancelhas, dedos sem vazamento, tênis, cinto, simetria esquerda/direita;
3) suavização, limite de 4 influências, normalização; 4) transferência para LOD1..3 e MASTER.
Entrada: blender/crash_rig.blend  Saída: blender/crash_skinned.blend"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from crashlib import *
from rigtools import *
from PIL import Image

open_blend(os.path.join(BLEND_DIR, 'crash_rig.blend'))
rig = bpy.data.objects['crash_rig']
ORDER = list(rig['joint_order'])
BI = {n: i for i, n in enumerate(ORDER)}
lod0 = bpy.data.objects['crash_LOD0']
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
c_hair = is_cls((160, 30, 30)); c_skin = is_cls((255, 170, 170))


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
# pernas não influenciam acima do cinto; braços não influenciam abaixo do cinto
for s in ('_l', '_r'):
    for n in ('thigh', 'shin', 'foot', 'toe'):
        W[z > 0.40, BI[n + s]] = 0
    for n in ('shin', 'foot', 'toe'):
        W[z > 0.30, BI[n + s]] = 0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2b) cabeça rígida
hw = col('head').copy()
head_geo = (z > 0.555) & (ax < 0.21) & ~((y > 0.085) & (z < 0.69)) & ~((z < 0.60) & (y > 0.03))
hs = smoothstep(0.30, 0.70, hw)
# núcleo rígido: rosto, crânio, orelhas, cabelo
core = head_geo & ((z > 0.66) | (y < -0.02))
hs[core] = 1.0
# suaviza a transição (só fora do núcleo)
tmp = hs[:, None].copy()
tmp = laplacian_smooth(tmp, E, iters=6, lam=0.5, lock=core)
hs = np.maximum(tmp[:, 0], 0)
hs[~head_geo & (z < 0.52)] = 0
W[:, BI['head']] = hs
renorm_keep([BI['head']], hs)

# ---------- 2c) orelhas, cabelo, sobrancelhas (subdividem o peso da cabeça)
headw = col('head').copy()
for s, sg in (('_l', 1), ('_r', -1)):
    a, b = H['ear' + s], T['ear' + s]
    t, d = seg_param(co, a, b)
    zone = (x * sg > 0.085) & (z > 0.735)
    ew = smoothstep(-0.25, 0.30, t) * zone
    W[:, BI['ear' + s]] = ew * headw
    # sobrancelha: bolha compacta em torno do arco da sobrancelha
    ba = np.array([0.018 * sg, -0.030, 0.762]); bb = np.array([0.095 * sg, -0.012, 0.778])
    t2, d2 = seg_param(co, ba, bb)
    R = 0.034
    bw = np.where(d2 < R, (1 - (d2 / R) ** 2) ** 2, 0) * smoothstep(0.742, 0.760, z) * (y < 0.03) * 0.9
    bw *= (x * sg > 0.004)
    W[:, BI['brow' + s]] = bw * headw
hz = smoothstep(0.838, 0.885, z) * (ax < 0.085) * (c_hair | (z > 0.87))
W[:, BI['hair']] = hz * headw
sub = W[:, [BI[n] for n in ('ear_l', 'ear_r', 'brow_l', 'brow_r', 'hair')]].sum(1)
sub = np.minimum(sub, headw)
W[:, BI['head']] = headw - sub

# ---------- 2d) dedos: pesos geométricos por cadeia, sem vazamento entre dedos
DIG = ('thumb', 'index', 'middle', 'ring')
for s, sg in (('_l', 1), ('_r', -1)):
    hand_dir = T['hand' + s] - H['hand' + s]; hand_len = np.linalg.norm(hand_dir); hand_dir /= hand_len
    along = (co - H['hand' + s]) @ hand_dir
    zone = (x * sg > 0.30) & (z < 0.47) & (z > 0.19)
    # rótulo de dedo: componentes de pele (além da luva) + crescimento geodésico limitado para dentro da luva
    dmin = np.full(nv, 1e9); lab = -np.ones(nv, int); tpar = np.zeros(nv)
    for k, f in enumerate(DIG):
        a, m_, b = H[f + '1' + s], T[f + '1' + s], T[f + '2' + s]
        t1, d1 = seg_param(co, a, b)
        better = (d1 < dmin) & zone
        dmin[better] = d1[better]; lab[better] = k; tpar[better] = t1[better]
    rad = 0.026
    digit = zone & (dmin < rad) & (tpar > -0.45)
    # pele exposta do dedo sempre pertence ao dedo mais próximo
    digit |= zone & c_skin & (along > hand_len * 0.9)
    hand_cols = [BI[f + i + s] for f in DIG for i in '12']
    W[np.ix_(np.nonzero(zone)[0], hand_cols)] = 0           # limpa pesos de dedos vindos do heat
    for k, f in enumerate(DIG):
        m = digit & (lab == k)
        a, mid, b = H[f + '1' + s], T[f + '1' + s], T[f + '2' + s]
        L1 = np.linalg.norm(mid - a); L2 = np.linalg.norm(b - mid)
        u = ((co[m] - a) @ ((b - a) / np.linalg.norm(b - a)))       # distância ao longo do dedo a partir da base
        w_f = smoothstep(-0.012, 0.012, u)                          # mão -> dedo1 (em torno da articulação da base)
        w_2 = smoothstep(L1 - 0.010, L1 + 0.010, u)                 # dedo1 -> dedo2
        idx = np.nonzero(m)[0]
        other = W[idx].copy(); other[:, hand_cols] = 0
        so = other.sum(1, keepdims=True)
        # o que não é dedo vira mão (antebraço não deve puxar dedos)
        W[idx] = 0
        W[idx, BI['hand' + s]] = (1 - w_f)
        W[idx, BI[f + '1' + s]] = w_f * (1 - w_2)
        W[idx, BI[f + '2' + s]] = w_f * w_2
    # palma/luva: mão + antebraço (heat), sem dedos
    palm = zone & ~digit & (along > 0.012)
    idx = np.nonzero(palm)[0]
    keep = [BI['hand' + s], BI['forearm' + s]]
    oth = np.ones(len(ORDER), bool); oth[keep] = False
    W[np.ix_(idx, np.nonzero(oth)[0])] = 0
    W[idx, BI['hand' + s]] += 1e-6
    fa = smoothstep(0.012, 0.035, along[idx])
    W[idx, BI['forearm' + s]] *= (1 - fa)
    np.save(os.path.join(TMP, f'digit_lab{s}.npy'), np.where(digit, lab, -1))
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2e) tênis: parte baixa rígida no pé/ponta
for s, sg in (('_l', 1), ('_r', -1)):
    side = x * sg > 0
    low = side & (z < 0.075)
    fd = T['foot' + s] - H['foot' + s]; fd[2] = 0; fd /= np.linalg.norm(fd)
    u = (co - T['foot' + s]) @ fd                      # >0 = à frente da articulação dos dedos do pé
    tw = smoothstep(-0.018, 0.022, u)
    blend = smoothstep(0.075, 0.045, z)                # 1 em baixo
    idx = np.nonzero(low)[0]
    rigid = np.zeros((len(idx), len(ORDER)))
    rigid[:, BI['toe' + s]] = tw[idx]; rigid[:, BI['foot' + s]] = 1 - tw[idx]
    W[idx] = W[idx] * (1 - blend[idx, None]) + rigid * blend[idx, None]
    # cano do tênis: sem coxa
    W[side & (z < 0.14), BI['thigh' + s]] = 0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2f) cinto/fivela quase rígidos na pelve
belt = (z > 0.352) & (z < 0.405) & (ax < 0.12)
bf = belt.astype(np.float64) * 0.8
buckle = belt & (ax < 0.04) & (y < 0.09)
bf[buckle] = 1.0
rig_p = np.zeros((nv, len(ORDER))); rig_p[:, BI['pelvis']] = 1
W = W * (1 - bf[:, None]) + rig_p * bf[:, None]

# ---------- 3) suavização geral (corpo), preservando máscaras rígidas
lock = np.zeros(nv, bool)
lock |= core
for s in ('_l', '_r'):
    lock |= np.load(os.path.join(TMP, f'digit_lab{s}.npy')) >= 0
lock |= buckle | (z < 0.045)
W = laplacian_smooth(W, E, iters=3, lam=0.5, lock=lock)
# dedos: suaviza só dentro do próprio dedo (arestas entre vértices com o mesmo rótulo)
for s in ('_l', '_r'):
    lab = np.load(os.path.join(TMP, f'digit_lab{s}.npy'))
    em = (lab[E[:, 0]] >= 0) & (lab[E[:, 0]] == lab[E[:, 1]])
    if em.any():
        sel = lab >= 0
        Ws = laplacian_smooth(W, E[em], iters=2, lam=0.5)
        W[sel] = Ws[sel]
# ombros/axilas e virilha: transição mais larga por difusão implícita (reduz o estrangulamento ao levar os braços à frente / sentar)
for s, sg in (('_l', 1), ('_r', -1)):
    d_sh = np.linalg.norm(co - H['upperarm' + s], axis=1)
    W = implicit_smooth(W, E, SH_LAM, (d_sh < SH_RAD) & ~core)
    d_hp = np.linalg.norm(co - H['thigh' + s], axis=1)
    W = implicit_smooth(W, E, 25.0, (d_hp < 0.085) & ~buckle)
W[:, BI['root']] = 0; W[:, BI['grip_l']] = 0; W[:, BI['grip_r']] = 0
W = limit_normalize(W.astype(np.float32), 4)
np.save(os.path.join(TMP, 'W_lod0.npy'), W)

# ---------- 4) aplica e transfere
t0 = time.time()
rep = {}
for name in ['crash_LOD0', 'crash_LOD1', 'crash_LOD2', 'crash_LOD3', 'crash_MASTER']:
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
save_blend(os.path.join(BLEND_DIR, 'crash_skinned.blend'))
