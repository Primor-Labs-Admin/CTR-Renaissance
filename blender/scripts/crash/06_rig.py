"""Parte 4a — armadura de deformação ajustada às proporções do modelo (unidades nativas, antes da escala do kart).
Entrada: blender/crash_lods.blend  Saída: blender/crash_rig.blend (malhas + armadura, sem pesos) + evidência do esqueleto."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from crashlib import *

open_blend(os.path.join(BLEND_DIR, 'crash_lods.blend'))
lod0 = bpy.data.objects['crash_LOD0']
co, tv, tl, uv = tri_arrays(lod0.data)

# ------------------------------------------------------------------ dedos: medidos da geometria (pele além da luva)
from PIL import Image
cls = np.asarray(Image.open(os.path.join(WORK, 'material_classes_2k.png')).convert('RGB')).astype(int)
lv = mesh_arrays(lod0.data)[1]
vuv = np.zeros((len(co), 2)); vuv[lv] = uv
px = np.clip((vuv[:, 0] * 2048).astype(int), 0, 2047); py = np.clip(((1 - vuv[:, 1]) * 2048).astype(int), 0, 2047)
skin = np.abs(cls[py, px] - np.array([255, 170, 170])).sum(1) < 30
E = mesh_edges(lod0.data)


def digits(sg):
    m = skin & (co[:, 0] * sg > 0.34) & (co[:, 2] < 0.47)
    idx = np.nonzero(m)[0]; remap = -np.ones(len(co), int); remap[idx] = np.arange(len(idx))
    e = E[m[E[:, 0]] & m[E[:, 1]]]
    n, lab = vert_components(len(idx), remap[e])
    wrist = np.array([0.32 * sg, 0.14, 0.34])
    out = []
    for k in range(n):
        p = co[idx[lab == k]].astype(np.float64)
        if len(p) < 40:
            continue
        cen = p.mean(0); _, _, vt = np.linalg.svd(p - cen, full_matrices=False); ax = vt[0]
        if np.dot(ax, cen - wrist) < 0:
            ax = -ax
        t = (p - cen) @ ax
        rad = np.linalg.norm((p - cen) - np.outer(t, ax), axis=1).mean()
        out.append({'base': cen + ax * t.min(), 'tip': cen + ax * t.max(), 'axis': ax, 'rad': rad})
    # polegar = o mais alto; os outros ordenados de cima (indicador) para baixo (anelar/mínimo)
    out.sort(key=lambda d: -d['base'][2])
    names = ['thumb', 'index', 'middle', 'ring']
    return dict(zip(names, out))


J = {}       # nome -> (head, tail)
def B(name, head, tail, parent=None, connect=False):
    J[name] = {'head': Vector(head), 'tail': Vector(tail), 'parent': parent}

# ------------------------------------------------------------------ tabela de articulações (lado esquerdo = +X), medidas dos cortes da malha
B('root', (0, 0, 0), (0, 0, 0.10))
B('pelvis', (0, 0.122, 0.335), (0, 0.122, 0.405), 'root')
B('spine', (0, 0.122, 0.405), (0, 0.124, 0.49), 'pelvis')
B('chest', (0, 0.124, 0.49), (0, 0.128, 0.60), 'spine')
B('neck', (0, 0.128, 0.60), (0, 0.105, 0.665), 'chest')
B('head', (0, 0.105, 0.665), (0, 0.105, 0.80), 'neck')
B('hair', (0, 0.07, 0.845), (0.012, 0.085, 0.912), 'head')
SIDE = {}
def S(name, head, tail, parent):
    SIDE[name] = (head, tail, parent)
S('ear', (0.118, 0.085, 0.765), (0.177, 0.116, 0.855), 'head')
S('brow', (0.042, -0.022, 0.762), (0.042, -0.052, 0.762), 'head')
S('clavicle', (0.035, 0.135, 0.585), (0.150, 0.155, 0.600), 'chest')
SH, EL, WR = Vector((0.165, 0.157, 0.598)), Vector((0.240, 0.168, 0.468)), Vector((0.314, 0.146, 0.342))
S('upperarm', SH, EL, 'clavicle')
S('forearm', EL, WR, 'upperarm')
S('thigh', (0.055, 0.122, 0.325), (0.076, 0.118, 0.205), 'pelvis')
S('shin', (0.076, 0.118, 0.205), (0.092, 0.136, 0.085), 'thigh')
S('foot', (0.092, 0.136, 0.085), (0.118, 0.040, 0.028), 'shin')
S('toe', (0.118, 0.040, 0.028), (0.123, -0.028, 0.028), 'foot')
for sg, sfx in ((1, '_l'), (-1, '_r')):
    mir = lambda v: Vector((v[0] * sg, v[1], v[2]))
    for n, (h, t, p) in SIDE.items():
        par = p if p in J else p + sfx
        B(n + sfx, mir(h), mir(t), par)
    d = digits(sg)
    assert len(d) == 4, d
    wr = mir(WR)
    # mão: do punho até a base média dos dedos (indicador/médio)
    knuck = sum((Vector(d[k]['base']) for k in ('index', 'middle', 'ring')), Vector()) / 3
    B('hand' + sfx, wr, wr + (knuck - wr) * 0.85, 'forearm' + sfx)
    for k, f in d.items():
        ax = Vector(f['axis']); base = Vector(f['base']); tip = Vector(f['tip'])
        kn = base - ax * (0.016 if k != 'thumb' else 0.022)       # articulação da base fica dentro da luva
        L = (tip - kn).length
        mid = kn + ax * L * 0.52
        B(f'{k}1{sfx}', kn, mid, 'hand' + sfx)
        B(f'{k}2{sfx}', mid, tip, f'{k}1{sfx}')
    # grip: centro da palma, eixo Y do osso saindo da palma
    pc = (wr + Vector(d['index']['base']) + Vector(d['ring']['base']) + Vector(d['middle']['base'])) / 4
    v1 = Vector(d['middle']['base']) - wr; v2 = Vector(d['thumb']['base']) - Vector(d['ring']['base'])
    nrm = v1.cross(v2).normalized()
    if nrm.y > 0:
        nrm = -nrm                       # palma voltada para a frente (-Y) na pose de repouso
    pc = pc + nrm * 0.018                # sobe do eixo da mão até a superfície da palma
    B('grip' + sfx, pc, pc + nrm * 0.04, 'hand' + sfx)

ORDER = ['root', 'pelvis', 'spine', 'chest', 'neck', 'head', 'hair', 'ear_l', 'ear_r', 'brow_l', 'brow_r']
for sfx in ('_l', '_r'):
    ORDER += [n + sfx for n in ('clavicle', 'upperarm', 'forearm', 'hand', 'thumb1', 'thumb2', 'index1', 'index2', 'middle1', 'middle2', 'ring1', 'ring2', 'grip')]
for sfx in ('_l', '_r'):
    ORDER += [n + sfx for n in ('thigh', 'shin', 'foot', 'toe')]
assert set(ORDER) == set(J), set(J) ^ set(ORDER)

arm = bpy.data.armatures.new('crash_rig')
rig = bpy.data.objects.new('crash_rig', arm)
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
    if base in ('thigh', 'shin', 'foot', 'toe', 'pelvis', 'spine', 'chest', 'neck', 'head', 'root', 'hair', 'ear'):
        b.align_roll(Vector((0, -1, 0)))          # Z do osso para a frente
    elif base == 'brow':
        b.align_roll(Vector((0, 0, 1)))
    elif base in ('clavicle', 'upperarm', 'forearm'):
        b.align_roll(Vector((0, -1, 0)))          # Z para a frente; cotovelo dobra em torno de X local
    else:
        b.align_roll(Vector((0, -1, 0)))          # mão/dedos: Z = normal da palma (aprox.)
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
bc = bpy.data.images.load(os.path.join(TEX, 'crash_basecolor.jpg')); bc.name = 'crash_basecolor'
nm = bpy.data.images.load(os.path.join(TEX, 'crash_normal.png')); orm = bpy.data.images.load(os.path.join(TEX, 'crash_orm.jpg')); fx = bpy.data.images.load(os.path.join(TEX, 'crash_fx.jpg'))
for im in (bc, nm, orm, fx):
    im.filepath = bpy.path.relpath(im.filepath, start=BLEND_DIR)
old = bpy.data.materials.get('crash')
if old:
    old.name = 'crash_old'
mat = textured_material('crash', bc, nm, orm, fx)
for o in bpy.data.objects:
    if o.type == 'MESH':
        o.data.materials.clear(); o.data.materials.append(mat)
for m in list(bpy.data.materials):
    if m.users == 0:
        bpy.data.materials.remove(m)
save_blend(os.path.join(BLEND_DIR, 'crash_rig.blend'))
