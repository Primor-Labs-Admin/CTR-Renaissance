"""Parte 3a — bakes em Cycles (pose de repouso, antes do rig):
 - normal tangente (OpenGL +Y) MASTER -> LOD0, 4096²
 - AO MASTER -> LOD0, 2048²
 - mapa de posição (emissão) do LOD0, 2048² float -> TMP/pos2k.npy (para classificar materiais)
Saídas brutas em working/: bake_normal_4k.png, bake_ao_2k.png"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from cortexlib import *

open_blend(os.path.join(BLEND_DIR, 'cortex_lods.blend'))
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 1
sc.render.threads_mode = 'AUTO'
master = bpy.data.objects['cortex_MASTER']; lod0 = bpy.data.objects['cortex_LOD0']
for o in sc.objects:
    o.hide_render = o not in (master, lod0)
    o.hide_set(o not in (master, lod0))

# material de bake no LOD0 (cópia para não mexer no material compartilhado)
bm_ = bpy.data.materials.new('bake_tmp'); bm_.use_nodes = True
nt = bm_.node_tree
tn = nt.nodes.new('ShaderNodeTexImage'); nt.nodes.active = tn
lod0.data.materials.clear(); lod0.data.materials.append(bm_)


def bake(kind, size, path, s2a=True, samples=1, is_float=False, **kw):
    img = bpy.data.images.new('bk_' + kind, size, size, alpha=False, float_buffer=is_float, is_data=True)
    img.colorspace_settings.name = 'Non-Color'
    tn.image = img
    sc.cycles.samples = samples
    b = sc.render.bake
    b.use_selected_to_active = s2a
    b.cage_extrusion = 0.006; b.max_ray_distance = 0.012
    b.margin = 24 if size >= 4096 else 12; b.margin_type = 'EXTEND'
    b.use_clear = True
    activate(lod0)
    if s2a:
        master.select_set(True)
    t = time.time()
    bpy.ops.object.bake(type=kind, **kw)
    print('BAKE', kind, size, round(time.time() - t, 1), 's', flush=True)
    if path:
        img.filepath_raw = path; img.file_format = 'PNG'
        sc.view_settings.view_transform = 'Standard'
        img.save()
    return img


bake('NORMAL', 4096, os.path.join(WORK, 'bake_normal_4k.png'), normal_space='TANGENT', normal_r='POS_X', normal_g='POS_Y', normal_b='POS_Z')
bake('AO', 2048, os.path.join(WORK, 'bake_ao_2k.png'), samples=48)

# posição: emissão = posição do objeto
em = nt.nodes.new('ShaderNodeEmission'); geo = nt.nodes.new('ShaderNodeNewGeometry')
nt.links.new(geo.outputs['Position'], em.inputs['Color'])
out = [n for n in nt.nodes if n.bl_idname == 'ShaderNodeOutputMaterial'][0]
nt.links.new(em.outputs[0], out.inputs['Surface'])
img = bake('EMIT', 2048, None, s2a=False, is_float=True)
px = np.empty(2048 * 2048 * 4, np.float32); img.pixels.foreach_get(px)
px = px.reshape(2048, 2048, 4)[::-1, :, :3]          # linha 0 = topo (v=1)
np.save(os.path.join(TMP, 'pos2k.npy'), px)
# normal geométrica (objeto) do LOD0 também, para detectar solas etc.
nt.links.new(geo.outputs['Normal'], em.inputs['Color'])
img = bake('EMIT', 2048, None, s2a=False, is_float=True)
px = np.empty(2048 * 2048 * 4, np.float32); img.pixels.foreach_get(px)
np.save(os.path.join(TMP, 'nrm2k.npy'), px.reshape(2048, 2048, 4)[::-1, :, :3])
print('DONE')
