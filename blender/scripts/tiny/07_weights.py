"""Parte 4b — pesos de skin.
1) bone heat do Blender no LOD0 (a malha soldada é fechada/manifold, então o heat funciona) só com os ossos do corpo;
2) correções por script: cabeça rígida, orelhas/cabelo/sobrancelhas, dedos sem vazamento, tênis, cinto, simetria esquerda/direita;
3) suavização, limite de 4 influências, normalização; 4) transferência para LOD1..3 e MASTER.
Entrada: blender/tiny_rig.blend  Saída: blender/tiny_skinned.blend"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from tinylib import *
from rigtools import *
from PIL import Image

open_blend(os.path.join(BLEND_DIR, 'tiny_rig.blend'))
rig = bpy.data.objects['tiny_rig']
ORDER = list(rig['joint_order'])
BI = {n: i for i, n in enumerate(ORDER)}
lod0 = bpy.data.objects['tiny_LOD0']
arm = rig.data
H = {n: np.array(arm.bones[n].head_local) for n in ORDER}
T = {n: np.array(arm.bones[n].tail_local) for n in ORDER}

PAD_R = float(os.environ.get('PAD_R', 0.035)); PAD_W = float(os.environ.get('PAD_W', 0.9))
SH_LAM = float(os.environ.get('SH_LAM', 60)); SH_RAD = float(os.environ.get('SH_RAD', 0.13))
# ---------- 1) heat só com ossos do corpo
NOHEAT = ['root', 'ear_l', 'ear_r', 'grip_l', 'grip_r', 'pauldron_l', 'pauldron_r', 'thumb1_l', 'thumb2_l', 'fingers1_l', 'fingers2_l', 'thumb1_r', 'thumb2_r', 'fingers1_r', 'fingers2_r']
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
c_pauld = is_cls((200, 0, 100)) | is_cls((100, 0, 200))
c_hard = is_cls((120, 70, 30)) | is_cls((0, 255, 255))          # couro / metal
c_knee = is_cls((200, 200, 200))


def majority_v(mask, iters=2):
    """limpa ruído de classificação: um vértice fica na máscara se a maioria dos vizinhos estiver."""
    from scipy.sparse import coo_matrix
    A = coo_matrix((np.ones(len(E) * 2, np.float32), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(nv, nv)).tocsr()
    deg = np.maximum(np.asarray(A.sum(1)).ravel(), 1)
    m = mask.astype(np.float32)
    for _ in range(iters):
        m = ((A @ m + m) / (deg + 1) > 0.5).astype(np.float32)
    return m > 0.5


def col(n):
    return W[:, BI[n]]


def renorm_keep(keep_cols, target_sum):
    """Reescala as colunas NÃO listadas para que a soma total seja 1, mantendo as listadas."""
    mask = np.ones(len(ORDER), bool); mask[keep_cols] = False
    rest = W[:, mask].sum(1)
    f = np.where(rest > 1e-9, (1 - target_sum) / np.maximum(rest, 1e-9), 0)
    W[:, mask] *= f[:, None]


def rigid(mask, bone, amount=1.0):
    global W
    f = mask.astype(np.float64) * amount
    R_ = np.zeros((nv, len(ORDER))); R_[:, BI[bone]] = 1
    W = W * (1 - f[:, None]) + R_ * f[:, None]


# ---------- 2a) esquerda/direita: nada do lado oposto em braços/pernas
for n in ORDER:
    if n.endswith('_l'):
        W[x < -0.012, BI[n]] = 0
    elif n.endswith('_r'):
        W[x > 0.012, BI[n]] = 0
# pernas não influenciam acima do cinto; canela/pé não sobem para a coxa; braços não descem para as pernas
for s in ('_l', '_r'):
    for n in ('thigh', 'shin', 'foot', 'toe'):
        W[z > 0.445, BI[n + s]] = 0
    for n in ('shin', 'foot', 'toe'):
        W[z > 0.32, BI[n + s]] = 0
    for n in ('foot', 'toe'):
        W[z > 0.17, BI[n + s]] = 0
hand_any = (ax > 0.27) & (z < 0.41)
arm_any = (ax > 0.215) & (z > 0.25) | hand_any
for s in ('_l', '_r'):
    for n in ('thigh', 'shin', 'foot', 'toe'):
        W[arm_any, BI[n + s]] = 0                      # mão pendurada ao lado da coxa: sem vazamento da perna
    for n in ('upperarm', 'forearm', 'hand', 'clavicle'):
        W[(ax < 0.20) & (z < 0.44), BI[n + s]] = 0      # coldres/coxa: sem vazamento do braço
W[arm_any, BI['pelvis']] = 0; W[arm_any & (z < 0.56), BI['spine']] = 0
W[:, BI['head']][(z < 0.60)] = 0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- máscaras das ombreiras (classe de material ombreira/metal + espinhos), antes da cabeça: a moldura interna da placa
# encosta na bochecha e não pode ser confundida com a cabeça
head_box = ((z > 0.635) & (ax < 0.118) & (y < 0.075)) | ((z > 0.84) & (ax < 0.14))
PADM = {}
for s, sg in (('_l', 1), ('_r', -1)):
    pz = (x * sg > 0.105) & (z > 0.655)
    p_ = majority_v(c_pauld & pz, 2) & pz
    p_ |= pz & (z > 0.775) & (ax > 0.125) & ~((z > 0.84) & (ax < 0.14) & (y < 0.06))      # espinhos (as orelhas ficam fora)
    PADM[s] = p_
pad_any = PADM['_l'] | PADM['_r']

# ---------- 2b) cabeça rígida (focinho, crânio, orelhas); a juba/nuca faz a transição com o pescoço
W[pad_any, BI['head']] = 0; W[pad_any, BI['neck']] = 0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
hw = col('head').copy()
head_geo = head_box & ~pad_any
hs = smoothstep(0.30, 0.70, hw)
core = head_geo & ((y < -0.015) | (z > 0.80)) & (z > 0.645)
hs[core] = 1.0
tmp = hs[:, None].copy()
tmp = laplacian_smooth(tmp, E, iters=6, lam=0.5, lock=core)
hs = np.maximum(tmp[:, 0], 0)
hs[~head_geo & (z < 0.62)] = 0
hs[ax > 0.15] = 0; hs[pad_any] = 0
W[:, BI['head']] = hs
renorm_keep([BI['head']], hs)

# ---------- 2c) orelhas (subdividem o peso da cabeça)
headw = col('head').copy()
for s, sg in (('_l', 1), ('_r', -1)):
    a, b = H['ear' + s], T['ear' + s]
    t, d = seg_param(co, a, b)
    zone = (x * sg > 0.045) & (z > 0.835) & (d < 0.06)
    ew = smoothstep(-0.20, 0.35, t) * zone
    W[:, BI['ear' + s]] = ew * headw
sub = np.minimum(W[:, [BI['ear_l'], BI['ear_r']]].sum(1), headw)
W[:, BI['head']] = headw - sub

# ---------- 2d) mãos: polegar + bloco único de 4 dedos (os dedos do modelo são colados e já curvados em garra)
lock_digits = np.zeros(nv, bool)
for s, sg in (('_l', 1), ('_r', -1)):
    zone = (x * sg > 0.27) & (z < 0.405)
    hand_cols = [BI[f + i + s] for f in ('thumb', 'fingers') for i in '12']
    # polegar: tubo em torno da cadeia do polegar
    a, m_, b = H['thumb1' + s], T['thumb1' + s], T['thumb2' + s]
    t_t, d_t = seg_param(co, a, b + (b - m_) * 0.5)
    Lt = np.linalg.norm(b + (b - m_) * 0.5 - a)
    thumb = zone & (d_t < 0.030) & (t_t > -0.35) & (x * sg < 0.362) & (y < 0.092)
    # dedos: tudo abaixo da linha dos nós (plano perpendicular a fingers1), fora o polegar
    fa, fm, fb = H['fingers1' + s], T['fingers1' + s], T['fingers2' + s]
    fd = (fm - fa) / np.linalg.norm(fm - fa)
    u = (co - fa) @ fd
    L1 = np.linalg.norm(fm - fa)
    fingers = zone & ~thumb & (u > -0.03)
    idx = np.nonzero(zone)[0]
    W[np.ix_(idx, hand_cols)] = 0
    # polegar
    idx = np.nonzero(thumb)[0]
    ut = t_t[idx] * Lt
    Lt1 = np.linalg.norm(m_ - a)
    w_f = smoothstep(-0.014, 0.010, ut); w_2 = smoothstep(Lt1 - 0.010, Lt1 + 0.010, ut)
    W[idx] = 0
    W[idx, BI['hand' + s]] = 1 - w_f; W[idx, BI['thumb1' + s]] = w_f * (1 - w_2); W[idx, BI['thumb2' + s]] = w_f * w_2
    # dedos
    idx = np.nonzero(fingers)[0]
    w_f = smoothstep(-0.022, 0.014, u[idx])
    # segunda articulação: plano perpendicular à bissetriz, passando por fm
    d2 = (fb - fm) / np.linalg.norm(fb - fm)
    bis = (fd + d2); bis /= np.linalg.norm(bis)
    u2 = (co[idx] - fm) @ bis
    w_2 = smoothstep(-0.012, 0.012, u2)
    W[idx] = 0
    W[idx, BI['hand' + s]] = 1 - w_f; W[idx, BI['fingers1' + s]] = w_f * (1 - w_2); W[idx, BI['fingers2' + s]] = w_f * w_2
    # resto da mão: mão + antebraço (heat), sem dedos
    palm = zone & ~thumb & ~fingers
    idx = np.nonzero(palm)[0]
    keep = [BI['hand' + s], BI['forearm' + s]]
    oth = np.ones(len(ORDER), bool); oth[keep] = False
    W[np.ix_(idx, np.nonzero(oth)[0])] = 0
    W[idx, BI['hand' + s]] += 1e-6
    hd = T['hand' + s] - H['hand' + s]; hd /= np.linalg.norm(hd)
    along = (co - H['hand' + s]) @ hd
    fa_ = smoothstep(0.004, 0.030, along[idx])
    W[idx, BI['forearm' + s]] *= (1 - fa_)
    lock_digits |= thumb | fingers
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2e) peças rígidas: ombreiras, braçadeiras, joelheiras, fivela, sola das botas
pauld = np.zeros(nv, bool); bracer = np.zeros(nv, bool); knee = np.zeros(nv, bool)
for s, sg in (('_l', 1), ('_r', -1)):
    side = x * sg > 0
    p_ = PADM[s]
    rigid(p_, 'pauldron' + s); pauld |= p_
    # a ombreira é fundida ao braço (malha única): o pelo escondido sob a placa acompanha a placa, com queda suave,
    # para a ligação placa-braço não virar uma "lona" esticada quando o braço sobe
    if p_.any():
        dpad, _ = kdtree(co[p_]).query(co)
        near = side & ~p_ & (z > 0.60) & (ax > 0.10) & ~head_geo & (dpad < PAD_R)
        bl = smoothstep(PAD_R, PAD_R * 0.15, dpad) * PAD_W
        R_ = np.zeros((nv, len(ORDER))); R_[:, BI['pauldron' + s]] = 1
        f_ = np.where(near, bl, 0.0)
        W = W * (1 - f_[:, None]) + R_ * f_[:, None]
    bz = side & (ax > 0.22) & (z > 0.392) & (z < 0.545)
    b_ = majority_v(c_hard & bz, 2) & bz
    rigid(b_, 'forearm' + s); bracer |= b_
    kz = side & (ax < 0.16) & (z > 0.185) & (z < 0.295) & (y < 0.075)
    k_ = majority_v(c_knee & kz, 2) & kz
    rigid(k_, 'shin' + s); knee |= k_
    # botas: parte baixa rígida no pé/ponta
    low = side & (z < 0.080) & (ax < 0.24) & ~hand_any
    fd = T['foot' + s] - H['foot' + s]; fd[2] = 0; fd /= np.linalg.norm(fd)
    u = (co - T['foot' + s]) @ fd
    tw = smoothstep(-0.020, 0.025, u)
    blend = smoothstep(0.080, 0.050, z)
    idx = np.nonzero(low)[0]
    rg = np.zeros((len(idx), len(ORDER)))
    rg[:, BI['toe' + s]] = tw[idx]; rg[:, BI['foot' + s]] = 1 - tw[idx]
    W[idx] = W[idx] * (1 - blend[idx, None]) + rg * blend[idx, None]
    W[side & (z < 0.15) & ~hand_any, BI['thigh' + s]] = 0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
belt = (z > 0.385) & (z < 0.440) & (ax < 0.125)
buckle = belt & (ax < 0.045) & (y < 0.03)
rigid(belt & ~buckle, 'pelvis', 0.8); rigid(buckle, 'pelvis', 1.0)
print('rígidos: ombreiras', int(pauld.sum()), 'braçadeiras', int(bracer.sum()), 'joelheiras', int(knee.sum()))

# ---------- 3) suavização geral (corpo), preservando máscaras rígidas
lock = core | lock_digits | buckle | pauld | bracer | knee | ((z < 0.045) & ~hand_any)
W = laplacian_smooth(W, E, iters=3, lam=0.5, lock=lock)
# dedos/polegar: suaviza só dentro da mão
Ws = laplacian_smooth(W, E[lock_digits[E[:, 0]] & lock_digits[E[:, 1]]], iters=2, lam=0.5)
W[lock_digits] = Ws[lock_digits]
# ombros/axilas e virilha: transição mais larga por difusão implícita
hard = core | pauld | bracer | knee | buckle
for s, sg in (('_l', 1), ('_r', -1)):
    d_sh = np.linalg.norm(co - H['upperarm' + s], axis=1)
    W = implicit_smooth(W, E, SH_LAM, (d_sh < SH_RAD) & ~hard)
    d_hp = np.linalg.norm(co - H['thigh' + s], axis=1)
    W = implicit_smooth(W, E, 25.0, (d_hp < 0.085) & ~hard)
W[:, BI['root']] = 0; W[:, BI['grip_l']] = 0; W[:, BI['grip_r']] = 0
W = limit_normalize(W.astype(np.float32), 4)
np.save(os.path.join(TMP, 'W_lod0.npy'), W)

# ---------- 4) aplica e transfere
t0 = time.time()
rep = {}
for name in ['tiny_LOD0', 'tiny_LOD1', 'tiny_LOD2', 'tiny_LOD3', 'tiny_MASTER']:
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
save_blend(os.path.join(BLEND_DIR, 'tiny_skinned.blend'))
