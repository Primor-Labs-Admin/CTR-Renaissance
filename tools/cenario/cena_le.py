# lê cena.bin (RSC1): malhas (posição, cor, índices, material), instâncias, blocos escondidos e onde cada parte começa
import struct, numpy as np
def le(p):
    b = open(p, 'rb').read(); assert b[:4] == b'RSC1'; nm, ni, nh = struct.unpack_from('<3I', b, 4); o = 16; ms = []
    for _ in range(nm):
        vc, ic, fl = struct.unpack_from('<3I', b, o); o += 12; mat = None
        if fl & 2: mat = struct.unpack_from('<5if', b, o); o += 24
        d = [('p', '<f4', 3), ('n', '<f4', 3), ('c', 'u1', 4)] + ([('u', '<f4', 2), ('t', '<f4', 4), ('s', 'u1', 4)] if fl & 2 else []); d = np.dtype(d)
        v = np.frombuffer(b, d, vc, o); o += d.itemsize * vc; i = np.frombuffer(b, '<u4', ic, o).reshape(-1, 3); o += 4 * ic; ms.append((v, i, fl, mat))
    oi = o; inst = []
    for _ in range(ni): inst.append((b[o:o + 32].split(b'\0')[0].decode(), np.frombuffer(b, '<f4', 12, o + 32))); o += 80
    return b, ms, inst, oi, (nm, ni, nh)
