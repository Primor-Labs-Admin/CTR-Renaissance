"""Referência do kart para o piloto: lê assets_hd/kart01/runtime/kart01_rig.json quando existir;
senão mede a geometria de trabalho do kart (somente leitura); senão usa os valores assumidos do briefing.
Tudo devolvido em espaço Blender do kart (Z para cima, frente = -Y, esquerda = +X)."""
import bpy, os, json, math
import numpy as np
from mathutils import Vector, Matrix
from crashlib import ROOT, KART_RT, BLEND_DIR

RIG_JSON = os.path.join(KART_RT, 'kart01_rig.json')
READY = os.path.join(KART_RT, 'READY')
PREPARED = os.path.join(BLEND_DIR, 'kart01_prepared.blend')
WORKING = os.path.join(ROOT, 'assets_hd/kart01/working/kart01_lods.blend')


def g2b(p):
    """glTF (x, y, z) -> Blender (x, -z, y)"""
    return Vector((p[0], -p[2], p[1]))


def b2g(p):
    return [float(p[0]), float(p[2]), float(-p[1])]


def _find(d, *keys):
    """busca tolerante por chave em dict aninhado"""
    if not isinstance(d, dict):
        return None
    for k in keys:
        if k in d:
            return d[k]
    for v in d.values():
        r = _find(v, *keys) if isinstance(v, dict) else None
        if r is not None:
            return r
    return None


def kart_blend():
    if os.path.exists(PREPARED):
        return PREPARED
    if os.path.exists(WORKING):
        return WORKING
    return None


def append_kart_lod1(collection_name='REF_KART'):
    """Anexa os objetos LOD1 do kart numa coleção de referência. Devolve dict peça->objeto."""
    path = kart_blend()
    col = bpy.data.collections.new(collection_name)
    bpy.context.scene.collection.children.link(col)
    out = {}
    if not path:
        return col, out, None
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        names = [n for n in src.objects if 'lod1' in n.lower()]
        dst.objects = names
    for o in dst.objects:
        if o is None:
            continue
        col.objects.link(o)
        part = o.name.lower().replace('.lod1', '').replace('_lod1', '').replace('kart01_', '')
        out[part] = o
        o.name = 'REF_' + o.name
    return col, out, path


def measure_from_objects(parts):
    """Mede volante, assento e piso a partir da geometria (fallback / conferência)."""
    from mathutils.bvhtree import BVHTree
    info = {}
    sw = parts.get('steering_wheel')
    body = parts.get('body')
    dg = bpy.context.evaluated_depsgraph_get()
    if sw:
        co = np.array([sw.matrix_world @ v.co for v in sw.data.vertices])
        # o aro é a parte mais distante do eixo: ajusta plano pelos pontos mais externos
        c = co.mean(0)
        _, _, vt = np.linalg.svd(co - c)
        n = vt[2]
        for _ in range(3):
            rad = np.linalg.norm((co - c) - np.outer((co - c) @ n, n), axis=1)
            rim = co[rad > rad.max() * 0.80]
            c = (rim.min(0) + rim.max(0)) / 2
            _, _, vt = np.linalg.svd(rim - rim.mean(0))
            n = vt[2]
        if n[1] > 0:
            n = -n                       # normal do volante apontando para a frente/baixo; eixo "para o piloto" = -n
        rad = np.linalg.norm((rim - c) - np.outer((rim - c) @ n, n), axis=1)
        info['wheel_center'] = Vector(c); info['wheel_axis'] = Vector(-n).normalized()      # aponta para o piloto
        info['wheel_radius_outer'] = float(rad.max()); info['wheel_radius_inner'] = float(rad.min())
        info['wheel_origin'] = sw.matrix_world.translation.copy()
    if body:
        bvh = BVHTree.FromObject(body, dg)
        def down(x, y):
            h = bvh.ray_cast(Vector((x, y, 2.0)), Vector((0, 0, -1)))
            return h[0].z if h[0] else None
        def back(x, z, y0=-0.05):
            h = bvh.ray_cast(Vector((x, y0, z)), Vector((0, 1, 0)))
            return h[0].y if h[0] else None
        info['bvh'] = bvh
        info['down'] = down; info['back'] = back
    return info


def load():
    """Devolve dict com: source, hip, grips{l,r}, pedals{l,r}, wheel_center, wheel_axis, raw."""
    k = {'source': 'assumido', 'raw': None, 'ready': os.path.exists(READY)}
    k['hip'] = g2b([0, 0.33, -0.30]); k['grip_l'] = g2b([0.17, 0.62, 0.30]); k['grip_r'] = g2b([-0.17, 0.62, 0.30])
    k['pedal_l'] = g2b([0.13, 0.22, 0.85]); k['pedal_r'] = g2b([-0.13, 0.22, 0.85])
    if os.path.exists(RIG_JSON):
        raw = json.load(open(RIG_JSON))
        k['raw'] = raw; k['source'] = 'kart01_rig.json'
        def vec(*keys):
            v = _find(raw, *keys)
            if isinstance(v, dict):
                v = v.get('position') or v.get('pos') or v.get('point') or v.get('gltf')
            return g2b(v) if isinstance(v, (list, tuple)) and len(v) == 3 else None
        for name, keys in (('hip', ('hip_point', 'hip', 'seat_hip_point')), ('grip_l', ('grip_l', 'grip_left', 'hand_grip_l')), ('grip_r', ('grip_r', 'grip_right', 'hand_grip_r')),
                           ('pedal_l', ('pedal_l', 'pedal_left', 'foot_l', 'footrest_l')), ('pedal_r', ('pedal_r', 'pedal_right', 'foot_r', 'footrest_r')),
                           ('wheel_center', ('steering_pivot', 'steering_wheel_pivot', 'wheel_center', 'steering_center')), ('wheel_axis_raw', ('steering_axis', 'column_axis'))):
            v = vec(*keys)
            if v is not None:
                k[name] = v
    return k
