"""Etapa 03: renders de verificação da separação em peças (cores chapadas, peças isoladas, backface)."""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(__file__))
from kartlib import *
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f'{NAME}_master.blend'))
COL = {'body': (0.6, 0.6, 0.6), 'wheel_fl': (1, 0.1, 0.1), 'wheel_fr': (0.1, 0.8, 0.1), 'wheel_rl': (0.1, 0.3, 1), 'wheel_rr': (1, 0.8, 0.0), 'steering_wheel': (1, 0.1, 0.9)}
objs = {o.name: o for o in bpy.data.collections['MASTER'].objects}
for n, o in objs.items():
    o.data.materials.clear(); o.data.materials.append(flat_mat('c_' + n, COL[n]))
setup_render('BLENDER_EEVEE', (1000, 750), 16); setup_world(0.9); three_point()
tg = Vector((0, -0.05, 0.4))
views = {'q_fl': (2.6, -3.0, 1.9), 'q_rr': (-2.6, 3.0, 1.9), 'q_fr': (-2.6, -3.0, 1.3), 'q_rl': (2.6, 3.0, 1.3), 'top': (0, -0.01, 5), 'bottom': (0, 0.01, -5), 'left': (4.5, 0, 0.4), 'front': (0, -4.5, 0.5)}
ps = []
for n, l in views.items():
    cam = add_camera(n, Vector(l), tg, lens=60); p = f'{TMP}/cs_{n}.png'; render_to(p, cam); ps.append(p)
contact_sheet(ps, ev('01_pecas_cores.jpg'), cols=4)
# peças isoladas: rodas vistas por dentro e volante; corpo sem rodas
ps = []
def only(names):
    for n, o in objs.items(): o.hide_render = n not in names
for k in ('fl', 'fr', 'rl', 'rr'):
    o = objs['wheel_' + k]; only([o.name]); c = o.location; sx = 1 if c.x > 0 else -1
    cam = add_camera('in_' + k, c + Vector((-sx * 1.1, 0.5, 0.35)), c, lens=50); p = f'{TMP}/iso_in_{k}.png'; render_to(p, cam); ps.append(p)
for k in ('fl', 'rl'):
    o = objs['wheel_' + k]; only([o.name]); c = o.location
    cam = add_camera('out_' + k, c + Vector((1.2, -0.4, 0.2)), c, lens=50); p = f'{TMP}/iso_out_{k}.png'; render_to(p, cam); ps.append(p)
o = objs['steering_wheel']; only([o.name]); c = o.location
for i, l in enumerate([(0.3, 0.6, 0.45), (0.4, -0.6, 0.0), (0, 0.887, 0.462)]):
    cam = add_camera(f'sw{i}', c + Vector(l) * 0.8, c, lens=50); p = f'{TMP}/iso_sw{i}.png'; render_to(p, cam); ps.append(p)
only(['body'])
for i, (l, t) in enumerate([((1.6, -1.6, 0.6), (0.3, -0.5, 0.25)), ((1.6, 1.8, 0.7), (0.3, 0.55, 0.25)), ((0.25, 0.5, 1.1), (0, -0.3, 0.45))]):
    cam = add_camera(f'b{i}', Vector(l), Vector(t), lens=50); p = f'{TMP}/iso_b{i}.png'; render_to(p, cam); ps.append(p)
contact_sheet(ps, ev('02_pecas_isoladas.jpg'), cols=4)
