"""Referência do kart para o piloto. Lê um kart_rig.json com as chaves do kart01_rig.json
(steering_wheel.center/axis/radius/tube_radius/grip_l.pos/grip_r.pos, seat.hip_point, pedals.l/r, footrest_plane...)
e importa o GLB LOD1 que fica no mesmo diretório (<prefixo>_rig.json -> <prefixo>_lod1.glb) como coleção REF_KART.

O caminho vem da variável de ambiente KART_RIG (o run_pipeline.sh a preenche com o 2º argumento);
padrão: assets_hd/kart_dingo/runtime/kart_dingo_rig.json se existir junto com READY; senão o kart01 (PROVISÓRIO).
Tudo é devolvido em espaço Blender do kart (Z para cima, frente = -Y, esquerda = +X)."""
import bpy, os, json
import numpy as np
from mathutils import Vector, Matrix
from dingolib import ROOT

FALLBACK_JSON = os.path.join(ROOT, 'assets_hd/kart01/runtime/kart01_rig.json')
OWN_JSON = os.path.join(ROOT, 'assets_hd/kart_dingo/runtime/kart_dingo_rig.json')


def default_json():
    """Kart próprio do Dingodile se estiver pronto (rig.json + READY); senão o kart01 (provisório)."""
    if os.path.exists(OWN_JSON) and os.path.exists(os.path.join(os.path.dirname(OWN_JSON), 'READY')):
        return OWN_JSON
    return FALLBACK_JSON


def rig_json_path():
    p = os.environ.get('KART_RIG') or default_json()
    return os.path.abspath(p if os.path.isabs(p) else os.path.join(ROOT, p))


def g2b(p):
    """glTF (x, y, z) -> Blender (x, -z, y)"""
    return Vector((p[0], -p[2], p[1]))


def b2g(p):
    return [float(p[0]), float(p[2]), float(-p[1])]


def source_label(path=None):
    path = path or rig_json_path()
    name = os.path.basename(path)
    return 'kart01 provisório' if name.startswith('kart01') else name.replace('_rig.json', '')


def load(path=None):
    path = path or rig_json_path()
    raw = json.load(open(path))
    sw = raw['steering_wheel']; seat = raw['seat']; ped = raw.get('pedals', {})
    ax = g2b(sw['axis']).normalized()
    if ax.y < 0:
        ax = -ax                                   # eixo da coluna apontando para o piloto (trás/cima)
    k = {'path': path, 'source': source_label(path), 'raw': raw,
         'wheel_center': g2b(sw['center']), 'wheel_axis': ax, 'wheel_radius': float(sw['radius']), 'tube_radius': float(sw['tube_radius']),
         'grip_l': g2b(sw['grip_l']['pos']), 'grip_r': g2b(sw['grip_r']['pos']),
         'hip': g2b(seat['hip_point']), 'seat_z': float(seat.get('seat_plane_y', seat['hip_point'][1] - 0.09)),
         'backrest_point': g2b(seat['backrest_point']) if 'backrest_point' in seat else None,
         'backrest_top_z': float(seat.get('backrest_top_y', 0.7)),
         'pedal_l': g2b(ped['l']) if 'l' in ped else None, 'pedal_r': g2b(ped['r']) if 'r' in ped else None,
         'pedal_n_l': g2b(ped['normal_l']) if 'normal_l' in ped else None,
         'floor_z': float(raw.get('footrest_plane', {}).get('y', 0.117)),
         'floor_y_range': (-float(raw.get('footrest_plane', {}).get('z_max', 0.39)), -float(raw.get('footrest_plane', {}).get('z_min', 0.055)))}
    return k


def lod1_glb(path=None):
    path = path or rig_json_path()
    p = path.replace('_rig.json', '_lod1.glb')
    return p if os.path.exists(p) else None


def append_kart_lod1(collection_name='REF_KART'):
    """Importa o GLB LOD1 do kart numa coleção de referência. Devolve (coleção, dict peça->objeto, caminho)."""
    col = bpy.data.collections.new(collection_name)
    bpy.context.scene.collection.children.link(col)
    out = {}
    path = lod1_glb()
    if not path:
        return col, out, None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    for o in new:
        if o.type != 'MESH':
            continue
        mw = o.matrix_world.copy()
        o.parent = None; o.matrix_world = mw
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
        out[o.name.split('.')[0]] = o
        o.name = f'REF_{o.name.split(".")[0]}.LOD1'
    for o in new:
        if o.type != 'MESH':
            bpy.data.objects.remove(o)
    return col, out, path


def body_probes(parts):
    """Funções de raycast na carroceria (para conferir assento/assoalho)."""
    from mathutils.bvhtree import BVHTree
    body = parts.get('body')
    if not body:
        return {}
    bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    mw = body.matrix_world

    def down(x, y, z0=2.0):
        h = bvh.ray_cast(mw.inverted() @ Vector((x, y, z0)), mw.inverted().to_3x3() @ Vector((0, 0, -1)))
        return (mw @ h[0]).z if h[0] else None

    def back(x, z, y0=-0.05):
        h = bvh.ray_cast(mw.inverted() @ Vector((x, y0, z)), mw.inverted().to_3x3() @ Vector((0, 1, 0)))
        return (mw @ h[0]).y if h[0] else None
    return {'down': down, 'back': back}
