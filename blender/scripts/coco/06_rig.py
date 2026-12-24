"""Parte 4a — armadura de deformação ajustada às proporções do modelo (unidades nativas, antes da escala do kart).
Entrada: blender/coco_lods.blend  Saída: blender/coco_rig.blend (malhas + armadura, sem pesos) + evidência do esqueleto."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from cocolib import *

open_blend(os.path.join(BLEND_DIR, 'coco_lods.blend'))
lod0 = bpy.data.objects['coco_LOD0']
co, tv, tl, uv = tri_arrays(lod0.data)

co = co.astype(np.float64)
E = mesh_edges(lod0.data)
SH, EL, WR = Vector((0.125, 0.045, 0.535)), Vector((0.190, 0.060, 0.450)), Vector((0.243, 0.038, 0.405))
FINGERS = ('index', 'middle', 'ring')          # polegar + 3 dedos separados (luva sem dedos)


def hand_measure(sg):
    """Dedos medidos na geometria: componentes conexos da mão abaixo de z=0.285 (pontas dos 3 dedos + polegar)."""
    c = co.copy(); c[:, 0] *= sg
    hm = ((c[:, 0] - 0.245) * 0.68 + (0.405 - c[:, 2]) * 0.73 > -0.012) & (c[:, 0] > 0.19)
    m = hm & (c[:, 2] < 0.285)
    idx = np.nonzero(m)[0]; remap = -np.ones(len(c), int); remap[idx] = np.arange(len(idx))
    e = E[m[E[:, 0]] & m[E[:, 1]]]
    n, lab = vert_components(len(idx), remap[e])
    comps = []
    for k in range(n):
        p = c[idx[lab == k]]
        if len(p) < 40:
            continue
        cen = p.mean(0); _, _, vt = np.linalg.svd(p - cen, full_matrices=False); a = vt[0]
        if a[2] > 0: a = -a
        t = (p - cen) @ a
        comps.append({'cen': cen, 'axis': a, 'tip': cen + a * t.max(), 'low': p[p[:, 2].argmin()], 'rad': float(np.linalg.norm((p - cen) - np.outer(t, a), axis=1).mean())})
    assert len(comps) == 4, len(comps)
    comps.sort(key=lambda d: d['cen'][0])
    th = comps[0]; fs = sorted(comps[1:], key=lambda d: d['cen'][1])          # indicador = o da frente (junto ao polegar)
    M = lambda v: Vector((v[0] * sg, v[1], v[2]))
    out = {}
    for name, f in zip(FINGERS, fs):
        a = f['axis']; tip = f['tip'] - a * 0.003; L = 0.078
        kn = tip - a * L
        out[name] = {'kn': M(kn), 'mid': M(kn + a * L * 0.52), 'tip': M(tip), 'rad': f['rad']}
    base = np.array([0.262, -0.012, 0.335]); tip = th['low']
    d = (tip - base) / np.linalg.norm(tip - base); tip = tip - d * 0.004
    out['thumb'] = {'kn': M(base), 'mid': M(base + (tip - base) * 0.52), 'tip': M(tip), 'rad': th['rad']}
    return out


J = {}       # nome -> (head, tail)
def B(name, head, tail, parent=None, connect=False):
    J[name] = {'head': Vector(head), 'tail': Vector(tail), 'parent': parent}

# ------------------------------------------------------------------ tabela de articulações (lado esquerdo = +X), medidas dos cortes da malha
B('root', (0, 0, 0), (0, 0, 0.10))
B('pelvis', (0, 0.028, 0.345), (0, 0.028, 0.410), 'root')
B('spine', (0, 0.028, 0.410), (0, 0.032, 0.475), 'pelvis')
B('chest', (0, 0.032, 0.475), (0, 0.040, 0.548), 'spine')
B('neck', (0, 0.040, 0.548), (0, 0.035, 0.598), 'chest')
B('head', (0, 0.035, 0.598), (0, 0.020, 0.750), 'neck')
# rabo de cavalo: nasce no alto da cabeça (lado esquerdo), sobe e cai por trás até a altura dos ombros
B('hair', (0.070, 0.085, 0.825), (0.078, 0.145, 0.875), 'head')
B('hair_2', (0.078, 0.145, 0.875), (0.085, 0.160, 0.775), 'hair')
B('hair_3', (0.085, 0.160, 0.775), (0.087, 0.158, 0.675), 'hair_2')
B('hair_4', (0.087, 0.158, 0.675), (0.090, 0.160, 0.570), 'hair_3')
B('bang', (-0.040, -0.100, 0.820), (-0.120, -0.100, 0.700), 'head')        # franja (cai sobre o lado direito do rosto)
SIDE = {}
def S(name, head, tail, parent):
    SIDE[name] = (head, tail, parent)
S('hair', (0.125, 0.010, 0.690), (0.135, 0.000, 0.610), 'head')            # mechas laterais com cacho (hair_l / hair_r)
S('ear', (0.115, 0.035, 0.765), (0.160, 0.040, 0.860), 'head')
S('brow', (0.055, -0.098, 0.745), (0.055, -0.128, 0.745), 'head')
S('clavicle', (0.030, 0.045, 0.535), (0.115, 0.045, 0.540), 'chest')
S('upperarm', SH, EL, 'clavicle')
S('forearm', EL, WR, 'upperarm')
S('thigh', (0.055, 0.030, 0.335), (0.075, 0.014, 0.210), 'pelvis')
S('shin', (0.075, 0.014, 0.210), (0.085, 0.040, 0.092), 'thigh')
S('foot', (0.085, 0.040, 0.092), (0.112, -0.060, 0.030), 'shin')
S('toe', (0.112, -0.060, 0.030), (0.132, -0.125, 0.030), 'foot')
PALM_N = {}
for sg, sfx in ((1, '_l'), (-1, '_r')):
    mir = lambda v: Vector((v[0] * sg, v[1], v[2]))
    for n, (h, t, p) in SIDE.items():
        par = p if (p in J and p not in SIDE) else p + sfx
        B(n + sfx, mir(h), mir(t), par)
    d = hand_measure(sg)
    wr = mir(WR)
    knuck = sum((d[k]['kn'] for k in FINGERS), Vector()) / 3
    B('hand' + sfx, wr, wr + (knuck - wr) * 0.85, 'forearm' + sfx)
    for k in FINGERS + ('thumb',):
        B(f'{k}1{sfx}', d[k]['kn'], d[k]['mid'], 'hand' + sfx)
        B(f'{k}2{sfx}', d[k]['mid'], d[k]['tip'], f'{k}1{sfx}')
    v1 = d['middle']['kn'] - wr; v2 = d['index']['kn'] - d['ring']['kn']
    nrm = v1.cross(v2).normalized()
    if nrm.x * sg > 0:
        nrm = -nrm                       # palma voltada para o corpo na pose em A
    PALM_N[sfx] = nrm
    pc = wr.lerp(knuck, 0.62) + nrm * 0.016          # centro da palma, na superfície
    B('grip' + sfx, pc, pc + nrm * 0.04, 'hand' + sfx)
    print('HAND', sfx, 'n', [round(x, 2) for x in nrm], 'knuck', [round(x, 3) for x in knuck], {k: [round(x, 3) for x in d[k]['tip']] for k in d})
    json.dump({k: [list(d[k]['kn']), list(d[k]['mid']), list(d[k]['tip']), float(d[k]['rad'])] for k in FINGERS + ('thumb',)} | {'n': list(nrm)},
              open(os.path.join(WORK, f'hand_measure{sfx}.json'), 'w'), indent=1)

ORDER = ['root', 'pelvis', 'spine', 'chest', 'neck', 'head', 'hair', 'hair_2', 'hair_3', 'hair_4', 'bang', 'hair_l', 'hair_r', 'ear_l', 'ear_r', 'brow_l', 'brow_r']
for sfx in ('_l', '_r'):
    ORDER += [n + sfx for n in ('clavicle', 'upperarm', 'forearm', 'hand', 'thumb1', 'thumb2', 'index1', 'index2', 'middle1', 'middle2', 'ring1', 'ring2', 'grip')]
for sfx in ('_l', '_r'):
    ORDER += [n + sfx for n in ('thigh', 'shin', 'foot', 'toe')]
assert set(ORDER) == set(J), set(J) ^ set(ORDER)

arm = bpy.data.armatures.new('coco_rig')
rig = bpy.data.objects.new('coco_rig', arm)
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
    if base in ('thigh', 'shin', 'foot', 'toe', 'pelvis', 'spine', 'chest', 'neck', 'head', 'root', 'hair', 'ear') or n.startswith('hair') or n == 'bang':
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
bc = bpy.data.images.load(os.path.join(TEX, 'coco_basecolor.jpg')); bc.name = 'coco_basecolor'
nm = bpy.data.images.load(os.path.join(TEX, 'coco_normal.png')); orm = bpy.data.images.load(os.path.join(TEX, 'coco_orm.jpg')); fx = bpy.data.images.load(os.path.join(TEX, 'coco_fx.jpg'))
for im in (bc, nm, orm, fx):
    im.filepath = bpy.path.relpath(im.filepath, start=BLEND_DIR)
old = bpy.data.materials.get('coco')
if old:
    old.name = 'coco_old'
mat = textured_material('coco', bc, nm, orm, fx)
for o in bpy.data.objects:
    if o.type == 'MESH':
        o.data.materials.clear(); o.data.materials.append(mat)
for m in list(bpy.data.materials):
    if m.users == 0:
        bpy.data.materials.remove(m)
save_blend(os.path.join(BLEND_DIR, 'coco_rig.blend'))
