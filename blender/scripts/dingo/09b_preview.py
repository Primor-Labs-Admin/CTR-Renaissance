"""Pré-visualização das animações com o kart LOD1.
Uso: 09b_preview.py -- live|baked clip1,clip2|all [nframes] [mp4]
 live  = aplica as funções de pose com o IK ativo (iteração rápida, usa dingo_seated.blend)
 baked = toca as ações bakeadas de dingo_anim.blend (confere o bake)
Gera evidence/dingo/anim_<clip>.jpg (folha de contato: N quadros x 2-4 ângulos) e, com 'mp4', evidence/dingo/anim_<clip>.mp4"""
import sys, os, importlib, subprocess
sys.path.insert(0, os.path.dirname(__file__))
from dingolib import *
a = args()
mode = a[0] if a else 'live'
A = importlib.import_module('09_anims')
if mode == 'baked':
    open_blend(os.path.join(BLEND_DIR, 'dingo_anim.blend'))
rig = bpy.data.objects['dingo_rig']
sel = a[1] if len(a) > 1 else 'all'
nfr = int(a[2]) if len(a) > 2 else 6
mp4 = len(a) > 3 and a[3] == 'mp4'
LOD = os.environ.get('LOD', 'LOD1')
for o in bpy.context.scene.objects:
    if o.type == 'MESH' and o.name.startswith('dingo_'):
        o.hide_render = o.name != f'dingo_{LOD}'
for o in bpy.data.collections['CTRL'].objects:
    o.hide_render = True
S = float(rig['char_scale'])
setup_render((int(os.environ.get('RESX', 640)), int(os.environ.get('RESY', 560))), samples=8); add_lights(center=(0, 0, 0.6), scale=2)
kc = (0, -0.05, 0.75)
CAMS = {'fl': view_cam('fl', kc, 4.2, 35, 18, lens=70), 'side': view_cam('side', kc, 4.2, 90, 3, lens=70), 'top': view_cam('top', (0, -0.05, 0.6), 4.2, 0, 89.9, lens=70),
        'rear': view_cam('rear', kc, 4.2, 150, 20, lens=70), 'front': view_cam('front', kc, 4.2, 0, 8, lens=70), 'right': view_cam('right', kc, 4.2, -60, 12, lens=70)}
CAMS['tail'] = view_cam('tail', (0.25, 0.35, 0.6), 3.4, 150, 28, lens=70); CAMS['back'] = view_cam('back', kc, 4.2, 180, 15, lens=70)
cut = view_cam('cut', kc, 5.0, 90, 0, ortho=1.9); cut.data.clip_start = 5.0 - 0.02; CAMS['cut'] = cut
sc_ = (0, 0, 0.45 * S)
CAMS['s_front'] = view_cam('s_front', sc_, 5.2, 20, 10, lens=70); CAMS['s_side'] = view_cam('s_side', sc_, 5.2, 110, 8, lens=70)
AINFO = json.load(open(os.path.join(WORK, 'anim_info.json')))['clips'] if mode == 'baked' else {}
def set_frame(name, f):
    bpy.context.scene.frame_set(f)
    w = bpy.data.objects['CTRL_wheel']
    ang = AINFO[name]['wheel_deg'][min(f, len(AINFO[name]['wheel_deg']) - 1)]
    w.matrix_world = Matrix([list(r) for r in w['rest_matrix']]) @ Matrix.Rotation(math.radians(ang), 4, 'Z')
clips = [c for c in A.CLIPS if sel == 'all' or c[0] in sel.split(',')]
views_arg = os.environ.get('VIEWS')
for name, n, loop, onw, fn in clips:
    seated = not name.startswith('stand')
    for o in bpy.data.collections['REF_KART'].objects:
        o.hide_render = not seated
    views = views_arg.split(',') if views_arg else ((['fl', 'side', 'top', 'rear', 'front', 'tail'] if n == 1 else ['fl', 'tail']) if seated else ['s_front', 's_side'])
    frames = [0] if n == 1 else [int(round(i * n / nfr)) for i in range(nfr)]
    if mode == 'baked':
        rig.animation_data.action = bpy.data.actions[name]
    ps = []; labels = []
    for v in views:
        for f in frames:
            if mode == 'live':
                A.apply(fn(f / n if n > 1 else 0.0))
            else:
                set_frame(name, f)
            p = f'{TMP}/an_{name}_{v}_{f}.png'; render_to(p, CAMS[v]); ps.append(p); labels.append(f'{name} {v} f{f}')
    montage(ps, os.environ.get('OUT') or f'{EVID}/anim_{name}.jpg', cols=int(os.environ.get('COLS', len(frames) if n > 1 else 3)), labels=labels)
    if mp4:
        d = f'{TMP}/seq_{name}'; os.makedirs(d, exist_ok=True)
        tot = max(n, 1) * (2 if n > 1 and loop else 1) if n > 1 else 1
        v = 'fl' if seated else 's_front'
        for i in range(tot + (0 if loop else 1)):
            f = i % n if loop else min(i, n)
            if mode == 'live':
                A.apply(fn(f / n if n > 1 else 0.0))
            else:
                set_frame(name, f)
            render_to(f'{d}/{i:04d}.png', CAMS[v])
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '30', '-i', f'{d}/%04d.png', '-pix_fmt', 'yuv420p', '-crf', '20', f'{EVID}/anim_{name}.mp4'])
    print('PREVIEW', name, flush=True)
