"""Etapa 07: bakes no layout de UV compartilhado (Cycles/CPU), peça por peça para uma peça não capturar a outra.
  - normal tangente (OpenGL +Y) do MASTER sobre o LOD0 (selected-to-active com extrusão pequena)
  - AO do MASTER sobre o LOD0 (corpo: todas as peças ocluem; rodas e volante: só auto-oclusão, pois giram)
  - posição (espaço do kart) e id da peça por texel, para a classificação de materiais
Saída: working/bake_{normal,ao,pos,part}.npy (linhas na convenção do Blender: linha 0 = v 0)
Uso: blender -b --factory-startup --python 07_bake.py -- [res=4096] [ao_samples=48]
"""
import bpy, sys, os, json, math, time
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from kartlib import *
a = argv()
RES = int(a[0]) if a else 4096
AO_SAMPLES = int(a[1]) if len(a) > 1 else 48
CAGE = 0.006; MAX_RAY = 0.014; AO_DIST = 0.30
T0 = time.time()
def log(*x): print(f'[{time.time() - T0:6.1f}s]', *x, flush=True)

bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f'{NAME}_lods.blend'))
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.render.threads_mode = 'AUTO'
sc.cycles.use_denoising = False
w = bpy.data.worlds.new('W'); sc.world = w
try: w.light_settings.distance = AO_DIST
except Exception as e: log('ao distance', e)
master = {o.name: o for o in bpy.data.collections['MASTER'].objects}
lod0 = {o.name.split('.')[0]: o for o in bpy.data.collections['LOD0'].objects}
for c in ('LOD1', 'LOD2', 'LOD3'):
    for o in bpy.data.collections[c].objects: o.hide_render = True; o.hide_set(True)
allv = np.concatenate([mesh_arrays(o.data)[0] + np.array(o.location) for o in master.values()])
BMIN = allv.min(0) - 0.05; BSIZE = (allv.max(0) + 0.05) - BMIN

img = bpy.data.images.new('bake', RES, RES, alpha=True, float_buffer=True, is_data=True)
# material de bake (LOD0): nó de imagem ativo + emissão = posição normalizada
mb = bpy.data.materials.new('bake'); mb.use_nodes = True; nt = mb.node_tree; nt.nodes.clear()
out = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission'); geo = nt.nodes.new('ShaderNodeNewGeometry')
sub = nt.nodes.new('ShaderNodeVectorMath'); sub.operation = 'SUBTRACT'; sub.inputs[1].default_value = tuple(BMIN)
div = nt.nodes.new('ShaderNodeVectorMath'); div.operation = 'DIVIDE'; div.inputs[1].default_value = tuple(BSIZE / 0.9)
add = nt.nodes.new('ShaderNodeVectorMath'); add.operation = 'ADD'; add.inputs[1].default_value = (0.05, 0.05, 0.05)
nt.links.new(geo.outputs['Position'], sub.inputs[0]); nt.links.new(sub.outputs[0], div.inputs[0]); nt.links.new(div.outputs[0], add.inputs[0])
nt.links.new(add.outputs[0], em.inputs[0]); nt.links.new(em.outputs[0], out.inputs[0])
tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img; nt.nodes.active = tn
for o in lod0.values(): o.data.materials.clear(); o.data.materials.append(mb)
mh = bpy.data.materials.new('high'); mh.use_nodes = True
for o in master.values(): o.data.materials.clear(); o.data.materials.append(mh)

bk = sc.render.bake
bk.margin = 0; bk.use_clear = True; bk.target = 'IMAGE_TEXTURES'
bk.normal_space = 'TANGENT'; bk.normal_r = 'POS_X'; bk.normal_g = 'POS_Y'; bk.normal_b = 'POS_Z'


def grab():
    a = np.empty(RES * RES * 4, np.float32); img.pixels.foreach_get(a)
    return a.reshape(RES, RES, 4).copy()


def select(active, others=()):
    for o in bpy.data.objects: o.select_set(False)
    for o in others: o.select_set(True)
    active.select_set(True); bpy.context.view_layer.objects.active = active


N = np.zeros((RES, RES, 3), np.float32); N[..., 2] = 1.0
AO = np.ones((RES, RES), np.float32)
POS = np.zeros((RES, RES, 3), np.float32)
PART = np.zeros((RES, RES), np.uint8)
stats = {}
for pid, name in enumerate(PARTS, 1):
    lo = lod0[name]; hi = master[name]
    # visibilidade: só o LOD0 desta peça + MASTER (todas as peças para o corpo; só a própria para rodas/volante)
    for n2, o in lod0.items(): o.hide_render = (n2 != name)
    for n2, o in master.items(): o.hide_render = False
    # 1) posição + máscara (emissão no próprio LOD0)
    sc.cycles.samples = 1
    select(lo); bk.use_selected_to_active = False
    bpy.ops.object.bake(type='EMIT')
    p = grab(); mask = p[..., :3].max(-1) > 0.01
    POS[mask] = (p[..., :3][mask] - 0.05) * (BSIZE / 0.9) + BMIN
    PART[mask] = pid
    # 2) normal tangente MASTER -> LOD0
    sc.cycles.samples = 4
    select(lo, [hi]); bk.use_selected_to_active = True; bk.cage_extrusion = CAGE; bk.max_ray_distance = MAX_RAY
    bpy.ops.object.bake(type='NORMAL')
    n = grab()[..., :3] * 2 - 1
    ln = np.linalg.norm(n, axis=-1)
    good = mask & (ln > 0.5) & (n[..., 2] > 0.05)
    miss = mask & ~good
    N[good] = n[good] / ln[good][:, None]
    # 3) AO
    sc.cycles.samples = AO_SAMPLES
    if name != 'body':
        for n2, o in master.items(): o.hide_render = (n2 != name)
    select(lo, [hi])
    bpy.ops.object.bake(type='AO')
    ao = grab()[..., 0]
    AO[mask] = ao[mask]
    stats[name] = {'texels': int(mask.sum()), 'normal_miss_texels': int(miss.sum()), 'ao_mean': float(ao[mask].mean())}
    log(name, stats[name])

np.save(os.path.join(WORK, 'bake_normal.npy'), N.astype(np.float16))
np.save(os.path.join(WORK, 'bake_ao.npy'), AO.astype(np.float16))
np.save(os.path.join(WORK, 'bake_pos.npy'), POS)
np.save(os.path.join(WORK, 'bake_part.npy'), PART)
json.dump({'res': RES, 'cage': CAGE, 'max_ray': MAX_RAY, 'ao_distance': AO_DIST, 'ao_samples': AO_SAMPLES, 'parts': stats},
          open(os.path.join(WORK, 'bake_info.json'), 'w'), indent=1)
log('ok')
