"""Checagem objetiva de interseções personagem x kart em todas as animações bakeadas.
Para cada clipe/quadro amostrado: pares de triângulos que se cruzam (BVH overlap) agrupados por peça do kart e osso dominante.
Uso: 09c_collide.py [-- clip1,clip2]   Saída: working/collision_report.json"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from cortexlib import *
from mathutils.bvhtree import BVHTree
open_blend(os.path.join(BLEND_DIR, 'cortex_anim.blend'))
rig = bpy.data.objects['cortex_rig']
ob = bpy.data.objects['cortex_LOD2']
AINFO = json.load(open(os.path.join(WORK, 'anim_info.json')))['clips']
only = args()[0].split(',') if args() else None
dg = bpy.context.evaluated_depsgraph_get()
kparts = {o.name.replace('REF_', '').split('.')[0]: o for o in bpy.data.collections['REF_KART'].objects if o.type == 'MESH'}
wheel = bpy.data.objects['CTRL_wheel']
# osso dominante por triângulo
me = ob.data; me.calc_loop_triangles()
gn = [g.name for g in ob.vertex_groups]
dom = []
for v in me.vertices:
    b = max(v.groups, key=lambda g: g.weight) if v.groups else None
    dom.append(gn[b.group] if b else '?')
tris = [tuple(t.vertices) for t in me.loop_triangles]
rep = {}
for name, inf in AINFO.items():
    if name.startswith('stand') or (only and name not in only):
        continue
    rig.animation_data.action = bpy.data.actions[name]
    nk = inf['keys']
    frames = sorted(set([0] if nk == 1 else [int(round(i * (nk - 1) / 7)) for i in range(8)]))
    worst = {}; depth = {}
    for f in frames:
        bpy.context.scene.frame_set(f)
        ang = inf['wheel_deg'][min(f, len(inf['wheel_deg']) - 1)]
        wheel.matrix_world = Matrix([list(r) for r in wheel['rest_matrix']]) @ Matrix.Rotation(math.radians(ang), 4, 'Z')
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg); m2 = ev.to_mesh()
        verts = [ev.matrix_world @ v.co for v in m2.vertices]
        bc = BVHTree.FromPolygons(verts, tris)
        ev.to_mesh_clear()
        cnt = {}
        for pn, ko in kparts.items():
            kev = ko.evaluated_get(dg); km = kev.to_mesh(); km.calc_loop_triangles()
            kv = [kev.matrix_world @ v.co for v in km.vertices]; kt = [tuple(t.vertices) for t in km.loop_triangles]
            bk = BVHTree.FromPolygons(kv, kt)
            kev.to_mesh_clear()
            # profundidade de penetração: vértices do personagem "atrás" da superfície mais próxima do kart (normal para fora)
            for vi, pv in enumerate(verts):
                loc, nor, _i, dist = bk.find_nearest(pv, 0.05)
                if loc is not None and (pv - loc).dot(nor) < 0 and dist > depth.get(pn + ':' + dom[vi], (0, 0))[0]:
                    depth[pn + ':' + dom[vi]] = (dist, f)
            for ci, ki in bc.overlap(bk):
                b = dom[tris[ci][0]]
                key = f'{pn}:{b}'
                cnt[key] = cnt.get(key, 0) + 1
        for k_, v_ in cnt.items():
            if v_ > worst.get(k_, (0, 0))[0]:
                worst[k_] = (v_, f)
    rep[name] = {k_: {'pairs': v_[0], 'frame': v_[1]} for k_, v_ in sorted(worst.items(), key=lambda x: -x[1][0])}
    rep[name]['_depth_mm'] = {k_: {'mm': round(v_[0] * 1000, 1), 'frame': v_[1]} for k_, v_ in sorted(depth.items(), key=lambda x: -x[1][0])}
    print('DEPTHmm', name, ' '.join(f'{k_}={v_[0]*1000:.1f}@{v_[1]}' for k_, v_ in sorted(depth.items(), key=lambda x: -x[1][0])[:12]), flush=True)
    print('COLL', name, ' '.join(f'{k_}={v_[0]}@{v_[1]}' for k_, v_ in sorted(worst.items(), key=lambda x: -x[1][0])[:14]), flush=True)
json.dump(rep, open(os.path.join(WORK, 'collision_report.json'), 'w'), indent=1)
