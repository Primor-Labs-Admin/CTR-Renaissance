"""Etapa 04: gera LOD0..LOD3 a partir do MASTER com orçamento por peça (decimate collapse, UVs preservadas).
Saída: working/kart01_lods.blend (coleções MASTER, LOD0..LOD3) + working/lods_info.json
"""
import bpy, bmesh, sys, os, json, math, time
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from kartlib import *
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc
T0 = time.time()
def log(*a): print(f'[{time.time() - T0:6.1f}s]', *a, flush=True)

# orçamento de triângulos por peça e por LOD
# (BUDGET vem de kartcfg.py: depende do kart)
SHARP = {'LOD0': 50, 'LOD1': 50, 'LOD2': 60, 'LOD3': 75}
# componentes soltas do corpo menores que isto (diagonal do bbox, unidades do kart) são descartadas no LOD
DROP_DIAG = {'LOD0': 0.0, 'LOD1': 0.0, 'LOD2': 0.03, 'LOD3': 0.06}

bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f'{NAME}_master.blend'))
master = {o.name: o for o in bpy.data.collections['MASTER'].objects}
info = {}


def bkey(name):
    return 'wheel_' + name[6] if name.startswith('wheel_') else name


def apply_mod(o, name):
    bpy.context.view_layer.objects.active = o
    with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
        bpy.ops.object.modifier_apply(modifier=name)




# fração do orçamento de vértices que pode ficar sobre costuras de UV
SEAM_FRACTION = {'LOD0': 0.30, 'LOD1': 0.30, 'LOD2': 0.32, 'LOD3': 0.35}
VG_FACTOR = 1.0
ANCHOR_S = {'LOD0': 0.05, 'LOD1': 0.08, 'LOD2': 0.13, 'LOD3': 0.22}
PRE = {'LOD0': 0.72, 'LOD1': 0.62, 'LOD2': 0.55, 'LOD3': 0.72}   # fração do orçamento usada na decimação; o resto vai para o refino de UV
ERR_CAP = {'LOD0': 0.03, 'LOD1': 0.045, 'LOD2': 0.08, 'LOD3': 0.06}   # erro máximo (UV) considerado legítimo no refino
TAU_MIN = 1.0             # erro de textura (texels a 4096) abaixo do qual uma aresta nunca é refinada
UV_TRUST = 0.01      # até aqui (41 texels) o ponto mais próximo é aceito sem desconfiar
UV_MATCH = 0.03      # correção máxima aceita na reprojeção de UV (unidades de UV)
W_LOCK = float(os.environ.get('KART_W_LOCK', '0.002'))


def seam_verts(bm):
    """Índices dos vértices sobre costuras de UV (ou bordas abertas) numa malha soldada."""
    uvl = bm.loops.layers.uv.active
    out = set(); nseam = 0
    for e in bm.edges:
        ll = e.link_loops
        if len(ll) != 2:
            out.update(v.index for v in e.verts); continue
        uvs = [{l.vert: l[uvl].uv, l.link_loop_next.vert: l.link_loop_next[uvl].uv} for l in ll]
        v0, v1 = e.verts
        if (uvs[0][v0] - uvs[1][v0]).length > 1e-6 or (uvs[0][v1] - uvs[1][v1]).length > 1e-6:
            out.add(v0.index); out.add(v1.index); nseam += 1
    return out, nseam


def build_uv_ref(src):
    """Referência do MASTER para reprojeção de UV: cartas de UV (componentes conexas em UV) e uma BVH por carta."""
    me = src.data
    co, lv, uv = mesh_arrays(me)
    tri = lv.reshape(-1, 3); tuv = uv.reshape(-1, 3, 2).astype(np.float64)
    # nós = (vértice, uv) únicos; faces ligadas por nós em comum
    k = np.c_[lv.astype(np.int64), np.round(uv * 1e6).astype(np.int64)]
    _, node = np.unique(k, axis=0, return_inverse=True)
    nt = node.reshape(-1, 3)
    lab = components(node.max() + 1, np.concatenate([nt[:, [0, 1]], nt[:, [1, 2]]]))
    chart = lab[nt[:, 0]]
    _, chart = np.unique(chart, return_inverse=True)
    ref = {'co': co, 'tri': tri, 'tuv': tuv, 'chart': chart, 'bvh': [], 'faces': []}
    ref['bvh_all'] = BVHTree.FromPolygons(co.tolist(), tri.tolist())
    for c in range(chart.max() + 1):
        fi = np.nonzero(chart == c)[0]; t = tri[fi]
        vs, inv = np.unique(t, return_inverse=True)
        ref['bvh'].append(BVHTree.FromPolygons(co[vs].tolist(), inv.reshape(-1, 3).tolist()))
        ref['faces'].append(fi)
    return ref


def ref_uv(ref, gi, p):
    t = ref['tri'][gi]; co = ref['co']
    w = poly_3d_calc([Vector(co[t[0]]), Vector(co[t[1]]), Vector(co[t[2]])], p)
    u = ref['tuv'][gi]
    return Vector((w[0] * u[0][0] + w[1] * u[1][0] + w[2] * u[2][0], w[0] * u[0][1] + w[1] * u[1][1] + w[2] * u[2][1]))


def chart_lookup(ref, ch, p, hint, max_uv):
    """UV do MASTER no ponto p dentro da carta ch. O ponto mais próximo vale se o UV for plausível (perto de hint);
    senão (cortes internos da carta, folhas sobrepostas) procura na vizinhança o ponto de UV mais parecido."""
    bvh = ref['bvh'][ch]; faces = ref['faces'][ch]
    pos, nrm, fi, d = bvh.find_nearest(p)
    u = ref_uv(ref, faces[fi], pos); e = (u - hint).length
    if e <= UV_TRUST: return pos, u
    best = (e, pos, u)
    for pos2, nrm2, fi2, d2 in bvh.find_nearest_range(p, max(2.0 * d, 0.004)):
        u2 = ref_uv(ref, faces[fi2], pos2); e2 = (u2 - hint).length
        if e2 < best[0]: best = (e2, pos2, u2)
    if best[0] > max_uv: return None
    return best[1], best[2]


def reproject_uvs(bm, ref):
    """O decimate interpola o UV ao longo da aresta colapsada mas põe o vértice noutro ponto: o erro acumula e a
    textura entorta. Aqui cada canto de face recebe o UV exato do MASTER (ponto mais próximo na mesma carta)."""
    uvl = bm.loops.layers.uv.active
    chl = bm.faces.layers.int.get('chart') or bm.faces.layers.int.new('chart')
    cache = {}; st = {'faces_kept_old_uv': 0, 'corners_kept_old_uv': 0}
    corr = []
    bm.verts.index_update()
    for f in bm.faces:
        c = f.calc_center_median()
        uvc = Vector((0, 0))
        for l in f.loops: uvc += l[uvl].uv
        uvc /= len(f.loops)
        hit = ref['bvh_all'].find_nearest(c)
        ch = None
        if hit[0] is not None:
            if (ref_uv(ref, hit[2], hit[0]) - uvc).length < UV_MATCH:
                ch = ref['chart'][hit[2]]
            else:
                best = UV_MATCH
                for pos, nrm, gi, d in ref['bvh_all'].find_nearest_range(c, max(2.5 * hit[3], 0.006)):
                    e = (ref_uv(ref, gi, pos) - uvc).length
                    if e < best: best = e; ch = ref['chart'][gi]
        if ch is None:
            f[chl] = -1; st['faces_kept_old_uv'] += 1; continue
        ch = int(ch); f[chl] = ch
        for l in f.loops:
            old = l[uvl].uv
            key = (l.vert.index, ch, round(old.x, 5), round(old.y, 5))
            u = cache.get(key)
            if u is None:
                r = chart_lookup(ref, ch, l.vert.co, old, UV_MATCH * 1.5)
                u = r[1] if r else False
                cache[key] = u
            if u is False:
                st['corners_kept_old_uv'] += 1; continue
            corr.append((u - old).length); l[uvl].uv = u
    corr = np.array(corr) * 4096 if corr else np.zeros(1)
    st['uv_fix_texels_mean'] = round(float(corr.mean()), 2); st['uv_fix_texels_p99'] = round(float(np.percentile(corr, 99)), 1)
    return st


def refine_uv(bm, ref, tgt, lod):
    """Refino guiado pelo erro de textura: a fonte tem UV fortemente não-afim (até dezenas de texels em painéis
    planos), então a interpolação linear dentro de triângulos grandes entorta a pintura. Mede-se o erro no ponto
    médio de cada aresta (UV interpolado x UV do MASTER no mesmo ponto) e dividem-se as piores arestas, com o
    vértice novo sobre a superfície do MASTER e com o UV exato, até esgotar o orçamento de triângulos."""
    uvl = bm.loops.layers.uv.active; chl = bm.faces.layers.int['chart']
    st = {'uv_splits': 0}
    def measure():
        out = []
        for e in bm.edges:
            ll = e.link_loops
            if len(ll) != 2: continue
            l1, l2 = ll
            ch = l1.face[chl]
            if ch < 0 or l2.face[chl] != ch: continue
            ua = l1[uvl].uv; ub = l1.link_loop_next[uvl].uv
            if l2.vert is l1.vert: va2 = l2[uvl].uv; vb2 = l2.link_loop_next[uvl].uv
            else: vb2 = l2[uvl].uv; va2 = l2.link_loop_next[uvl].uv
            if (va2 - ua).length > 1e-6 or (vb2 - ub).length > 1e-6: continue
            m = (e.verts[0].co + e.verts[1].co) / 2
            r = chart_lookup(ref, ch, m, (ua + ub) / 2, ERR_CAP[lod])
            if r is None: continue
            pos, ut = r
            err = (ut - (ua + ub) / 2).length * 4096
            out.append((err, e, pos, ut, err * e.calc_length()))
        return out
    for it, share in enumerate((0.45, 0.6, 0.8, 1.0)):
        budget = (tgt - len(bm.faces)) // 2
        cand = measure()
        errs = np.array([c[0] for c in cand]) if cand else np.zeros(1)
        if it == 0: st['uv_err_before_p99'] = round(float(np.percentile(errs, 99)), 1); st['uv_err_before_max'] = round(float(errs.max()), 1)
        if budget <= 0: break
        cand = [c for c in cand if c[0] > TAU_MIN]
        cand.sort(key=lambda x: -x[4]); cand = cand[:max(1, int(budget * share))]
        if not cand: break
        newv = set()
        for err, e, pos, ut, pri in cand:
            ne, nv = bmesh.utils.edge_split(e, e.verts[0], 0.5)   # fica no ponto médio: a geometria não muda
            for l in nv.link_loops: l[uvl].uv = ut
            newv.add(nv)
        st['uv_splits'] += len(cand)
        # triangula à mão (o vértice novo é colinear com os vizinhos; 'beauty' escolheria diagonais degeneradas)
        queue = list({f for v in newv for f in v.link_faces})
        while queue:
            f = queue.pop()
            if len(f.verts) <= 3: continue
            vs = list(f.verts); n = len(vs); done = False
            for i, v in enumerate(vs):
                if v not in newv: continue
                others = [vs[(i + k) % n] for k in range(2, n - 1)]
                if not others: continue
                w = next((x for x in others if x in newv), others[0])
                r = bmesh.utils.face_split(f, v, w)
                queue.append(f)
                if r and r[0]: queue.append(r[0])
                done = True; break
            if not done:
                bmesh.ops.triangulate(bm, faces=[f])
    errs = np.array([c[0] for c in measure()] or [0])
    st['uv_err_after_p99'] = round(float(np.percentile(errs, 99)), 1); st['uv_err_after_max'] = round(float(errs.max()), 1)
    return st


def clean(bm):
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-12], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bmesh.ops.triangulate(bm, faces=bm.faces)


def decimate(o, ratio, vg=None, invert=False):
    mod = o.modifiers.new('dec', 'DECIMATE'); mod.decimate_type = 'COLLAPSE'
    mod.ratio = max(0.0, min(1.0, ratio)); mod.use_collapse_triangulate = True
    if vg:
        mod.vertex_group = vg; mod.invert_vertex_group = invert; mod.vertex_group_factor = VG_FACTOR
    apply_mod(o, 'dec')


def make_lod(src, name, lod, tgt, ref):
    """Decima src (objeto do MASTER) até ~tgt triângulos preservando as costuras de UV.
    Passo A: só as costuras são simplificadas (vértices internos travados por peso) -> os dois lados da
             costura colapsam juntos, a costura não sai do lugar.
    Passo B: o interior das cartas é simplificado com os vértices de costura travados."""
    o = src.copy(); o.data = src.data.copy(); o.name = f'{name}.{lod}'; o.data.name = f'{name}.{lod}'
    bpy.context.scene.collection.objects.link(o)
    me = o.data
    if me.has_custom_normals:
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bm = bmesh.new(); bm.from_mesh(me)
    if DROP_DIAG[lod] > 0 and name == 'body':
        seen = set(); kill = []
        for v in bm.verts:
            if v in seen: continue
            st = [v]; seen.add(v); cv = [v]
            while st:
                x = st.pop()
                for e in x.link_edges:
                    w = e.other_vert(x)
                    if w not in seen: seen.add(w); st.append(w); cv.append(w)
            p = np.array([q.co[:] for q in cv])
            if np.linalg.norm(p.max(0) - p.min(0)) < DROP_DIAG[lod]: kill += cv
        bmesh.ops.delete(bm, geom=kill, context='VERTS')
    bm.verts.index_update()
    sv, nseam = seam_verts(bm)
    n0 = len(bm.faces)
    bm.to_mesh(me); bm.free()
    # peso 1 = livre para colapsar; peso baixo = fortemente penalizado (peso 0 travaria de vez e o decimate empaca)
    allv = set(range(len(me.vertices)))
    vg = o.vertex_groups.new(name='seamA'); vg.add(list(sv), 1.0, 'REPLACE'); vg.add(list(allv - sv), W_LOCK, 'REPLACE')
    # âncoras: um vértice por célula de uma grade 3D (espaçamento ANCHOR_S) fica penalizado no passo B;
    # limita o tamanho dos triângulos em painéis planos.
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    cs = ANCHOR_S[lod]; cell = np.floor(co / cs).astype(np.int64)
    d2 = ((co - (cell + 0.5) * cs) ** 2).sum(1)
    key = (cell[:, 0] + 1000) * 4000000 + (cell[:, 1] + 1000) * 2000 + (cell[:, 2] + 1000)
    order = np.lexsort((d2, key)); ks = key[order]
    first = np.r_[True, ks[1:] != ks[:-1]]
    anchors = set(order[first].tolist()) - sv
    st_anch = len(anchors)
    vg = o.vertex_groups.new(name='seamB'); vg.add(list(sv | anchors), W_LOCK, 'REPLACE'); vg.add(list(allv - sv - anchors), 1.0, 'REPLACE')
    ns_t = int(SEAM_FRACTION[lod] * tgt / 2)
    st = {'seam_verts_master': len(sv), 'seam_verts_target': ns_t, 'anchors': st_anch}
    if len(sv) > ns_t:
        decimate(o, (n0 - 2 * (len(sv) - ns_t)) / n0, 'seamA', False)
    n1 = tri_count(o); st['tris_after_seam_pass'] = n1
    decimate(o, tgt * PRE[lod] / n1, 'seamB', False)
    bm = bmesh.new(); bm.from_mesh(me)
    clean(bm)
    st.update(reproject_uvs(bm, ref))
    st.update(refine_uv(bm, ref, tgt, lod))
    clean(bm)
    st['boundary_edges'] = sum(1 for e in bm.edges if e.is_boundary)
    st['nonmanifold_edges'] = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.to_mesh(me); bm.free()
    o.vertex_groups.clear()
    st['tris'] = tri_count(o)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(SHARP[lod]))
    mod = o.modifiers.new('wn', 'WEIGHTED_NORMAL'); mod.keep_sharp = True; mod.weight = 50; mod.mode = 'FACE_AREA_WITH_ANGLE'
    apply_mod(o, 'wn')
    bpy.context.scene.collection.objects.unlink(o)
    return o, st


cols = {}
for lod in BUDGET:
    cols[lod] = bpy.data.collections.new(lod); bpy.context.scene.collection.children.link(cols[lod]); info[lod] = {'total': 0}
for name in PARTS:
    ref = build_uv_ref(master[name])
    log(name, 'cartas de UV:', len(ref['bvh']))
    for lod, budget in BUDGET.items():
        o, st = make_lod(master[name], name, lod, budget[bkey(name)], ref)
        cols[lod].objects.link(o)
        info[lod][name] = st; info[lod]['total'] += st['tris']
        log(lod, name, st)
    del ref
for lod in BUDGET: log(lod, 'TOTAL', info[lod]['total'])
json.dump(info, open(os.path.join(WORK, 'lods_info.json'), 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f'{NAME}_lods.blend'), compress=True)
log('ok')
