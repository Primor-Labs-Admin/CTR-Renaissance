"""Validação das exportações: (a) inspeção binária dos GLB; (b) reimportação em cena limpa do Blender,
ações de cortex_anims.glb aplicadas ao LOD1 reimportado, comparação numérica com o .blend e renders de conferência.
Saída: working/validation_report.json + evidence/cortex/11_reimport_*.jpg"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from cortexlib import *
from glbtool import GLB

EXPECT = json.load(open(os.path.join(RUNTIME, 'cortex_rig.json')))
AINFO = json.load(open(os.path.join(WORK, 'anim_info.json')))
rep = {'files': {}, 'errors': []}
err = rep['errors'].append
ref_j = None; ref_ibm = None
for f in ['cortex_lod0.glb', 'cortex_lod1.glb', 'cortex_lod2.glb', 'cortex_lod3.glb', 'cortex_anims.glb', 'cortex_view.glb']:
    g = GLB(os.path.join(RUNTIME, f)); j = g.j
    r = {'bytes': os.path.getsize(os.path.join(RUNTIME, f))}
    names, idx = g.joints()
    ibm = g.accessor(j['skins'][0]['inverseBindMatrices'])
    if ref_j is None:
        ref_j, ref_ibm = names, ibm
    r['joints'] = len(names); r['same_skeleton'] = bool(names == ref_j and np.allclose(ibm, ref_ibm, atol=1e-6))
    if not r['same_skeleton']:
        err(f'{f}: esqueleto diferente')
    if names != EXPECT['joints']:
        err(f'{f}: juntas diferentes do cortex_rig.json')
    r['meshes'] = len(j.get('meshes', []))
    if f == 'cortex_anims.glb':
        if r['meshes'] or j.get('materials') or j.get('images'):
            err(f'{f}: deveria conter só esqueleto + animações')
        r['nodes'] = len(j['nodes'])
    prim = [] if not r['meshes'] else None
    if r['meshes']:
        prim = j['meshes'][0]['primitives']
        r['primitives'] = len(prim); at = prim[0]['attributes']
        r['attributes'] = sorted(at)
        for need in ('POSITION', 'NORMAL', 'TANGENT', 'TEXCOORD_0', 'JOINTS_0', 'WEIGHTS_0'):
            if need not in at:
                err(f'{f}: falta {need}')
        if 'JOINTS_1' in at:
            err(f'{f}: mais de 4 influências')
        r['tris'] = j['accessors'][prim[0]['indices']]['count'] // 3
        r['verts'] = j['accessors'][at['POSITION']]['count']
        W = g.accessor(at['WEIGHTS_0']).astype(np.float64); Jn = g.accessor(at['JOINTS_0'])
        if W.dtype != np.float64:
            W = W.astype(np.float64)
        wa = j['accessors'][at['WEIGHTS_0']]
        if wa['componentType'] != 5126:
            W = W / (255.0 if wa['componentType'] == 5121 else 65535.0)
        r['weight_sum_min'] = float(W.sum(1).min()); r['weight_sum_max'] = float(W.sum(1).max()); r['max_joint_index'] = int(Jn.max())
        if abs(r['weight_sum_min'] - 1) > 1e-3 or abs(r['weight_sum_max'] - 1) > 1e-3:
            err(f'{f}: pesos não normalizados')
        N = g.accessor(at['NORMAL']); T = g.accessor(at['TANGENT'])
        r['normal_len_min'] = float(np.linalg.norm(N, axis=1).min()); r['tangent_w_values'] = sorted(set(np.round(T[:, 3]).astype(int).tolist()))
        P = g.accessor(at['POSITION']); r['bbox_min'] = P.min(0).round(4).tolist(); r['bbox_max'] = P.max(0).round(4).tolist()
    r['images'] = len(j.get('images', [])); r['extensions'] = j.get('extensionsUsed', [])
    r['materials'] = [m.get('name') for m in j.get('materials', [])]
    sc = [n.get('scale') for n in j['nodes'] if n.get('scale') and not np.allclose(n['scale'], 1, atol=1e-5)]
    r['non_unit_scales'] = sc
    if sc:
        err(f'{f}: escalas não unitárias {sc}')
    if f.startswith('cortex_lod') and (r['images'] or r['extensions']):
        err(f'{f}: imagens/extensões inesperadas')
    an = j.get('animations', [])
    r['animations'] = len(an)
    if f in ('cortex_anims.glb', 'cortex_view.glb'):
        names_a = [a['name'] for a in an]
        if names_a != list(EXPECT['animations']):
            err(f'{f}: nomes de animação diferentes')
        jset = set(idx); det = {}
        for a in an:
            paths = set(); ok = True
            for c in a['channels']:
                paths.add(c['target']['path'])
                if c['target']['node'] not in jset:
                    ok = False
            tacc = j['accessors'][a['samplers'][0]['input']]
            det[a['name']] = {'keys': tacc['count'], 'duration': round(tacc['max'][0], 5), 'paths': sorted(paths)}
            exp = EXPECT['animations'][a['name']]
            if tacc['count'] != exp['keys'] or not ok or paths - {'rotation', 'translation'}:
                err(f'{f}: animação {a["name"]} fora do esperado')
            # loop sem emenda: primeira e última chave iguais
            if exp['loop']:
                for s in a['samplers']:
                    o = g.accessor(s['output'])
                    if np.abs(o[0] - o[-1]).max() > 1e-5:
                        err(f'{f}: loop {a["name"]} não fecha'); break
        r['animation_detail'] = det
    exp_t = EXPECT['triangles']
    if f.startswith('cortex_lod') and r['tris'] != exp_t[f.split('_')[1].split('.')[0]]:
        err(f'{f}: triângulos {r["tris"]} != {exp_t[f.split('_')[1].split('.')[0]]}')
    rep['files'][f] = r
    print('GLB', f, {k: v for k, v in r.items() if k not in ('animation_detail',)}, flush=True)

# ------------------------------------------------------------------ reimportação
# posições deformadas de referência no .blend
open_blend(os.path.join(BLEND_DIR, 'cortex_prepared.blend'))
rig0 = bpy.data.objects['cortex_rig']; ob0 = bpy.data.objects['cortex_LOD1']
refpos = {}
for clip, fr in (('sit_idle', 0), ('sit_idle', 30), ('victory', 15), ('steer_left', 0), ('stand_victory', 20)):
    rig0.animation_data.action = bpy.data.actions[clip]
    bpy.context.scene.frame_set(fr)
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob0.evaluated_get(dg); m = ev.to_mesh()
    refpos[(clip, fr)] = np.array([ev.matrix_world @ v.co for v in m.vertices]); ev.to_mesh_clear()

reset()
bpy.context.scene.render.fps = 30          # o importador converte tempo->quadros pelo fps da cena
bpy.ops.import_scene.gltf(filepath=os.path.join(RUNTIME, 'cortex_lod1.glb'))
arm1 = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE'][0]
mesh1 = [o for o in bpy.context.scene.objects if o.type == 'MESH'][0]
n_before = set(bpy.data.actions.keys())
bpy.ops.import_scene.gltf(filepath=os.path.join(RUNTIME, 'cortex_anims.glb'))
arm2 = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE' and o is not arm1][0]
mesh2 = next((o for o in bpy.context.scene.objects if o.type == 'MESH' and o is not mesh1), None)
acts = {a.name: a for a in bpy.data.actions}
ri = {'lod1_armature_scale': list(arm1.scale), 'lod1_mesh_scale': list(mesh1.scale), 'lod1_bones': len(arm1.data.bones), 'lod1_tris': tri_count(mesh1),
      'lod1_vertex_groups': len(mesh1.vertex_groups), 'imported_actions': sorted(acts), 'armature_rotation_euler': list(arm1.rotation_euler)}
mx = max(len(v.groups) for v in mesh1.data.vertices)
ri['lod1_max_groups_per_vertex'] = mx
if mx > 4:
    err('reimport: mais de 4 grupos por vértice')
missing = [n for n in EXPECT['animations'] if n not in acts]
if missing:
    err(f'reimport: ações ausentes {missing}')
if mesh2 is not None:
    mesh2.hide_render = True
ri_anims_bones = len(arm2.data.bones)
# kart de referência
with bpy.data.libraries.load(os.path.join(BLEND_DIR, 'cortex_prepared.blend'), link=False) as (src, dst):
    dst.collections = [c for c in src.collections if c == 'REF_KART']
for c in dst.collections:
    bpy.context.scene.collection.children.link(c)
img = bpy.data.images.load(os.path.join(TEX, 'cortex_basecolor.jpg'))
mesh1.data.materials.clear(); mesh1.data.materials.append(textured_material('cortex_val', img))
setup_render((760, 640)); add_lights(center=(0, 0, 0.6), scale=2)
cams = [view_cam('a', (0, -0.05, 0.75), 4.2, 35, 18, lens=70), view_cam('b', (0, -0.05, 0.75), 4.2, 110, 8, lens=70)]
if arm1.animation_data is None:
    arm1.animation_data_create()
from scipy.spatial import cKDTree
ps = []; labels = []; devs = {}
for clip, fr in (('sit_idle', 0), ('sit_idle', 30), ('victory', 15), ('steer_left', 0), ('stand_victory', 20)):
    a = acts[clip]
    arm1.animation_data.action = a
    try:
        if a.slots and arm1.animation_data.action_slot is None:
            arm1.animation_data.action_slot = a.slots[0]
    except Exception as e:
        print('slot', e)
    bpy.context.scene.frame_set(fr)
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh1.evaluated_get(dg); m = ev.to_mesh()
    pos = np.array([ev.matrix_world @ v.co for v in m.vertices]); ev.to_mesh_clear()
    d, _ = kdtree(refpos[(clip, fr)]).query(pos)
    devs[f'{clip}@{fr}'] = {'max_dev': float(d.max()), 'mean_dev': float(d.mean()), 'bbox_min': pos.min(0).round(3).tolist(), 'bbox_max': pos.max(0).round(3).tolist()}
    if d.max() > 0.004:
        err(f'reimport: desvio {d.max():.4f} em {clip}@{fr}')
    for c in bpy.data.collections['REF_KART'].objects:
        c.hide_render = clip.startswith('stand')
    for i, cam in enumerate(cams):
        p = f'{TMP}/val_{clip}_{fr}_{i}.png'; render_to(p, cam); ps.append(p); labels.append(f'REIMPORT lod1 {clip} f{fr}')
ri['deformed_vs_blend'] = devs
rep['reimport'] = ri
montage(ps, f'{EVID}/11_reimport_lod1_anims.jpg', cols=4, labels=labels)
rep['ok'] = not rep['errors']
json.dump(rep, open(os.path.join(WORK, 'validation_report.json'), 'w'), indent=1)
print('REIMPORT', {k: v for k, v in ri.items() if k != 'imported_actions'})
print('ACTIONS', ri['imported_actions'])
print('ERRORS', rep['errors'])
