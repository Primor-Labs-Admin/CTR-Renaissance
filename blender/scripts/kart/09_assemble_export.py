"""Etapa 09: monta blender/kart01_prepared.blend (MASTER, LOD0..3, SOCKETS, material com texturas) e exporta
runtime/kart01_lod{0..3}.glb (só geometria), runtime/kart01_view.glb (LOD0 com texturas) e runtime/kart01_rig.json.
"""
import bpy, bmesh, sys, os, json, math, struct
import numpy as np
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(__file__))
from kartlib import *

ready = os.path.join(RUNTIME, 'READY')
if os.path.exists(ready): os.remove(ready)           # as saídas vão mudar: READY só volta depois da validação
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f'{NAME}_lods.blend'))
OUT_BLEND = os.path.join(BLEND_DIR, f'{NAME}_prepared.blend')
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)      # define o caminho base para caminhos relativos
rig = json.load(open(os.path.join(WORK, 'rig_measure.json')))
lods_info = json.load(open(os.path.join(WORK, 'lods_info.json')))
LODS = ['LOD0', 'LOD1', 'LOD2', 'LOD3']
# a reprojeção de UV pode deixar um canto alguns texels fora de [0,1] numa carta encostada na borda do atlas
# (visto no kart_ngin LOD3: u=1,0012): prende ao intervalo; não altera nada quando já está dentro
for c in LODS:
    for o in bpy.data.collections[c].objects:
        uvd = o.data.uv_layers.active.data; uv = np.empty(len(uvd) * 2, np.float32); uvd.foreach_get('uv', uv)
        nbad = int(((uv < 0) | (uv > 1)).sum())
        if nbad: print(f'UV preso a [0,1]: {c}/{o.name}: {nbad} componente(s), extremos {uv.min():.5f} {uv.max():.5f}'); uvd.foreach_set('uv', np.clip(uv, 0, 1))

# ------------------------------------------------------------------ nomes, materiais, atributos auxiliares
for m in list(bpy.data.materials): bpy.data.materials.remove(m)
mat = make_pbr_material(NAME)
for o in bpy.data.collections['MASTER'].objects:
    o.name = o.name.split('.')[0] + '.MASTER'; o.data.name = o.name
for c in ['MASTER'] + LODS:
    for o in bpy.data.collections[c].objects:
        o.hide_render = False; o.hide_set(False)
        o.data.materials.clear(); o.data.materials.append(mat)
        for a in ('part', 'cap', 'chart'):
            if a in o.data.attributes: o.data.attributes.remove(o.data.attributes[a])
        assert tuple(o.rotation_euler) == (0, 0, 0) and tuple(o.scale) == (1, 1, 1)
# só o LOD0 visível por padrão na viewport
for c in ['MASTER', 'LOD1', 'LOD2', 'LOD3']:
    lc = bpy.context.view_layer.layer_collection.children.get(c)
    if lc: lc.hide_viewport = True

# ------------------------------------------------------------------ sockets
sk = bpy.data.collections.new('SOCKETS'); bpy.context.scene.collection.children.link(sk)
def empty(name, pos, zdir=None, kind='ARROWS', size=0.08):
    e = bpy.data.objects.new(name, None); sk.objects.link(e); e.empty_display_type = kind; e.empty_display_size = size
    e.location = pos
    if zdir is not None: e.rotation_euler = Vector(zdir).to_track_quat('Z', 'Y').to_euler()
    return e
S = rig['steering_wheel']
empty('socket_grip_l', S['grip_l']['pos'], S['grip_l']['normal'])
empty('socket_grip_r', S['grip_r']['pos'], S['grip_r']['normal'])
empty('socket_hip', rig['seat']['hip_point'], None, 'SPHERE', 0.05)
empty('socket_pedal_l', rig['pedals']['l']['pos'], rig['pedals']['l']['normal'])
empty('socket_pedal_r', rig['pedals']['r']['pos'], rig['pedals']['r']['normal'])
ax = empty('steering_axis', S['center'], S['axis'], 'SINGLE_ARROW', 0.35)        # Z local = eixo da coluna (do cubo para o piloto)
empty('socket_seat_back', rig['seat']['backrest_point'], rig['seat']['back_normal'], 'SINGLE_ARROW', 0.15)
for k, w in rig['wheels'].items(): empty('socket_wheel_' + k, w['center'], (1, 0, 0), 'CIRCLE', w['radius'])
# orientação customizada "steering_axis" não pode ser criada sem viewport; o empty acima cumpre esse papel
bpy.context.scene[f'{NAME}_steering_axis'] = S['axis']

# ------------------------------------------------------------------ export
def export(path, objs, textured):
    for o in bpy.data.objects: o.select_set(False)
    renamed = []
    for o in objs:
        old = (o.name, o.data.name); n = o.name.split('.')[0]; o.name = n; o.data.name = n; renamed.append((o, old))
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    kw = dict(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_apply=False,
              export_normals=True, export_tangents=True, export_texcoords=True, export_materials='EXPORT',
              export_animations=False, export_skins=False, export_morph=False, export_cameras=False, export_lights=False,
              export_extras=False, export_draco_mesh_compression_enable=False, export_attributes=False,
              export_vertex_color='NONE')
    if textured: kw['export_image_format'] = 'AUTO'
    try:
        bpy.ops.export_scene.gltf(**kw)
    except TypeError as e:
        print('export: opção não suportada, tentando sem export_vertex_color:', e)
        kw.pop('export_vertex_color'); bpy.ops.export_scene.gltf(**kw)
    for o, old in renamed: o.name, o.data.name = old

os.makedirs(RUNTIME, exist_ok=True)
plain = bpy.data.materials.new(f'{NAME}_plain'); plain.use_nodes = True
plain.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.5
tris = {}
for i, lod in enumerate(LODS):
    col = bpy.data.collections[lod]
    lc = bpy.context.view_layer.layer_collection.children.get(lod); lc.hide_viewport = False
    objs = sorted(col.objects, key=lambda o: PARTS.index(o.name.split('.')[0]))
    # material liso chamado exatamente NAME no arquivo de geometria
    mat.name = f'{NAME}_pbr'; plain.name = NAME
    for o in objs: o.data.materials.clear(); o.data.materials.append(plain)
    export(os.path.join(RUNTIME, f'{NAME}_lod{i}.glb'), objs, False)
    plain.name = f'{NAME}_plain'; mat.name = NAME
    for o in objs: o.data.materials.clear(); o.data.materials.append(mat)
    tris[f'lod{i}'] = {o.name.split('.')[0]: tri_count(o) for o in objs}
    if i == 0:
        # view: PBR glTF padrão (sem clearcoat/sheen, que ficam no kart01_fx.jpg para o shader do jogo)
        nt = mat.node_tree; b = nt.nodes['Principled BSDF']
        saved = [(l.from_socket, l.to_socket) for l in nt.links if l.to_socket in (b.inputs['Coat Weight'], b.inputs['Sheen Weight'])]
        for l in [l for l in nt.links if l.to_socket in (b.inputs['Coat Weight'], b.inputs['Sheen Weight'])]: nt.links.remove(l)
        export(os.path.join(RUNTIME, f'{NAME}_view.glb'), objs, True)
        for a, b_ in saved: nt.links.new(a, b_)
    if i > 0: lc.hide_viewport = True
bpy.data.materials.remove(plain)

# ------------------------------------------------------------------ rig.json (espaço glTF do kart: Y cima, +Z frente, +X esquerda)
G = to_gltf
bmin = rig['bbox_min']; bmax = rig['bbox_max']
gb = np.array([G(bmin), G(bmax)])
W = {}
for k, w in rig['wheels'].items():
    W[k] = {'center': G(w['center']), 'radius': w['radius'], 'width': w['width'], 'spin_axis': [1, 0, 0], 'steer_axis': [0, 1, 0]}
seat = rig['seat']; ped = rig['pedals']; fp = rig['footrest_plane']; cc = rig['cockpit_clearance']
out = {
    'length': rig['length'], 'bbox_min': gb.min(0).tolist(), 'bbox_max': gb.max(0).tolist(),
    'units': 'unidades do kart (comprimento total = 2.0); espaço glTF: +Y cima, +Z frente, +X esquerda; origem no chão sob o centro do retângulo das rodas',
    'wheels': W, 'wheelbase': rig['wheelbase'], 'track_front': rig['track_front'], 'track_rear': rig['track_rear'],
    'steering_wheel': {'center': G(S['center']), 'axis': G(S['axis']), 'radius': S['radius'], 'tube_radius': S['tube_radius'],
                       'up_in_plane': G(S['up_in_plane']),
                       'grip_l': {'pos': G(S['grip_l']['pos']), 'normal': G(S['grip_l']['normal']), 'radial': G(S['grip_l']['radial'])},
                       'grip_r': {'pos': G(S['grip_r']['pos']), 'normal': G(S['grip_r']['normal']), 'radial': G(S['grip_r']['radial'])}},
    'seat': {'hip_point': G(seat['hip_point']), 'back_normal': G(seat['back_normal']), 'seat_plane_y': seat['seat_plane_z'],
             'backrest_angle_deg': seat['backrest_angle_deg'], 'inner_width': seat['inner_width'],
             'backrest_point': G(seat['backrest_point']), 'backrest_top_y': seat['backrest_top_z'],
             'cushion_front_z': -seat['cushion_front_y'], 'cushion_back_z': -seat['cushion_back_y'],
             'bolster_top_y': seat['bolster_top_z'], 'hip_height_above_cushion': seat['hip_height_above_cushion']},
    'pedals': {'l': G(ped['l']['pos']), 'r': G(ped['r']['pos']), 'normal_l': G(ped['l']['normal']), 'normal_r': G(ped['r']['normal']),
               'exist_in_model': True},
    'footrest_plane': {'point': [0.0, fp['z'], -(fp['y_min'] + fp['y_max']) / 2], 'normal': [0, 1, 0], 'y': fp['z'],
                       'z_min': -fp['y_max'], 'z_max': -fp['y_min']},
    'cockpit_clearance': {
        'steering_rim_lowest_point': G(cc['steering_rim_lowest_point']), 'thigh_gap_y': cc['thigh_gap_z'],
        'hip_to_steering_center': cc['hip_to_wheel_center_dist'], 'hip_to_pedal_l': cc['hip_to_pedal_dist_l'], 'hip_to_pedal_r': cc['hip_to_pedal_dist_r'],
        'seat_front_to_pedal_z': cc['seat_front_to_pedal_y'],
        'notes': ('Pedais existem no modelo (duas placas sob o bico) e fazem parte de body. '
                  'grip normal = unit(0.8*radial + 0.6*axis): a palma chega por fora do aro, do lado do piloto; '
                  'a pega fica na linha de centro do tubo (raio tube_radius). hip_point = centro da pelve, '
                  'hip_height_above_cushion acima do assento e ~0.11 à frente do encosto. As abas laterais do banco são baixas '
                  '(bolster_top_y); inner_width é medido entre elas. O vão entre o assento e o ponto mais baixo do aro do volante '
                  'é thigh_gap_y; a coluna do volante desce pelo centro (x=0) até o assoalho entre os pedais, então as pernas '
                  'devem passar uma de cada lado. Rodas dianteiras: esterçar em torno de steer_axis no centro da roda; '
                  'o cubo/manga de eixo fica parado em body.')},
    'lods': {k: sum(v.values()) for k, v in tris.items()},
    'lods_per_part': tris,
    'textures': {'basecolor': f'{NAME}_basecolor.jpg', 'normal': f'{NAME}_normal.png (OpenGL, +Y)', 'orm': f'{NAME}_orm.jpg (R=AO, G=roughness, B=metallic)',
                 'fx': f'{NAME}_fx.jpg (R=sheen, G=clearcoat, B=0)'},
}
json.dump(out, open(os.path.join(RUNTIME, f'{NAME}_rig.json'), 'w'), indent=1, ensure_ascii=False)
print(json.dumps(out['lods_per_part']))
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True, relative_remap=True)
print('ok', os.path.getsize(OUT_BLEND) // 1024, 'KB')
