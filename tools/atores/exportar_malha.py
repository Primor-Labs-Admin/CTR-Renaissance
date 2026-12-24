# blender -b arquivo.blend -P exportar_malha.py -- saida.npz : malha triangulada (vértices, triângulos, UV) e textura
import bpy, sys, numpy as np
out = sys.argv[-1]
m = [o for o in bpy.data.objects if o.type == 'MESH'][0].data
m.calc_loop_triangles()
v = np.empty(len(m.vertices) * 3, 'f'); m.vertices.foreach_get('co', v)
t = np.empty(len(m.loop_triangles) * 3, 'i'); m.loop_triangles.foreach_get('vertices', t)
l = np.empty(len(m.loop_triangles) * 3, 'i'); m.loop_triangles.foreach_get('loops', l)
uv = np.empty(len(m.loops) * 2, 'f'); m.uv_layers.active.data.foreach_get('uv', uv)
np.savez(out, v=v.reshape(-1, 3), t=t.reshape(-1, 3), uv=uv.reshape(-1, 2)[l].reshape(-1, 3, 2))
for i in bpy.data.images:
    if i.size[0] > 64:
        i.filepath_raw = out[:-4] + '.png'; i.file_format = 'PNG'; i.save()
