"""Etapa 05: renders comparativos MASTER x LODs (texturizado e wireframe). Uso: ... -- [prefixo] [blend]"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(__file__))
from kartlib import *
a = argv()
prefix = a[0] if a else '03_lods'
blend = a[1] if len(a) > 1 else os.path.join(WORK, f'{NAME}_lods.blend')
bpy.ops.wm.open_mainfile(filepath=blend)
img = bpy.data.images.load(os.path.join(WORK, 'basecolor_orig.png'))
def tex_mat(wire=False):
    m = bpy.data.materials.new('cmp'); m.use_nodes = True; nt = m.node_tree
    b = nt.nodes['Principled BSDF']; t = nt.nodes.new('ShaderNodeTexImage'); t.image = img
    nt.links.new(t.outputs[0], b.inputs['Base Color']); b.inputs['Roughness'].default_value = 0.6
    m.use_backface_culling = True
    return m
m = tex_mat()
cols = ['MASTER', 'LOD0', 'LOD1', 'LOD2', 'LOD3']
for c in cols:
    for o in bpy.data.collections[c].objects:
        o.data.materials.clear(); o.data.materials.append(m)
setup_render('BLENDER_EEVEE', (900, 620), 16); setup_world(1.0); three_point()
tg = Vector((0, -0.05, 0.38))
views = {'q34': ((2.7, -3.1, 1.9), 55), 'front': ((0, -5, 0.6), 70), 'side': ((5, -0.05, 0.5), 60), 'top': ((0, -0.06, 6), 70), 'rear34': ((-2.6, 3.2, 1.6), 55)}
cams = {n: add_camera(n, Vector(l), tg, lens=f) for n, (l, f) in views.items()}
def show(c):
    for cc in cols:
        for o in bpy.data.collections[cc].objects: o.hide_render = cc != c
for n, cam in cams.items():
    ps = []
    for c in cols:
        show(c); p = f'{TMP}/cmp_{n}_{c}.png'; render_to(p, cam); ps.append(p)
    contact_sheet(ps, ev(f'{prefix}_tex_{n}.jpg'), cols=3)
# wireframe: modificador wireframe barato demais em 1M tris -> usa render de arestas via material + freestyle off; aqui: modifier WIREFRAME só nos LODs
wm = flat_mat('wire', (0.02, 0.02, 0.02)); fm = flat_mat('fill', (0.75, 0.75, 0.78))
ps = []
for c in cols[1:]:
    show(c)
    tmp = []
    for o in bpy.data.collections[c].objects:
        o.data.materials.clear(); o.data.materials.append(fm); o.data.materials.append(wm)
        md = o.modifiers.new('w', 'WIREFRAME'); md.thickness = 0.0025; md.use_replace = False; md.material_offset = 1; md.use_even_offset = False
    for n in ('q34', 'side'):
        p = f'{TMP}/wire_{n}_{c}.png'; render_to(p, cams[n]); ps.append(p)
contact_sheet(ps, ev(f'{prefix}_wire.jpg'), cols=2)
