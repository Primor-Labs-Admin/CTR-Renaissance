#!/usr/bin/env python3
# Borracha dos pneus nao e metal: zera o metal e deixa fosco, so nos texels escuros do pneu (a banda e a lateral, fora do aro).
# Uso: borracha_fosca.py <pasta do kart>/ <nome>
import json, struct, sys, numpy as np, cv2
CT={5126:'<f4',5123:'<u2',5125:'<u4',5121:'u1'}; NC={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
def le(p):
    b=open(p,'rb').read(); l=struct.unpack_from('<I',b,12)[0]; j=json.loads(b[20:20+l]); B=b[28+l:]
    def ac(i):
        a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; n=NC[a['type']]; d=np.dtype(CT[a['componentType']]); o=v.get('byteOffset',0)+a.get('byteOffset',0); st=v.get('byteStride',0) or n*d.itemsize
        return np.ndarray((a['count'],n),d,B,o,(st,d.itemsize)).copy()
    return j,ac
D, k = sys.argv[1], sys.argv[2]
for suf in ('', '_2k'):
    b = cv2.imread(f'{D}/textures/{k}_basecolor{suf}.jpg').astype(int); f = f'{D}/textures/{k}_orm{suf}.jpg'; o = cv2.imread(f); H, W = o.shape[:2]; b = cv2.resize(b.astype(np.uint8), (W, H)).astype(int); m = np.zeros((H, W), np.uint8)
    for lod in (0, 1, 2, 3):
        j, ac = le(f'{D}/runtime/{k}_lod{lod}.glb')
        for n in j['nodes']:
            if n.get('name', '').startswith('wheel_'):
                p = j['meshes'][n['mesh']]['primitives'][0]; P = ac(p['attributes']['POSITION']); t = ac(p['indices']).reshape(-1, 3).astype(int); uv = ac(p['attributes']['TEXCOORD_0']); r = np.linalg.norm(P[t].mean(1)[:, 1:], axis=1); R = np.linalg.norm(P[:, 1:], axis=1).max()
                for q in uv[t[r > R * .72]] * (W, H): cv2.fillConvexPoly(m, np.round(q).astype(np.int32), 255)
    m = cv2.dilate(m, np.ones((5, 5), np.uint8)); m = (m > 0) & (b.max(2) < 110) & (b.max(2) - b.min(2) < 45); a = cv2.GaussianBlur(m.astype(np.float32), (3, 3), 0)[..., None]; x = o.astype(np.float32); y = x.copy(); y[..., 0] = 0; y[..., 1] = np.maximum(y[..., 1], 205)   # BGR: B = metal, G = aspereza
    print(suf or 'cheia', 'texels de borracha', int(m.sum()), 'eram metal', int((m & (o[..., 0] > 90)).sum())); cv2.imwrite(f, x * (1 - a) + y * a, [cv2.IMWRITE_JPEG_QUALITY, 95])
