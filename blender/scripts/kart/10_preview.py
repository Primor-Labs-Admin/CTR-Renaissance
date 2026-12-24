"""Etapa 10: renders de conferência a partir de blender/kart01_prepared.blend:
 05_pbr_lod0.jpg        LOD0 com basecolor+normal+ORM+FX (céu + sol), vários ângulos
 06_master_vs_lod0.jpg  MASTER (só cor, normais próprias) x LOD0 (com normal map), mesma câmera e luz
 07_articulacao.jpg     rodas esterçadas ±25°, giradas 45°, volante ±90°
 08_lods_pbr.jpg        LOD0..LOD3 com o material final
 09_classes_material.jpg classificação de materiais em cores falsas sobre o LOD0
"""
import bpy, sys, os, math, json
sys.path.insert(0, os.path.dirname(__file__))
from kartlib import *
from mathutils import Matrix, Quaternion
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND_DIR, f'{NAME}_prepared.blend'))
rig = json.load(open(os.path.join(WORK, 'rig_measure.json')))
sc = setup_render('BLENDER_EEVEE', (1200, 800), 32)
try:
    sc.eevee.use_raytracing = True
except Exception as e: print('raytracing', e)
sc.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in type(sc.view_settings).bl_rna.properties['view_transform'].enum_items] else 'Filmic'
# mundo: céu físico + sol
w = bpy.data.worlds.new('sky'); sc.world = w; w.use_nodes = True; nt = w.node_tree
bg = nt.nodes['Background']; sky = nt.nodes.new('ShaderNodeTexSky')
for t in ('MULTIPLE_SCATTERING', 'SINGLE_SCATTERING', 'NISHITA', 'HOSEK_WILKIE'):
    try: sky.sky_type = t; break
    except Exception: pass
try: sky.sun_elevation = math.radians(40); sky.sun_rotation = math.radians(140); sky.sun_disc = False
except Exception as e: print('sky', e)
nt.links.new(sky.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 0.25
sun = add_sun('sun', (48, 0, 140), 4.0, 3)
# chão
pm = bpy.data.meshes.new('ground'); pm.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
ground = bpy.data.objects.new('ground', pm); sc.collection.objects.link(ground)
gm = bpy.data.materials.new('ground'); gm.use_nodes = True; gb = gm.node_tree.nodes['Principled BSDF']; gb.inputs['Base Color'].default_value = (0.32, 0.32, 0.33, 1); gb.inputs['Roughness'].default_value = 0.8
pm.materials.append(gm)

COLS = ['MASTER', 'LOD0', 'LOD1', 'LOD2', 'LOD3']
for c in COLS:
    lc = bpy.context.view_layer.layer_collection.children.get(c); lc.hide_viewport = False
for o in bpy.data.collections['SOCKETS'].objects: o.hide_render = True
def show(c):
    for cc in COLS:
        for o in bpy.data.collections[cc].objects: o.hide_render = cc != c
mat = bpy.data.materials[NAME]
prev = make_pbr_material(f'{NAME}_preview', preview_ao=True)          # AO multiplicado na cor só para o preview
mcol = bpy.data.materials.new('master_color'); mcol.use_nodes = True
t = mcol.node_tree.nodes.new('ShaderNodeTexImage'); t.image = load_image(os.path.join(TEX, f'{NAME}_basecolor.jpg'))
mcol.node_tree.links.new(t.outputs[0], mcol.node_tree.nodes['Principled BSDF'].inputs['Base Color']); mcol.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.5
for c in COLS:
    for o in bpy.data.collections[c].objects:
        o.data.materials.clear(); o.data.materials.append(mcol if c == 'MASTER' else prev)
tg = Vector((0, -0.05, 0.38))
cams = {n: add_camera(n, Vector(l), Vector(tt), lens=f) for n, (l, tt, f) in {
    'q34': ((2.6, -3.0, 1.7), tg, 55), 'rear34': ((-2.5, 3.1, 1.5), tg, 55), 'side': ((4.6, -0.05, 0.6), tg, 60),
    'front': ((0.6, -4.6, 0.9), tg, 60), 'top': ((0.01, -0.3, 5.2), (0, -0.05, 0.3), 60),
    'cu_engine': ((-1.1, 1.9, 1.1), (0, 0.6, 0.5), 60), 'cu_cockpit': ((0.9, -0.9, 1.3), (0, -0.05, 0.4), 50), 'cu_wheel': ((1.6, -1.5, 0.5), (0.45, -0.55, 0.25), 70)}.items()}
# a0) opcional: referência em Cycles (path tracing) para julgar os materiais sem as aproximações do EEVEE
if 'cycles' in argv():
    setup_render('CYCLES', (1200, 800), 64); show('LOD0'); ps = []
    for o in bpy.data.collections['MASTER'].objects: o.hide_viewport = True
    for n in ('q34', 'rear34', 'cu_engine', 'cu_cockpit', 'cu_wheel', 'side'):
        p = f'{TMP}/pbrc_{n}.png'; render_to(p, cams[n]); ps.append(p)
    contact_sheet(ps, ev('05b_pbr_lod0_cycles.jpg'), cols=3)
    sys.exit(0)
# a) PBR LOD0
show('LOD0'); ps = []
for n in ('q34', 'rear34', 'side', 'front', 'top', 'cu_engine', 'cu_cockpit', 'cu_wheel'):
    p = f'{TMP}/pbr_{n}.png'; render_to(p, cams[n]); ps.append(p)
contact_sheet(ps, ev('05_pbr_lod0.jpg'), cols=3)
# b) MASTER x LOD0
ps = []
for n in ('q34', 'cu_engine', 'cu_cockpit', 'cu_wheel'):
    for c in ('MASTER', 'LOD0'):
        show(c)
        if c == 'LOD0':
            for o in bpy.data.collections[c].objects: o.data.materials.clear(); o.data.materials.append(mcol_n)
        elif 'mcol_n' not in globals():
            # LOD0 com a mesma cor/rugosidade do MASTER + normal map: isola o efeito do bake de normal
            mcol_n = mcol.copy(); mcol_n.name = 'lod0_color_normal'; nt2 = mcol_n.node_tree
            tn = nt2.nodes.new('ShaderNodeTexImage'); tn.image = load_image(os.path.join(TEX, f'{NAME}_normal.png'), True)
            nm = nt2.nodes.new('ShaderNodeNormalMap'); nt2.links.new(tn.outputs[0], nm.inputs['Color']); nt2.links.new(nm.outputs[0], nt2.nodes['Principled BSDF'].inputs['Normal'])
        p = f'{TMP}/mvl_{n}_{c}.png'; render_to(p, cams[n]); ps.append(p)
contact_sheet(ps, ev('06_master_vs_lod0.jpg'), cols=2)
for o in bpy.data.collections['LOD0'].objects: o.data.materials.clear(); o.data.materials.append(prev)
# c) articulação (LOD0)
show('LOD0')
L = {o.name.split('.')[0]: o for o in bpy.data.collections['LOD0'].objects}
axis = Vector(rig['steering_wheel']['axis'])
def pose(steer_deg, spin_deg, sw_deg):
    for k in ('fl', 'fr', 'rl', 'rr'):
        o = L['wheel_' + k]; o.rotation_mode = 'QUATERNION'
        q = Quaternion((1, 0, 0), math.radians(spin_deg))
        if k[0] == 'f': q = Quaternion((0, 0, 1), math.radians(steer_deg)) @ q
        o.rotation_quaternion = q
    o = L['steering_wheel']; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Quaternion(axis, math.radians(sw_deg))
ps = []
acam = {'a_front': add_camera('a_front', (1.2, -3.6, 1.6), (0, -0.4, 0.3), lens=55), 'a_top': add_camera('a_top', (0, -0.45, 3.6), (0, -0.4501, 0.2), lens=55),
        'a_drv': add_camera('a_drv', (0.0, 0.55, 1.05), (0, -0.3, 0.45), lens=40), 'a_wheel': add_camera('a_wheel', (-0.25, -1.6, 0.7), (0.42, -0.57, 0.22), lens=60)}
for label, (st, sp, swd) in {'neutro': (0, 0, 0), 'esq25': (25, 45, 90), 'dir25': (-25, 45, -90)}.items():
    pose(st, sp, swd)
    for n in ('a_front', 'a_top', 'a_drv', 'a_wheel'):
        p = f'{TMP}/art_{label}_{n}.png'; render_to(p, acam[n]); ps.append(p)
pose(0, 0, 0)
for o in L.values(): o.rotation_mode = 'XYZ'; o.rotation_euler = (0, 0, 0)
contact_sheet(ps, ev('07_articulacao.jpg'), cols=4)
# d) LODs com material final
ps = []
for n in ('q34', 'rear34'):
    for c in ('LOD0', 'LOD1', 'LOD2', 'LOD3'):
        show(c); p = f'{TMP}/lp_{n}_{c}.png'; render_to(p, cams[n]); ps.append(p)
contact_sheet(ps, ev('08_lods_pbr.jpg'), cols=4)
# e) classes de material em cores falsas
cm = bpy.data.materials.new('classes'); cm.use_nodes = True; n = cm.node_tree; n.nodes.clear()
o_ = n.nodes.new('ShaderNodeOutputMaterial'); e_ = n.nodes.new('ShaderNodeEmission'); t_ = n.nodes.new('ShaderNodeTexImage')
t_.image = bpy.data.images.load(os.path.join(WORK, 'material_class_preview.png')); t_.interpolation = 'Closest'
n.links.new(t_.outputs[0], e_.inputs[0]); n.links.new(e_.outputs[0], o_.inputs[0])
show('LOD0'); ground.hide_render = True; sc.view_settings.view_transform = 'Standard'
for o in bpy.data.collections['LOD0'].objects: o.data.materials.clear(); o.data.materials.append(cm)
ps = []
for n_ in ('q34', 'rear34', 'top', 'cu_engine', 'cu_cockpit', 'cu_wheel'):
    p = f'{TMP}/cls_{n_}.png'; render_to(p, cams[n_]); ps.append(p)
contact_sheet(ps, ev('09_classes_material.jpg'), cols=3)
