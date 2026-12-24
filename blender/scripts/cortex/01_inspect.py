"""Parte 1a — inspeção do GLB original: ilhas, bordas, degenerados, simetria, UV. Gera JSON + renders."""
import faulthandler; faulthandler.enable()
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from cortexlib import *

reset()
ob = import_original()
me = ob.data
# extrai a textura original sem perdas
img = bpy.data.images[0]
img.pack() if img.packed_file is None else None
raw = img.packed_file.data
open(os.path.join(WORK, 'basecolor_orig_raw.jpg'), 'wb').write(raw)
from PIL import Image
import io
pim = Image.open(io.BytesIO(raw)).convert('RGB')
pim.save(os.path.join(WORK, 'basecolor_orig.png'))
tex = np.asarray(pim).astype(np.float32) / 255.0

co, tv, tl, uv = tri_arrays(me)
nv = len(co)
edges = mesh_edges(me)
info = {'verts': nv, 'tris': len(tv), 'edges': len(edges)}
info['bbox_min'] = co.min(0).tolist(); info['bbox_max'] = co.max(0).tolist()

# degenerados
a, b, c = co[tv[:, 0]], co[tv[:, 1]], co[tv[:, 2]]
area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
info['degenerate_faces'] = int((area < 1e-12).sum())
info['area_total'] = float(area.sum())

# duplicados por posição (soldagem potencial)
from scipy.spatial import cKDTree
tree = kdtree(co)
for tol in (1e-6, 1e-5, 1e-4):
    q = np.unique(np.round(co.astype(np.float64) / tol).astype(np.int64), axis=0)
    info[f'unique_positions_tol_{tol:g}'] = int(len(q))

# bordas / não-manifold
bm = bmesh.new(); bm.from_mesh(me)
nb = sum(1 for e in bm.edges if len(e.link_faces) == 1)
nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
info['boundary_edges'] = nb; info['nonmanifold_edges_gt2'] = nm
bm.free()

# ilhas
ncomp, lab = vert_components(nv, edges)
info['islands'] = int(ncomp)
tri_lab = lab[tv[:, 0]]
# cor média por ilha (amostra UV no centroide do triângulo)
uvc = uv[tl].mean(1)
px = np.clip((uvc[:, 0] * tex.shape[1]).astype(int), 0, tex.shape[1] - 1)
py = np.clip(((1 - uvc[:, 1]) * tex.shape[0]).astype(int), 0, tex.shape[0] - 1)
tcol = tex[py, px]
isl = []
for i in range(ncomp):
    vm = lab == i; tm = tri_lab == i
    if not tm.any():
        info['loose_vert_components'] = info.get('loose_vert_components', 0) + 1
        continue
    p = co[vm]
    w = area[tm]
    isl.append({'id': i, 'verts': int(vm.sum()), 'tris': int(tm.sum()),
                'min': np.round(p.min(0), 4).tolist(), 'max': np.round(p.max(0), 4).tolist(),
                'cen': np.round(p.mean(0), 4).tolist(), 'area': float(w.sum()),
                'color': np.round((tcol[tm] * w[:, None]).sum(0) / max(w.sum(), 1e-12), 3).tolist(),
                'uvmin': np.round(uv[tl[tm]].reshape(-1, 2).min(0), 4).tolist(), 'uvmax': np.round(uv[tl[tm]].reshape(-1, 2).max(0), 4).tolist()})
isl.sort(key=lambda d: -d['verts'])
info['island_list'] = isl
# simetria: fração de vértices com espelho próximo
mir = co * np.array([-1, 1, 1], np.float32)
d, _ = tree.query(mir)
info['symmetry_mean_mirror_dist'] = float(d.mean()); info['symmetry_frac_lt_5mm'] = float((d < 0.005).mean())
# UV
info['uv_min'] = uv.min(0).tolist(); info['uv_max'] = uv.max(0).tolist()
uva = uv[tl]
uarea = 0.5 * np.abs((uva[:, 1, 0] - uva[:, 0, 0]) * (uva[:, 2, 1] - uva[:, 0, 1]) - (uva[:, 2, 0] - uva[:, 0, 0]) * (uva[:, 1, 1] - uva[:, 0, 1]))
info['uv_area_sum'] = float(uarea.sum())
# costuras UV: nº de vértices com >1 uv
order = np.lexsort((uv[:, 1], uv[:, 0], np.empty(0) if False else mesh_arrays(me)[1]))
lvs = mesh_arrays(me)[1]
key = np.stack([lvs.astype(np.float64), np.round(uv[:, 0] * 65536), np.round(uv[:, 1] * 65536)], 1)
uniq = np.unique(key, axis=0)
info['unique_vertex_uv_pairs'] = int(len(uniq))
json.dump(info, open(os.path.join(WORK, 'inspect_original.json'), 'w'), indent=1)
print('INFO', {k: v for k, v in info.items() if k != 'island_list'})
for d_ in isl[:92]:
    print(d_['id'], d_['verts'], d_['tris'], d_['min'], d_['max'], d_['color'])

# ---- renders: texturizado + mapa de ilhas
rng = np.random.default_rng(7)
pal = rng.uniform(0.15, 1.0, (ncomp, 3))
set_color_attr(me, 'island_col', pal[lab])
mat_t = me.materials[0]
mat_i = bpy.data.materials.new('islands'); mat_i.use_nodes = True
nt = mat_i.node_tree; bs = nt.nodes['Principled BSDF']
ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'island_col'
nt.links.new(ca.outputs[0], bs.inputs['Base Color']); bs.inputs['Roughness'].default_value = 0.8
me.materials.append(mat_i)
setup_render((800, 900))
add_lights()
cen = (0, 0, float((co[:, 2].min() + co[:, 2].max()) / 2))
views = [('front', 0, 5), ('fl', 45, 15), ('left', 90, 5), ('back', 180, 5), ('br', 225, 15), ('right', 270, 5), ('top', 0, 85), ('bottom', 0, -80)]
cams = {n: view_cam(n, cen, 3.2, az, el, lens=85) for n, az, el in views}
for mode, mi in (('tex', 0), ('isl', 1)):
    me.polygons.foreach_set('material_index', np.full(len(me.polygons), mi, np.int32)); me.update()
    ps = []
    for n, _, _ in views:
        p = f'{TMP}/insp_{mode}_{n}.png'; render_to(p, cams[n]); ps.append(p)
    montage(ps, f'{EVID}/01_original_{mode}.jpg', cols=4, labels=[v[0] for v in views])
