#!/usr/bin/env python3
# Portais das cinco áreas da Aventura: um modelo por portal, moldado sobre o disco original (altura e cor de cada um).
# Uso: portais.py <Portal.npz> <pasta do Portal_HD_MASTER.glb> <posicoes.txt: nível x y z> <cenarios originais> <cenarios de saída>
import sys, os, json, struct, glob, shutil, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../atores')
from cena_le import le; import gaiola as G
malha, fontes, pos, ent, sai = sys.argv[1:6]; R = 640.
d = np.load(malha); v, t, uv = d['v'].astype(float), d['t'], d['uv']; q = np.round(np.c_[t.reshape(-1), uv.reshape(-1, 2) * 4096]).astype(int); _, k, T = np.unique(q, axis=0, return_index=True, return_inverse=True); T = T.reshape(-1, 3); V = v[t.reshape(-1)[k]]; UV = uv.reshape(-1, 2)[k]
a, b = V.min(0), V.max(0); V = V - [(a[0] + b[0]) / 2, 0, (a[2] + b[2]) / 2]; V *= 2 * R / (b[0] - a[0]); r = np.hypot(V[:, 0], V[:, 2])
f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); ar = np.linalg.norm(f, axis=1); topo = np.flatnonzero(f[:, 1] > .8 * ar); g_ = np.random.default_rng(1); e = g_.choice(topo, 200000, p=ar[topo] / ar[topo].sum()); w = g_.dirichlet((1, 1, 1), 200000); am = (V[T[e]] * w[..., None]).sum(1); ra = np.hypot(am[:, 0], am[:, 2])
x = np.arange(0, 640, 20.); piso = np.array([np.percentile(am[abs(ra - c) < 25, 1], 25) for c in x]); piso = np.minimum(piso, np.median(piso) + 25); print('perfil', piso.round().tolist()); x = np.r_[x, 660]; base = np.interp(r, x[:-1], piso)      # superfície sem os marcos
b_ = open(f'{fontes}/Portal_HD_MASTER.glb', 'rb').read(); nj = struct.unpack_from('<I', b_, 12)[0]; J = json.loads(b_[20:20 + nj]); o = 20 + nj + 8; m = J['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']; bv = J['bufferViews'][J['images'][J['textures'][m]['source']]['bufferView']]
im = cv2.resize(cv2.imdecode(np.frombuffer(b_, np.uint8, bv['byteLength'], o + bv.get('byteOffset', 0)), 1), (1024, 1024), interpolation=cv2.INTER_AREA).astype(np.float32) * 1.12
B, Gr, Rd = im[..., 0], im[..., 1], im[..., 2]; verm = np.clip((Rd - np.maximum(B, Gr) - 45) / 40, 0, 1); azul = np.clip((B - Rd - 12) / 25, 0, 1); luz = (Rd / 190)[..., None]
CORES = {'vermelho': (28, 22, 215), 'azul': (225, 85, 35), 'verde': (30, 190, 35), 'roxo': (205, 35, 160), 'amarelo': (15, 170, 235)}; ref = {'vermelho': (231, 3, 19), 'azul': (32, 77, 213), 'verde': (9, 231, 6), 'roxo': (163, 1, 220), 'amarelo': (231, 171, 1)}


def glb(p, V, N, UV, T):
    P = [V.astype('<f4').tobytes(), N.astype('<f4').tobytes(), UV.astype('<f4').tobytes(), T.astype('<u4').tobytes()]; o = np.cumsum([0] + [len(z) for z in P]); bb = b''.join(P)
    j = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}], 'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2}, 'indices': 3}]}], 'buffers': [{'byteLength': len(bb)}],
         'bufferViews': [{'buffer': 0, 'byteOffset': int(o[i]), 'byteLength': len(P[i])} for i in range(4)],
         'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': len(V), 'type': 'VEC3', 'min': V.min(0).tolist(), 'max': V.max(0).tolist()}, {'bufferView': 1, 'componentType': 5126, 'count': len(V), 'type': 'VEC3'}, {'bufferView': 2, 'componentType': 5126, 'count': len(V), 'type': 'VEC2'}, {'bufferView': 3, 'componentType': 5125, 'count': T.size, 'type': 'SCALAR'}]}
    j = json.dumps(j).encode(); j += b' ' * (-len(j) % 4); open(p, 'wb').write(b'glTF' + struct.pack('<2I', 2, 28 + len(j) + len(bb)) + struct.pack('<I', len(j)) + b'JSON' + j + struct.pack('<I', len(bb)) + b'BIN\0' + bb)


P = [tuple(map(int, l.split())) for l in open(pos)]
for lv in sorted({p[0] for p in P}):
    b, ms, inst, oi, (nm, ni, nh) = le(f'{ent}/lvl{lv}/cena.bin'); assert ni == 0; b = bytearray(b); novas = b''; o = 16
    ini = []                                                          # onde começam os vértices e os índices de cada malha
    for w, i, fl, mat in ms: o += 12 + (24 if fl & 2 else 0); ini.append((o, o + w.nbytes)); o += w.nbytes + i.nbytes
    w, i, fl, mat = ms[0]
    for num, (_, X, Y, Z) in enumerate(p for p in P if p[0] == lv):
        g = w['p'][i].mean(1); dd = np.hypot(g[:, 0] - X, g[:, 2] - Z); til = w['s'][i[:, 0], 0]; anel = (dd < 530) & (dd > 300) & (abs(g[:, 1] - Y) < 100); med = {}
        for u in np.unique(til[anel]): c = cv2.imread(glob.glob(f'{ent}/lvl{lv}/tiles/{u:03d}_b*')[0]).reshape(-1, 3).mean(0)[::-1]; med[int(u)] = min((np.abs(c - z).sum(), nome) for nome, z in ref.items())
        disc = [u for u, (e, _) in med.items() if e < 60]; cor = med[max(disc, key=lambda u: (til[anel] == u).sum())][1]
        s = (dd < 560) & (abs(g[:, 1] - Y) < 110) & (np.isin(til, disc) | (dd < 290) & (g[:, 1] > Y - 30)); pv = w['p'][np.unique(i[s])]; pr = np.hypot(pv[:, 0] - X, pv[:, 2] - Z); alto = pv[pr < 60, 1].max() - Y; fundo = pv[pr > 440, 1].min() - Y; rb = pr.max()
        chao = lambda r: alto + (fundo - alto) * np.clip((r - 292) / (rb - 292), 0, 1); y = chao(r) + 5 + np.clip(V[:, 1] - base, -60, None); W = np.c_[V[:, 0], y, V[:, 2]]; nome = f'portal_{lv}_{num}'
        os.makedirs(f'{sai}/props/{nome}/textures', exist_ok=True); glb(f'{sai}/props/{nome}.glb', W, G.normais(W, T), UV, T)
        z = im * (1 - verm[..., None]) + np.array(CORES[cor], np.float32) * luz * verm[..., None]; z = z * (1 - azul[..., None]) + (np.array((255, 190, 90), np.float32) * (im.mean(2) / 165)[..., None]) * azul[..., None]; cv2.imwrite(f'{sai}/props/{nome}/textures/{nome}_basecolor.jpg', np.clip(z, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
        novas += nome.encode().ljust(32, b'\0') + np.array([1, 0, 0, X, 0, 1, 0, Y, 0, 0, 1, Z], '<f4').tobytes(); capim = 0
        for (iv, ii), (mv, mi, _, _), qual in zip(ini, ms, range(9)):
            c = mv['p'][mi].mean(1); e = np.hypot(c[:, 0] - X, c[:, 2] - Z)
            if qual == 0: apaga = s
            elif qual == 2: apaga = (e < R) & (abs(c[:, 1] - Y) < 170); capim = int(apaga.sum())
            else: continue
            z = np.frombuffer(b, '<u4', mi.size, ii).reshape(-1, 3).copy(); z[apaga] = 0; b[ii:ii + z.nbytes] = z.tobytes()          # o disco antigo e o capim em cima dele saem
        print(lv, num, cor, 'alto', round(float(alto)), 'fundo', round(float(fundo)), 'raio', round(float(rb)), 'triângulos do disco', int(s.sum()), 'capim', capim)
    struct.pack_into('<I', b, 8, novas.__len__() // 80); b = bytes(b[:oi]) + novas + bytes(b[oi:]); os.makedirs(f'{sai}/lvl{lv}', exist_ok=True); open(f'{sai}/lvl{lv}/cena.bin', 'wb').write(b)
