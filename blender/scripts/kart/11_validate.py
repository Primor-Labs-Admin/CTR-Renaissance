"""Etapa 11: valida os GLBs exportados (leitura direta do glTF + reimportação numa cena vazia) e renderiza cada um.
Se tudo passar, cria runtime/READY (último passo do pipeline); se algo falhar, remove READY e sai com erro.
Saída: evidence/kart01/10_glb_reimport.jpg, working/validation.json
"""
import bpy, sys, os, json, struct, math
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from kartlib import *

READY = os.path.join(RUNTIME, 'READY')
if os.path.exists(READY): os.remove(READY)
rig = json.load(open(os.path.join(RUNTIME, f'{NAME}_rig.json')))
# RANGES (faixas de triângulos) vem de kartcfg.py
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
errors = []; report = {}
def check(cond, msg):
    if not cond: errors.append(msg); print('FALHA:', msg)


def read_glb(path):
    with open(path, 'rb') as f:
        magic, ver, ln = struct.unpack('<4sII', f.read(12))
        clen, ct = struct.unpack('<II', f.read(8)); js = json.loads(f.read(clen))
        blen, bt = struct.unpack('<II', f.read(8)); b = f.read(blen)
    return js, b


def accessor(js, b, i):
    a = js['accessors'][i]; bv = js['bufferViews'][a['bufferView']]; n = NC[a['type']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    assert 'byteStride' not in bv or bv['byteStride'] == np.dtype(CT[a['componentType']]).itemsize * n
    return np.frombuffer(b, CT[a['componentType']], a['count'] * n, off).reshape(a['count'], n)


expected_pivot = {'body': [0, 0, 0], 'steering_wheel': rig['steering_wheel']['center']}
for k, w in rig['wheels'].items(): expected_pivot['wheel_' + k] = w['center']

for fn in [f'{NAME}_lod0.glb', f'{NAME}_lod1.glb', f'{NAME}_lod2.glb', f'{NAME}_lod3.glb', f'{NAME}_view.glb']:
    path = os.path.join(RUNTIME, fn); tag = fn[len(NAME) + 1:-4]
    js, b = read_glb(path)
    r = {'file_kb': os.path.getsize(path) // 1024, 'nodes': {}}
    used = js.get('extensionsUsed', [])
    check(not any('draco' in e.lower() or 'meshopt' in e.lower() for e in used), f'{fn}: compressão presente {used}')
    roots = js['scenes'][js.get('scene', 0)]['nodes']
    names = [js['nodes'][i]['name'] for i in roots]
    check(sorted(names) == sorted(PARTS) and len(js['nodes']) == 6, f'{fn}: nós na raiz = {names} (total {len(js["nodes"])})')
    if tag != 'view':
        check(not js.get('images') and not js.get('textures'), f'{fn}: contém imagens/texturas')
        check([m['name'] for m in js.get('materials', [])] == [NAME], f'{fn}: materiais = {[m.get("name") for m in js.get("materials", [])]}')
    else:
        check(len(js.get('images', [])) == 3, f'{fn}: esperava 3 imagens embutidas, achei {len(js.get("images", []))}')
        m0 = js['materials'][0]
        check('baseColorTexture' in m0['pbrMetallicRoughness'] and 'metallicRoughnessTexture' in m0['pbrMetallicRoughness'] and 'normalTexture' in m0 and 'occlusionTexture' in m0,
              f'{fn}: material sem todas as texturas PBR')
        r['images'] = [(i.get('mimeType'), i.get('name')) for i in js['images']]
    tot = 0; bmin = np.full(3, 1e9); bmax = np.full(3, -1e9)
    for i in roots:
        n = js['nodes'][i]; name = n['name']
        check('rotation' not in n or np.allclose(n['rotation'], [0, 0, 0, 1], atol=1e-6), f'{fn}/{name}: rotação {n.get("rotation")}')
        check('scale' not in n or np.allclose(n['scale'], [1, 1, 1], atol=1e-6), f'{fn}/{name}: escala {n.get("scale")}')
        check('children' not in n and 'matrix' not in n, f'{fn}/{name}: tem filhos/matriz')
        t = np.array(n.get('translation', [0, 0, 0]), float)
        check(np.allclose(t, expected_pivot[name], atol=1e-4), f'{fn}/{name}: translação {t.tolist()} != pivô {expected_pivot[name]}')
        mesh = js['meshes'][n['mesh']]
        check(len(mesh['primitives']) == 1, f'{fn}/{name}: {len(mesh["primitives"])} primitivas')
        p = mesh['primitives'][0]; at = p['attributes']
        for need in ('POSITION', 'NORMAL', 'TANGENT', 'TEXCOORD_0'):
            check(need in at, f'{fn}/{name}: falta {need}')
        check(p.get('mode', 4) == 4, f'{fn}/{name}: modo {p.get("mode")}')
        idx = accessor(js, b, p['indices']); pos = accessor(js, b, at['POSITION']).astype(np.float64)
        nrm = accessor(js, b, at['NORMAL']).astype(np.float64); tan = accessor(js, b, at['TANGENT']).astype(np.float64); uv = accessor(js, b, at['TEXCOORD_0'])
        ntri = len(idx) // 3; tot += ntri
        check(np.isfinite(pos).all() and np.isfinite(nrm).all() and np.isfinite(tan).all() and np.isfinite(uv).all(), f'{fn}/{name}: valores não finitos')
        nl = np.linalg.norm(nrm, axis=1); tl = np.linalg.norm(tan[:, :3], axis=1)
        check(abs(nl - 1).max() < 1e-2, f'{fn}/{name}: normais não unitárias (máx desvio {abs(nl - 1).max():.3f})')
        bad_t = int((abs(tl - 1) > 1e-2).sum())
        check(bad_t <= 0.002 * len(tan), f'{fn}/{name}: {bad_t} tangentes não unitárias de {len(tan)}')
        check(np.isin(tan[:, 3], (-1, 1)).all(), f'{fn}/{name}: tangente.w fora de ±1')
        check(uv.min() >= -1e-4 and uv.max() <= 1 + 1e-4, f'{fn}/{name}: UV fora de [0,1]')
        check(idx.max() < len(pos), f'{fn}/{name}: índice fora do intervalo')
        if len(pos) > 65535: check(idx.dtype == np.uint32, f'{fn}/{name}: precisa de índices de 32 bits')
        w = pos + t; bmin = np.minimum(bmin, w.min(0)); bmax = np.maximum(bmax, w.max(0))
        r['nodes'][name] = {'tris': ntri, 'verts': len(pos), 'index_type': str(idx.dtype), 'translation': t.round(5).tolist(), 'tangent_bad': bad_t}
        if name.startswith('wheel_'):
            # pivô no eixo: no espaço local o pneu deve ser centrado (y,z) e ter o raio do rig
            rr = np.hypot(pos[:, 1], pos[:, 2]); wr = rig['wheels'][name[6:]]['radius']
            check(abs(np.percentile(rr, 99.5) - wr) < 0.03 * wr, f'{fn}/{name}: raio {np.percentile(rr, 99.5):.4f} != {wr:.4f}')
            # centro por ajuste de círculo (mínimos quadrados) na banda de rodagem; a média dos vértices seria
            # enviesada pela amostragem irregular depois da decimação
            tr = pos[rr > 0.93 * rr.max()][:, 1:]
            A = np.c_[2 * tr, np.ones(len(tr))]; sol = np.linalg.lstsq(A, (tr ** 2).sum(1), rcond=None)[0]; c = sol[:2]
            tol = {'lod0': 0.01, 'view': 0.01, 'lod1': 0.015, 'lod2': 0.025, 'lod3': 0.05}[tag] * wr
            r['nodes'][name]['tread_center_offset'] = [float(c[0]), float(c[1])]
            check(np.abs(c).max() < tol, f'{fn}/{name}: banda de rodagem descentrada {c} (tol {tol:.4f})')
    r['tris'] = tot; r['bbox_min'] = bmin.round(4).tolist(); r['bbox_max'] = bmax.round(4).tolist()
    key = tag if tag != 'view' else 'lod0'
    check(RANGES[key][0] <= tot <= RANGES[key][1], f'{fn}: {tot} triângulos fora da faixa {RANGES[key]}')
    if tag != 'view': check(tot == rig['lods'][tag], f'{fn}: {tot} triângulos != rig.json {rig["lods"][tag]}')
    check(abs((bmax[2] - bmin[2]) - 2.0) < (0.004 if tag in ('lod0', 'view') else 0.03), f'{fn}: comprimento {(bmax[2] - bmin[2]):.4f}')
    check(abs(bmin[1]) < ((0.004 if LEGACY else 0.008) if tag in ('lod0', 'view') else 0.02), f'{fn}: chão em y={bmin[1]:.4f}')
    report[fn] = r
    print(fn, 'tris', tot, 'bbox', r['bbox_min'], r['bbox_max'], {k: v['tris'] for k, v in r['nodes'].items()})

# ------------------------------------------------------------------ reimportação no Blender + render
ps = []
for fn in [f'{NAME}_lod0.glb', f'{NAME}_lod1.glb', f'{NAME}_lod2.glb', f'{NAME}_lod3.glb', f'{NAME}_view.glb']:
    reset()
    bpy.ops.import_scene.gltf(filepath=os.path.join(RUNTIME, fn))
    obs = {o.name: o for o in bpy.context.scene.objects}
    check(sorted(obs) == sorted(PARTS), f'{fn}: objetos reimportados = {sorted(obs)}')
    tt = 0
    for n, o in obs.items():
        check(o.parent is None, f'{fn}/{n}: tem pai')
        q = o.rotation_quaternion if o.rotation_mode == 'QUATERNION' else o.rotation_euler.to_quaternion()
        check(abs(abs(q.w) - 1) < 1e-6 and np.allclose(o.scale, (1, 1, 1), atol=1e-6), f'{fn}/{n}: rotação/escala não identidade após importar')
        g = to_gltf(o.location); check(np.allclose(g, expected_pivot[n], atol=1e-4), f'{fn}/{n}: pivô reimportado {g}')
        check(len(o.data.uv_layers) == 1, f'{fn}/{n}: {len(o.data.uv_layers)} camadas de UV'); tt += tri_count(o)
        check(o.data.has_custom_normals, f'{fn}/{n}: sem normais customizadas')
    check(tt == report[fn]['tris'], f'{fn}: triângulos reimportados {tt}')
    if 'view' not in fn:
        clay = bpy.data.materials.new('clay'); clay.use_nodes = True; bb = clay.node_tree.nodes['Principled BSDF']
        bb.inputs['Base Color'].default_value = (0.6, 0.6, 0.62, 1); bb.inputs['Roughness'].default_value = 0.5
        for o in obs.values(): o.data.materials.clear(); o.data.materials.append(clay)
    setup_render('BLENDER_EEVEE', (900, 620), 16); setup_world(1.0); three_point()
    for i, (l, f) in enumerate([((2.7, -3.1, 1.9), 55), ((-2.6, 3.2, 1.6), 55)]):
        cam = add_camera(f'c{i}', Vector(l), Vector((0, -0.05, 0.38)), lens=f); p = f'{TMP}/val_{fn}_{i}.png'; render_to(p, cam); ps.append(p)
contact_sheet(ps, ev('10_glb_reimport.jpg'), cols=2)

# arquivos de textura
from PIL import Image
for f, size in {f'{NAME}_basecolor.jpg': 4096, f'{NAME}_basecolor_2k.jpg': 2048, f'{NAME}_normal.png': 4096, f'{NAME}_normal_2k.png': 2048,
                f'{NAME}_orm.jpg': 4096, f'{NAME}_orm_2k.jpg': 2048, f'{NAME}_fx.jpg': 2048}.items():
    p = os.path.join(TEX, f)
    check(os.path.exists(p), f'textura ausente: {f}')
    if os.path.exists(p):
        im = Image.open(p); check(im.size == (size, size) and im.mode == 'RGB', f'{f}: {im.size} {im.mode}')
report['errors'] = errors
json.dump(report, open(os.path.join(WORK, 'validation.json'), 'w'), indent=1, ensure_ascii=False)
if errors:
    print(f'VALIDAÇÃO FALHOU: {len(errors)} erro(s)'); sys.exit(1)
open(READY, 'w').close()
print('VALIDAÇÃO OK -> READY criado')
