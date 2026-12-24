"""Funções comuns do pipeline do personagem N. Gin (Blender 5.3, headless).

Uso: blender -b --factory-startup --python blender/scripts/ngin/NN_xxx.py
"""
import bpy, bmesh, os, sys, math, json
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
SRC_GLB = os.path.join(ROOT, 'assets_hd/ngin/original/ngin_hi3d_original.glb')
WORK = os.path.join(ROOT, 'assets_hd/ngin/working')
RUNTIME = os.path.join(ROOT, 'assets_hd/ngin/runtime')
TEX = os.path.join(ROOT, 'assets_hd/ngin/textures')
EVID = os.path.join(ROOT, 'evidence/ngin')
BLEND_DIR = os.path.join(ROOT, 'blender')
REPORTS = os.path.join(ROOT, 'reports')
KART_RT = os.path.join(ROOT, 'assets_hd/kart01/runtime')
TMP = '/tmp/ctr-renaissance/ngin'
for d in (WORK, RUNTIME, TEX, EVID, TMP):
    os.makedirs(d, exist_ok=True)

LODS = ['LOD0', 'LOD1', 'LOD2', 'LOD3']


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def open_blend(path):
    bpy.ops.wm.open_mainfile(filepath=path)


def save_blend(path):
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)


def import_original():
    """Importa o GLB original, aplica a transformação e devolve o objeto malha (Z para cima)."""
    bpy.ops.import_scene.gltf(filepath=SRC_GLB, merge_vertices=False)
    ob = [o for o in bpy.context.scene.objects if o.type == 'MESH'][0]
    mw = ob.matrix_world.copy()
    par = ob.parent
    ob.parent = None
    ob.matrix_world = Matrix.Identity(4)
    ob.data.transform(mw)
    if par:
        bpy.data.objects.remove(par)
    return ob


def activate(ob):
    bpy.context.view_layer.update()
    for o in list(bpy.context.scene.objects):
        try:
            o.select_set(False)
        except Exception:
            pass
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def mesh_arrays(me):
    nv, nl = len(me.vertices), len(me.loops)
    co = np.empty(nv * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    lv = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', lv)
    uv = None
    if me.uv_layers.active:
        uv = np.empty(nl * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    return co, lv, uv


def tri_arrays(me):
    """Devolve co (V,3), tris (T,3) índices de vértice, tri_loops (T,3), uv por loop (L,2). Malha deve ser triangulada."""
    co, lv, uv = mesh_arrays(me)
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    tl = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get('loops', tl); tl = tl.reshape(-1, 3)
    tv = lv[tl]
    return co, tv, tl, uv


def tri_count(ob):
    me = ob.data
    n = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', n)
    return int((n - 2).sum())


def vert_components(nv, edges):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    g = coo_matrix((np.ones(len(edges), np.int8), (edges[:, 0], edges[:, 1])), shape=(nv, nv))
    n, lab = connected_components(g, directed=False)
    return n, lab


def mesh_edges(me):
    e = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get('vertices', e)
    return e.reshape(-1, 2)


def set_int_attr(me, name, values, domain='POINT'):
    a = me.attributes.get(name)
    if a is None:
        a = me.attributes.new(name, 'INT', domain)
    a.data.foreach_set('value', np.asarray(values, np.int32))


def get_int_attr(me, name):
    a = me.attributes[name]
    v = np.empty(len(a.data), np.int32); a.data.foreach_get('value', v)
    return v


def set_float_attr(me, name, values, domain='POINT'):
    a = me.attributes.get(name)
    if a is None:
        a = me.attributes.new(name, 'FLOAT', domain)
    a.data.foreach_set('value', np.asarray(values, np.float32))


def get_float_attr(me, name):
    a = me.attributes[name]
    v = np.empty(len(a.data), np.float32); a.data.foreach_get('value', v)
    return v


def set_color_attr(me, name, rgb, domain='POINT'):
    a = me.color_attributes.get(name)
    if a is None:
        a = me.color_attributes.new(name, 'FLOAT_COLOR', domain)
    rgba = np.ones((len(rgb), 4), np.float32); rgba[:, :3] = rgb
    a.data.foreach_set('color', rgba.ravel())
    return a


# ---------------------------------------------------------------- render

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


def setup_render(res=(900, 900), engine='BLENDER_EEVEE', samples=16, bg=(0.25, 0.27, 0.3), world_strength=0.9, transparent=False):
    sc = bpy.context.scene
    sc.render.engine = engine
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.film_transparent = transparent
    try:
        sc.eevee.taa_render_samples = samples
    except Exception:
        pass
    try:
        sc.view_settings.view_transform = 'Standard'
    except Exception:
        pass
    w = bpy.data.worlds.get('W') or bpy.data.worlds.new('W')
    w.use_nodes = True
    b = w.node_tree.nodes.get('Background')
    b.inputs[0].default_value = (*bg, 1); b.inputs[1].default_value = world_strength
    sc.world = w
    return sc


def add_lights(center=(0, 0, 0.5), scale=1.0, name='L'):
    out = []
    for i, (d, e, col) in enumerate([((-1, -1.2, 1.6), 3.0, (1, .98, .95)), ((1.5, -0.6, 0.6), 1.2, (.9, .95, 1)), ((0.2, 1.5, 1.0), 1.5, (1, 1, 1))]):
        l = bpy.data.lights.new(f'{name}{i}', 'SUN'); l.energy = e; l.color = col
        try:
            l.angle = 0.3
        except Exception:
            pass
        o = bpy.data.objects.new(f'{name}{i}', l); bpy.context.scene.collection.objects.link(o)
        o.location = Vector(center) + Vector(d) * 5 * scale
        look_at(o, center)
        out.append(o)
    return out


def render_to(path, cam=None, frame=None):
    sc = bpy.context.scene
    if cam:
        sc.camera = cam
    if frame is not None:
        sc.frame_set(frame)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def view_cam(name, center, dist, az_deg, el_deg, lens=50, ortho=None):
    """Câmera orbitando 'center'. az=0 olha de frente (câmera em -Y), az=90 câmera em +X (lado esquerdo do personagem)."""
    az, el = math.radians(az_deg), math.radians(el_deg)
    d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    return add_camera(name, Vector(center) + d * dist, center, lens=lens, ortho=ortho)


def montage(paths, out, cols=None, labels=None, scale=1.0, bg=(40, 40, 46)):
    from PIL import Image, ImageDraw
    ims = [Image.open(p).convert('RGB') for p in paths]
    if scale != 1.0:
        ims = [im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS) for im in ims]
    n = len(ims)
    cols = cols or min(n, 4)
    rows = (n + cols - 1) // cols
    w, h = max(i.width for i in ims), max(i.height for i in ims)
    sheet = Image.new('RGB', (cols * w, rows * h), bg)
    dr = ImageDraw.Draw(sheet)
    for i, im in enumerate(ims):
        x, y = (i % cols) * w, (i // cols) * h
        sheet.paste(im, (x, y))
        if labels:
            dr.rectangle([x, y, x + 9 + 7 * len(labels[i]), y + 16], fill=(0, 0, 0))
            dr.text((x + 4, y + 2), labels[i], fill=(255, 255, 0))
    sheet.save(out, quality=90)
    return out


def textured_material(name, image, normal=None, orm=None, fx=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (400, 0)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled'); b.location = (100, 0)
    nt.links.new(b.outputs[0], out.inputs[0])
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = image; t.location = (-500, 200); t.name = 'BaseColor'
    nt.links.new(t.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.6
    if normal is not None:
        tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = normal; tn.location = (-500, -400); tn.name = 'Normal'
        normal.colorspace_settings.name = 'Non-Color'
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.location = (-200, -400)
        nt.links.new(tn.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], b.inputs['Normal'])
    if orm is not None:
        to = nt.nodes.new('ShaderNodeTexImage'); to.image = orm; to.location = (-800, -100); to.name = 'ORM'
        orm.colorspace_settings.name = 'Non-Color'
        sp = nt.nodes.new('ShaderNodeSeparateColor'); sp.location = (-500, -100)
        nt.links.new(to.outputs[0], sp.inputs[0])
        nt.links.new(sp.outputs[1], b.inputs['Roughness']); nt.links.new(sp.outputs[2], b.inputs['Metallic'])
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.location = (-200, 200)
        mx.inputs['Factor'].default_value = 0.7
        nt.links.new(t.outputs[0], mx.inputs['A']); nt.links.new(sp.outputs[0], mx.inputs['B'])
        nt.links.new(mx.outputs['Result'], b.inputs['Base Color'])
    if fx is not None:
        tf = nt.nodes.new('ShaderNodeTexImage'); tf.image = fx; tf.location = (-800, -700); tf.name = 'FX'
        fx.colorspace_settings.name = 'Non-Color'
        sp2 = nt.nodes.new('ShaderNodeSeparateColor'); sp2.location = (-500, -700)
        nt.links.new(tf.outputs[0], sp2.inputs[0])
        try:
            mm = nt.nodes.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = 0.25; mm.location = (-200, -700)
            nt.links.new(sp2.outputs[0], mm.inputs[0])
            nt.links.new(mm.outputs[0], b.inputs['Sheen Weight'])      # prévia: fuzz atenuado (o jogo usa o próprio shader)
            b.inputs['Sheen Roughness'].default_value = 0.4
            nt.links.new(sp2.outputs[1], b.inputs['Coat Weight'])
            b.inputs['Coat Roughness'].default_value = 0.05
        except Exception as e:
            print('fx wiring', e)
    return m


def args():
    return sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def kdtree(co):
    """cKDTree seguro: o scipy deste sistema estoura a pilha com muitos pontos coincidentes,
    então aplica um ruído determinístico de 1e-9 antes de construir."""
    from scipy.spatial import cKDTree
    c = np.ascontiguousarray(co, dtype=np.float64)
    rng = np.random.default_rng(12345)
    return cKDTree(c + rng.uniform(-1e-9, 1e-9, c.shape))


# ---------------------------------------------------------------- zonas do N. Gin (unidades nativas, pés em z=0, frente = -Y, esquerda = +X)
SH_N = np.array([0.156, 0.082, 0.525]); EL_N = np.array([0.236, 0.093, 0.448]); WR_N = np.array([0.308, 0.058, 0.378])
FOREARM_DIR = (WR_N - EL_N) / np.linalg.norm(WR_N - EL_N)
PACK_BOX = ((-0.20, 0.20), (0.112, 0.24), (0.385, 0.70))          # mochila/tanque (x, y, z)
MISSILE_A = np.array([-0.062, -0.004, 0.715]); MISSILE_B = np.array([-0.190, -0.004, 0.905])     # eixo do míssil (base -> cauda)


def hand_zone(c, margin=0.0):
    """Luva (mão + dedos) dos dois lados: além do plano do pulso, perpendicular ao antebraço."""
    c = np.asarray(c, np.float64)
    m = np.zeros(len(c), bool)
    for sg in (1, -1):
        w = WR_N * (sg, 1, 1); d = FOREARM_DIR * (sg, 1, 1)
        m |= (c[:, 0] * sg > 0.20) & (((c - w) @ d) > -margin) & (c[:, 2] < 0.40)
    return m


def pack_zone(c):
    (x0, x1), (y0, y1), (z0, z1) = PACK_BOX
    return (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1) & (c[:, 2] > z0) & (c[:, 2] < z1)


def missile_zone(c, rad=0.085):
    """Míssil cravado no lado direito da cabeça (cilindro em torno do eixo, da base para fora)."""
    c = np.asarray(c, np.float64)
    ab = MISSILE_B - MISSILE_A; L = np.linalg.norm(ab); ab = ab / L
    t = (c - MISSILE_A) @ ab
    d = np.linalg.norm((c - MISSILE_A) - t[:, None] * ab, axis=1)
    return (t > 0.0) & (d < rad + 0.06 * np.clip(t / L, 0, 1)) & (c[:, 2] > 0.70)
