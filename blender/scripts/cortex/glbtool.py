"""Leitura/escrita mínima de GLB (glTF 2.0 binário) em Python puro, para injetar animações/texturas e validar."""
import json, struct
import numpy as np

CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


class GLB:
    def __init__(self, path=None):
        self.j = {'asset': {'version': '2.0'}}; self.bin = bytearray()
        if path:
            d = open(path, 'rb').read()
            magic, ver, length = struct.unpack_from('<4sII', d, 0)
            assert magic == b'glTF' and ver == 2
            off = 12
            while off < length:
                clen, ctype = struct.unpack_from('<I4s', d, off); off += 8
                chunk = d[off:off + clen]; off += clen
                if ctype == b'JSON':
                    self.j = json.loads(chunk.decode('utf-8'))
                elif ctype == b'BIN\x00':
                    self.bin = bytearray(chunk)
            if self.j.get('buffers'):
                self.bin = self.bin[:self.j['buffers'][0]['byteLength']]

    def accessor(self, i):
        a = self.j['accessors'][i]; bv = self.j['bufferViews'][a['bufferView']]
        dt = CT[a['componentType']]; nc = NC[a['type']]
        off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        stride = bv.get('byteStride')
        isz = np.dtype(dt).itemsize * nc
        if stride and stride != isz:
            raw = np.frombuffer(bytes(self.bin), np.uint8, count=stride * (a['count'] - 1) + isz, offset=off)
            idx = (np.arange(a['count'])[:, None] * stride + np.arange(isz)[None, :]).ravel()
            arr = np.frombuffer(raw[idx].tobytes(), dt)
        else:
            arr = np.frombuffer(bytes(self.bin), dt, count=a['count'] * nc, offset=off)
        return arr.reshape(a['count'], nc) if nc > 1 else arr

    def add_view(self, data, target=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        off = len(self.bin); self.bin += data
        bv = {'buffer': 0, 'byteOffset': off, 'byteLength': len(data)}
        if target:
            bv['target'] = target
        self.j.setdefault('bufferViews', []).append(bv)
        return len(self.j['bufferViews']) - 1

    def add_accessor(self, arr, typ, minmax=False):
        arr = np.ascontiguousarray(arr, np.float32)
        bv = self.add_view(arr.tobytes())
        a = {'bufferView': bv, 'componentType': 5126, 'count': int(arr.shape[0]), 'type': typ}
        if minmax:
            a['min'] = [float(arr.min())]; a['max'] = [float(arr.max())]
        self.j.setdefault('accessors', []).append(a)
        return len(self.j['accessors']) - 1

    def add_image(self, path, mime):
        bv = self.add_view(open(path, 'rb').read())
        self.j.setdefault('images', []).append({'bufferView': bv, 'mimeType': mime})
        return len(self.j['images']) - 1

    def save(self, path):
        while len(self.bin) % 4:
            self.bin.append(0)
        self.j['buffers'] = [{'byteLength': len(self.bin)}]
        js = json.dumps(self.j, separators=(',', ':')).encode('utf-8')
        while len(js) % 4:
            js += b' '
        total = 12 + 8 + len(js) + 8 + len(self.bin)
        with open(path, 'wb') as f:
            f.write(struct.pack('<4sII', b'glTF', 2, total))
            f.write(struct.pack('<I4s', len(js), b'JSON')); f.write(js)
            f.write(struct.pack('<I4s', len(self.bin), b'BIN\x00')); f.write(bytes(self.bin))

    # ---- utilidades de inspeção
    def joints(self, skin=0):
        s = self.j['skins'][skin]
        return [self.j['nodes'][i].get('name') for i in s['joints']], s['joints']

    def parents(self):
        par = {}
        for i, n in enumerate(self.j['nodes']):
            for c in n.get('children', []):
                par[c] = i
        return par


def add_animations(g, bake, info, clips=None, pose_two_keys=True):
    """bake: dict npz com '<clip>__R' [F,J,4] xyzw e '<clip>__T' [F,J,3] em espaço local glTF; ordem dos ossos em bake['order']."""
    order = [str(x) for x in bake['order']]
    name2node = {n.get('name'): i for i, n in enumerate(g.j['nodes'])}
    g.j['animations'] = []
    TR = ('root', 'pelvis', 'brow_l', 'brow_r')
    for name, inf in info.items():
        if clips and name not in clips:
            continue
        R = np.array(bake[name + '__R']); T = np.array(bake[name + '__T'])
        if R.shape[0] == 1 and pose_two_keys:
            R = np.concatenate([R, R]); T = np.concatenate([T, T])
        times = (np.arange(R.shape[0]) / float(inf['fps'])).astype(np.float32)
        ti = g.add_accessor(times, 'SCALAR', minmax=True)
        samplers = []; channels = []
        for j, bn in enumerate(order):
            node = name2node[bn]
            ro = g.add_accessor(R[:, j], 'VEC4')
            samplers.append({'input': ti, 'output': ro, 'interpolation': 'LINEAR'})
            channels.append({'sampler': len(samplers) - 1, 'target': {'node': node, 'path': 'rotation'}})
            if bn in TR:
                to = g.add_accessor(T[:, j], 'VEC3')
                samplers.append({'input': ti, 'output': to, 'interpolation': 'LINEAR'})
                channels.append({'sampler': len(samplers) - 1, 'target': {'node': node, 'path': 'translation'}})
        g.j['animations'].append({'name': name, 'samplers': samplers, 'channels': channels})
    return g


def skeleton_only(src):
    """Novo GLB só com os nós das juntas + skin (IBM) do GLB de origem; sem malha, material ou imagem."""
    names, idx = src.joints()
    remap = {old: new for new, old in enumerate(idx)}
    g = GLB()
    g.j['asset'] = {'version': '2.0', 'generator': 'CTR-Renaissance cortex pipeline'}
    nodes = []
    for old in idx:
        n = dict(src.j['nodes'][old]); n.pop('mesh', None); n.pop('skin', None)
        ch = [remap[c] for c in n.get('children', []) if c in remap]
        if ch:
            n['children'] = ch
        else:
            n.pop('children', None)
        nodes.append(n)
    g.j['nodes'] = nodes
    par = src.parents()
    roots = [remap[o] for o in idx if par.get(o) not in remap]
    g.j['scenes'] = [{'name': 'Scene', 'nodes': roots}]; g.j['scene'] = 0
    ibm = np.array(src.accessor(src.j['skins'][0]['inverseBindMatrices']), np.float32)
    g.j['skins'] = [{'name': src.j['skins'][0].get('name', 'cortex_rig'), 'joints': list(range(len(idx))), 'skeleton': roots[0],
                     'inverseBindMatrices': g.add_accessor(ibm, 'MAT4')}]
    return g
