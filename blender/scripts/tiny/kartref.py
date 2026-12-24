"""Referência do kart para o piloto Tiny.
Lê um kart_rig.json (chaves do kart01_rig.json: wheels.*.center/radius, steering_wheel.center/axis/radius/tube_radius/grip_*.pos,
seat.hip_point, pedals.l/r) e importa a geometria LOD1 do kart a partir do GLB de runtime que fica ao lado do JSON
(<prefixo>_lod1.glb, nós body / steering_wheel / wheel_*). Nada do kart é alterado.
Tudo devolvido em espaço Blender do kart (Z para cima, frente = -Y, esquerda = +X)."""
import bpy, os, json, math
import numpy as np
from mathutils import Vector, Matrix
from tinylib import ROOT

DEFAULT_JSON = os.path.join(ROOT, 'assets_hd/kart01/runtime/kart01_rig.json')
FINAL_JSON = os.path.join(ROOT, 'assets_hd/kart_tiny/runtime/kart_tiny_rig.json')


def g2b(p):
    """glTF (x, y, z) -> Blender (x, -z, y)"""
    return Vector((p[0], -p[2], p[1]))


def b2g(p):
    return [float(p[0]), float(p[2]), float(-p[1])]


def resolve(path=None):
    """Caminho absoluto do kart_rig.json a usar: argumento > variável KART_RIG_JSON > kart01 (provisório)."""
    p = path or os.environ.get('KART_RIG_JSON') or DEFAULT_JSON
    if not os.path.isabs(p):
        p = os.path.join(ROOT, p)
    p = os.path.abspath(p)
    assert os.path.exists(p), f'kart_rig.json não encontrado: {p}'
    return p


def source_label(path):
    name = os.path.basename(path).replace('_rig.json', '')
    if os.path.abspath(path) == os.path.abspath(DEFAULT_JSON):
        return 'kart01 provisório'
    return name


def load(path=None):
    """Devolve dict com as medidas do kart em espaço Blender."""
    path = resolve(path)
    raw = json.load(open(path))
    sw = raw['steering_wheel']; seat = raw['seat']
    ax = g2b(sw['axis']).normalized()
    if ax.y < 0:                     # o eixo deve apontar para o piloto (para trás = +Y no Blender)
        ax = -ax
    k = {'path': path, 'rel': os.path.relpath(path, ROOT), 'source': source_label(path), 'raw': raw,
         'prefix': os.path.basename(path).replace('_rig.json', ''),
         'ready': os.path.exists(os.path.join(os.path.dirname(path), 'READY')),
         'wheel_center': g2b(sw['center']), 'wheel_axis': ax, 'wheel_radius': float(sw['radius']), 'tube_radius': float(sw.get('tube_radius', 0.02)),
         'grip_l': g2b(sw['grip_l']['pos']), 'grip_r': g2b(sw['grip_r']['pos']),
         'hip': g2b(seat['hip_point']), 'seat': seat,
         'pedal_l': g2b(raw['pedals']['l']), 'pedal_r': g2b(raw['pedals']['r']),
         'wheels': {n: {'center': g2b(w['center']), 'radius': float(w['radius']), 'width': float(w.get('width', 0.2))} for n, w in raw['wheels'].items()},
         'length': float(raw.get('length', 2.0))}
    return k


def append_kart_lod1(k, collection_name='REF_KART'):
    """Importa <prefixo>_lod1.glb numa coleção de referência. Devolve (coleção, dict peça->objeto, caminho do GLB)."""
    col = bpy.data.collections.new(collection_name)
    bpy.context.scene.collection.children.link(col)
    glb = os.path.join(os.path.dirname(k['path']), k['prefix'] + '_lod1.glb')
    out = {}
    if not os.path.exists(glb):
        return col, out, None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    # textura do kart (só para as pré-visualizações)
    tex = os.path.join(os.path.dirname(os.path.dirname(k['path'])), 'textures', k['prefix'] + '_basecolor.jpg')
    mat = None
    if os.path.exists(tex):
        from tinylib import textured_material
        mat = textured_material('REF_kart', bpy.data.images.load(tex))
    for o in new:
        mw = o.matrix_world.copy()
        for c in list(o.users_collection):
            c.objects.unlink(o)
        if o.type != 'MESH':
            bpy.data.objects.remove(o)
            continue
        col.objects.link(o)
        o.parent = None; o.matrix_world = mw
        out[o.name.split('.')[0]] = o
        o.name = 'REF_' + o.name
        if mat:
            o.data.materials.clear(); o.data.materials.append(mat)
    return col, out, glb


def measure_from_objects(parts):
    """Raios sobre a carroceria (perfil do assento/encosto/assoalho), para conferir e completar o JSON."""
    from mathutils.bvhtree import BVHTree
    info = {}
    body = parts.get('body')
    if body:
        bpy.context.view_layer.update()
        bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
        mw = body.matrix_world; imw = mw.inverted()
        def down(x, y, z0=2.0):
            h = bvh.ray_cast(imw @ Vector((x, y, z0)), Vector((0, 0, -1)))
            return (mw @ h[0]).z if h[0] else None
        def back(x, z, y0=-0.05):
            h = bvh.ray_cast(imw @ Vector((x, y0, z)), Vector((0, 1, 0)))
            return (mw @ h[0]).y if h[0] else None
        info['bvh'] = bvh; info['down'] = down; info['back'] = back
    return info
