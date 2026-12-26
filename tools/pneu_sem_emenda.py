#!/usr/bin/env python3
# Pneu sem emenda: refaz a roda espelhando a metade de fora (limpa) no friso central. Some a linha do corte e as lascas.
# Uso: pneu_sem_emenda.py <entrada.glb> <saida.glb> <rodas: rl,rr> [distancia do friso central ao eixo do no, medida no lod0]
import json, struct, sys, numpy as np
CT = {5126: '<f4', 5123: '<u2', 5125: '<u4', 5121: 'u1'}; NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
ent, sai, quais = sys.argv[1], sys.argv[2], sys.argv[3].split(','); b = open(ent, 'rb').read(); l = struct.unpack_from('<I', b, 12)[0]; j = json.loads(b[20:20 + l]); B = b[28 + l:]
def ac(i):
    a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; n = NC[a['type']]; d = np.dtype(CT[a['componentType']]); o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    return np.ndarray((a['count'], n), d, B, o, (v.get('byteStride', 0) or n * d.itemsize, d.itemsize)).copy()
dados = [ac(i) for i in range(len(j['accessors']))]; nos = {n['name']: n for n in j['nodes'] if 'mesh' in n}; prim = lambda n: j['meshes'][nos[n]['mesh']]['primitives'][0]
def malha(n): p = prim(n); return p, {k: dados[i] for k, i in p['attributes'].items()}, dados[p['indices']].reshape(-1, 3).astype(np.int64)
for w in quais:
    n = 'wheel_' + w; p, a, t = malha(n); o = np.array(nos[n]['translation'], float); s = np.sign(o[0]); a = {k: v.astype(float) for k, v in a.items()}
    # so a ilha grande conta para achar o centro (as lascas soltas ficam de fora)
    P = a['POSITION']; r = np.linalg.norm(P[:, 1:], axis=1); q = P[r > r.max() * .93, 0]; c = float(sys.argv[4]) * -s if len(sys.argv) > 4 else (q.min() + q.max()) / 2; d = (P[:, 0] - c) * s; V = {k: list(v) for k, v in a.items()}; novo = []; cache = {}
    def corta(i, j):
        k = (min(i, j), max(i, j))
        if k not in cache:
            u = d[k[0]] / (d[k[0]] - d[k[1]])
            for nm in V: x = a[nm][k[0]] * (1 - u) + a[nm][k[1]] * u; V[nm].append(x)
            V['POSITION'][-1][0] = c; cache[k] = len(V['POSITION']) - 1
        return cache[k]
    for tri in t:
        pol = []
        for i, j_ in zip(tri, np.roll(tri, -1)):
            if d[i] >= 0: pol.append(int(i))
            if (d[i] >= 0) != (d[j_] >= 0): pol.append(corta(int(i), int(j_)))
        novo += [(pol[0], pol[m], pol[m + 1]) for m in range(1, len(pol) - 1)]
    V = {k: np.array(v) for k, v in V.items()}; t = np.array(novo); u, inv = np.unique(t, return_inverse=True); t = inv.reshape(-1, 3); V = {k: v[u] for k, v in V.items()}; N = len(u); eixo = abs(V['POSITION'][:, 0] - c) < 1e-6
    V['NORMAL'][eixo, 0] = 0; E = {k: v.copy() for k, v in V.items()}; E['POSITION'][:, 0] = 2 * c - E['POSITION'][:, 0]; E['NORMAL'][:, 0] *= -1
    if 'TANGENT' in E: E['TANGENT'][:, 0] *= -1; E['TANGENT'][:, 3] *= -1
    antes = len(dados[p['indices']]) // 3; t = np.r_[t, t[:, ::-1] + N]
    for k, i in p['attributes'].items():
        x = np.r_[V[k], E[k]]
        if k == 'NORMAL': x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)
        dados[i] = x.astype(dados[i].dtype)
    dados[p['indices']] = t; print(w, 'centro', round(c, 4), 'triangulos', antes, '->', len(t), 'largura', np.ptp(dados[p['attributes']['POSITION']][:, 0]).round(3))
# lascas da carroceria que ficaram dentro da borracha (nao giram com a roda e furam o pneu)
pc, ab, tb = malha('body'); B_ = ab['POSITION'].astype(float); fora = np.zeros(len(tb), bool)
for w in quais:
    n = 'wheel_' + w; p, a, t = malha(n); o = np.array(nos[n]['translation'], float); P = a['POSITION'] + o; R_ = np.linalg.norm(a['POSITION'][:, 1:], axis=1).max(); q = B_[tb]; r = np.linalg.norm(q[:, :, 1:] - o[1:], axis=2)
    m = ((r > R_ * .62) & (r < R_ * 1.04) & (q[:, :, 0] > P[:, 0].min() + .012) & (q[:, :, 0] < P[:, 0].max() - .012)).any(1) & (abs(q[:, :, 0]).min(1) > abs(P[:, 0]).min() - .02); print(w, 'lascas da carroceria', int(m.sum())); fora |= m
if fora.any():
    u, inv = np.unique(tb[~fora], return_inverse=True); dados[pc['indices']] = inv.reshape(-1, 3)
    for k, i in pc['attributes'].items(): dados[i] = ab[k][u]
out = b''; imagens = {im['bufferView']: im for im in j.get('images', []) if 'bufferView' in im}; views = []
for i, (A, d) in enumerate(zip(j['accessors'], dados)):
    if A['type'] == 'SCALAR' and A['componentType'] in (5123, 5125): d = d.reshape(-1, 1); A['componentType'] = 5125 if d.max() > 65534 else 5123; d = d.astype(CT[A['componentType']]); alvo = 34963
    else: alvo = 34962
    out += b'\0' * (-len(out) % 4); views.append({'buffer': 0, 'byteOffset': len(out), 'byteLength': d.nbytes, 'target': alvo}); A['bufferView'] = i; A.pop('byteOffset', None); A['count'] = len(d)
    if 'min' in A: A['min'] = d.min(0).tolist(); A['max'] = d.max(0).tolist()
    out += np.ascontiguousarray(d).tobytes()
for k, im in imagens.items():
    v = j['bufferViews'][k]; o = v.get('byteOffset', 0); out += b'\0' * (-len(out) % 4); im['bufferView'] = len(views); views.append({'buffer': 0, 'byteOffset': len(out), 'byteLength': v['byteLength']}); out += B[o:o + v['byteLength']]
out += b'\0' * (-len(out) % 4); j['bufferViews'] = views; j['buffers'] = [{'byteLength': len(out)}]; J = json.dumps(j, separators=(',', ':')).encode(); J += b' ' * (-len(J) % 4)
if 'so_medir' not in sys.argv: open(sai, 'wb').write(struct.pack('<4sII', b'glTF', 2, 28 + len(J) + len(out)) + struct.pack('<I4s', len(J), b'JSON') + J + struct.pack('<I4s', len(out), b'BIN\0') + out)
