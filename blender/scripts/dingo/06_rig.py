"""Parte 4a — armadura de deformação ajustada às proporções do modelo (unidades nativas, antes da escala do kart).
Entrada: blender/dingo_lods.blend  Saída: blender/dingo_rig.blend (malhas + armadura, sem pesos) + evidência do esqueleto."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from dingolib import *

open_blend(os.path.join(BLEND_DIR, 'dingo_lods.blend'))
lod0 = bpy.data.objects['dingo_LOD0']
co, tv, tl, uv = tri_arrays(lod0.data)

co = co.astype(np.float64)
SH, EL, WR = Vector((0.190, 0.065, 0.622)), Vector((0.275, 0.078, 0.495)), Vector((0.325, 0.045, 0.405))
FINGERS = ('index', 'middle', 'pinky')          # o modelo tem polegar + 3 dedos
# linha central da cauda medida em cortes da malha (curva para a esquerda do personagem e encosta no chão)
TAIL = [(0.0, 0.110, 0.310), (0.012, 0.175, 0.245), (0.050, 0.245, 0.160), (0.120, 0.285, 0.108), (0.210, 0.320, 0.088), (0.300, 0.343, 0.076), (0.385, 0.360, 0.062)]


def hand_measure(sg):
    """Mede os 3 dedos e o polegar na geometria. Devolve tudo no lado sg."""
    c = co.copy(); c[:, 0] *= sg
    c = c[c[:, 1] < 0.12]                                        # fora a ponta da cauda
    f = c[(c[:, 0] > 0.325) & (c[:, 2] < 0.30)]                  # dedos (sem polegar)
    cen = f.mean(0); _, sv, vt = np.linalg.svd(f - cen, full_matrices=False)
    li = int(np.argmax(np.abs(vt[:, 2])))                        # eixo mais vertical = comprimento dos dedos
    rest = [i for i in range(3) if i != li]
    w, l, n = vt[rest[0]], vt[li], vt[rest[1]]                   # maior variância restante = largura da mão
    if w[1] > 0: w = -w                                          # +w = lado do indicador (frente, perto do polegar)
    if l[2] > 0: l = -l                                          # +l = pontas dos dedos (para baixo/fora)
    if n[0] > 0: n = -n                                          # normal da palma: aponta para o corpo
    hand = c[(c[:, 0] > 0.30) & (c[:, 2] < 0.36)]
    pw = (hand - cen) @ w; pl = (hand - cen) @ l; pn = (hand - cen) @ n
    fw = (f - cen) @ w
    w0, w1 = np.percentile(fw, 1), np.percentile(fw, 99)
    out = {'w': w, 'l': l, 'n': n, 'cen': cen, 'w0': w0, 'w1': w1}
    M = lambda v: Vector((v[0] * sg, v[1], v[2]))
    nf = len(FINGERS)
    for i, name in enumerate(FINGERS):
        wa = w1 - (w1 - w0) * i / nf; wb = w1 - (w1 - w0) * (i + 1) / nf
        m = (pw <= wa) & (pw >= wb) & (pl > -0.03)
        tip_t = np.percentile(pl[m], 99.5); mid_n = np.median(pn[m & (pl > tip_t - 0.05)])
        wc = (wa + wb) / 2
        L = 0.084 if name != 'pinky' else 0.078
        tip = cen + w * wc + l * (tip_t - 0.004) + n * mid_n
        kn = tip - l * L
        out[name] = {'kn': M(kn), 'mid': M(kn + l * L * 0.5), 'tip': M(tip), 'rad': abs(wa - wb) / 2}
    th = c[(c[:, 0] < 0.312) & (c[:, 0] > 0.25) & (c[:, 2] < 0.335) & (c[:, 1] < 0.03)]
    tip = th[th[:, 2].argmin()]; base = np.array([0.312, 0.000, 0.352])
    tipc = th[th[:, 2] < tip[2] + 0.012].mean(0)
    out['thumb'] = {'kn': M(base), 'mid': M(base + (tipc - base) * 0.5), 'tip': M(tipc + (tipc - base) / np.linalg.norm(tipc - base) * 0.004), 'rad': 0.017}
    out['wM'] = M(w); out['lM'] = M(l); out['nM'] = M(n)
    return out


J = {}       # nome -> (head, tail)
def B(name, head, tail, parent=None, connect=False):
    J[name] = {'head': Vector(head), 'tail': Vector(tail), 'parent': parent}

# ------------------------------------------------------------------ tabela de articulações (lado esquerdo = +X), medidas dos cortes da malha
B('root', (0, 0, 0), (0, 0, 0.10))
B('pelvis', (0, 0.030, 0.330), (0, 0.030, 0.400), 'root')
B('spine', (0, 0.030, 0.400), (0, 0.030, 0.490), 'pelvis')
B('chest', (0, 0.030, 0.490), (0, 0.035, 0.610), 'spine')
B('neck', (0, 0.035, 0.610), (0, 0.020, 0.700), 'chest')
B('head', (0, 0.020, 0.700), (0, -0.020, 0.860), 'neck')
B('jaw', (0, -0.035, 0.722), (0, -0.225, 0.645), 'head')                   # mandíbula: pivô atrás do canto da boca
for i in range(6):
    B(f'tail_{i + 1}', TAIL[i], TAIL[i + 1], 'pelvis' if i == 0 else f'tail_{i}')
SIDE = {}
def S(name, head, tail, parent):
    SIDE[name] = (head, tail, parent)
S('ear', (0.060, -0.062, 0.842), (0.081, -0.072, 0.925), 'head')
S('brow', (0.052, -0.150, 0.812), (0.052, -0.185, 0.812), 'head')
S('clavicle', (0.035, 0.050, 0.625), (0.165, 0.062, 0.632), 'chest')
S('upperarm', SH, EL, 'clavicle')
S('forearm', EL, WR, 'upperarm')
S('thigh', (0.085, 0.030, 0.330), (0.100, 0.015, 0.205), 'pelvis')
S('shin', (0.100, 0.015, 0.205), (0.105, 0.030, 0.095), 'thigh')
S('foot', (0.105, 0.030, 0.095), (0.125, -0.065, 0.030), 'shin')
S('toe', (0.125, -0.065, 0.030), (0.135, -0.135, 0.030), 'foot')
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
    pc = wr.lerp(knuck, 0.70) + nrm * 0.020          # centro da palma, na superfície
    B('grip' + sfx, pc, pc + nrm * 0.04, 'hand' + sfx)
    print('HAND', sfx, 'w', [round(x, 2) for x in d['wM']], 'l', [round(x, 2) for x in d['lM']], 'n', [round(x, 2) for x in nrm], 'knuck', [round(x, 3) for x in knuck])
    json.dump({k: [list(d[k]['kn']), list(d[k]['mid']), list(d[k]['tip']), float(d[k]['rad'])] for k in FINGERS + ('thumb',)} | {'w': list(d['wM']), 'l': list(d['lM']), 'n': list(nrm), 'cen': [float(d['cen'][0] * sg), float(d['cen'][1]), float(d['cen'][2])], 'w0': float(d['w0']), 'w1': float(d['w1'])},
              open(os.path.join(WORK, f'hand_measure{sfx}.json'), 'w'), indent=1)

ORDER = ['root', 'pelvis', 'spine', 'chest', 'neck', 'head', 'jaw', 'ear_l', 'ear_r', 'brow_l', 'brow_r']
for sfx in ('_l', '_r'):
    ORDER += [n + sfx for n in ('clavicle', 'upperarm', 'forearm', 'hand', 'thumb1', 'thumb2', 'index1', 'index2', 'middle1', 'middle2', 'pinky1', 'pinky2', 'grip')]
for sfx in ('_l', '_r'):
    ORDER += [n + sfx for n in ('thigh', 'shin', 'foot', 'toe')]
ORDER += [f'tail_{i + 1}' for i in range(6)]
assert set(ORDER) == set(J), set(J) ^ set(ORDER)

arm = bpy.data.armatures.new('dingo_rig')
rig = bpy.data.objects.new('dingo_rig', arm)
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
    if base in ('thigh', 'shin', 'foot', 'toe', 'pelvis', 'spine', 'chest', 'neck', 'head', 'root', 'ear'):
        b.align_roll(Vector((0, -1, 0)))          # Z do osso para a frente
    elif base == 'brow' or n == 'jaw' or n.startswith('tail_'):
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
bc = bpy.data.images.load(os.path.join(TEX, 'dingo_basecolor.jpg')); bc.name = 'dingo_basecolor'
nm = bpy.data.images.load(os.path.join(TEX, 'dingo_normal.png')); orm = bpy.data.images.load(os.path.join(TEX, 'dingo_orm.jpg')); fx = bpy.data.images.load(os.path.join(TEX, 'dingo_fx.jpg'))
for im in (bc, nm, orm, fx):
    im.filepath = bpy.path.relpath(im.filepath, start=BLEND_DIR)
old = bpy.data.materials.get('dingo')
if old:
    old.name = 'dingo_old'
mat = textured_material('dingo', bc, nm, orm, fx)
for o in bpy.data.objects:
    if o.type == 'MESH':
        o.data.materials.clear(); o.data.materials.append(mat)
for m in list(bpy.data.materials):
    if m.users == 0:
        bpy.data.materials.remove(m)
save_blend(os.path.join(BLEND_DIR, 'dingo_rig.blend'))
