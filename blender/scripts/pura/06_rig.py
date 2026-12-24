"""Parte 4a — armadura de deformação ajustada às proporções do modelo (unidades nativas, antes da escala do kart).
Entrada: blender/pura_lods.blend  Saída: blender/pura_rig.blend (malhas + armadura, sem pesos) + evidência do esqueleto."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from puralib import *

open_blend(os.path.join(BLEND_DIR, 'pura_lods.blend'))
lod0 = bpy.data.objects['pura_LOD0']
co, tv, tl, uv = tri_arrays(lod0.data)

co = co.astype(np.float64)
MEAS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pura_measures.json')))
SH, EL, WR = Vector((0.150, 0.070, 0.585)), Vector((0.225, 0.092, 0.497)), Vector((0.305, 0.058, 0.415))
FINGERS = ('index', 'middle', 'ring')          # pata: 3 dedos + polegar
NTAIL = 6
FL = 0.060                                     # comprimento do dedo (nó -> ponta, sem a garra)


def hand_measure(sg):
    """Mede os 3 dedos e o polegar da pata na geometria. Devolve tudo no lado sg."""
    c = co.copy(); c[:, 0] *= sg
    hz = (c[:, 0] > 0.262) & (c[:, 2] < 0.435) & (c[:, 2] > 0.21) & (c[:, 1] < 0.13)
    f = c[hz & (c[:, 0] > 0.325) & (c[:, 2] < 0.300)]            # dedos (sem polegar)
    tips = f[f[:, 2] < 0.262]
    kn = c[hz & (c[:, 0] > 0.325) & (c[:, 2] > 0.300) & (c[:, 2] < 0.318)]
    l = tips.mean(0) - kn.mean(0); l /= np.linalg.norm(l)        # +l = pontas dos dedos
    q = f - f.mean(0); q = q - np.outer(q @ l, l)
    _, _, vt = np.linalg.svd(q, full_matrices=False)
    w = vt[0]
    if w[1] > 0: w = -w                                          # +w = lado do indicador (frente, perto do polegar)
    n = np.cross(w, l); n /= np.linalg.norm(n)
    if n[0] > 0: n = -n                                          # normal da palma: aponta para o corpo
    cen = f.mean(0)
    hand = c[hz & (c[:, 2] < 0.34)]
    pw = (hand - cen) @ w; pl = (hand - cen) @ l; pn = (hand - cen) @ n
    fw = (f - cen) @ w
    w0, w1 = np.percentile(fw, 1), np.percentile(fw, 99)
    out = {'w': w, 'l': l, 'n': n, 'cen': cen, 'w0': w0, 'w1': w1}
    M = lambda v: Vector((v[0] * sg, v[1], v[2]))
    nf = len(FINGERS)
    for i, name in enumerate(FINGERS):
        wa = w1 - (w1 - w0) * i / nf; wb = w1 - (w1 - w0) * (i + 1) / nf
        m = (pw <= wa) & (pw >= wb) & (hand[:, 0] > 0.325)
        tip_t = np.percentile(pl[m], 97.0)                       # 97%: ignora a garra
        mid_n = np.median(pn[m & (pl > tip_t - 0.045)])
        wc = (wa + wb) / 2
        tip = cen + w * wc + l * (tip_t - 0.006) + n * mid_n
        kn_ = tip - l * FL
        out[name] = {'kn': M(kn_), 'mid': M(kn_ + l * FL * 0.5), 'tip': M(tip), 'rad': abs(wa - wb) / 2}
    th = c[hz & (c[:, 0] < 0.312) & (c[:, 2] < 0.312) & (c[:, 1] < 0.03)]
    tip = th[th[:, 2].argmin()]; tc = th[th[:, 2] < 0.300].mean(0)
    base = np.array([0.302, 0.002, 0.330])
    tip = np.array([tc[0], tc[1], tip[2] + 0.004])
    out['thumb'] = {'kn': M(base), 'mid': M(base + (tip - base) * 0.5), 'tip': M(tip), 'rad': 0.02}
    out['wM'] = M(w); out['lM'] = M(l); out['nM'] = M(n)
    return out


J = {}       # nome -> (head, tail)
def B(name, head, tail, parent=None, connect=False):
    J[name] = {'head': Vector(head), 'tail': Vector(tail), 'parent': parent}

# ------------------------------------------------------------------ tabela de articulações (lado esquerdo = +X), medidas dos cortes da malha
B('root', (0, 0, 0), (0, 0, 0.10))
B('pelvis', (0, 0.040, 0.315), (0, 0.040, 0.375), 'root')
B('spine', (0, 0.040, 0.375), (0, 0.036, 0.440), 'pelvis')           # coluna em 3 ossos (flexibilidade felina): spine, spine2, chest
B('spine2', (0, 0.036, 0.440), (0, 0.036, 0.500), 'spine')
B('chest', (0, 0.036, 0.500), (0, 0.040, 0.575), 'spine2')
B('neck', (0, 0.040, 0.575), (0, 0.030, 0.625), 'chest')
B('head', (0, 0.030, 0.625), (0, 0.010, 0.800), 'neck')
B('hair', (0.0, -0.040, 0.898), (-0.005, -0.045, 0.930), 'head')          # tufo no topo da cabeça
# cauda: NTAIL ossos de comprimento igual ao longo do eixo medido
tc = np.array(MEAS['tail_centerline'])
seg = np.linalg.norm(np.diff(tc, axis=0), axis=1); cum = np.r_[0, np.cumsum(seg)]
tpts = [Vector([float(np.interp(t, cum, tc[:, k])) for k in range(3)]) for t in np.linspace(0, cum[-1], NTAIL + 1)]
for i in range(NTAIL):
    B(f'tail_{i + 1}', tpts[i], tpts[i + 1], 'pelvis' if i == 0 else f'tail_{i}')
print('TAIL length', cum[-1], [tuple(round(x, 3) for x in p) for p in tpts])
SIDE = {}
def S(name, head, tail, parent):
    SIDE[name] = (head, tail, parent)
S('ear', (0.100, -0.015, 0.835), (0.150, -0.020, 0.915), 'head')
S('brow', (0.055, -0.150, 0.805), (0.055, -0.185, 0.805), 'head')
S('clavicle', (0.035, 0.050, 0.555), (0.135, 0.065, 0.580), 'chest')
S('upperarm', SH, EL, 'clavicle')
S('forearm', EL, WR, 'upperarm')
S('thigh', (0.078, 0.035, 0.305), (0.090, 0.022, 0.205), 'pelvis')
S('shin', (0.090, 0.022, 0.205), (0.098, 0.045, 0.080), 'thigh')
S('foot', (0.098, 0.045, 0.080), (0.118, -0.060, 0.030), 'shin')
S('toe', (0.118, -0.060, 0.030), (0.126, -0.125, 0.030), 'foot')
PALM_N = {}
for sg, sfx in ((1, '_l'), (-1, '_r')):
    mir = lambda v: Vector((v[0] * sg, v[1], v[2]))
    for n, (h, t, p) in SIDE.items():
        par = p if (p in J and p not in SIDE) else p + sfx
        B(n + sfx, mir(h), mir(t), par)
    d = hand_measure(sg)
    wr = mir(WR)
    knuck = sum((d[k]['kn'] for k in FINGERS), Vector()) / len(FINGERS)
    B('hand' + sfx, wr, wr + (knuck - wr) * 0.85, 'forearm' + sfx)
    for k in FINGERS + ('thumb',):
        B(f'{k}1{sfx}', d[k]['kn'], d[k]['mid'], 'hand' + sfx)
        B(f'{k}2{sfx}', d[k]['mid'], d[k]['tip'], f'{k}1{sfx}')
    nrm = d['nM'].normalized(); PALM_N[sfx] = nrm
    pc = wr.lerp(knuck, 0.66) + nrm * 0.024          # centro da palma, na superfície
    B('grip' + sfx, pc, pc + nrm * 0.04, 'hand' + sfx)
    print('HAND', sfx, 'w', [round(x, 2) for x in d['wM']], 'l', [round(x, 2) for x in d['lM']], 'n', [round(x, 2) for x in nrm], 'knuck', [round(x, 3) for x in knuck],
          {k: [tuple(round(x, 3) for x in d[k][q]) for q in ('kn', 'tip')] for k in FINGERS + ('thumb',)})
    json.dump({k: [list(d[k]['kn']), list(d[k]['mid']), list(d[k]['tip']), float(d[k]['rad'])] for k in FINGERS + ('thumb',)} | {'w': list(d['wM']), 'l': list(d['lM']), 'n': list(nrm), 'cen': [float(d['cen'][0] * sg), float(d['cen'][1]), float(d['cen'][2])], 'w0': float(d['w0']), 'w1': float(d['w1'])},
              open(os.path.join(WORK, f'hand_measure{sfx}.json'), 'w'), indent=1)

ORDER = ['root', 'pelvis', 'spine', 'spine2', 'chest', 'neck', 'head', 'hair', 'ear_l', 'ear_r', 'brow_l', 'brow_r']
for sfx in ('_l', '_r'):
    ORDER += [n + sfx for n in ('clavicle', 'upperarm', 'forearm', 'hand', 'thumb1', 'thumb2', 'index1', 'index2', 'middle1', 'middle2', 'ring1', 'ring2', 'grip')]
for sfx in ('_l', '_r'):
    ORDER += [n + sfx for n in ('thigh', 'shin', 'foot', 'toe')]
ORDER += [f'tail_{i + 1}' for i in range(NTAIL)]
assert set(ORDER) == set(J), set(J) ^ set(ORDER)

arm = bpy.data.armatures.new('pura_rig')
rig = bpy.data.objects.new('pura_rig', arm)
col = bpy.data.collections.new('RIG'); bpy.context.scene.collection.children.link(col); col.objects.link(rig)
activate(rig)
bpy.ops.object.mode_set(mode='EDIT')
for n in ORDER:
    b = arm.edit_bones.new(n)
    b.head = J[n]['head']; b.tail = J[n]['tail']
    b.use_deform = True
for n in ORDER:
    if J[n]['parent']:
        arm.edit_bones[n].parent = arm.edit_bones[J[n]['parent']]
        arm.edit_bones[n].use_connect = False
# rolls: eixo Z do osso alinhado de forma previsível
for n in ORDER:
    b = arm.edit_bones[n]
    base = n.rsplit('_', 1)[0]
    if base in ('thigh', 'shin', 'foot', 'toe', 'ear') or n in ('pelvis', 'spine', 'spine2', 'chest', 'neck', 'head', 'root', 'hair') or n.startswith('tail_'):
        b.align_roll(Vector((0, -1, 0)))          # Z do osso para a frente
    elif base == 'brow':
        b.align_roll(Vector((0, 0, 1)))
    elif base in ('clavicle', 'upperarm', 'forearm'):
        b.align_roll(Vector((0, -1, 0)))          # Z para a frente; cotovelo dobra em torno de X local
    else:
        b.align_roll(PALM_N['_l' if n.endswith('_l') else '_r'])          # mão/dedos: Z = normal da palma
bpy.ops.object.mode_set(mode='OBJECT')
for pb in rig.pose.bones:
    pb.rotation_mode = 'QUATERNION'
arm.display_type = 'STICK'; rig.show_in_front = True
rig['joint_order'] = ORDER
json.dump({n: {'head': list(J[n]['head']), 'tail': list(J[n]['tail']), 'parent': J[n]['parent']} for n in ORDER},
          open(os.path.join(WORK, 'rig_joints_native.json'), 'w'), indent=1)
for n in ORDER:
    print(f"{n:12s} head {tuple(round(x, 3) for x in J[n]['head'])} tail {tuple(round(x, 3) for x in J[n]['tail'])} parent {J[n]['parent']}")

# materiais finais nas malhas
bc = bpy.data.images.load(os.path.join(TEX, 'pura_basecolor.jpg')); bc.name = 'pura_basecolor'
nm = bpy.data.images.load(os.path.join(TEX, 'pura_normal.png')); orm = bpy.data.images.load(os.path.join(TEX, 'pura_orm.jpg')); fx = bpy.data.images.load(os.path.join(TEX, 'pura_fx.jpg'))
for im in (bc, nm, orm, fx):
    im.filepath = bpy.path.relpath(im.filepath, start=BLEND_DIR)
old = bpy.data.materials.get('pura')
if old:
    old.name = 'pura_old'
mat = textured_material('pura', bc, nm, orm, fx)
for o in bpy.data.objects:
    if o.type == 'MESH':
        o.data.materials.clear(); o.data.materials.append(mat)
for m in list(bpy.data.materials):
    if m.users == 0:
        bpy.data.materials.remove(m)
save_blend(os.path.join(BLEND_DIR, 'pura_rig.blend'))
