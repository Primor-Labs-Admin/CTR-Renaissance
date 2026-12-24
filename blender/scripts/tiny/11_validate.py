"""Validação das exportações: (a) inspeção binária dos GLB; (b) reimportação em cena limpa do Blender,
ações de tiny_anims.glb aplicadas ao LOD1 reimportado, comparação numérica com o .blend e renders de conferência.
Saída: working/validation_report.json + evidence/tiny/11_reimport_*.jpg"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from tinylib import *
from glbtool import GLB

EXPECT = json.load(open(os.path.join(RUNTIME, 'tiny_rig.json')))
AINFO = json.load(open(os.path.join(WORK, 'anim_info.json')))
rep = {'files': {}, 'errors': []}
TRI_RANGE = {'lod0': (60000, 100000), 'lod1': (25000, 45000), 'lod2': (8000, 18000), 'lod3': (3000, 6000)}
CLIP_NAMES = ['sit_idle', 'steer_left', 'steer_right', 'accel', 'brake', 'drift_left', 'drift_right', 'turbo', 'jump', 'fall', 'land', 'hit', 'spin', 'recover', 'victory', 'defeat', 'present', 'stand_idle', 'stand_victory', 'stand_defeat']
NEED_JOINTS = ['root', 'pelvis', 'spine', 'chest', 'neck', 'head'] + [n + s for s in ('_l', '_r') for n in ('clavicle', 'upperarm', 'forearm', 'hand', 'grip', 'thigh', 'shin', 'foot', 'toe')]
NEED_KEYS = json.load(open(os.path.join(os.path.dirname(RUNTIME), '..', 'crash', 'runtime', 'crash_rig.json')))
err = rep['errors'].append
def keydiff(a, b, path=''):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in a:
            if k not in b:
                out.append(path + k)
            elif path + k not in ('optional_bones.', 'seated_rest.', 'kart_reference.') and k not in ('optional_bones', 'animations', 'seated_rest'):
                out += keydiff(a[k], b[k], path + k + '.')
    return out
missing_keys = keydiff(NEED_KEYS, EXPECT)
rep['rig_json_keys_missing_vs_crash'] = missing_keys
if missing_keys:
    err(f'tiny_rig.json: chaves do crash_rig.json ausentes {missing_keys}')
for k_ in ('pelvis', 'head', 'hand_l', 'hand_r', 'foot_l', 'foot_r', 'grip_l', 'grip_r', 'toe_l', 'toe_r', 'upperarm_l', 'upperarm_r', 'forearm_l', 'forearm_r', 'head_top'):
    if k_ not in EXPECT['seated_rest']:
        err(f'tiny_rig.json: seated_rest.{k_} ausente')
if EXPECT['kart_reference']['source'] != 'kart01 provisório' and 'kart_tiny' not in EXPECT['kart_reference']['source']:
    err('kart_reference.source inesperado')
rep['kart_reference_source'] = EXPECT['kart_reference']['source']
# pegas: a posição de repouso do osso grip tem de coincidir com steering.grip_rest_*
for sfx in ('_l', '_r'):
    d_ = float(np.linalg.norm(np.array(EXPECT['seated_rest']['grip' + sfx]) - np.array(EXPECT['steering']['grip_rest' + sfx])))
    rep['grip_rest_vs_seated' + sfx] = d_
    if d_ > 0.003:
        err(f'grip{sfx}: osso a {d_:.4f} do ponto de pega')
ref_j = None; ref_ibm = None
for f in ['tiny_lod0.glb', 'tiny_lod1.glb', 'tiny_lod2.glb', 'tiny_lod3.glb', 'tiny_anims.glb', 'tiny_view.glb']:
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
        err(f'{f}: juntas diferentes do tiny_rig.json')
    if len(names) > 96:
        err(f'{f}: {len(names)} juntas (> 96)')
    miss = [n for n in NEED_JOINTS if n not in names]
    if miss:
        err(f'{f}: juntas obrigatórias ausentes {miss}')
    r['meshes'] = len(j.get('meshes', []))
    if f == 'tiny_anims.glb':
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
    if f.startswith('tiny_lod') and (r['images'] or r['extensions']):
        err(f'{f}: imagens/extensões inesperadas')
    an = j.get('animations', [])
    r['animations'] = len(an)
    if f in ('tiny_anims.glb', 'tiny_view.glb'):
        names_a = [a['name'] for a in an]
        if names_a != list(EXPECT['animations']) or sorted(names_a) != sorted(CLIP_NAMES) or len(names_a) != 20:
            err(f'{f}: nomes de animação diferentes dos 20 exigidos')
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
    if f.startswith('tiny_lod'):
        lk = f.split('_')[1][:4]
        if r['tris'] != exp_t[lk]:
            err(f'{f}: triângulos {r["tris"]} != {exp_t[lk]}')
        lo_, hi_ = TRI_RANGE[lk]
        if not (lo_ <= r['tris'] <= hi_):
            err(f'{f}: {r["tris"]} triângulos fora da faixa {lo_}-{hi_}')
        if r.get('materials') != ['tiny'] or j.get('textures') or j.get('samplers'):
            err(f'{f}: material/texturas inesperados')
    rep['files'][f] = r
    print('GLB', f, {k: v for k, v in r.items() if k not in ('animation_detail',)}, flush=True)

# ------------------------------------------------------------------ reimportação
# posições deformadas de referência no .blend
open_blend(os.path.join(BLEND_DIR, 'tiny_prepared.blend'))
rig0 = bpy.data.objects['tiny_rig']; ob0 = bpy.data.objects['tiny_LOD1']
refpos = {}
for clip, fr in (('sit_idle', 0), ('sit_idle', 30), ('victory', 15), ('steer_left', 0), ('stand_idle', 0), ('stand_victory', 20)):
    rig0.animation_data.action = bpy.data.actions[clip]
    bpy.context.scene.frame_set(fr)
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob0.evaluated_get(dg); m = ev.to_mesh()
    refpos[(clip, fr)] = np.array([ev.matrix_world @ v.co for v in m.vertices]); ev.to_mesh_clear()

reset()
bpy.context.scene.render.fps = 30          # o importador converte tempo->quadros pelo fps da cena
bpy.ops.import_scene.gltf(filepath=os.path.join(RUNTIME, 'tiny_lod1.glb'))
arm1 = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE'][0]
mesh1 = [o for o in bpy.context.scene.objects if o.type == 'MESH'][0]
n_before = set(bpy.data.actions.keys())
bpy.ops.import_scene.gltf(filepath=os.path.join(RUNTIME, 'tiny_anims.glb'))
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
with bpy.data.libraries.load(os.path.join(BLEND_DIR, 'tiny_prepared.blend'), link=False) as (src, dst):
    dst.collections = [c for c in src.collections if c == 'REF_KART']
for c in dst.collections:
    bpy.context.scene.collection.children.link(c)
img = bpy.data.images.load(os.path.join(TEX, 'tiny_basecolor.jpg'))
mesh1.data.materials.clear(); mesh1.data.materials.append(textured_material('tiny_val', img))
setup_render((760, 640)); add_lights(center=(0, 0, 0.6), scale=2)
cams = [view_cam('a', (0, -0.05, 0.75), 4.2, 35, 18, lens=70), view_cam('b', (0, -0.05, 0.75), 4.2, 110, 8, lens=70)]
if arm1.animation_data is None:
    arm1.animation_data_create()
from scipy.spatial import cKDTree
ps = []; labels = []; devs = {}
for clip, fr in (('sit_idle', 0), ('sit_idle', 30), ('victory', 15), ('steer_left', 0), ('stand_idle', 0), ('stand_victory', 20)):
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
    if clip == 'stand_idle':
        low = pos[pos[:, 2] < pos[:, 2].min() + 0.02]
        ri['stand_idle_min_z'] = float(pos[:, 2].min()); ri['stand_idle_feet_center_xy'] = low[:, :2].mean(0).round(4).tolist(); ri['stand_idle_height'] = float(pos[:, 2].max() - pos[:, 2].min())
        if abs(pos[:, 2].min()) > 0.01 or abs(low[:, 0].mean()) > 0.03 or abs(low[:, 1].mean()) > 0.15:
            err(f'stand_idle: pés fora do chão/origem (min z {pos[:, 2].min():.4f}, centro {low[:, :2].mean(0)})')
    for c in bpy.data.collections['REF_KART'].objects:
        c.hide_render = clip.startswith('stand')
    for i, cam in enumerate(cams):
        p = f'{TMP}/val_{clip}_{fr}_{i}.png'; render_to(p, cam); ps.append(p); labels.append(f'REIMPORT lod1 {clip} f{fr}')
ri['deformed_vs_blend'] = devs
rep['reimport'] = ri
montage(ps, f'{EVID}/11_reimport_lod1_anims.jpg', cols=4, labels=labels)
# demais LODs: reimporta e confere contagem/juntas/influências
for lod in ('lod0', 'lod2', 'lod3'):
    reset(); bpy.ops.import_scene.gltf(filepath=os.path.join(RUNTIME, f'tiny_{lod}.glb'))
    a_ = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE'][0]; m_ = [o for o in bpy.context.scene.objects if o.type == 'MESH'][0]
    mg = max(len(v.groups) for v in m_.data.vertices)
    ri[f'{lod}_reimport'] = {'tris': tri_count(m_), 'bones': len(a_.data.bones), 'max_groups_per_vertex': mg, 'images': len(bpy.data.images)}
    if mg > 4 or len(a_.data.bones) != len(EXPECT['joints']) or tri_count(m_) != EXPECT['triangles'][lod]:
        err(f'reimport {lod}: {ri[f"{lod}_reimport"]}')
rep['ok'] = not rep['errors']
json.dump(rep, open(os.path.join(WORK, 'validation_report.json'), 'w'), indent=1)
print('REIMPORT', {k: v for k, v in ri.items() if k != 'imported_actions'})
print('ACTIONS', ri['imported_actions'])
print('ERRORS', rep['errors'])
