"""Etapa 02: GLB original -> espaço do kart, limpeza, corte em peças (MASTER).
Saída: assets_hd/kart01/working/kart01_master.blend + working/split_info.json
Uso: blender -b --factory-startup --python 02_split.py
"""
import bpy, bmesh, sys, os, json, math, time
import numpy as np
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(__file__))
from kartlib import *

# ---------------------------------------------------------------- parâmetros (unidades da FONTE)
WHEEL_Q = {'fl': (1, -1), 'fr': (-1, -1), 'rl': (1, 1), 'rr': (-1, 1)}   # (sinal x, sinal y)
# plano de corte do cubo (|x| na fonte) e raio máximo da região cortada, por eixo
CUT_X = {'f': 0.1862, 'r': 0.1720}
CUT_R = {'f': 0.060, 'r': 0.060}
# volante: estimativa inicial (fonte) e corte na coluna
SW_C0 = np.array([0.0, -0.0794, 0.0520]); SW_AX0 = np.array([0.0, 0.889, 0.458])
SW_CUT_T = -0.0345; SW_CUT_R = 0.030
SHARP_ANGLE = 50.0
MIN_COMPONENT_VERTS = 100
T0 = time.time()
def log(*a): print(f'[{time.time() - T0:6.1f}s]', *a, flush=True)

reset()
ob = import_original()
me = ob.data
co, lv, uv = mesh_arrays(me)
co = co.astype(np.float64)
info = {'source': {'verts': len(co), 'tris': len(me.polygons), 'bbox_min': co.min(0).tolist(), 'bbox_max': co.max(0).tolist()}}


def fit_wheel(co, sx, sy):
    m = (co[:, 0] * sx > 0.12) & (co[:, 1] * sy > 0.05)
    p = co[m]
    xo = np.abs(p[:, 0]).max()
    s = p[np.abs(p[:, 0]) > xo - 0.04]          # fatia externa: só pneu/aro
    c = (s[:, 1:].min(0) + s[:, 1:].max(0)) / 2
    for it in range(8):
        r = np.hypot(s[:, 1] - c[0], s[:, 2] - c[1]); t = s[r > 0.93 * r.max()]
        A = np.c_[2 * t[:, 1], 2 * t[:, 2], np.ones(len(t))]; b = t[:, 1] ** 2 + t[:, 2] ** 2
        sol = np.linalg.lstsq(A, b, rcond=None)[0]; c = sol[:2]
    rs = np.hypot(s[:, 1] - c[0], s[:, 2] - c[1]); rmax = rs.max()
    r = np.hypot(p[:, 1] - c[0], p[:, 2] - c[1])
    tire = p[(r > 0.62 * rmax) & (r < rmax * 1.005) & (np.abs(p[:, 0]) > xo - 0.125)]
    rt = np.hypot(tire[:, 1] - c[0], tire[:, 2] - c[1])
    R = float(np.percentile(rt, 99.5))
    x0, x1 = np.abs(tire[:, 0]).min(), np.abs(tire[:, 0]).max()
    # eixo de revolução: autovetor "único" da covariância do pneu
    cc = np.array([sx * (x0 + x1) / 2, c[0], c[1]])
    w, v = np.linalg.eigh(np.cov((tire - cc).T))
    gaps = [abs(w[0] - w[1]), abs(w[1] - w[2])]
    axis = v[:, 2] if gaps[1] > gaps[0] else v[:, 0]
    axis = axis * np.sign(axis[0])
    return {'center': cc, 'radius': R, 'x_in': float(x0), 'x_out': float(x1), 'axis': axis}


fits = {k: fit_wheel(co, *q) for k, q in WHEEL_Q.items()}
if not LEGACY:
    # orientação da fonte: as rodas dianteiras (-Y) são as menores; se não for assim a fonte veio virada
    rf = (fits['fl']['radius'] + fits['fr']['radius']) / 2; rr_ = (fits['rl']['radius'] + fits['rr']['radius']) / 2
    if not rf < rr_ * 0.97: raise RuntimeError(f'orientação inesperada da fonte: raio dianteiro {rf:.4f} x traseiro {rr_:.4f}')
for k, f in fits.items():
    tilt = math.degrees(math.acos(min(1, abs(f['axis'][0]))))
    log('fit', k, f['center'].round(5), 'R', round(f['radius'], 5), 'x', round(f['x_in'], 4), round(f['x_out'], 4), 'axis tilt deg', round(tilt, 2))
    f['axis_tilt_deg'] = tilt

# ---------------------------------------------------------------- transformação fonte -> espaço do kart
P = np.array([[f['center'][0], f['center'][1], f['center'][2] - f['radius']] for f in fits.values()])
A = np.c_[P[:, 0], P[:, 1], np.ones(4)]
a, b, c0 = np.linalg.lstsq(A, P[:, 2], rcond=None)[0]
n = Vector((-a, -b, 1.0)).normalized()
Rm = n.rotation_difference(Vector((0, 0, 1))).to_matrix()
Rn = np.array(Rm)
log('nivelamento: normal do chão na fonte', tuple(round(x, 5) for x in n), 'ângulo deg', round(math.degrees(n.angle(Vector((0, 0, 1)))), 3))
co_r = co @ Rn.T
length = co_r[:, 1].max() - co_r[:, 1].min()
S = 2.0 / length
cent_r = np.array([f['center'] for f in fits.values()]) @ Rn.T
ground = np.mean(cent_r[:, 2] - np.array([f['radius'] for f in fits.values()]))
T = -np.array([cent_r[:, 0].mean(), cent_r[:, 1].mean(), ground]) * S
M = Matrix.Translation(Vector(T)) @ Matrix.Scale(S, 4) @ Rm.to_4x4()
Mn = np.array(M)
def xf(p): return (np.asarray(p) @ Rn.T) * S + T
def xfv(v): return np.asarray(v) @ Rn.T
info['transform'] = {'scale': S, 'matrix_source_to_kart': [list(r) for r in M], 'level_angle_deg': math.degrees(n.angle(Vector((0, 0, 1))))}
log('escala', S)

ob.parent = None
ob.matrix_world = Matrix.Identity(4)
for o in list(bpy.data.objects):
    if o != ob: bpy.data.objects.remove(o)
me.transform(M)
me.update()

wheels = {}
for k, f in fits.items():
    cK = xf(f['center'])
    wheels[k] = {'center': cK, 'radius': f['radius'] * S, 'width': (f['x_out'] - f['x_in']) * S,
                 'x_in': f['x_in'] * S, 'x_out': f['x_out'] * S, 'axis_tilt_deg': f['axis_tilt_deg']}
    log('kart', k, cK.round(4), 'R', round(wheels[k]['radius'], 4), 'bottom z', round(cK[2] - wheels[k]['radius'], 4))

# ---------------------------------------------------------------- limpeza
bm = bmesh.new(); bm.from_mesh(me)
nv0, nf0 = len(bm.verts), len(bm.faces)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
nv1 = len(bm.verts)
bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
deg = [f for f in bm.faces if f.calc_area() < 1e-12]
bmesh.ops.delete(bm, geom=deg, context='FACES')
loose = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=loose, context='VERTS')
log(f'limpeza: verts {nv0}->{nv1}->{len(bm.verts)}  faces {nf0}->{len(bm.faces)} (área nula removidas {len(deg)})')
info['cleanup'] = {'verts_before': nv0, 'verts_after_weld': nv1, 'verts_final': len(bm.verts), 'faces_before': nf0, 'faces_after': len(bm.faces)}

# ---------------------------------------------------------------- busca automática dos planos de corte (karts novos)
SK = S if LEGACY else 2.1225397            # as tolerâncias abaixo foram calibradas no kart01 (unidades da fonte x escala)
def graph_arrays():
    bm.verts.ensure_lookup_table(); bm.verts.index_update()
    return np.array([v.co[:] for v in bm.verts]), np.array([(e.verts[0].index, e.verts[1].index) for e in bm.edges], np.int64)
def leak_test(vco, ed, local, cut_e, seed_pos, okv):
    """Corta (virtualmente) as arestas cut_e e devolve (nº de vértices da componente do seed, nº fora do volume esperado)."""
    idx = np.full(len(vco), -1, np.int64); li = np.nonzero(local)[0]; idx[li] = np.arange(len(li))
    e = ed[~cut_e & local[ed[:, 0]] & local[ed[:, 1]]]
    lab = components(len(li), idx[e])
    sd = li[np.argmin(np.linalg.norm(vco[li] - seed_pos, axis=1))]
    comp = li[lab == lab[idx[sd]]]
    return len(comp), int((~okv[comp]).sum())
if not LEGACY:
    G_CO, G_ED = graph_arrays()

uvl = bm.loops.layers.uv.active
part = bm.faces.layers.int.new('part')   # 0 body, 1..4 rodas, 5 volante
capl = bm.faces.layers.int.new('cap')    # 1 = tampa criada no corte


def cut_and_extract(pco, pno, sel_fn, seed_fn, pid, check_fn, label):
    """Corta por plano as faces selecionadas, separa as arestas do corte e marca a componente do seed."""
    pco = Vector(pco); pno = Vector(pno).normalized()
    faces = [f for f in bm.faces if any(sel_fn(v.co) for v in f.verts)]
    geom = set(faces)
    for f in faces:
        geom.update(f.edges); geom.update(f.verts)
    res = bmesh.ops.bisect_plane(bm, geom=list(geom), dist=1e-7, plane_co=pco, plane_no=pno, clear_inner=False, clear_outer=False)
    cut_edges = [e for e in res['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
    # inclui arestas pré-existentes exatamente no plano
    bmesh.ops.split_edges(bm, edges=cut_edges)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    seed = seed_fn()
    seen = {seed}; stack = [seed]; fset = set()
    while stack:
        v = stack.pop()
        for f in v.link_faces:
            if f not in fset:
                fset.add(f)
                for w in f.verts:
                    if w not in seen:
                        seen.add(w); stack.append(w)
    bad = [v for v in seen if not check_fn(v.co)]
    log(f'{label}: faces cortadas {len(faces)}, arestas de corte {len(cut_edges)}, componente {len(fset)} faces, verts fora do volume esperado {len(bad)}')
    if len(bad) > 0.02 * len(seen):
        raise RuntimeError(f'{label}: corte vazou ({len(bad)} verts fora)')
    for f in fset: f[part] = pid
    # tampas: laços de borda sobre o plano, de cada lado
    ncap = 0
    for side_pid, flip_to in ((pid, -1.0), (0, 1.0)):
        be = [e for e in bm.edges if e.is_boundary and abs((e.verts[0].co - pco).dot(pno)) < 1e-5 and abs((e.verts[1].co - pco).dot(pno)) < 1e-5
              and sel_fn(e.verts[0].co) and e.link_faces[0][part] == side_pid]
        if not be: continue
        r = bmesh.ops.edgeloop_fill(bm, edges=be)
        newf = r['faces']
        for f in newf:
            # normal: tampa da peça aponta para -n (lado do corpo); tampa do corpo aponta para +n
            if f.normal.dot(pno) * flip_to < 0: f.normal_flip()
            f[part] = side_pid; f[capl] = 1
            # UV: micro-leque em torno do UV de um vértice da borda (cor constante, sem degenerar)
            l0 = None
            for l in f.loops:
                for ol in l.vert.link_loops:
                    if ol.face is not f: l0 = ol; break
                if l0: break
            base = l0[uvl].uv.copy() if l0 else Vector((0.5, 0.5))
            nl = len(f.loops)
            for i, l in enumerate(f.loops):
                a = 2 * math.pi * i / nl
                l[uvl].uv = base + Vector((math.cos(a), math.sin(a))) * 2e-5
        bmesh.ops.triangulate(bm, faces=newf)
        ncap += len(newf)
    log(f'{label}: tampas criadas {ncap}')
    return len(fset)


split_stats = {}
for k, (sx, sy) in WHEEL_Q.items():
    w = wheels[k]; c = Vector(w['center']); R = w['radius']
    xc = CUT_X[k[0]] * S; rc = CUT_R[k[0]] * SK
    if not LEGACY:
        # mesmo critério do kart01 (plano logo para dentro da face interna do pneu, só no raio do cubo), mas a
        # posição é procurada: a mais próxima da do kart01 em que a roda se solta sem levar nada do corpo
        d0 = {'f': 0.0089, 'r': 0.0053}[k[0]]
        rv = np.hypot(G_CO[:, 1] - c.y, G_CO[:, 2] - c.z); xs = G_CO[:, 0] * sx
        local = (xs > w['x_in'] - 0.12) & (rv < 1.25 * R)
        cands = sorted(np.arange(0.001, 0.0331, 0.002), key=lambda d: abs(d - d0)); xc = None; tried = []
        for d in cands:
            x_ = w['x_in'] - d
            a_, b_ = G_ED[:, 0], G_ED[:, 1]
            cut_e = ((xs[a_] - x_) * (xs[b_] - x_) <= 0) & (np.minimum(rv[a_], rv[b_]) < rc)
            okv = (xs > x_ - 2e-3) & (rv < R * 1.03)
            nc, nbad = leak_test(G_CO, G_ED, local, cut_e, np.array([c.x, c.y, c.z - R]), okv)
            tried.append((round(float(d), 4), nc, nbad))
            if nbad <= 0.002 * nc and nc > 5000: xc = float(x_); break
        log(k, 'busca do corte (d, verts, fora):', tried)
        if xc is None: raise RuntimeError(f'{k}: nenhum plano de corte válido')
    def rad(p, c=c): return math.hypot(p.y - c.y, p.z - c.z)
    def sel(p, c=c, xc=xc, rc=rc, sx=sx): return rad(p) < rc and abs(p.x * sx - xc) < 0.03 * SK
    def seed(c=c, R=R, sx=sx, w=w):
        best = None; bd = 1e9
        tgt = Vector((c.x, c.y, c.z - R))
        for v in bm.verts:
            if abs(v.co.x - c.x) < 0.05 and abs(v.co.y - c.y) < 0.05 and v.co.z < 0.05:
                d = (v.co - tgt).length
                if d < bd: bd = d; best = v
        return best
    def chk(p, c=c, R=R, sx=sx, xc=xc): return p.x * sx > xc - 1e-4 and rad(p) < R * 1.03
    split_stats[k] = cut_and_extract((sx * xc, 0, 0), (sx, 0, 0), sel, seed, 1 + list(WHEEL_Q).index(k), chk, k)
    w['cut_x'] = xc

# volante: refino do eixo/centro no espaço do kart
bm.verts.ensure_lookup_table()
allco = np.array([v.co[:] for v in bm.verts])
c = xf(SW_C0); ax = xfv(SW_AX0); ax /= np.linalg.norm(ax)
if not LEGACY:   # mesmo desenho: parte da posição medida no kart01 (espaço do kart) e refina
    c = np.array([0.0, -0.2587, 0.5776]); ax = np.array([0.0, 0.8868, 0.4621])
near = allco[np.linalg.norm(allco - c, axis=1) < 0.09 * SK]
for it in range(8):
    t = (near - c) @ ax; radv = np.linalg.norm((near - c) - np.outer(t, ax), axis=1)
    rim = near[(radv > 0.052 * SK) & (radv < 0.08 * SK) & (np.abs(t) < 0.02 * SK)]
    cm = rim.mean(0); u, s_, vt = np.linalg.svd(rim - cm, full_matrices=False); nrm = vt[2]
    if nrm @ ax < 0: nrm = -nrm
    ax = nrm
    q = np.c_[(rim - cm) @ vt[0], (rim - cm) @ vt[1]]
    sol = np.linalg.lstsq(np.c_[2 * q, np.ones(len(q))], (q ** 2).sum(1), rcond=None)[0]
    c = cm + sol[0] * vt[0] + sol[1] * vt[1]; Rrim = math.sqrt(sol[2] + sol[0] ** 2 + sol[1] ** 2)
# raio da linha de centro do aro = média de (raio externo, raio interno) do tubo
t = (rim - c) @ ax; radv = np.linalg.norm((rim - c) - np.outer(t, ax), axis=1)
r_out, r_in = np.percentile(radv, 99.5), np.percentile(radv, 0.5)
t_mid = (np.percentile(t, 99.5) + np.percentile(t, 0.5)) / 2
c = c + ax * t_mid            # centro do aro no plano médio do tubo
c[0] = 0.0; ax[0] = 0.0; ax /= np.linalg.norm(ax)   # simetria: desvio medido < 1 mm / 0,06°
sw = {'rim_center': c.copy(), 'axis': ax.copy(), 'rim_radius': (r_out + r_in) / 2, 'tube_radius': (r_out - r_in) / 2, 'r_out': r_out}
log('volante: centro do aro', c.round(4), 'eixo', ax.round(4), 'raio aro', round(sw['rim_radius'], 4), 'raio tubo', round(sw['tube_radius'], 4))
cV = Vector(c); aV = Vector(ax)
t0 = SW_CUT_T * SK
if not LEGACY:
    G_CO, G_ED = graph_arrays()
    dd = G_CO - c; tt = dd @ ax; rr2 = np.linalg.norm(dd - np.outer(tt, ax), axis=1)
    local = np.linalg.norm(dd, axis=1) < 0.40
    tried = []; found = None
    for t_ in sorted(np.arange(-0.045, -0.1201, -0.004), key=lambda q: abs(q - t0)):
        a_, b_ = G_ED[:, 0], G_ED[:, 1]
        cut_e = ((tt[a_] - t_) * (tt[b_] - t_) <= 0) & (np.minimum(rr2[a_], rr2[b_]) < SW_CUT_R * SK)
        okv = (tt > t_ - 2e-3) & (rr2 < sw['r_out'] * 1.1) & (tt < 0.03 * SK)
        nc, nbad = leak_test(G_CO, G_ED, local, cut_e, c + np.array([sw['rim_radius'], 0, 0]), okv)
        tried.append((round(float(t_), 4), nc, nbad))
        if nbad <= 0.002 * nc and nc > 3000: found = float(t_); break
    log('volante: busca do corte (t, verts, fora):', tried)
    if found is None: raise RuntimeError('volante: nenhum plano de corte válido')
    t0 = found
def sw_tr(p):
    d = p - cV; t = d.dot(aV); return t, (d - aV * t).length
def sw_sel(p):
    t, r = sw_tr(p); return r < SW_CUT_R * SK and abs(t - t0) < 0.02 * SK
def sw_seed():
    best = None; bd = 1e9; tgt = cV + Vector((sw['rim_radius'], 0, 0))
    for v in bm.verts:
        if abs(v.co.x - tgt.x) < 0.05 and abs(v.co.y - tgt.y) < 0.05:
            d = (v.co - tgt).length
            if d < bd: bd = d; best = v
    return best
def sw_chk(p):
    t, r = sw_tr(p); return t > t0 - 1e-4 and r < sw['r_out'] * 1.1 and t < 0.03 * SK
split_stats['steering_wheel'] = cut_and_extract(cV + aV * t0, aV, sw_sel, sw_seed, 5, sw_chk, 'steering_wheel')
sw['cut_t'] = t0
# pivô do volante = ponto do eixo no plano do aro (cubo)
sw['hub_center'] = c.copy()

# ---------------------------------------------------------------- componentes soltas pequenas
bm.verts.index_update(); bm.faces.index_update()
seenv = set(); comps = []
for v in bm.verts:
    if v in seenv: continue
    st = [v]; seenv.add(v); cv = [v]
    while st:
        x = st.pop()
        for e in x.link_edges:
            o = e.other_vert(x)
            if o not in seenv: seenv.add(o); st.append(o); cv.append(o)
    comps.append(cv)
comps.sort(key=len, reverse=True)
info['components'] = []
junk = []
for cv in comps:
    p = np.array([v.co[:] for v in cv]); pid = cv[0].link_faces[0][part]
    rem = len(cv) < MIN_COMPONENT_VERTS      # fragmentos sub-milimétricos flutuantes (lixo da geração)
    info['components'].append({'verts': len(cv), 'part': PARTS[pid], 'removed': rem, 'bbox_min': p.min(0).round(4).tolist(), 'bbox_max': p.max(0).round(4).tolist()})
    if rem: junk += cv
bmesh.ops.delete(bm, geom=junk, context='VERTS')
log('fragmentos removidos (verts):', len(junk))
log('componentes:', [(c_['verts'], c_['part']) for c_ in info['components']])

# ---------------------------------------------------------------- normais para fora (por peça) e gravação
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])   # o corte por plano gera quads
flipped = 0
for pid in range(6):
    fs = [f for f in bm.faces if f[part] == pid]
    before = {f: f.normal.copy() for f in fs[::50]}
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    flipped += sum(1 for f, n0 in before.items() if f.normal.dot(n0) < 0)
log('amostra de faces invertidas pelo recalc (1/50):', flipped)
info['cleanup']['normals_flipped_sample_1_in_50'] = flipped
bm.to_mesh(me); bm.free(); me.update()

# separa em objetos
col = bpy.data.collections.new('MASTER'); bpy.context.scene.collection.children.link(col)
for c_ in list(ob.users_collection): c_.objects.unlink(ob)
pivots = {'body': Vector((0, 0, 0)), 'steering_wheel': Vector(sw['hub_center'])}
for k in WHEEL_Q: pivots['wheel_' + k] = Vector(wheels[k]['center'])
mat = bpy.data.materials.new(NAME); mat.use_nodes = True
tris = {}
for pid, name in enumerate(PARTS):
    m2 = me.copy(); m2.name = name
    b2 = bmesh.new(); b2.from_mesh(m2)
    pl = b2.faces.layers.int['part']
    bmesh.ops.delete(b2, geom=[f for f in b2.faces if f[pl] != pid], context='FACES')
    bmesh.ops.delete(b2, geom=[v for v in b2.verts if not v.link_faces], context='VERTS')
    bmesh.ops.translate(b2, verts=b2.verts, vec=-pivots[name])
    b2.to_mesh(m2); b2.free()
    m2.materials.clear(); m2.materials.append(mat)
    o = bpy.data.objects.new(name, m2); col.objects.link(o); o.location = pivots[name]
    # sombreamento: suave com arestas vivas por ângulo + normais ponderadas
    m2.polygons.foreach_set('use_smooth', [True] * len(m2.polygons))
    m2.set_sharp_from_angle(angle=math.radians(SHARP_ANGLE))
    mod = o.modifiers.new('wn', 'WEIGHTED_NORMAL'); mod.keep_sharp = True; mod.weight = 50; mod.mode = 'FACE_AREA_WITH_ANGLE'
    bpy.context.view_layer.objects.active = o
    with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
        bpy.ops.object.modifier_apply(modifier='wn')
    tris[name] = tri_count(o)
    log(name, 'tris', tris[name], 'pivô', tuple(round(x, 4) for x in o.location), 'custom normals', m2.has_custom_normals)
bpy.data.objects.remove(ob)

allv = np.concatenate([np.array([(o.matrix_world @ v.co)[:] for v in o.data.vertices]) for o in col.objects])
info['kart'] = {'bbox_min': allv.min(0).tolist(), 'bbox_max': allv.max(0).tolist(),
                'wheels': {k: {kk: (vv.tolist() if hasattr(vv, 'tolist') else vv) for kk, vv in w.items()} for k, w in wheels.items()},
                'steering_wheel': {kk: (vv.tolist() if hasattr(vv, 'tolist') else float(vv)) for kk, vv in sw.items()},
                'tris': tris, 'tris_total': sum(tris.values())}
log('bbox kart', allv.min(0).round(4), allv.max(0).round(4), 'tris total', sum(tris.values()))
json.dump(info, open(os.path.join(WORK, 'split_info.json'), 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f'{NAME}_master.blend'), compress=True)
log('ok')
