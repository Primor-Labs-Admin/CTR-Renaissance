#!/usr/bin/env python3
# Rodas de um kart HD: devolve à roda o pedaço de pneu que ficou na carroceria, tira as tampas do corte,
# põe o eixo no centro do pneu e deixa o pneu redondo.
# Uso: rodas_kart.py <entrada.glb> <saida.glb> <rodas: rl,rr> [so_medir]
import json, struct, sys, numpy as np
CT = {5126: '<f4', 5123: '<u2', 5125: '<u4', 5121: 'u1'}; NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
ent, sai, quais = sys.argv[1], sys.argv[2], sys.argv[3].split(','); b = open(ent, 'rb').read(); l = struct.unpack_from('<I', b, 12)[0]; j = json.loads(b[20:20 + l]); B = b[28 + l:]
def ac(i):
    a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; n = NC[a['type']]; d = np.dtype(CT[a['componentType']]); o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    return np.ndarray((a['count'], n), d, B, o, (v.get('byteStride', 0) or n * d.itemsize, d.itemsize)).copy()
dados = [ac(i) for i in range(len(j['accessors']))]; nos = {n['name']: n for n in j['nodes'] if 'mesh' in n}; prim = lambda n: j['meshes'][nos[n]['mesh']]['primitives'][0]
def malha(n): p = prim(n); return p, {k: dados[i] for k, i in p['attributes'].items()}, dados[p['indices']].reshape(-1, 3).astype(np.int64)
pc, ac_, tc = malha('body'); bv = ac_['POSITION'].astype(float)
def medida(v):                                                        # centro e raios em z e y do pneu
    return (v[:, 1:].min(0) + v[:, 1:].max(0)) / 2, (v[:, 1:].max(0) - v[:, 1:].min(0)) / 2
for w in ('fl', 'fr', 'rl', 'rr'):
    n = 'wheel_' + w; p, a, t = malha(n); o = np.array(nos[n]['translation'], float); v = a['POSITION'].astype(float) + o; s = np.sign(o[0])
    c, r = medida(v); corte = (v[:, 0] * s).min()
    def tampa(P, T): return (abs(P[T][:, :, 0] * s - corte) < 1.5e-3).all(1) & (np.linalg.norm(P[T].mean(1)[:, 1:] - c, axis=1) < r.max() * 1.02)
    if w in quais:
        d = np.linalg.norm(bv[:, 1:] - c, axis=1); dentro = (d < r.max() * 1.06) & (bv[:, 0] * s > corte - .115) & (bv[:, 0] * s < corte + 2e-3); m = dentro[tc].all(1); tp = tampa(bv, tc)
        muda = tc[m & ~tp]; tc = tc[~(m | tp)]; t = t[~tampa(v, t)]; u, inv = np.unique(muda, return_inverse=True); print(w, 'corte', round(corte, 3), 'triângulos movidos', len(muda), 'tampas', int(tp.sum()))
        t = np.r_[t, inv.reshape(-1, 3) + len(v)]; v = np.r_[v, bv[u]]
        for k in a:
            if k != 'POSITION': a[k] = np.r_[a[k], ac_[k][u]]
        c, r = medida(v)
    alvo = r.max(); print(w, 'raios y,z', r.round(4), 'centro', c.round(4), 'eixo antes', o[1:].round(4)); novo = np.array([o[0], c[0], c[1]]); v = v - novo; v[:, 1:] *= alvo / r; novo[1] = alvo + .001 if abs(c[0] - r[0]) < .02 else novo[1]
    nos[n]['translation'] = novo.tolist(); a['POSITION'] = v.astype('<f4')
    for k, i in p['attributes'].items(): dados[i] = a[k]
    dados[p['indices']] = t
dados[pc['indices']] = tc
u, inv = np.unique(tc, return_inverse=True); dados[pc['indices']] = inv.reshape(-1, 3)
for k, i in pc['attributes'].items(): dados[i] = ac_[k][u]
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
