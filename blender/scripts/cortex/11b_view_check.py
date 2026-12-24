import bpy, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from cortexlib import *
reset(); bpy.context.scene.render.fps = 30
bpy.ops.import_scene.gltf(filepath=os.path.join(RUNTIME, 'cortex_view.glb'))
arm = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE'][0]
me = [o for o in bpy.context.scene.objects if o.type == 'MESH'][0]
print('VIEW', tri_count(me), len(bpy.data.actions), [i.size[:] for i in bpy.data.images], [n.type for n in me.data.materials[0].node_tree.nodes])
setup_render((800, 800)); add_lights(center=(0, 0, 0.7), scale=2)
ps = []
for clip, fr in (('present', 45), ('stand_victory', 30)):
    a = bpy.data.actions[clip]; arm.animation_data.action = a
    try:
        if a.slots and arm.animation_data.action_slot is None: arm.animation_data.action_slot = a.slots[0]
    except Exception as e: print(e)
    bpy.context.scene.frame_set(fr)
    for i, cam in enumerate([view_cam('a', (0, -0.05, 0.8), 4.0, 30, 12, lens=70), view_cam('b', (0, 0, 1.1), 2.0, 15, 5, lens=70)]):
        p = f'{TMP}/vw_{clip}_{i}.png'; render_to(p, cam); ps.append(p)
montage(ps, f'{EVID}/12_view_glb_reimport.jpg', cols=4, labels=['cortex_view.glb present f45', 'idem close', 'cortex_view.glb stand_victory f30', 'idem close'])
