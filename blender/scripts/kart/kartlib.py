"""Funções comuns do pipeline do kart01 (Blender 5.3, headless)."""
import bpy, bmesh, os, sys, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import Vector, Matrix

from kartcfg import *
for d in (WORK, RUNTIME, TEX, EVID, TMP):
    os.makedirs(d, exist_ok=True)
PARTS = ['body', 'wheel_fl', 'wheel_fr', 'wheel_rl', 'wheel_rr', 'steering_wheel']


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_original():
    bpy.ops.import_scene.gltf(filepath=SRC_GLB, merge_vertices=False)
    ob = [o for o in bpy.context.scene.objects if o.type == 'MESH'][0]
    return ob


def mesh_arrays(me):
    """co (V,3), tris via loops: loop_vert (L,), loop_uv (L,2), poly loop_start (P,)"""
    nv, nl, npol = len(me.vertices), len(me.loops), len(me.polygons)
    co = np.empty(nv * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    lv = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', lv)
    uv = None
    if me.uv_layers.active:
        uv = np.empty(nl * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    return co, lv, uv


def tri_count(ob):
    me = ob.data
    n = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', n)
    return int((n - 2).sum())


def components(nv, edges):
    """Rótulos de componentes conexos (union-find vetorizado via scipy-less)."""
    parent = np.arange(nv, dtype=np.int64)
    a = edges[:, 0].astype(np.int64); b = edges[:, 1].astype(np.int64)
    while True:
        pa = parent[a]; pb = parent[b]
        m = np.minimum(pa, pb)
        ch = (pa != pb)
        if not ch.any():
            break
        np.minimum.at(parent, pa, m); np.minimum.at(parent, pb, m)
        np.minimum.at(parent, a, m); np.minimum.at(parent, b, m)
        # compressão
        for _ in range(64):
            pp = parent[parent]
            if (pp == parent).all():
                break
            parent = pp
    _, lab = np.unique(parent, return_inverse=True)
    return lab


def look_at(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def add_camera(name, loc, target, lens=50, ortho=None):
    cam = bpy.data.cameras.new(name)
    ob = bpy.data.objects.new(name, cam); bpy.context.scene.collection.objects.link(ob)
    ob.location = loc; look_at(ob, target)
    if ortho:
        cam.type = 'ORTHO'; cam.ortho_scale = ortho
    cam.lens = lens; cam.clip_start = 0.01; cam.clip_end = 1000
    return ob


def setup_render(engine='BLENDER_EEVEE', res=(1280, 960), samples=32, transparent=False):
    sc = bpy.context.scene
    try:
        sc.render.engine = engine
    except Exception:
        sc.render.engine = 'BLENDER_EEVEE_NEXT'
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = 'PNG'
    if sc.render.engine == 'CYCLES':
        sc.cycles.samples = samples; sc.cycles.use_denoising = True
        sc.cycles.device = 'CPU'
    else:
        try: sc.eevee.taa_render_samples = samples
        except Exception: pass
    try:
        sc.view_settings.view_transform = 'Standard'
    except Exception: pass
    return sc


def setup_world(strength=1.0, color=(0.75, 0.78, 0.82)):
    w = bpy.data.worlds.new('W'); bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (*color, 1); bg.inputs[1].default_value = strength
    return w


def add_sun(name, rot_deg, energy=3.0, angle=10):
    l = bpy.data.lights.new(name, 'SUN'); l.energy = energy; l.angle = math.radians(angle)
    ob = bpy.data.objects.new(name, l); bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = [math.radians(a) for a in rot_deg]
    return ob


def three_point():
    add_sun('key', (50, 0, 35), 3.5)
    add_sun('fill', (60, 0, -110), 1.2, 30)
    add_sun('rim', (-60, 180, 20), 1.5, 20)


def render_to(path, cam):
    sc = bpy.context.scene; sc.camera = cam; sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def contact_sheet(paths, out, cols=2, labels=None, scale=1.0):
    """Monta folha de contato usando apenas bpy/numpy (sem PIL no Python do Blender)."""
    ims = []
    for p in paths:
        im = bpy.data.images.load(p); w, h = im.size
        a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4)
        ims.append(a); bpy.data.images.remove(im)
    h, w = ims[0].shape[:2]
    rows = (len(ims) + cols - 1) // cols
    sheet = np.ones((rows * h, cols * w, 4), np.float32)
    for i, a in enumerate(ims):
        r, c = divmod(i, cols)
        sheet[(rows - 1 - r) * h:(rows - r) * h, c * w:(c + 1) * w] = a[:h, :w]
    o = bpy.data.images.new('sheet', cols * w, rows * h, alpha=True)
    o.pixels.foreach_set(sheet.ravel()); o.filepath_raw = out; o.file_format = 'JPEG' if out.lower().endswith('.jpg') else 'PNG'
    o.save(); bpy.data.images.remove(o)


def flat_mat(name, color):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); d = nt.nodes.new('ShaderNodeBsdfDiffuse')
    d.inputs[0].default_value = (*color, 1); nt.links.new(d.outputs[0], out.inputs[0])
    m.diffuse_color = (*color, 1)
    return m


def argv():
    return sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def load_image(path, non_color=False, rel=True):
    img = bpy.data.images.load(path, check_existing=True)
    if non_color: img.colorspace_settings.name = 'Non-Color'
    if rel and bpy.data.filepath:
        try: img.filepath = bpy.path.relpath(path)
        except Exception: pass
    return img


def make_pbr_material(name=NAME, suffix='', preview_ao=False, fx=True):
    """Material Principled com as texturas geradas (basecolor, normal OpenGL, ORM, FX).
    O AO (ORM.R) vai para o grupo 'glTF Material Output' (o exportador glTF o reconhece como occlusion);
    preview_ao=True também multiplica o AO na cor, só para renders de conferência dentro do Blender."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    b = nt.nodes['Principled BSDF']; out = nt.nodes['Material Output']
    def tex(file, non_color, x, y):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = load_image(os.path.join(TEX, file), non_color); t.location = (x, y); t.label = file
        return t
    tb = tex(f'{NAME}_basecolor{suffix}.jpg', False, -900, 500)
    tn = tex(f'{NAME}_normal{suffix}.png', True, -900, -400)
    to = tex(f'{NAME}_orm{suffix}.jpg', True, -900, 100)
    sep = nt.nodes.new('ShaderNodeSeparateColor'); sep.location = (-550, 100); nt.links.new(to.outputs['Color'], sep.inputs[0])
    nt.links.new(sep.outputs[1], b.inputs['Roughness']); nt.links.new(sep.outputs[2], b.inputs['Metallic'])
    nm = nt.nodes.new('ShaderNodeNormalMap'); nm.location = (-550, -400); nt.links.new(tn.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs[0], b.inputs['Normal'])
    if preview_ao:
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.location = (-350, 450)
        mx.inputs[0].default_value = 1.0
        nt.links.new(tb.outputs['Color'], mx.inputs[6]); nt.links.new(sep.outputs[0], mx.inputs[7]); nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    else:
        nt.links.new(tb.outputs['Color'], b.inputs['Base Color'])
        g = bpy.data.node_groups.get('glTF Material Output')
        if g is None:
            g = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
            g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
            g.nodes.new('NodeGroupInput')
        gn = nt.nodes.new('ShaderNodeGroup'); gn.node_tree = g; gn.location = (-250, 250); gn.name = 'glTF Material Output'
        nt.links.new(sep.outputs[0], gn.inputs['Occlusion'])
    if fx:
        tf = tex(f'{NAME}_fx.jpg', True, -900, -800)
        sf = nt.nodes.new('ShaderNodeSeparateColor'); sf.location = (-550, -800); sf.name = 'fx_sep'; nt.links.new(tf.outputs['Color'], sf.inputs[0])
        nt.links.new(sf.outputs[1], b.inputs['Coat Weight']); b.inputs['Coat Roughness'].default_value = 0.06
        nt.links.new(sf.outputs[0], b.inputs['Sheen Weight']); b.inputs['Sheen Roughness'].default_value = 0.4
    return m


def to_gltf(v):
    """Blender (X, Y, Z-cima, frente -Y) -> glTF do kart (X esquerda, Y cima, Z frente)."""
    return [float(v[0]), float(v[2]), float(-v[1])]
