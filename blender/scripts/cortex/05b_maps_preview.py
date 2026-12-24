"""Verificação das texturas: (a) classes de material sobre o LOD0, (b) LOD0 com normal+ORM+FX x MASTER, (c) canais.
Uso: 05b_maps_preview.py"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from cortexlib import *
open_blend(os.path.join(BLEND_DIR, 'cortex_lods.blend'))
master = bpy.data.objects['cortex_MASTER']; lod0 = bpy.data.objects['cortex_LOD0']
L = lambda p, nc=True: bpy.data.images.load(p)
bc = L(os.path.join(TEX, 'cortex_basecolor.jpg'))
nm = L(os.path.join(TEX, 'cortex_normal.png')); orm = L(os.path.join(TEX, 'cortex_orm.jpg')); fx = L(os.path.join(TEX, 'cortex_fx.jpg'))
clsimg = L(os.path.join(WORK, 'material_classes_2k.png'))
full = textured_material('cortex_pbr', bc, nm, orm, fx)
plain = textured_material('cortex_plain', bc)
nonly = textured_material('cortex_nrm', bc, nm)


def emit_mat(name, img, channel=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission'); t = nt.nodes.new('ShaderNodeTexImage'); t.image = img
    if channel is None:
        nt.links.new(t.outputs[0], e.inputs[0])
    else:
        img.colorspace_settings.name = 'Non-Color'
        sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(t.outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[channel], e.inputs[0])
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


mats = [('MASTER', master, plain), ('LOD0 liso', lod0, plain), ('LOD0+normal', lod0, nonly), ('LOD0 PBR', lod0, full), ('classes', lod0, emit_mat('cls', clsimg)),
        ('AO', lod0, emit_mat('ao', orm, 0)), ('rugosidade', lod0, emit_mat('ro', orm, 1)), ('metal', lod0, emit_mat('me', orm, 2)),
        ('fuzz', lod0, emit_mat('fu', fx, 0)), ('clearcoat', lod0, emit_mat('cc', fx, 1))]
setup_render((700, 760), samples=32); add_lights()
shots = [('front', (0, 0.05, 0.46), 3.0, 0, 5, 85), ('back', (0, 0.05, 0.46), 3.0, 200, 10, 85), ('face', (0, -0.04, 0.70), 1.3, 15, 0, 100), ('hand', (0.29, 0.05, 0.27), 1.0, 30, 0, 100), ('feet', (0, 0.1, 0.1), 1.6, 30, 20, 100), ('belt', (0, 0.05, 0.42), 1.2, 10, 5, 100)]
cams = [view_cam(n, c, d, az, el, lens=l) for n, c, d, az, el, l in shots]
for o in bpy.context.scene.objects:
    if o.type == 'MESH':
        o.hide_render = True
ps = []; labels = []
for lab, o, m in mats:
    master.hide_render = o is not master; lod0.hide_render = o is not lod0
    o.data.materials.clear(); o.data.materials.append(m)
    for (n, *_), cam in zip(shots, cams):
        f = f'{TMP}/maps_{lab.replace(" ", "_")}_{n}.png'; render_to(f, cam); ps.append(f); labels.append(f'{lab} {n}')
montage(ps[:24], f'{EVID}/05_texturas_pbr_vs_master.jpg', cols=6, labels=labels[:24])
montage(ps[24:], f'{EVID}/05_texturas_canais.jpg', cols=6, labels=labels[24:])
