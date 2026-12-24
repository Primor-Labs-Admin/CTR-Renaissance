"""Parte 2 — LODs por decimação ponderada (grupo de vértices de importância), preservando UVs.
Entrada: blender/coco_master.blend  Saída: blender/coco_lods.blend (MASTER + LOD0..3) + working/lods_report.json"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from cocolib import *

TARGETS = {'LOD0': 90000, 'LOD1': 40000, 'LOD2': 15000, 'LOD3': 5600}
HAND_SHARE = {'LOD0': 0.12, 'LOD1': 0.125, 'LOD2': 0.13, 'LOD3': 0.14}

open_blend(os.path.join(BLEND_DIR, 'coco_master.blend'))
ob = bpy.data.objects['coco_MASTER']; me = ob.data
co, tv, tl, uv = tri_arrays(me)
nv = len(co)


def hand_mask(c):
    # braço em A a ~45°: mão = além do punho (0.245, ., 0.405) ao longo do eixo do braço
    return ((np.abs(c[:, 0]) - 0.245) * 0.68 + (0.405 - c[:, 2]) * 0.73 > -0.012) & (np.abs(c[:, 0]) > 0.19)


def regions(c):
    r = np.zeros(len(c), int)
    r[c[:, 2] > 0.565] = 1
    r[hand_mask(c)] = 2
    r[c[:, 2] < 0.15] = 3
    return r


# ---- importância por vértice (1 = preservar mais)
I = np.full(nv, 0.0)
head = co[:, 2] > 0.565
I[head] = 0.5
face = head & (co[:, 1] < 0.0) & (co[:, 2] < 0.80) & (np.abs(co[:, 0]) < 0.14)
I[head & (co[:, 2] > 0.76) & (np.abs(co[:, 0]) > 0.10) & (co[:, 1] < 0.09)] = 0.8      # orelhas
I[head & (co[:, 0] > 0.0) & (co[:, 0] < 0.12) & (co[:, 1] < -0.02) & (co[:, 2] > 0.74) & (co[:, 2] < 0.84)] = 0.9   # flor
I[face] = 1.0
I[hand_mask(co)] = 0.40                   # luvas e dedos (já densos no original)
I[co[:, 2] < 0.15] = 0.12                 # tênis
# costuras UV (vértices com mais de um UV) ganham proteção extra
lv = mesh_arrays(me)[1]
key = np.round(uv * 8192).astype(np.int64)
k = key[:, 0] * 100003 + key[:, 1]
order = np.lexsort((k, lv))
lvs, ks = lv[order], k[order]
diff = (lvs[1:] == lvs[:-1]) & (ks[1:] != ks[:-1])
seam = np.zeros(nv, bool); seam[lvs[1:][diff]] = True
I[seam] = np.minimum(1.0, I[seam] + 0.3)
set_float_attr(me, 'importance', I)
set_int_attr(me, 'uv_seam', seam.astype(np.int32))
vg = ob.vertex_groups.new(name='dec')
w = 1 - 0.95 * I
for val in np.unique(w):
    vg.add(np.nonzero(w == val)[0].tolist(), float(val), 'REPLACE')

rep = {'master': {'tris': len(tv), 'verts': nv, 'uv_seam_verts': int(seam.sum())}}


def decimate(target, fac):
    o2 = ob.copy(); o2.data = me.copy(); bpy.context.scene.collection.objects.link(o2)
    m = o2.modifiers.new('d', 'DECIMATE'); m.ratio = target / len(tv); m.vertex_group = 'dec'; m.vertex_group_factor = fac
    m.use_collapse_triangulate = True
    activate(o2); bpy.ops.object.modifier_apply(modifier='d')
    c2, tv2, _, _ = tri_arrays(o2.data)
    r = regions(c2); t2 = np.bincount(r[tv2[:, 0]], minlength=4)
    return o2, t2 / t2.sum(), len(tv2)


# Fator do grupo de importância fixo por LOD (escolhido por varredura: a busca binária do Cortex é instável aqui,
# porque a resposta do decimador ao fator não é monotônica). SCAN=1 imprime a varredura.
FACTOR = {'LOD0': 2.5e-4, 'LOD1': 1e-3, 'LOD2': 6e-3, 'LOD3': 3e-2}
if os.environ.get('SCAN'):
    for name in ('LOD0', 'LOD2', 'LOD3'):
        for e in (-4, -3.5, -3, -2.5, -2):
            o2, share, nt = decimate(TARGETS[name], 10 ** e)
            print('LODSCAN', name, e, [round(float(x), 3) for x in share], flush=True)
            bpy.data.meshes.remove(o2.data)
    sys.exit(0)
for name, target in TARGETS.items():
    o2, share, nt = decimate(target, FACTOR[name])
    best = (o2, 0.0, share, nt, FACTOR[name])
    o2, err, share, nt, fac = best
    o2.name = f'coco_{name}'; o2.data.name = f'coco_{name}'
    o2.vertex_groups.clear()
    col = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(col)
    for c_ in o2.users_collection:
        c_.objects.unlink(o2)
    col.objects.link(o2)
    # limpeza pós-decimação: degenerados, normais suaves
    bm = bmesh.new(); bm.from_mesh(o2.data)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-7)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    nb = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(o2.data); bm.free()
    c2, tv2, tl2, uv2 = tri_arrays(o2.data)
    rep[name] = {'tris': len(tv2), 'verts': len(c2), 'vertex_group_factor': fac, 'non_manifold_edges': nb,
                 'share_body_head_hands_feet': [round(float(x), 3) for x in share]}
    print(name, rep[name], flush=True)

ob.vertex_groups.clear()
json.dump(rep, open(os.path.join(WORK, 'lods_report.json'), 'w'), indent=1)
save_blend(os.path.join(BLEND_DIR, 'coco_lods.blend'))
