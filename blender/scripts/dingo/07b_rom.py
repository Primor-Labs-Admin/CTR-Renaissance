"""Teste de amplitude de movimento (ROM): aplica poses FK e renderiza o LOD escolhido.
Uso: 07b_rom.py -- [blend] [LOD] [saida.jpg]"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from dingolib import *
from rigtools import *
a = args()
open_blend(a[0] if a else os.path.join(BLEND_DIR, 'dingo_skinned.blend'))
lod = a[1] if len(a) > 1 else 'LOD1'
out = a[2] if len(a) > 2 else f'{EVID}/07_rom_{lod}.jpg'
rig = bpy.data.objects['dingo_rig']
mesh = bpy.data.objects[f'dingo_{lod}']
for o in bpy.context.scene.objects:
    if o.type == 'MESH':
        o.hide_render = o is not mesh
S = float(rig.get('char_scale', 1.0))
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def arms_forward():
    for s in ('_l', '_r'):
        aim(rig, 'upperarm' + s, (0, -1, 0))


def elbows():
    arms_forward()
    for s, sg in (('_l', 1), ('_r', -1)):
        rot(rig, 'forearm' + s, Z, -90 * sg)       # antebraços para dentro


def elbows_up():
    for s, sg in (('_l', 1), ('_r', -1)):
        aim(rig, 'upperarm' + s, (sg, 0, 0))
        rot(rig, 'forearm' + s, Y, -90 * sg)


def arms_up():
    for s, sg in (('_l', 1), ('_r', -1)):
        aim(rig, 'upperarm' + s, (sg * 0.35, 0, 1))


def arms_down():
    for s, sg in (('_l', 1), ('_r', -1)):
        aim(rig, 'upperarm' + s, (sg * 0.12, 0, -1))


def sit():
    for s in ('_l', '_r'):
        rot(rig, 'thigh' + s, X, 90)
        rot(rig, 'shin' + s, X, -90)


def step():
    rot(rig, 'thigh_l', X, 60); rot(rig, 'shin_l', X, -70); rot(rig, 'thigh_r', X, -30); rot(rig, 'foot_r', X, 30); rot(rig, 'toe_l', X, -30)


def head_l():
    rot(rig, 'head', Z, 45)


def head_r():
    rot(rig, 'head', Z, -45)


def head_nod():
    rot(rig, 'head', X, 30); rot(rig, 'neck', X, 10)


def head_back():
    rot(rig, 'head', X, -25); rot(rig, 'neck', X, -10)


def head_tilt():
    rot(rig, 'head', Y, 25)


def twist():
    rot(rig, 'spine', Z, 20); rot(rig, 'chest', Z, 20)


def bend():
    rot(rig, 'spine', X, 20); rot(rig, 'chest', X, 20)


def sidebend():
    rot(rig, 'spine', Y, 15); rot(rig, 'chest', Y, 15)


def fists():
    arms_forward()
    for s in ('_l', '_r'):
        curl_fingers(rig, s, 1.0)


def half_grip():
    arms_forward()
    for s in ('_l', '_r'):
        curl_fingers(rig, s, 0.6)


def face():
    for s, sg in (('_l', 1), ('_r', -1)):
        pb = rig.pose.bones['brow' + s]
        r = rest_q(rig, 'brow' + s)
        pb.location = r.inverted() @ Vector((0, 0, 0.012 * S))
        rot(rig, 'ear' + s, X, 30); rot(rig, 'ear' + s, Y, 20 * sg)
    rot(rig, 'jaw', X, 18)


def jaw_open():
    rot(rig, 'jaw', X, 25)


def jaw_close():
    rot(rig, 'jaw', X, -6)


def tail_up():
    for i in range(1, 7):
        rot(rig, f'tail_{i}', X, 14)


def tail_side():
    for i in range(1, 7):
        rot(rig, f'tail_{i}', Z, 22)


def tail_side2():
    for i in range(1, 7):
        rot(rig, f'tail_{i}', Z, -22)


def sit_tail():
    sit()
    rot(rig, 'tail_1', Z, 60); rot(rig, 'tail_2', Z, 30); rot(rig, 'tail_1', X, 25)


def wrists():
    arms_forward()
    rot(rig, 'hand_l', X, 45); rot(rig, 'hand_r', Z, 40)


def shrug():
    for s, sg in (('_l', 1), ('_r', -1)):
        rot(rig, 'clavicle' + s, Y, -25 * sg)


POSES = [('repouso', lambda: None), ('bracos_frente', arms_forward), ('cotovelos_90', elbows), ('cotovelos_cima', elbows_up), ('bracos_cima', arms_up), ('bracos_baixo', arms_down),
         ('sentado_90_90', sit), ('passo', step), ('cabeca_esq45', head_l), ('cabeca_dir45', head_r), ('cabeca_baixo', head_nod), ('cabeca_tras', head_back), ('cabeca_incl', head_tilt),
         ('torcao', twist), ('flexao', bend), ('lateral', sidebend), ('punhos', fists), ('meia_pegada', half_grip), ('rosto_orelhas', face), ('pulsos', wrists), ('ombros', shrug),
         ('boca_aberta', jaw_open), ('boca_fechada', jaw_close), ('cauda_cima', tail_up), ('cauda_esq', tail_side), ('cauda_dir', tail_side2), ('sentado_cauda', sit_tail)]
only = a[3].split(',') if len(a) > 3 else None
RES = int(os.environ.get("ROMRES", "560"))
setup_render((RES, int(RES * 8 / 7))); add_lights(scale=S)
cen = (0.05 * S, 0.06 * S, 0.47 * S)
cams = [view_cam('c0', cen, 3.6 * S, 30, 12, lens=85), view_cam('c1', cen, 3.6 * S, 150, 12, lens=85), view_cam('c2', cen, 3.6 * S, -80, 5, lens=85)]
HC = (0, -0.08 * S, 0.74 * S); HD = (0.19 * S, -0.27 * S, 0.60 * S)
closeups = {'punhos': (HD, 1.2 * S, 50, 10), 'meia_pegada': (HD, 1.2 * S, 50, -20), 'rosto_orelhas': (HC, 1.6 * S, 30, 5),
            'cabeca_esq45': (HC, 1.7 * S, 10, 0), 'cabeca_dir45': (HC, 1.7 * S, 150, 10), 'cabeca_baixo': (HC, 1.7 * S, 80, 0), 'cabeca_tras': (HC, 1.7 * S, 80, 0),
            'cabeca_incl': (HC, 1.7 * S, 0, 0), 'sentado_90_90': ((0, -0.05 * S, 0.3 * S), 1.8 * S, 60, 0), 'pulsos': ((0, -0.3 * S, 0.55 * S), 1.6 * S, 0, 30),
            'boca_aberta': (HC, 1.4 * S, 75, -5), 'boca_fechada': (HC, 1.4 * S, 75, -5), 'cauda_cima': ((0.1 * S, 0.2 * S, 0.2 * S), 2.2 * S, 100, 10),
            'cauda_esq': ((0.1 * S, 0.2 * S, 0.2 * S), 2.4 * S, 0, 70), 'cauda_dir': ((0.1 * S, 0.2 * S, 0.2 * S), 2.4 * S, 0, 70), 'sentado_cauda': ((0.1 * S, 0.2 * S, 0.3 * S), 2.4 * S, 150, 30)}
ps = []; labels = []
for name, fn in POSES:
    if only and name not in only:
        continue
    reset_pose(rig); fn()
    bpy.context.view_layer.update()
    cc = list(cams)
    if name in closeups:
        c, d, az, el = closeups[name]
        cc[2] = view_cam('cu', c, d, az, el, lens=85)
    for i, cam in enumerate(cc):
        p = f'{TMP}/rom_{name}_{i}.png'; render_to(p, cam); ps.append(p); labels.append(f'{name} {i}')
reset_pose(rig)
montage(ps, out, cols=6, labels=labels, scale=0.8)
