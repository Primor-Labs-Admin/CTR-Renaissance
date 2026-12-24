"""Parte 4b — pesos de skin.
1) bone heat do Blender no LOD0 (a malha soldada é fechada/manifold, então o heat funciona) só com os ossos do corpo;
2) correções por script: cabeça rígida, orelhas/cabelo/sobrancelhas, dedos sem vazamento, tênis, cinto, simetria esquerda/direita;
3) suavização, limite de 4 influências, normalização; 4) transferência para LOD1..3 e MASTER.
Entrada: blender/coco_rig.blend  Saída: blender/coco_skinned.blend"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from cocolib import *
from rigtools import *
from PIL import Image

open_blend(os.path.join(BLEND_DIR, 'coco_rig.blend'))
rig = bpy.data.objects['coco_rig']
ORDER = list(rig['joint_order'])
BI = {n: i for i, n in enumerate(ORDER)}
lod0 = bpy.data.objects['coco_LOD0']
arm = rig.data
H = {n: np.array(arm.bones[n].head_local) for n in ORDER}
T = {n: np.array(arm.bones[n].tail_local) for n in ORDER}

SH_LAM = float(os.environ.get('SH_LAM', 12)); SH_RAD = float(os.environ.get('SH_RAD', 0.06))
# ---------- 1) heat só com ossos do corpo
NOHEAT = ['root', 'hair', 'hair_2', 'hair_3', 'hair_4', 'bang', 'hair_l', 'hair_r', 'ear_l', 'ear_r', 'brow_l', 'brow_r', 'grip_l', 'grip_r']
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
c_hair = is_cls((160, 30, 30)); c_skin = is_cls((255, 170, 170)); c_eye = is_cls((0, 255, 0))


def hz(sg=None):
    a = ax if sg is None else x * sg
    return ((a - 0.245) * 0.68 + (0.405 - z) * 0.73 > -0.012) & (a > 0.19)


hand_zone_all = hz()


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
for s in ('_l', '_r'):
    for n in ('thigh', 'shin', 'foot', 'toe'):
        W[z > 0.42, BI[n + s]] = 0
    for n in ('shin', 'foot', 'toe'):
        W[z > 0.27, BI[n + s]] = 0
    for n in ('foot', 'toe'):
        W[z > 0.17, BI[n + s]] = 0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2b) cabeça rígida (crânio, rosto, cabelo, orelhas, flor)
hw = col('head').copy()
core = ((z > 0.605) | ((z > 0.555) & (y > 0.10)) | ((z > 0.578) & (y < -0.04)) | (c_hair & (z > 0.56))) & (ax < 0.19) & ~hand_zone_all
hs = smoothstep(0.30, 0.70, hw)
hs[core] = 1.0
tmp = hs[:, None].copy()
tmp = laplacian_smooth(tmp, E, iters=6, lam=0.5, lock=core)
hs = np.maximum(tmp[:, 0], 0)
hs[~core & (z < 0.555)] = 0
W[:, BI['head']] = hs
renorm_keep([BI['head']], hs)

# ---------- 2c) orelhas, sobrancelhas, rabo de cavalo (cadeia de 4), franja e mechas laterais (subdividem o peso da cabeça)
headw = col('head').copy()
SUB = ['hair', 'hair_2', 'hair_3', 'hair_4', 'bang', 'hair_l', 'hair_r', 'ear_l', 'ear_r', 'brow_l', 'brow_r']
tail = (c_hair | (y > 0.125)) & (y > 0.055) & (x > -0.035) & (x < 0.165) & (z > 0.55)
for s, sg in (('_l', 1), ('_r', -1)):
    t, d = seg_param(co, H['ear' + s], T['ear' + s])
    zone = (x * sg > 0.095) & (z > 0.745) & (y > -0.015) & (y < 0.085) & (d < 0.055) & ~c_hair & ~(tail & (y > 0.075))
    W[:, BI['ear' + s]] = smoothstep(-0.10, 0.35, t) * zone * headw
    ba = np.array([0.018 * sg, -0.112, 0.745]); bb = np.array([0.092 * sg, -0.092, 0.750])
    t2, d2 = seg_param(co, ba, bb)
    R = 0.026
    bw = np.where(d2 < R, (1 - (d2 / R) ** 2) ** 2, 0) * smoothstep(0.722, 0.736, z) * (y < -0.05) * 0.9 * ~c_hair
    bw *= (x * sg > 0.004)
    W[:, BI['brow' + s]] = bw * headw
    # mecha lateral: presa na cabeça em cima, cacho livre em baixo
    lock_ = c_hair & (x * sg > 0.085) & (y > -0.065) & (y < 0.09) & (z < 0.70) & ~tail
    W[:, BI['hair' + s]] = smoothstep(0.69, 0.63, z) * lock_ * headw
# franja: grande onda sobre o lado direito do rosto; a ponta de baixo é livre
bang = c_hair & (y < -0.045) & (x < 0.02) & (z > 0.655)
W[:, BI['bang']] = smoothstep(0.80, 0.71, z) * smoothstep(-0.03, -0.085, x) * bang * headw * 0.9
# rabo de cavalo: fração 'a' solta da cabeça + distribuição ao longo da cadeia
a_t = np.maximum(smoothstep(0.070, 0.120, y), smoothstep(0.83, 0.87, z))
a_t = np.maximum(a_t, smoothstep(0.78, 0.74, z)) * tail
CH = ['hair', 'hair_2', 'hair_3', 'hair_4']
pts = [H['hair']] + [T[n] for n in CH]
cum = [0.0]
for k in range(4):
    cum.append(cum[-1] + np.linalg.norm(pts[k + 1] - pts[k]))
best_d = np.full(nv, 1e9); u = np.zeros(nv)
for k in range(4):
    t, d = seg_param(co, pts[k], pts[k + 1])
    better = d < best_d
    best_d[better] = d[better]; u[better] = cum[k] + np.clip(t[better], 0, 1) * (cum[k + 1] - cum[k])
# a parte que cai é melhor descrita pela altura: abaixo do topo do arco usa z
fall = tail & (y > 0.10) & (z < T['hair_2'][2] + 0.02)
uz = cum[2] + (T['hair_2'][2] - z) / (T['hair_2'][2] - T['hair_4'][2]) * (cum[4] - cum[2])
u = np.where(fall, np.clip(uz, cum[2] - 0.02, cum[4]), u)
BW = 0.030
cw = np.zeros((nv, 4))
s1, s2, s3 = (smoothstep(cum[k] - BW, cum[k] + BW, u) for k in (1, 2, 3))
cw[:, 0] = 1 - s1; cw[:, 1] = s1 * (1 - s2); cw[:, 2] = s2 * (1 - s3); cw[:, 3] = s3
for k, n in enumerate(CH):
    W[:, BI[n]] = a_t * cw[:, k] * headw
sub = W[:, [BI[n] for n in SUB]].sum(1)
over = np.where(sub > headw, headw / np.maximum(sub, 1e-9), 1.0)
for n in SUB:
    W[:, BI[n]] *= over
W[:, BI['head']] = headw - np.minimum(sub, headw)
hair_free = (tail | bang | (c_hair & (z < 0.70))) & core

# ---------- 2d) dedos separados: pesos geométricos por cadeia, sem vazamento entre dedos
DIG = ('thumb', 'index', 'middle', 'ring')
DIGLAB = {}
for s, sg in (('_l', 1), ('_r', -1)):
    hand_dir = T['hand' + s] - H['hand' + s]; hand_len = np.linalg.norm(hand_dir); hand_dir /= hand_len
    along = (co - H['hand' + s]) @ hand_dir
    zone = hz(sg)
    dmin = np.full(nv, 1e9); lab = -np.ones(nv, int); tpar = np.zeros(nv)
    for k, f in enumerate(DIG):
        a, b = H[f + '1' + s], T[f + '2' + s]
        t1, d1 = seg_param(co, a, b)
        better = (d1 < dmin) & zone
        dmin[better] = d1[better]; lab[better] = k; tpar[better] = t1[better]
    digit = zone & (dmin < 0.024) & (tpar > -0.20)
    digit |= zone & (z < 0.285)
    hand_cols = [BI[f + i + s] for f in DIG for i in '12']
    W[np.ix_(np.nonzero(zone)[0], hand_cols)] = 0
    for k, f in enumerate(DIG):
        m = digit & (lab == k)
        a, mid, b = H[f + '1' + s], T[f + '1' + s], T[f + '2' + s]
        L1 = np.linalg.norm(mid - a)
        uu = ((co[m] - a) @ ((b - a) / np.linalg.norm(b - a)))
        w_f = smoothstep(-0.012, 0.012, uu)
        w_2 = smoothstep(L1 - 0.010, L1 + 0.010, uu)
        idx = np.nonzero(m)[0]
        W[idx] = 0
        W[idx, BI['hand' + s]] = (1 - w_f)
        W[idx, BI[f + '1' + s]] = w_f * (1 - w_2)
        W[idx, BI[f + '2' + s]] = w_f * w_2
    palm = zone & ~digit & (along > 0.0)
    idx = np.nonzero(palm)[0]
    keep = [BI['hand' + s], BI['forearm' + s]]
    oth = np.ones(len(ORDER), bool); oth[keep] = False
    W[np.ix_(idx, np.nonzero(oth)[0])] = 0
    W[idx, BI['hand' + s]] += 1e-6
    fa = smoothstep(0.0, 0.03, along[idx])
    W[idx, BI['forearm' + s]] *= (1 - fa)
    DIGLAB[s] = digit
    np.save(os.path.join(TMP, f'digit_lab{s}.npy'), np.where(digit, lab, -1))
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 2e) tênis: parte baixa rígida no pé/ponta
for s, sg in (('_l', 1), ('_r', -1)):
    side = x * sg > 0
    low = side & (z < 0.085)
    fd = T['foot' + s] - H['foot' + s]; fd[2] = 0; fd /= np.linalg.norm(fd)
    uu = (co - T['foot' + s]) @ fd
    tw = smoothstep(-0.018, 0.022, uu)
    blend = smoothstep(0.085, 0.05, z)
    idx = np.nonzero(low)[0]
    rigid = np.zeros((len(idx), len(ORDER)))
    rigid[:, BI['toe' + s]] = tw[idx]; rigid[:, BI['foot' + s]] = 1 - tw[idx]
    W[idx] = W[idx] * (1 - blend[idx, None]) + rigid * blend[idx, None]
    W[side & (z < 0.15), BI['thigh' + s]] = 0
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- 3) suavização geral (corpo), preservando máscaras rígidas
lock = np.zeros(nv, bool)
lock |= core
for s in ('_l', '_r'):
    lock |= np.load(os.path.join(TMP, f'digit_lab{s}.npy')) >= 0
lock |= (z < 0.045)
W = laplacian_smooth(W, E, iters=3, lam=0.5, lock=lock)
# cabelo solto: suaviza as transições cabeça->cabelo e entre os ossos da cadeia
Ws = laplacian_smooth(W, E, iters=5, lam=0.5)
W[hair_free] = Ws[hair_free]
# dedos: suaviza só dentro do próprio dedo
for s in ('_l', '_r'):
    lab = np.load(os.path.join(TMP, f'digit_lab{s}.npy'))
    em = (lab[E[:, 0]] >= 0) & (lab[E[:, 0]] == lab[E[:, 1]])
    if em.any():
        sel = lab >= 0
        Ws = laplacian_smooth(W, E[em], iters=2, lam=0.5)
        W[sel] = Ws[sel]
for s, sg in (('_l', 1), ('_r', -1)):
    d_sh = np.linalg.norm(co - H['upperarm' + s], axis=1)
    W = implicit_smooth(W, E, SH_LAM, (d_sh < SH_RAD) & ~core)
    d_hp = np.linalg.norm(co - H['thigh' + s], axis=1)
    W = implicit_smooth(W, E, 25.0, (d_hp < 0.07))
W[:, BI['root']] = 0; W[:, BI['grip_l']] = 0; W[:, BI['grip_r']] = 0
W = limit_normalize(W.astype(np.float32), 4)
np.save(os.path.join(TMP, 'W_lod0.npy'), W)

# ---------- 4) aplica e transfere
t0 = time.time()
rep = {}
for name in ['coco_LOD0', 'coco_LOD1', 'coco_LOD2', 'coco_LOD3', 'coco_MASTER']:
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
save_blend(os.path.join(BLEND_DIR, 'coco_skinned.blend'))
