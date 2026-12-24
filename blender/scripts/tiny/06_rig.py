"""Parte 4a — armadura de deformação ajustada às proporções do modelo (unidades nativas, antes da escala do kart).
Entrada: blender/tiny_lods.blend  Saída: blender/tiny_rig.blend (malhas + armadura, sem pesos) + evidência do esqueleto."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from tinylib import *

open_blend(os.path.join(BLEND_DIR, 'tiny_lods.blend'))
lod0 = bpy.data.objects['tiny_LOD0']
co, tv, tl, uv = tri_arrays(lod0.data)

from mathutils.bvhtree import BVHTree
bvh = BVHTree.FromObject(lod0, bpy.context.evaluated_depsgraph_get())

J = {}       # nome -> (head, tail)
def B(name, head, tail, parent=None, connect=False):
    J[name] = {'head': Vector(head), 'tail': Vector(tail), 'parent': parent}

# ------------------------------------------------------------------ tabela de articulações (lado esquerdo = +X), medidas dos cortes da malha
# (evidence/tiny/02_medidas_*.jpg). O Tiny é corcunda: a cabeça sai para a frente (-Y) do alto do peito.
B('root', (0, 0, 0), (0, 0, 0.10))
B('pelvis', (0, 0.090, 0.365), (0, 0.090, 0.435), 'root')
B('spine', (0, 0.090, 0.435), (0, 0.098, 0.530), 'pelvis')
B('chest', (0, 0.098, 0.530), (0, 0.112, 0.665), 'spine')
B('neck', (0, 0.095, 0.675), (0, 0.035, 0.745), 'chest')
B('head', (0, 0.035, 0.745), (0, 0.010, 0.880), 'neck')
SIDE = {}
def S(name, head, tail, parent):
    SIDE[name] = (head, tail, parent)
S('ear', (0.070, 0.005, 0.850), (0.113, 0.022, 0.925), 'head')
S('clavicle', (0.040, 0.120, 0.670), (0.185, 0.128, 0.690), 'chest')
SH, EL, WR = Vector((0.200, 0.128, 0.690)), Vector((0.298, 0.156, 0.545)), Vector((0.360, 0.125, 0.398))
S('pauldron', (0.195, 0.125, 0.715), (0.255, 0.125, 0.790), 'clavicle')
S('upperarm', SH, EL, 'clavicle')
S('forearm', EL, WR, 'upperarm')
KN = Vector((0.404, 0.105, 0.318))             # linha dos nós dos dedos (meio)
S('hand', WR, WR + (KN - WR) * 0.85, 'forearm')
S('fingers1', KN, (0.398, 0.105, 0.272), 'hand')
S('fingers2', (0.398, 0.105, 0.272), (0.345, 0.100, 0.245), 'fingers1')
S('thumb1', (0.345, 0.062, 0.357), (0.322, 0.050, 0.318), 'hand')
S('thumb2', (0.322, 0.050, 0.318), (0.302, 0.045, 0.283), 'thumb1')
S('thigh', (0.072, 0.092, 0.355), (0.087, 0.090, 0.236), 'pelvis')
S('shin', (0.087, 0.090, 0.236), (0.100, 0.115, 0.092), 'thigh')
S('foot', (0.100, 0.115, 0.092), (0.125, 0.005, 0.032), 'shin')
S('toe', (0.125, 0.005, 0.032), (0.133, -0.062, 0.032), 'foot')
for sg, sfx in ((1, '_l'), (-1, '_r')):
    mir = lambda v: Vector((v[0] * sg, v[1], v[2]))
    for n, (h, t, p) in SIDE.items():
        par = p if p in J else p + sfx
        B(n + sfx, mir(h), mir(t), par)
    # grip: centro da palma medido por raios lançados do lado de dentro (a palma do Tiny olha para a coxa), eixo Y do osso saindo da palma
    hits = []; nrms = []
    for dy in (-0.012, 0.0, 0.012, 0.024):
        for dz in (-0.012, 0.0, 0.012):
            o = Vector((sg * 0.20, 0.105 + dy, 0.337 + dz))
            loc, nor, idx, dist = bvh.ray_cast(o, Vector((sg, 0, 0)))
            if loc is not None and abs(loc.x) > 0.30:
                hits.append(loc); nrms.append(nor)
    assert len(hits) >= 6, len(hits)
    pc = sum(hits, Vector()) / len(hits); nrm = sum(nrms, Vector()).normalized()
    print('PALM', sfx, tuple(round(v, 4) for v in pc), tuple(round(v, 3) for v in nrm), len(hits))
    B('grip' + sfx, pc, pc + nrm * 0.04, 'hand' + sfx)

ORDER = ['root', 'pelvis', 'spine', 'chest', 'neck', 'head', 'ear_l', 'ear_r']
for sfx in ('_l', '_r'):
    ORDER += [n + sfx for n in ('clavicle', 'pauldron', 'upperarm', 'forearm', 'hand', 'thumb1', 'thumb2', 'fingers1', 'fingers2', 'grip')]
for sfx in ('_l', '_r'):
    ORDER += [n + sfx for n in ('thigh', 'shin', 'foot', 'toe')]
assert set(ORDER) == set(J), set(J) ^ set(ORDER)

arm = bpy.data.armatures.new('tiny_rig')
rig = bpy.data.objects.new('tiny_rig', arm)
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
    if base in ('thigh', 'shin', 'foot', 'toe', 'pelvis', 'spine', 'chest', 'neck', 'head', 'root', 'ear', 'pauldron'):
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
bc = bpy.data.images.load(os.path.join(TEX, 'tiny_basecolor.jpg')); bc.name = 'tiny_basecolor'
nm = bpy.data.images.load(os.path.join(TEX, 'tiny_normal.png')); orm = bpy.data.images.load(os.path.join(TEX, 'tiny_orm.jpg')); fx = bpy.data.images.load(os.path.join(TEX, 'tiny_fx.jpg'))
for im in (bc, nm, orm, fx):
    im.filepath = bpy.path.relpath(im.filepath, start=BLEND_DIR)
old = bpy.data.materials.get('tiny')
if old:
    old.name = 'tiny_old'
mat = textured_material('tiny', bc, nm, orm, fx)
for o in bpy.data.objects:
    if o.type == 'MESH':
        o.data.materials.clear(); o.data.materials.append(mat)
for m in list(bpy.data.materials):
    if m.users == 0:
        bpy.data.materials.remove(m)
save_blend(os.path.join(BLEND_DIR, 'tiny_rig.blend'))
