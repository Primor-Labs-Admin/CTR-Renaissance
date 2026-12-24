#!/usr/bin/env python3
"""Mede as bocas dos dois escapamentos de um kart HD e grava em <kart>_rig.json ("exhaust").
Uso: tools/kart_exhaust.py <kart_id> [--dry]
As bocas são os aros mais recuados da carroceria, acima do eixo, um de cada lado."""
import sys, json, numpy as np, trimesh
k = sys.argv[1]; dry = '--dry' in sys.argv
base = f'assets_hd/{k}/runtime/{k}'
s = trimesh.load(base + '_lod0.glb')
g = [n for n in s.graph.nodes_geometry if 'body' in n][0]
T, gn = s.graph[g]; m = s.geometry[gn].copy(); m.apply_transform(T); v = m.vertices
out = {}
for name, sign in (('left', 1.0), ('right', -1.0)):
    side = v[(v[:, 0] * sign > 0.22) & (v[:, 1] > 0.50) & (v[:, 1] < 0.735) & (v[:, 2] < -0.6)]
    zmin = side[:, 2].min()
    tip = side[side[:, 2] < zmin + 0.05]
    c = (tip.min(0) + tip.max(0)) * 0.5
    out[name] = [round(float(c[0]), 4), round(float(c[1]), 4), round(float(zmin), 4)]
    out[name + '_radius'] = round(float(max(np.ptp(tip[:, 0]), np.ptp(tip[:, 1])) * 0.5), 4)
print(k, out)
if not dry:
    rig = json.load(open(base + '_rig.json')); rig['exhaust'] = out
    json.dump(rig, open(base + '_rig.json', 'w'), indent=1)
