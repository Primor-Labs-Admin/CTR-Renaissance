"""Parte 2 — LODs por decimação ponderada (grupo de vértices de importância), preservando UVs.
Entrada: blender/polar_master.blend  Saída: blender/polar_lods.blend (MASTER + LOD0..3) + working/lods_report.json"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from polarlib import *

TARGETS = {'LOD0': 90000, 'LOD1': 40000, 'LOD2': 15000, 'LOD3': 5600}
HAND_SHARE = {'LOD0': 0.10, 'LOD1': 0.12, 'LOD2': 0.14, 'LOD3': 0.15}   # fração de triângulos nas mãos

open_blend(os.path.join(BLEND_DIR, 'polar_master.blend'))
ob = bpy.data.objects['polar_MASTER']; me = ob.data
co, tv, tl, uv = tri_arrays(me)
nv = len(co)


def hand_mask(c):
    return hand_zone(c)


def regions(c):
    r = np.zeros(len(c), int)
    r[head_zone(c)] = 1
    r[hand_mask(c)] = 2
    r[c[:, 2] < 0.12] = 3
    return r


# ---- importância por vértice (1 = preservar mais)
I = np.full(nv, 0.0)
head = head_zone(co)
I[head] = 0.5
face = head & (co[:, 1] < 0.0) & (co[:, 2] < 0.84) & (np.abs(co[:, 0]) < 0.13)
I[face] = 1.0
I[head & (co[:, 2] > 0.83) & (np.abs(co[:, 0]) > 0.085)] = 0.8      # orelhas
I[hand_mask(co)] = 1.0                    # luvas, dedos e garras
I[co[:, 2] < 0.12] = 0.35                 # tênis
# articulações: ombros/axilas, cotovelos, virilha e joelhos mantêm mais laços para dobrar sem facetar
ax_ = np.abs(co[:, 0])
jm = lambda p, r: np.linalg.norm(np.stack([ax_, co[:, 1], co[:, 2]], 1) - np.array(p), axis=1) < r
I[jm((0.21, 0.12, 0.545), 0.075) & ~head] = np.maximum(I[jm((0.21, 0.12, 0.545), 0.075) & ~head], 0.45)
I[jm((0.272, 0.105, 0.482), 0.07)] = np.maximum(I[jm((0.272, 0.105, 0.482), 0.07)], 0.45)
I[jm((0.095, 0.085, 0.265), 0.08)] = np.maximum(I[jm((0.095, 0.085, 0.265), 0.08)], 0.4)
I[jm((0.105, 0.075, 0.165), 0.07)] = np.maximum(I[jm((0.105, 0.075, 0.165), 0.07)], 0.4)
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


for name, target in TARGETS.items():
    lo, hi = -5.0, 1.0          # log10 do fator
    best = None
    for it in range(7):
        mid = (lo + hi) / 2
        o2, share, nt = decimate(target, 10 ** mid)
        err = share[2] - HAND_SHARE[name]
        if best is None or abs(err) < abs(best[1]):
            if best:
                bpy.data.meshes.remove(best[0].data)
            best = (o2, err, share, nt, 10 ** mid)
        else:
            bpy.data.meshes.remove(o2.data)
        if err > 0:
            hi = mid
        else:
            lo = mid
        if abs(err) < 0.006:
            break
    o2, err, share, nt, fac = best
    o2.name = f'polar_{name}'; o2.data.name = f'polar_{name}'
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
save_blend(os.path.join(BLEND_DIR, 'polar_lods.blend'))
