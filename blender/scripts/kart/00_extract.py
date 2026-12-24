#!/usr/bin/env python3
"""Etapa 00: extrai a imagem base color do GLB original sem perdas (bytes originais + PNG)."""
import json, struct, sys, os, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kartcfg import ROOT, SRC_GLB as SRC, WORK as OUT
os.makedirs(OUT, exist_ok=True)
with open(SRC, 'rb') as f:
    magic, ver, length = struct.unpack('<4sII', f.read(12))
    clen, ctype = struct.unpack('<II', f.read(8)); js = json.loads(f.read(clen))
    blen, btype = struct.unpack('<II', f.read(8)); bin_ = f.read(blen)
info = {k: js.get(k) for k in ('asset', 'scene', 'scenes', 'nodes', 'materials', 'textures', 'images', 'samplers', 'meshes')}
info['accessors'] = js.get('accessors')
json.dump(info, open(os.path.join(OUT, 'original_gltf_header.json'), 'w'), indent=1)
for i, img in enumerate(js.get('images', [])):
    bv = js['bufferViews'][img['bufferView']]
    data = bin_[bv.get('byteOffset', 0): bv.get('byteOffset', 0) + bv['byteLength']]
    ext = {'image/png': 'png', 'image/jpeg': 'jpg', 'image/webp': 'webp'}[img['mimeType']]
    raw = os.path.join(OUT, f'basecolor_orig_raw{i}.{ext}')
    open(raw, 'wb').write(data)
    from PIL import Image
    im = Image.open(io.BytesIO(data)); print(i, img['mimeType'], im.size, im.mode, len(data))
    im.save(os.path.join(OUT, 'basecolor_orig.png' if i == 0 else f'basecolor_orig{i}.png'))
print(json.dumps({k: info[k] for k in ('nodes', 'materials', 'textures', 'images', 'samplers', 'meshes')}, indent=1))
print(json.dumps(js['accessors'], indent=None))
