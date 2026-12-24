"""Close-ups da pose sentada (clipe e quadro à escolha) para conferir mãos/volante, pés/assoalho, mochila/encosto.
Uso: 09d_seat_closeups.py -- [clip] [frame] [saida.jpg]"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from nginlib import *
a = args()
clip = a[0] if a else 'sit_idle'; fr = int(a[1]) if len(a) > 1 else 0
out = a[2] if len(a) > 2 else f'{EVID}/09_sentado_closeups_{clip}.jpg'
open_blend(os.path.join(BLEND_DIR, 'ngin_anim.blend'))
rig = bpy.data.objects['ngin_rig']
AINFO = json.load(open(os.path.join(WORK, 'anim_info.json')))['clips']
LOD = os.environ.get('LOD', 'LOD0')
for o in bpy.context.scene.objects:
    if o.type == 'MESH' and o.name.startswith('ngin_'):
        o.hide_render = o.name != f'ngin_{LOD}'
for o in bpy.data.collections['CTRL'].objects:
    o.hide_render = True
rig.animation_data.action = bpy.data.actions[clip]
bpy.context.scene.frame_set(fr)
w = bpy.data.objects['CTRL_wheel']
ang = AINFO[clip]['wheel_deg'][min(fr, len(AINFO[clip]['wheel_deg']) - 1)]
w.matrix_world = Matrix([list(r) for r in w['rest_matrix']]) @ Matrix.Rotation(math.radians(ang), 4, 'Z')
# kart cinza médio para dar contraste
km = bpy.data.materials.new('kartgrey'); km.use_nodes = True
km.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.25, 0.32, 0.45, 1)
for o in bpy.data.collections['REF_KART'].objects:
    if o.type == 'MESH':
        o.data.materials.clear(); o.data.materials.append(km)
setup_render((720, 640), samples=16); add_lights(center=(0, 0, 0.6), scale=2)
shots = [('piloto (por trás/cima)', (0, -0.15, 0.62), 1.6, 180, 35, 50, None), ('maos frente', (0, -0.25, 0.60), 1.5, 0, 25, 50, None), ('mao esq', (0.16, -0.25, 0.62), 1.0, 70, 20, 60, None), ('mao dir', (-0.16, -0.25, 0.62), 1.0, -70, 20, 60, None),
         ('pes frente-cima', (0, -0.3, 0.25), 1.8, 0, 50, 50, None), ('pe esq lado', (0.2, -0.25, 0.25), 1.6, 90, 8, 50, None), ('pe dir lado', (-0.2, -0.25, 0.25), 1.6, -90, 8, 50, None), ('mochila x encosto (lado)', (0, 0.25, 0.75), 2.0, 90, 5, 50, None),
         ('mochila 3/4 tras', (0, 0.2, 0.75), 2.2, 150, 20, 50, None), ('corte x=0', (0, 0, 0.7), 5.0, 90, 0, 0, 1.7), ('corte x=+0.135 (perna esq)', (0.135, 0, 0.7), 5.0, 90, 0, 0, 1.7), ('corte x=-0.135 (perna dir)', (-0.135, 0, 0.7), 5.0, -90, 0, 0, 1.7)]
ps = []
for i, (n, c, d, az, el, lens, ortho) in enumerate(shots):
    cam = view_cam(f'c{i}', c, d, az, el, lens=lens or 50, ortho=ortho)
    if ortho:
        cam.data.clip_start = d - 0.004
    p = f'{TMP}/cu9_{i}.png'; render_to(p, cam); ps.append(p)
montage(ps, out, cols=4, labels=[s[0] for s in shots])
