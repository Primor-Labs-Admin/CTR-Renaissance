# blender -b -P glb_malha.py -- <pasta de saída> <triângulos> <arquivo.glb>... : GLB do usuário -> malha leve (npz: v, t, uv) e textura (png)
# Eixos de saída: +Y cima, +Z frente, +X esquerda do personagem.
import bpy, bmesh, sys, os, numpy as np
out, alvo, *arqs = sys.argv[sys.argv.index('--') + 1:]
for arq in arqs:
    nome = os.path.basename(arq).replace('_HD_MASTER.glb', '')
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=arq)
    o = [q for q in bpy.context.scene.objects if q.type == 'MESH'][0]; bpy.context.view_layer.objects.active = o
    b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-6); b.to_mesh(o.data); b.free()   # o GLB vem cortado nas costuras de UV
    n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    d = o.modifiers.new('d', 'DECIMATE'); d.ratio = min(1, int(alvo) / n)
    m = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); m.calc_loop_triangles(); M = np.array(o.matrix_world)
    v = np.empty(len(m.vertices) * 3, 'f'); m.vertices.foreach_get('co', v); v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    t = np.empty(len(m.loop_triangles) * 3, 'i'); m.loop_triangles.foreach_get('vertices', t)
    l = np.empty(len(m.loop_triangles) * 3, 'i'); m.loop_triangles.foreach_get('loops', l)
    uv = np.empty(len(m.loops) * 2, 'f'); m.uv_layers.active.data.foreach_get('uv', uv)
    np.savez(f'{out}/{nome}.npz', v=np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1), t=t.reshape(-1, 3), uv=uv.reshape(-1, 2)[l].reshape(-1, 3, 2))
    for i in bpy.data.images:
        if i.size[0] > 64: i.filepath_raw = f'{out}/{nome}.png'; i.file_format = 'PNG'; i.save()
    print('MALHA', nome, n, '->', len(t) // 3, flush=True)
