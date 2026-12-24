"""Parte 6 — exportações de runtime em assets_hd/dingo/runtime/ + blender/dingo_prepared.blend.
Entrada: blender/dingo_anim.blend, working/anim_bake.npz, working/anim_info.json
NÃO cria o arquivo READY (isso é feito por 12_finalize.py depois da validação)."""
import sys, os, shutil
sys.path.insert(0, os.path.dirname(__file__))
from dingolib import *
from rigtools import *
from glbtool import GLB, add_animations, skeleton_only
import kartref

open_blend(os.path.join(BLEND_DIR, 'dingo_anim.blend'))
rig = bpy.data.objects['dingo_rig']
ORDER = list(rig['joint_order'])
S = float(rig['char_scale'])
ready = os.path.join(RUNTIME, 'READY')
if os.path.exists(ready):
    os.remove(ready)
AINFO = json.load(open(os.path.join(WORK, 'anim_info.json')))
bake = np.load(os.path.join(WORK, 'anim_bake.npz'))
SEAT = json.load(open(os.path.join(WORK, 'seat_setup.json')))

# pose de repouso, sem ação
rig.animation_data.action = None
reset_pose(rig)
for pb in rig.pose.bones:
    for c in pb.constraints:
        c.mute = True
bpy.context.view_layer.update()
bpy.context.scene.frame_set(0)
tri = {}
for lod in LODS:
    ob = bpy.data.objects[f'dingo_{lod}']
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in bpy.data.objects:
        o.hide_set(False) if o.name in bpy.context.view_layer.objects else None
    ob.select_set(True); rig.select_set(True); bpy.context.view_layer.objects.active = rig
    path = os.path.join(RUNTIME, f'dingo_{lod.lower()}.glb')
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_apply=False,
                              export_texcoords=True, export_normals=True, export_tangents=True, export_materials='EXPORT', export_image_format='NONE',
                              export_vertex_color='NONE', export_attributes=False, export_extras=False,
                              export_skins=True, export_all_influences=False, export_influence_nb=4, export_def_bones=False, export_rest_position_armature=True,
                              export_armature_object_remove=True, export_animations=False, export_morph=False,
                              export_draco_mesh_compression_enable=False, export_leaf_bone=False, export_shared_accessors=False)
    tri[lod] = tri_count(ob)
    print('EXPORTED', path, tri[lod], flush=True)

# ---------------------------------------------------------------- pós-processamento / conferências
ref = GLB(os.path.join(RUNTIME, 'dingo_lod0.glb'))
jn0, _ = ref.joints()
ibm0 = ref.accessor(ref.j['skins'][0]['inverseBindMatrices'])
rep = {'joints': jn0}
for lod in LODS:
    p = os.path.join(RUNTIME, f'dingo_{lod.lower()}.glb')
    g = GLB(p)
    # limpa o material: sem texturas, nome 'dingo'
    for m in g.j.get('materials', []):
        m['name'] = 'dingo'
        for k in ('normalTexture', 'occlusionTexture', 'emissiveTexture', 'extensions'):
            m.pop(k, None)
        pbr = m.setdefault('pbrMetallicRoughness', {})
        for k in ('baseColorTexture', 'metallicRoughnessTexture'):
            pbr.pop(k, None)
        pbr['baseColorFactor'] = [1, 1, 1, 1]; pbr['metallicFactor'] = 0.0; pbr['roughnessFactor'] = 0.6
    for k in ('images', 'textures', 'samplers', 'extensionsUsed', 'extensionsRequired'):
        g.j.pop(k, None)
    g.save(p)
    jn, _ = g.joints(); ibm = g.accessor(g.j['skins'][0]['inverseBindMatrices'])
    assert jn == jn0, (lod, 'ordem de juntas diferente')
    assert np.allclose(ibm, ibm0, atol=1e-6), (lod, 'IBM diferente')
    prim = g.j['meshes'][0]['primitives']
    assert len(g.j['meshes']) == 1 and len(prim) == 1
    print(lod, 'joints', len(jn), 'attrs', sorted(prim[0]['attributes']), 'tris', g.j['accessors'][prim[0]['indices']]['count'] // 3, 'bytes', os.path.getsize(p))
assert set(jn0) == set(ORDER) and len(jn0) == len(ORDER), 'conjunto de juntas exportado difere'
print('JOINT ORDER (exportador, profundidade primeiro):', jn0)

# confere TRS de repouso calculado x exportado (garante que as animações injetadas usam a mesma convenção)
name2node = {n.get('name'): n for n in ref.j['nodes']}
maxd = 0.0
for j, n in enumerate([str(x) for x in bake['order']]):
    nd = name2node[n]
    r = np.array(nd.get('rotation', [0, 0, 0, 1])); t = np.array(nd.get('translation', [0, 0, 0]))
    rb = bake['REST__R'][0, j]; tb = bake['REST__T'][0, j]
    dq = min(np.abs(r - rb).max(), np.abs(r + rb).max()); dt = np.abs(t - tb).max()
    maxd = max(maxd, dq, dt)
print('REST TRS max diff (bake x export):', maxd)
assert maxd < 1e-4, 'convenção de TRS do bake difere do exportador'
par = ref.parents()
node_idx = {n.get('name'): i for i, n in enumerate(ref.j['nodes'])}
idx_node = {i: n for n, i in node_idx.items()}
parents = [(jn0.index(idx_node[par[node_idx[n]]]) if node_idx[n] in par and idx_node[par[node_idx[n]]] in jn0 else -1) for n in jn0]

# ---------------------------------------------------------------- dingo_anims.glb (só esqueleto/skin + todas as animações; sem malha)
g = skeleton_only(GLB(os.path.join(RUNTIME, 'dingo_lod3.glb')))
add_animations(g, bake, AINFO['clips'])
g.save(os.path.join(RUNTIME, 'dingo_anims.glb'))
print('anims', len(g.j['animations']), os.path.getsize(os.path.join(RUNTIME, 'dingo_anims.glb')))

# ---------------------------------------------------------------- dingo_view.glb (LOD0 + texturas embutidas + animações)
g = GLB(os.path.join(RUNTIME, 'dingo_lod0.glb'))
ib = g.add_image(os.path.join(TEX, 'dingo_basecolor.jpg'), 'image/jpeg')
inr = g.add_image(os.path.join(TEX, 'dingo_normal_2k.png'), 'image/png')
io_ = g.add_image(os.path.join(TEX, 'dingo_orm_2k.jpg'), 'image/jpeg')
g.j['samplers'] = [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}]
g.j['textures'] = [{'sampler': 0, 'source': ib}, {'sampler': 0, 'source': inr}, {'sampler': 0, 'source': io_}]
m = g.j['materials'][0]
m['pbrMetallicRoughness'] = {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 2}, 'baseColorFactor': [1, 1, 1, 1], 'metallicFactor': 1.0, 'roughnessFactor': 1.0}
m['normalTexture'] = {'index': 1, 'scale': 1.0}; m['occlusionTexture'] = {'index': 2, 'strength': 1.0}
add_animations(g, bake, AINFO['clips'])
g.save(os.path.join(RUNTIME, 'dingo_view.glb'))
print('view', os.path.getsize(os.path.join(RUNTIME, 'dingo_view.glb')))

# ---------------------------------------------------------------- dingo_rig.json
b2g = kartref.b2g
sref = AINFO['sit_ref_blender']
arm = rig.data
L = lambda a, b: float((arm.bones[a].head_local - arm.bones[b].head_local).length)
K = kartref.load()
NATIVE_H = round(float(max(v.co.z for v in bpy.data.objects['dingo_LOD0'].data.vertices)) / S, 4)
rigj = {
    'asset': 'dingo', 'units': 'unidades do kart (kart = 2.0 de comprimento)', 'space': 'glTF kart space: +Y cima, +Z frente, +X esquerda',
    'character_scale_applied': S, 'native_height': NATIVE_H, 'standing_height': round(NATIVE_H * S, 4),
    'joints': jn0, 'parents': parents, 'joint_count': len(jn0),
    'optional_bones': {'jaw': True, 'eye_l': False, 'eye_r': False, 'brow_l': True, 'brow_r': True, 'ear_l': True, 'ear_r': True, 'hair': False,
                       'tail': [f'tail_{i + 1}' for i in range(6)],
                       'fingers': ['thumb', 'index', 'middle', 'pinky'], 'finger_note': 'o modelo tem polegar + 3 dedos separados (luva sem dedos); "pinky" é o dedo do lado mínimo',
                       'jaw_note': 'jaw: filho de head, pivô atrás do canto da boca; a boca do modelo tem cavidade real e dentes; rotação positiva em torno do eixo esquerda-direita abre. Repouso = sorriso aberto',
                       'tail_note': 'tail_1..tail_6: cadeia filha de pelvis. Sentado, a cauda sai pela lateral ESQUERDA do banco, passa sobre o sidepod e por cima da roda traseira esquerda; em pé fica na pose original (curva para a esquerda, apoiada no chão)',
                       'shoulder_plate_note': 'placas de escamas dos ombros: peso constante 80% clavicle / 20% upperarm (movem-se como ombreira)',
                       'eyes_note': 'olhos fundidos na malha única: sem eye bones'},
    'seated_rest': {k: [round(x, 5) for x in b2g(v)] for k, v in sref.items()},
    'pelvis_seat_point': [round(x, 5) for x in b2g(AINFO['pelvis_seat'])],
    'arm_lengths': {'upperarm': round(L('forearm_l', 'upperarm_l'), 5), 'forearm': round(L('hand_l', 'forearm_l'), 5), 'hand_to_grip': round(L('grip_l', 'hand_l'), 5)},
    'leg_lengths': {'thigh': round(L('shin_l', 'thigh_l'), 5), 'shin': round(L('foot_l', 'shin_l'), 5)},
    'steering': {'wheel_center': [round(x, 5) for x in b2g(SEAT['wheel_center'])], 'wheel_axis_toward_driver': [round(x, 5) for x in b2g(SEAT['wheel_axis'])],
                 'grip_radius': round(SEAT['wheel_R_mid'], 5), 'tube_radius': round(SEAT['tube_r'], 5), 'full_lock_deg': 80, 'positive_is_left': True,
                 'grip_rest_l': [round(x, 5) for x in b2g(SEAT['grip_rest_l'])], 'grip_rest_r': [round(x, 5) for x in b2g(SEAT['grip_rest_r'])]},
    'grip_bone': 'grip_l/grip_r: folha filha de hand_*, na palma; eixo +Y local do osso sai da palma',
    'kart_reference': {'source': K['source'], 'kart_rig_json': os.path.relpath(K['path'], ROOT), 'kart_lod1_glb': SEAT.get('kart_glb'),
                       'note': 'pose sentada ajustada ao kart indicado em kart_rig_json; para trocar de kart: bash blender/scripts/dingo/run_pipeline.sh 08 <kart_rig.json>'},
    'animations': {n: {'frames': i['frames'], 'keys': (2 if i['keys'] == 1 else i['keys']), 'fps': i['fps'], 'duration': round((max(i['keys'], 2) - 1) / i['fps'], 5),
                       'loop': i['loop'], 'hands_on_wheel': i['hands_on_wheel'], 'pose': i['frames'] == 1, 'standing': n.startswith('stand_')} for n, i in AINFO['clips'].items()},
    'animation_notes': 'loops: a última chave repete a primeira (frames+1 chaves). Poses de 1 quadro: 2 chaves idênticas (t=0 e t=1/30). Canais: rotation em todas as juntas; translation só em root, pelvis, brow_l, brow_r.',
    'triangles': {l.lower(): tri[l] for l in LODS},
    'files': {'lods': [f'dingo_{l.lower()}.glb' for l in LODS], 'anims': 'dingo_anims.glb', 'view': 'dingo_view.glb',
              'textures': ['dingo_basecolor.jpg', 'dingo_basecolor_2k.jpg', 'dingo_normal.png', 'dingo_normal_2k.png', 'dingo_orm.jpg', 'dingo_orm_2k.jpg', 'dingo_fx.jpg']},
}
json.dump(rigj, open(os.path.join(RUNTIME, 'dingo_rig.json'), 'w'), indent=1, ensure_ascii=False)
print('RIGJSON ok')

# ---------------------------------------------------------------- blender/dingo_prepared.blend
for o in bpy.context.scene.objects:
    o.select_set(False)
rig.animation_data.action = bpy.data.actions['sit_idle']
for a in bpy.data.actions:
    a.use_fake_user = True
bpy.context.scene.frame_start = 0; bpy.context.scene.frame_end = 60; bpy.context.scene.render.fps = 30
for c in bpy.data.collections:
    if c.name in ('MASTER', 'LOD0', 'LOD2', 'LOD3'):
        for o in c.objects:
            o.hide_viewport = True; o.hide_render = True
txt = bpy.data.texts.new('LEIA-ME')
txt.write('dingo_prepared.blend (Dingodile: jaw, ear_l/r, tail_1..6)\n- Coleções: MASTER, LOD0..LOD3 (skin na armadura dingo_rig), RIG, CTRL (alvos IK), REF_KART (kart LOD1 de referência).\n'
          '- As ações (fake user) são FK bakeado nos ossos de deformação. As restrições IK (forearm_*, hand_*, shin_*, foot_*) estão SILENCIADAS;\n'
          '  para re-autorar, reative-as e rode blender/scripts/dingo/09_anims.py (as poses são geradas por funções nesse script).\n'
          '- MASTER/LOD0/LOD2/LOD3 estão ocultos na viewport para abrir leve; LOD1 visível.\n')
bpy.ops.file.make_paths_relative() if False else None
save_blend(os.path.join(BLEND_DIR, 'dingo_prepared.blend'))
print('SAVED prepared')
