"""Closes da pose sentada (sit_idle quadro 0, ou outro clipe/quadro): mãos no volante, pés, quadril, ombros, costas.
Uso: 09d_seat_closeups.py -- live|baked [clip] [u 0..1] [saida.jpg]"""
import sys, os, importlib
sys.path.insert(0, os.path.dirname(__file__))
from tinylib import *
a = args()
mode = a[0] if a else 'live'
clip = a[1] if len(a) > 1 else 'sit_idle'
u = float(a[2]) if len(a) > 2 else 0.0
out = a[3] if len(a) > 3 else f'{EVID}/08_sentado_closeups.jpg'
A = importlib.import_module('09_anims')
if mode == 'baked':
    open_blend(os.path.join(BLEND_DIR, 'tiny_anim.blend'))
rig = bpy.data.objects['tiny_rig']
LOD = os.environ.get('LOD', 'LOD0')
for o in bpy.context.scene.objects:
    if o.type == 'MESH' and o.name.startswith('tiny_'):
        o.hide_render = o.name != f'tiny_{LOD}'
for o in bpy.data.collections['CTRL'].objects:
    o.hide_render = True
fn = {c[0]: c for c in A.CLIPS}[clip]
if mode == 'live':
    A.apply(fn[4](u))
else:
    info = json.load(open(os.path.join(WORK, 'anim_info.json')))['clips'][clip]
    rig.animation_data.action = bpy.data.actions[clip]
    f = int(round(u * fn[1])); bpy.context.scene.frame_set(f)
    w = bpy.data.objects['CTRL_wheel']
    w.matrix_world = Matrix([list(r) for r in w['rest_matrix']]) @ Matrix.Rotation(math.radians(info['wheel_deg'][min(f, len(info['wheel_deg']) - 1)]), 4, 'Z')
bpy.context.view_layer.update()
pb = rig.pose.bones
P = lambda n: (rig.matrix_world @ pb[n].head)
hands = (P('grip_l') + P('grip_r')) / 2; feet = (P('foot_l') + P('foot_r')) / 2; hip = P('pelvis'); sh = (P('upperarm_l') + P('upperarm_r')) / 2; head = P('head')
setup_render((760, 680), samples=16); add_lights(center=(0, 0, 0.6), scale=2)
shots = [('maos_piloto', hands, 1.6, 180, 35), ('maos_frente', hands, 1.6, 0, 15), ('mao_esq', hands, 1.5, 75, 10), ('mao_dir', hands, 1.5, -75, 10), ('maos_cima', hands, 1.6, 0, 80), ('maos_baixo', hands, 1.5, 20, -35),
         ('pes_cima', feet, 1.8, 0, 70), ('pes_frente', feet, 1.8, 20, 20), ('pes_lado', feet, 1.8, 90, 5), ('quadril_lado', hip, 1.9, 90, 5), ('quadril_34', hip, 1.9, 140, 25), ('costas', hip + Vector((0, 0, 0.3)), 2.6, 180, 15),
         ('ombro_esq', P('upperarm_l'), 1.7, 60, 15), ('ombro_dir', P('upperarm_r'), 1.7, -60, 15), ('ombros_cima', sh, 2.4, 0, 75), ('cabeca', head, 1.7, 30, 5), ('tras_34', hip + Vector((0, 0, 0.3)), 3.0, 215, 20), ('frente', hip + Vector((0, 0, 0.3)), 3.2, 0, 5)]
ps = []
for n, c, d, az, el in shots:
    p = f'{TMP}/cu_{n}.png'; render_to(p, view_cam(n, c, d, az, el, lens=60)); ps.append(p)
montage(ps, out, cols=6, labels=[s_[0] for s_ in shots])
print('CLOSEUPS', out)
