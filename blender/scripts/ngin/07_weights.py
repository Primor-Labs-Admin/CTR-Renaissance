"""Parte 4b — pesos de skin.
1) bone heat do Blender no LOD0 (a malha soldada é fechada/manifold, então o heat funciona) só com os ossos do corpo;
2) correções por script: cabeça rígida, orelhas/cabelo/sobrancelhas, dedos sem vazamento, tênis, cinto, simetria esquerda/direita;
3) suavização, limite de 4 influências, normalização; 4) transferência para LOD1..3 e MASTER.
Entrada: blender/ngin_rig.blend  Saída: blender/ngin_skinned.blend"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from nginlib import *
from rigtools import *
from PIL import Image

open_blend(os.path.join(BLEND_DIR, 'ngin_rig.blend'))
rig = bpy.data.objects['ngin_rig']
ORDER = list(rig['joint_order'])
BI = {n: i for i, n in enumerate(ORDER)}
lod0 = bpy.data.objects['ngin_LOD0']
arm = rig.data
H = {n: np.array(arm.bones[n].head_local) for n in ORDER}
T = {n: np.array(arm.bones[n].tail_local) for n in ORDER}

SH_LAM = float(os.environ.get('SH_LAM', 40)); SH_RAD = float(os.environ.get('SH_RAD', 0.085))
# ---------- 1) heat só com ossos do corpo
NOHEAT = ['root', 'backpack', 'missile', 'hair', 'brow_l', 'grip_l', 'grip_r']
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
# classes de material por vértice (moda dos cantos de face, para não errar nas costuras UV)
cls = np.asarray(Image.open(os.path.join(WORK, 'material_classes_2k.png')).convert('RGB')).astype(int)
lv = mesh_arrays(lod0.data)[1]
vuv = np.zeros((nv, 2)); vuv[lv] = uv
px = np.clip((vuv[:, 0] * 2048).astype(int), 0, 2047); py = np.clip(((1 - vuv[:, 1]) * 2048).astype(int), 0, 2047)
vc = cls[py, px]
is_cls = lambda rgb: np.abs(vc - np.array(rgb)).sum(1) < 30
c_hair = is_cls((160, 30, 30)); c_skin = is_cls((255, 170, 170)); c_eye = is_cls((0, 255, 0)); c_teeth = is_cls((255, 255, 255)); c_metal = is_cls((0, 255, 255))
c_lens = is_cls((255, 60, 0)); c_paint = is_cls((255, 0, 255)); c_pack = is_cls((0, 140, 140)); c_rubber = is_cls((255, 140, 0))
c_jacket = is_cls((235, 235, 235)) | is_cls((240, 200, 40))
hand_zone_all = hand_zone(co)
pack_all = pack_zone(co)
miss_all = missile_zone(co)
HC = np.array([0.005, -0.015, 0.640]); dhead = np.linalg.norm(co - HC, axis=1)


def col(n):
    return W[:, BI[n]]


def renorm_keep(keep_cols, target_sum):
    """Reescala as colunas NÃO listadas para que a soma total seja 1, mantendo as listadas."""
    mask = np.ones(len(ORDER), bool); mask[keep_cols] = False
    rest = W[:, mask].sum(1)
    f = np.where(rest > 1e-9, (1 - target_sum) / np.maximum(rest, 1e-9), 0)
    W[:, mask] *= f[:, None]
    dead = (rest <= 1e-9) & (target_sum < 1 - 1e-6)
    if dead.any():
        W[dead, BI['chest']] = 1 - target_sum[dead]


def rigid(mask, bone):
    W[mask] = 0; W[mask, BI[bone]] = 1.0


# ---------- 2a) esquerda/direita: nada do lado oposto em braços/pernas
for n in ORDER:
    if n.endswith('_l'):
        W[x < -0.012, BI[n]] = 0
    elif n.endswith('_r'):
        W[x > 0.012, BI[n]] = 0
for s in ('_l', '_r'):
    for n in ('thigh', 'shin', 'foot', 'toe'):
        W[z > 0.345, BI[n + s]] = 0                 # pernas não sobem além do cinto
    for n in ('foot', 'toe'):
        W[z > 0.17, BI[n + s]] = 0
    for n in ('upperarm', 'forearm', 'hand', 'clavicle'):
        W[z < 0.30, BI[n + s]] *= (ax[z < 0.30] > 0.20)   # braços não puxam a calça
W[W.sum(1) < 1e-6, BI['pelvis']] = 1.0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2b) cadeia do tronco redistribuída pela altura: cinto 100% pelve, casaco (conectores, gorjal, alças) 100% peito
TOR = [BI[n] for n in ('pelvis', 'spine', 'chest', 'neck', 'head')]
tsum = W[:, TOR].sum(1)
w_sp = smoothstep(0.352, 0.378, z); w_ch = smoothstep(0.372, 0.402, z)
W[:, TOR] = 0
W[:, BI['pelvis']] = tsum * (1 - w_sp); W[:, BI['spine']] = tsum * w_sp * (1 - w_ch); W[:, BI['chest']] = tsum * w_sp * w_ch

# ---------- 2c) cabeça rígida (pele, cabelo, olhos, dentes, lente, placa metálica) + míssil
core = (c_skin | c_hair | c_eye | c_teeth | c_lens) & (z > 0.51) & ~hand_zone_all & ~pack_all & (dhead < 0.20)
core |= (c_metal | c_paint) & (dhead < 0.125) & (z > 0.545) & (x < 0.03) & ~pack_all & ~((z < 0.60) & (ax > 0.085))
core |= (z > 0.665) & (y < 0.105) & ~pack_all
c_leather = is_cls((150, 90, 40))
core |= (y < -0.055) & (dhead < 0.17) & (z > 0.497 + 0.9 * np.clip(ax - 0.04, 0, 1)) & (ax < 0.09) & (c_skin | c_teeth | c_hair | (z > 0.524))     # rosto inferior inteiro (boca, dentes, queixo até z~0.50)
core |= miss_all
core &= ~((z < 0.535) & (y > -0.055) & ~c_skin)
# pele sob o queixo (pescoço escondido atrás do gorjal): transição suave em vez de um degrau de 1 aresta
neckskin = c_skin & (z < 0.532) & (y >= -0.055) & (dhead < 0.18)
core &= ~neckskin
hs = np.zeros(nv); hs[core] = 1.0
hs[neckskin] = smoothstep(0.495, 0.530, z[neckskin]) * smoothstep(-0.02, -0.055, y[neckskin]) ** 0.5
core_n = core | neckskin
tmp = laplacian_smooth(hs[:, None].copy(), E, iters=5, lam=0.5, lock=core_n)
hs = np.clip(tmp[:, 0], 0, 1)
hs[~core & ((z < 0.493) | pack_all)] = 0
hs[~core & (dhead > 0.16)] = 0                            # gola/casaco longe do pescoço ficam no peito
W[:, BI['head']] = hs
renorm_keep([BI['head']], hs)
nk = 4 * hs * (1 - hs) * 0.5 * neckskin                   # faixa de transição: parte vai para o pescoço
W[:, BI['neck']] = nk * (1 - hs)
W[:, BI['chest']] = np.where(neckskin, (1 - hs) * (1 - nk), W[:, BI['chest']])
# míssil: rígido no osso 'missile' (filho de head); só a base faz a transição com a placa da cabeça
mab = MISSILE_B - MISSILE_A; mL = np.linalg.norm(mab); mab = mab / mL
mt = (co - MISSILE_A) @ mab
wm = np.where(miss_all, smoothstep(0.004, 0.022, mt), 0.0)
headw = col('head').copy()
W[:, BI['missile']] = wm * headw
# franja (lado humano) e sobrancelha humana subdividem o peso da cabeça
hz_ = c_hair & (x > 0.0) & ~miss_all
hw_ = smoothstep(0.095, 0.135, dhead) * smoothstep(-0.02, -0.07, y) * smoothstep(0.665, 0.70, z) * hz_ * 0.7
W[:, BI['hair']] = hw_ * headw * (1 - wm)
ba = np.array([0.018, -0.118, 0.662]); bb = np.array([0.095, -0.098, 0.676])
t2, d2 = seg_param(co, ba, bb)
bw = np.where(d2 < 0.026, (1 - (d2 / 0.026) ** 2) ** 2, 0) * (y < -0.05) * (x > 0.006) * 0.9
W[:, BI['brow_l']] = bw * headw * (1 - wm) * (1 - hw_)
sub = W[:, [BI[n] for n in ('missile', 'hair', 'brow_l')]].sum(1)
W[:, BI['head']] = np.maximum(headw - sub, 0)

# ---------- 2d) mochila/tanque: 100% no osso 'backpack' (filho de chest)
pack_core = pack_all & ~c_jacket & ~core
rigid(pack_core, 'backpack')

# ---------- 2e) braçadeiras (antebraço): rígidas no antebraço, com anel do punho e cabos
BRACER = np.zeros(nv, bool)
for s, sg in (('_l', 1), ('_r', -1)):
    e_ = EL_N * (sg, 1, 1); d_ = FOREARM_DIR * (sg, 1, 1); w_ = WR_N * (sg, 1, 1)
    ua = (co - e_) @ d_; uw = (co - w_) @ d_
    side = x * sg > 0.20
    br = side & (ax > 0.225) & (ua > 0.012) & ~hand_zone_all & ~pack_all & (z > 0.33) & (z < 0.50) & (c_rubber | c_metal | c_paint)
    rigid(br, 'forearm' + s)
    BRACER |= br
    # manga: só clavícula/braço/antebraço/peito
    sleeve = side & ~br & ~hand_zone_all & ~pack_all & ~core & (z > 0.36) & (z < 0.60)
    for n in ORDER:
        if n not in ('chest', 'clavicle' + s, 'upperarm' + s, 'forearm' + s, 'backpack'):
            W[sleeve, BI[n]] = 0
    W[sleeve & (W.sum(1) < 1e-6), BI['upperarm' + s]] = 1.0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2f) mãos: 4 dedos encostados (mistura suave pela largura da mão) + polegar
FING = ('index', 'middle', 'ring', 'pinky')
DIGLAB = {}; HANDZ = np.zeros(nv, bool)
for s, sg in (('_l', 1), ('_r', -1)):
    hm = json.load(open(os.path.join(WORK, f'hand_measure{s}.json')))
    wv, lv_, cen = np.array(hm['w']), np.array(hm['l']), np.array(hm['cen'])
    zone = hand_zone_all & (x * sg > 0)
    HANDZ |= zone
    w_ = WR_N * (sg, 1, 1); d_ = FOREARM_DIR * (sg, 1, 1)
    uwr = (co - w_) @ d_
    knuck = np.mean([H[f + '1' + s] for f in FING], axis=0)
    uk = (co - knuck) @ lv_
    pw = (co - cen) @ wv
    bw_ = (hm['w1'] - hm['w0']) / 4
    centers = [hm['w1'] - bw_ * (i + 0.5) for i in range(4)]
    ta, tb = H['thumb1' + s], T['thumb2' + s]
    tt, td = seg_param(co, ta, tb)
    thumb = zone & (td < 0.026) & (tt > -0.30) & (x * sg < 0.305) & (z < 0.345)
    finger = zone & ~thumb & (uk > -0.012)
    W[zone] = 0
    W[zone, BI['hand' + s]] = 1.0
    idx = np.nonzero(finger)[0]
    hat = np.stack([np.clip(1 - np.abs(pw[idx] - c) / bw_, 0, 1) for c in centers], 1)
    hat[pw[idx] >= centers[0], 0] = 1; hat[pw[idx] <= centers[3], 3] = 1
    hat /= hat.sum(1, keepdims=True)
    L1 = np.mean([np.linalg.norm(T[f + '1' + s] - H[f + '1' + s]) for f in FING])
    w_f = smoothstep(-0.010, 0.010, uk[idx]); w_2 = smoothstep(L1 - 0.009, L1 + 0.009, uk[idx])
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
    # punho da luva: transição curta mão -> antebraço
    palm = zone & ~finger & ~thumb
    idx = np.nonzero(palm)[0]
    fa = smoothstep(-0.002, 0.016, uwr[idx])
    W[idx] = 0
    W[idx, BI['hand' + s]] = fa; W[idx, BI['forearm' + s]] = 1 - fa
    DIGLAB[s] = finger | thumb
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2g) botas: parte baixa rígida no pé/ponta
BOOTLOCK = np.zeros(nv, bool)
for s, sg in (('_l', 1), ('_r', -1)):
    side = (x * sg > 0) & ~hand_zone_all
    low = side & (z < 0.085)
    fd = T['foot' + s] - H['foot' + s]; fd[2] = 0; fd /= np.linalg.norm(fd)
    u = (co - T['foot' + s]) @ fd                      # >0 = à frente da articulação dos dedos do pé
    tw = smoothstep(-0.018, 0.022, u)
    blend = smoothstep(0.085, 0.060, z)                # 1 em baixo
    idx = np.nonzero(low)[0]
    rg = np.zeros((len(idx), len(ORDER)))
    rg[:, BI['toe' + s]] = tw[idx]; rg[:, BI['foot' + s]] = 1 - tw[idx]
    W[idx] = W[idx] * (1 - blend[idx, None]) + rg * blend[idx, None]
    W[side & (z < 0.13), BI['thigh' + s]] = 0
    W[side & (z < 0.17), BI['pelvis']] = 0
    BOOTLOCK |= side & (z < 0.058)
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
# cinto e fivela: rígidos na pelve
belt = (z > 0.326) & (z < 0.356) & ~hand_zone_all & (ax < 0.16) & ~pack_all
rigid(belt & (c_metal | c_paint), 'pelvis')

# ---------- 3) suavização geral (corpo), preservando máscaras rígidas
lock = core | pack_core | BRACER | BOOTLOCK | HANDZ
torso_rigid = (z > 0.405) & (ax < 0.125) & ~core & ~pack_core & ~HANDZ & ~BRACER      # miolo do casaco: conectores/gorjal/alças não dobram
W = laplacian_smooth(W, E, iters=3, lam=0.5, lock=lock | torso_rigid)
Ws = laplacian_smooth(W, E, iters=3, lam=0.5)          # dedos/polegar: suaviza as transições das falanges
for s in ('_l', '_r'):
    W[DIGLAB[s]] = Ws[DIGLAB[s]]
free = ~(lock | torso_rigid)
for s, sg in (('_l', 1), ('_r', -1)):
    d_sh = np.linalg.norm(co - H['upperarm' + s], axis=1)
    W = implicit_smooth(W, E, SH_LAM, (d_sh < SH_RAD) & free)
    d_hp = np.linalg.norm(co - H['thigh' + s], axis=1)
    W = implicit_smooth(W, E, 25.0, (d_hp < 0.075) & free & (z < 0.33))
    d_kn = np.linalg.norm(co - H['shin' + s], axis=1)
    W = implicit_smooth(W, E, 12.0, (d_kn < 0.06) & free)
W[:, BI['root']] = 0; W[:, BI['grip_l']] = 0; W[:, BI['grip_r']] = 0
W = limit_normalize(W.astype(np.float32), 4)
np.save(os.path.join(TMP, 'W_lod0.npy'), W)
# conferência: componentes rígidos têm 1 influência
RIG_CHECK = {'missile(>base)': (miss_all & (mt > 0.03), 'missile'), 'placa_cabeca+cabeca': (core & ~miss_all & (W[:, BI['hair']] == 0) & (W[:, BI['brow_l']] == 0), 'head'),
             'mochila': (pack_core, 'backpack'), 'bracadeira_l': (BRACER & (x > 0), 'forearm_l'), 'bracadeira_r': (BRACER & (x < 0), 'forearm_r')}
rigrep = {}
for k_, (m_, b_) in RIG_CHECK.items():
    rigrep[k_] = {'verts': int(m_.sum()), 'bone': b_, 'min_weight': float(W[m_, BI[b_]].min()) if m_.any() else None}
    print('RIGID', k_, rigrep[k_])

# ---------- 4) aplica e transfere
def rigid_masks(ob):
    """Mesmas zonas rígidas do LOD0, recalculadas na malha 'ob' (posição + classe de material pelo UV)."""
    c_, _, _, uv_ = tri_arrays(ob.data); c_ = c_.astype(np.float64)
    lv_ = mesh_arrays(ob.data)[1]; n_ = len(c_)
    vuv_ = np.zeros((n_, 2)); vuv_[lv_] = uv_
    px_ = np.clip((vuv_[:, 0] * 2048).astype(int), 0, 2047); py_ = np.clip(((1 - vuv_[:, 1]) * 2048).astype(int), 0, 2047)
    vc_ = cls[py_, px_]
    ic = lambda rgb: np.abs(vc_ - np.array(rgb)).sum(1) < 30
    k_hair, k_skin, k_eye, k_teeth, k_metal = ic((160, 30, 30)), ic((255, 170, 170)), ic((0, 255, 0)), ic((255, 255, 255)), ic((0, 255, 255))
    k_lens, k_paint, k_rubber = ic((255, 60, 0)), ic((255, 0, 255)), ic((255, 140, 0))
    k_jacket = ic((235, 235, 235)) | ic((240, 200, 40))
    x_, y_, z_ = c_[:, 0], c_[:, 1], c_[:, 2]; ax_ = np.abs(x_)
    hz_a, pk_a, ms_a = hand_zone(c_), pack_zone(c_), missile_zone(c_)
    dh = np.linalg.norm(c_ - HC, axis=1)
    co_ = (k_skin | k_hair | k_eye | k_teeth | k_lens) & (z_ > 0.51) & ~hz_a & ~pk_a & (dh < 0.20)
    co_ |= (k_metal | k_paint) & (dh < 0.125) & (z_ > 0.545) & (x_ < 0.03) & ~pk_a & ~((z_ < 0.60) & (ax_ > 0.085))
    co_ |= (z_ > 0.665) & (y_ < 0.105) & ~pk_a
    co_ |= (y_ < -0.055) & (dh < 0.17) & (z_ > 0.497 + 0.9 * np.clip(ax_ - 0.04, 0, 1)) & (ax_ < 0.09) & (k_skin | k_teeth | k_hair | (z_ > 0.524))
    co_ |= ms_a
    co_ &= ~((z_ < 0.535) & (y_ > -0.055) & ~k_skin)
    co_ &= ~(k_skin & (z_ < 0.532) & (y_ >= -0.055) & (dh < 0.18))
    out = {'core': co_, 'pack': pk_a & ~k_jacket & ~co_, 'miss': ms_a, 'mt': (c_ - MISSILE_A) @ mab}
    for s_, sg in (('_l', 1), ('_r', -1)):
        ua_ = (c_ - EL_N * (sg, 1, 1)) @ (FOREARM_DIR * (sg, 1, 1))
        out['bracer' + s_] = (x_ * sg > 0.20) & (ax_ > 0.225) & (ua_ > 0.012) & ~hz_a & ~pk_a & (z_ > 0.33) & (z_ < 0.50) & (k_rubber | k_metal | k_paint)
    return out


def enforce_rigid(ob, Wt):
    """Depois da transferência baricêntrica, repõe 100% de peso nos componentes rígidos (nenhum metal dobra)."""
    m = rigid_masks(ob)
    Wt = Wt.astype(np.float64)
    HEADFAM = [BI[n] for n in ('head', 'missile', 'hair', 'brow_l')]
    oth = np.ones(len(ORDER), bool); oth[HEADFAM] = False
    ci = np.nonzero(m['core'])[0]
    Wt[np.ix_(ci, np.nonzero(oth)[0])] = 0
    # míssil: mistura só head <-> missile, pela posição ao longo do eixo
    mi = np.nonzero(m['miss'])[0]
    wm_ = smoothstep(0.004, 0.022, m['mt'][mi])
    Wt[mi] = 0; Wt[mi, BI['missile']] = wm_; Wt[mi, BI['head']] = 1 - wm_
    nm = m['core'] & ~m['miss']
    Wt[nm, BI['missile']] = 0
    dead = m['core'] & (Wt.sum(1) < 1e-6)
    Wt[dead, BI['head']] = 1.0
    for key, bone in (('pack', 'backpack'), ('bracer_l', 'forearm_l'), ('bracer_r', 'forearm_r')):
        Wt[m[key]] = 0; Wt[m[key], BI[bone]] = 1.0
    Wt /= np.maximum(Wt.sum(1, keepdims=True), 1e-9)
    chk = {'missile': float(Wt[m['miss'] & (m['mt'] > 0.03), BI['missile']].min()) if (m['miss'] & (m['mt'] > 0.03)).any() else None,
           'head_family': float(Wt[m['core']][:, HEADFAM].sum(1).min()), 'backpack': float(Wt[m['pack'], BI['backpack']].min()),
           'forearm_l': float(Wt[m['bracer_l'], BI['forearm_l']].min()), 'forearm_r': float(Wt[m['bracer_r'], BI['forearm_r']].min()),
           'verts': {k: int(v.sum()) for k, v in m.items() if k != 'mt'}}
    return limit_normalize(Wt.astype(np.float32), 4), chk


t0 = time.time()
rep = {}
for name in ['ngin_LOD0', 'ngin_LOD1', 'ngin_LOD2', 'ngin_LOD3', 'ngin_MASTER']:
    ob = bpy.data.objects[name]
    Wt = W if ob is lod0 else limit_normalize(transfer_weights(lod0, W, ob), 4)
    Wt, chk = enforce_rigid(ob, Wt)
    print('RIGID', name, chk, flush=True)
    set_weights(ob, ORDER, Wt)
    for m in list(ob.modifiers):
        ob.modifiers.remove(m)
    md = ob.modifiers.new('Armature', 'ARMATURE'); md.object = rig
    ob.parent = rig; ob.matrix_parent_inverse = Matrix.Identity(4)
    infl = (Wt > 0).sum(1)
    rep[name] = {'verts': int(len(Wt)), 'max_influences': int(infl.max()), 'mean_influences': float(infl.mean()),
                 'min_weight_sum': float(Wt.sum(1).min()), 'max_weight_sum': float(Wt.sum(1).max()),
                 'bones_used': int((Wt.sum(0) > 0).sum()), 'rigid_min_weight': chk}
    print(name, rep[name], round(time.time() - t0, 1), flush=True)
rep['rigid_check_lod0'] = rigrep
json.dump(rep, open(os.path.join(WORK, 'weights_report.json'), 'w'), indent=1)
save_blend(os.path.join(BLEND_DIR, 'ngin_skinned.blend'))
