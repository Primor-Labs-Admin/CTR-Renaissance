"""Evidência do esqueleto: ossos (bastões emissivos) sobre a malha semitransparente, frente/lado/topo + mão.
Uso: 06b_rig_preview.py -- [blend] [saida.jpg]"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from tinylib import *
a = args()
open_blend(a[0] if a else os.path.join(BLEND_DIR, 'tiny_rig.blend'))
out = a[1] if len(a) > 1 else f'{EVID}/06_esqueleto.jpg'
rig = bpy.data.objects['tiny_rig']
mesh = bpy.data.objects['tiny_LOD1']
for o in bpy.context.scene.objects:
    if o.type == 'MESH':
        o.hide_render = o is not mesh
sc = float(rig.get('char_scale', 1.0))
# malha semitransparente
m = bpy.data.materials.new('ghost'); m.use_nodes = True
b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (0.7, 0.7, 0.75, 1); b.inputs['Alpha'].default_value = 0.28
try:
    m.surface_render_method = 'BLENDED'
except Exception:
    m.blend_method = 'BLEND'
mesh.data.materials.clear(); mesh.data.materials.append(m)
# ossos como curvas
em = bpy.data.materials.new('bone'); em.use_nodes = True; nt = em.node_tree; nt.nodes.clear()
o_ = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (1, 0.9, 0, 1); nt.links.new(e.outputs[0], o_.inputs[0])
em2 = em.copy(); em2.node_tree.nodes['Emission'].inputs[0].default_value = (1, 0, 0, 1)
cu = bpy.data.curves.new('bones', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.0022 * sc
for pb in rig.pose.bones:
    s = cu.splines.new('POLY'); s.points.add(1)
    s.points[0].co = (*(rig.matrix_world @ pb.head), 1); s.points[1].co = (*(rig.matrix_world @ pb.tail), 1)
co_ = bpy.data.objects.new('bones', cu); bpy.context.scene.collection.objects.link(co_); cu.materials.append(em)
for pb in rig.pose.bones:
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.005 * sc, location=rig.matrix_world @ pb.head, segments=8, ring_count=6)
    bpy.context.object.data.materials.append(em2)
setup_render((1000, 1000)); add_lights()
S = sc
shots = [('front', (0, 0.05 * S, 0.47 * S), 0, 0, 1.0), ('left', (0, 0.05 * S, 0.47 * S), 90, 0, 1.0), ('top', (0, 0.05 * S, 0.47 * S), 0, 89.9, 1.0), ('back', (0, 0.05 * S, 0.47 * S), 180, 0, 1.0),
         ('handL_front', (0.36 * S, 0.09 * S, 0.32 * S), 0, 0, 0.3), ('handL_back', (0.36 * S, 0.09 * S, 0.32 * S), 180, 0, 0.3), ('handL_in', (0.36 * S, 0.09 * S, 0.32 * S), -90, 0, 0.3), ('legs_left', (0, 0.05 * S, 0.19 * S), 90, 0, 0.45)]
ps = []
for n, c, az, el, osc in shots:
    cam = view_cam(n, c, 5 * S, az, el, ortho=osc * S)
    p = f'{TMP}/rig_{n}.png'; render_to(p, cam); ps.append(p)
montage(ps, out, cols=4, labels=[s[0] for s in shots])
