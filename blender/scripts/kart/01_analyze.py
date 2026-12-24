"""Etapa 01: análise do GLB original (ilhas, estatísticas) + renders de reconhecimento."""
import bpy, sys, os, json, math, time
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from kartlib import *
reset()
ob = import_original()
print('rot', tuple(ob.rotation_euler), 'scale', tuple(ob.scale), 'parent', ob.parent)
me = ob.data
co, lv, uv = mesh_arrays(me)
print('verts', len(co), 'polys', len(me.polygons), 'bbox', co.min(0), co.max(0))
t = time.time()
# ilhas por posição soldada
key = np.round(co / 1e-6).astype(np.int64)
_, inv = np.unique(key, axis=0, return_inverse=True)
tri = lv.reshape(-1, 3); wt = inv[tri]
edges = np.concatenate([wt[:, [0, 1]], wt[:, [1, 2]], wt[:, [2, 0]]])
lab = components(inv.max() + 1, edges)
print('welded verts', inv.max() + 1, 'islands', lab.max() + 1, 'time', time.time() - t)
# ilhas sem soldar
edges2 = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
lab2 = components(len(co), edges2)
print('unwelded islands', lab2.max() + 1)
setup_render('BLENDER_EEVEE', (1000, 750), 16)
print('engine', bpy.context.scene.render.engine)
setup_world(1.0); three_point()
np.save(f"{TMP}/lab_welded.npy", lab[inv]); print("sizes", np.sort(np.bincount(lab))[::-1])
c = (co.min(0) + co.max(0)) / 2
wc = ob.matrix_world @ Vector(c)
views = {'front': (0, -2.0, 0.4), 'back': (0, 2.0, 0.5), 'left': (2.0, 0, 0.3), 'right': (-2.0, 0, 0.3), 'top': (0, -0.01, 2.2), 'q1': (1.3, -1.5, 0.9), 'q2': (-1.3, 1.5, 0.9), 'bottom': (0, 0.01, -2.2)}
paths = []
for n, l in views.items():
    cam = add_camera(n, Vector(l) + wc, wc, lens=60)
    p = f'{TMP}/an_{n}.png'; render_to(p, cam); paths.append(p)
contact_sheet(paths, f'{TMP}/an_sheet.jpg', cols=4)
np.savez(f'{TMP}/orig_arrays.npz', co=co, tri=tri, uv=uv, weld=inv, lab=lab[inv])
