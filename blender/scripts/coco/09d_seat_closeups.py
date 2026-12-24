"""Close-ups da pose sentada (mãos no volante, pés, assento, ombros, rabo de cavalo x encosto) a partir de coco_anim.blend.
Uso: 09d_seat_closeups.py -- [clipe] [quadro] [saida.jpg]"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from cocolib import *
a = args()
clip = a[0] if a else 'sit_idle'; fr = int(a[1]) if len(a) > 1 else 0
out = a[2] if len(a) > 2 else f'{EVID}/09_sentada_closeups.jpg'
open_blend(os.path.join(BLEND_DIR, 'coco_anim.blend'))
rig = bpy.data.objects['coco_rig']
LOD = os.environ.get('LOD', 'LOD0')
for o in bpy.context.scene.objects:
    if o.type == 'MESH' and o.name.startswith('coco_'):
        o.hide_render = o.name != f'coco_{LOD}'
for o in bpy.data.collections['CTRL'].objects:
    o.hide_render = True
AINFO = json.load(open(os.path.join(WORK, 'anim_info.json')))['clips']
rig.animation_data.action = bpy.data.actions[clip]
bpy.context.scene.frame_set(fr)
w = bpy.data.objects['CTRL_wheel']
ang = AINFO[clip]['wheel_deg'][min(fr, len(AINFO[clip]['wheel_deg']) - 1)]
w.matrix_world = Matrix([list(r) for r in w['rest_matrix']]) @ Matrix.Rotation(math.radians(ang), 4, 'Z')
setup_render((760, 680), samples=16); add_lights(center=(0, 0, 0.6), scale=2)
shots = [('maos_cima', (0, -0.22, 0.62), 1.5, 180, 55, 60), ('mao_esq', (0.15, -0.24, 0.62), 1.1, 60, 15, 60), ('mao_dir', (-0.15, -0.24, 0.62), 1.1, -60, 15, 60), ('maos_frente', (0, -0.24, 0.60), 1.3, 0, 10, 60),
         ('pes_frente', (0, -0.33, 0.25), 1.5, 25, 35, 60), ('pes_lado', (0, -0.3, 0.25), 1.6, 90, 5, 60), ('assento_tras', (0, 0.15, 0.55), 2.2, 180, 25, 60), ('assento_lado', (0, 0.1, 0.55), 2.2, 100, 5, 60),
         ('ombro_esq', (0.15, 0.0, 0.75), 1.3, 40, 10, 60), ('ombro_dir', (-0.15, 0.0, 0.75), 1.3, -40, 10, 60), ('rabo_tras', (0.1, 0.3, 0.95), 2.0, 160, 15, 60), ('rosto', (0, -0.1, 1.15), 1.6, 15, 5, 60)]
ps = []
for n, c, d, az, el, lens in shots:
    cam = view_cam(n, c, d, az, el, lens=lens)
    p = f'{TMP}/sc_{clip}_{n}.png'; render_to(p, cam); ps.append(p)
cut = view_cam('cut', (0, -0.05, 0.6), 5.0, 90, 0, ortho=1.5); cut.data.clip_start = 5.0 - 0.10
p = f'{TMP}/sc_{clip}_cut.png'; render_to(p, cut); ps.append(p)
cut2 = view_cam('cut2', (0, -0.05, 0.6), 5.0, 90, 0, ortho=1.5); cut2.data.clip_start = 5.0 + 0.0
p = f'{TMP}/sc_{clip}_cut2.png'; render_to(p, cut2); ps.append(p)
montage(ps, out, cols=4, labels=[s[0] for s in shots] + ['corte x=+0.10', 'corte x=0'])
