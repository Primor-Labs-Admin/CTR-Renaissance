"""Parte 1b — limpeza: solda costuras dos blocos 'allparts', remove degenerados/detritos, normais consistentes.
Saída: blender/polar_master.blend (objeto MASTER) + working/clean_report.json"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from polarlib import *

reset()
ob = import_original()
ob.name = 'polar_MASTER'; ob.data.name = 'polar_MASTER'
me = ob.data
rep = {'before': {'verts': len(me.vertices), 'tris': tri_count(ob)}}


def stats(bm):
    nb = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    w = sum(1 for e in bm.edges if len(e.link_faces) == 0)
    return {'verts': len(bm.verts), 'faces': len(bm.faces), 'boundary_edges': nb, 'nonmanifold_gt2': nm, 'wire_edges': w}


bm = bmesh.new(); bm.from_mesh(me)
rep['raw'] = stats(bm)
# 1) soldar SOMENTE vértices de borda (costuras dos blocos) — não toca no interior da superfície
WELD = 2e-5
SMALL = 3000          # Polar: só 2 detritos minúsculos (64 e 10 faces)
bverts = list({v for e in bm.edges if len(e.link_faces) == 1 for v in e.verts})
loose = [v for v in bm.verts if not v.link_faces]
rep['loose_verts_removed'] = len(loose)
bmesh.ops.delete(bm, geom=loose, context='VERTS')
bverts = [v for v in bverts if v.is_valid]
bmesh.ops.remove_doubles(bm, verts=bverts, dist=WELD)
rep['after_weld'] = stats(bm)
# 2) degenerados
deg = [f for f in bm.faces if f.calc_area() < 1e-12]
rep['degenerate_faces_removed'] = len(deg)
bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-7)
deg = [f for f in bm.faces if f.is_valid and f.calc_area() < 1e-13]
bmesh.ops.delete(bm, geom=deg, context='FACES')
rep['after_degenerate'] = stats(bm)
# 3) detritos: componentes minúsculos (< 60 faces)
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
seen = set(); comps = []
for f in bm.faces:
    if f.index in seen:
        continue
    st = [f]; seen.add(f.index); c = []
    while st:
        g = st.pop(); c.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h.index not in seen:
                    seen.add(h.index); st.append(h)
    comps.append(c)
comps.sort(key=len, reverse=True)
rep['components_after_weld'] = [len(c) for c in comps]
rep['small_components'] = []
for c in comps[1:]:
    pts = [v.co for f in c for v in f.verts]
    cen = sum(pts, Vector()) / len(pts)
    rep['small_components'].append({'faces': len(c), 'cen': [round(x, 4) for x in cen], 'ext': round(max((p_ - cen).length for p_ in pts), 4)})
small = [f for c in comps[1:] if len(c) < SMALL for f in c]
rep['debris_faces_removed'] = len(small)
rep['debris_components_removed'] = sum(1 for c in comps[1:] if len(c) < SMALL)
bmesh.ops.delete(bm, geom=small, context='FACES')
lv = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=lv, context='VERTS')
# 3b) fecha os micro-furos deixados pela remoção de degenerados
be0 = [e for e in bm.edges if len(e.link_faces) == 1]
r = bmesh.ops.holes_fill(bm, edges=be0, sides=12)
rep['microholes_filled_faces'] = len(r['faces'])
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
# 3c) Polar: abas soltas (faces com aresta de borda penduradas numa aresta de 3 faces) -> remove e fecha
for _ in range(4):
    fins = [f for f in bm.faces if any(len(e.link_faces) == 1 for e in f.edges) and any(len(e.link_faces) > 2 for e in f.edges)]
    if not fins:
        break
    bmesh.ops.delete(bm, geom=fins, context='FACES')
    rep['fin_faces_removed'] = rep.get('fin_faces_removed', 0) + len(fins)
be1 = [e for e in bm.edges if len(e.link_faces) == 1]
if be1:
    bmesh.ops.holes_fill(bm, edges=be1, sides=12)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
be1 = list({v for e in bm.edges if len(e.link_faces) == 1 for v in e.verts})
if be1:
    bmesh.ops.remove_doubles(bm, verts=be1, dist=2e-4)          # micro-furo degenerado: colapsa
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-7)
lv = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=lv, context='VERTS')
# 4) normais consistentes para fora
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
rep['final'] = stats(bm)
# bordas restantes: laços
be = [e for e in bm.edges if len(e.link_faces) == 1]
bvs = {}
for e in be:
    for v in e.verts:
        bvs.setdefault(v.index, []).append(e)
seen = set(); loops = []
for e in be:
    if e.index in seen:
        continue
    st = [e]; seen.add(e.index); pts = []
    while st:
        g = st.pop()
        for v in g.verts:
            pts.append(v.co.copy())
            for h in bvs[v.index]:
                if h.index not in seen:
                    seen.add(h.index); st.append(h)
    c = sum(pts, Vector()) / len(pts)
    loops.append({'edges': len(pts) // 2, 'cen': [round(x, 4) for x in c], 'ext': round(max((p - c).length for p in pts), 4)})
loops.sort(key=lambda d: -d['edges'])
rep['boundary_loops'] = loops
for f in bm.faces:
    f.smooth = True
bm.to_mesh(me); bm.free()
me.update()
# volume assinado para conferir orientação
co, tv, tl, uv = tri_arrays(me)
a, b, c = co[tv[:, 0]].astype(np.float64), co[tv[:, 1]].astype(np.float64), co[tv[:, 2]].astype(np.float64)
rep['signed_volume'] = float((a * np.cross(b, c)).sum() / 6)
rep['after'] = {'verts': len(me.vertices), 'tris': tri_count(ob)}
# coloca os pés no chão e centra em X (guarda o deslocamento)
zmin = float(co[:, 2].min())
rep['z_offset_applied'] = -zmin
me.transform(Matrix.Translation((0, 0, -zmin)))
# ilhas conectadas finais -> atributo
n, lab = vert_components(len(me.vertices), mesh_edges(me))
set_int_attr(me, 'island', lab)
rep['islands_final'] = int(n)
col = bpy.data.collections.new('MASTER'); bpy.context.scene.collection.children.link(col)
for c_ in ob.users_collection:
    c_.objects.unlink(ob)
col.objects.link(ob)
# material com a textura original (PNG em working/)
img = bpy.data.images.load(os.path.join(WORK, 'basecolor_orig.png'))
img.name = 'polar_basecolor'
mat = textured_material('polar', img)
me.materials.clear(); me.materials.append(mat)
for m in list(bpy.data.materials):
    if m.users == 0:
        bpy.data.materials.remove(m)
json.dump(rep, open(os.path.join(WORK, 'clean_report.json'), 'w'), indent=1)
print('REP', json.dumps({k: v for k, v in rep.items() if k not in ('boundary_loops',)}))
print('LOOPS', len(loops), loops[:40])
save_blend(os.path.join(BLEND_DIR, 'polar_master.blend'))
