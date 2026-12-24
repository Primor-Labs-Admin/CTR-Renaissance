"""Close-ups do MASTER limpo (rosto, mãos, pés, tronco) + cortes transversais para estudar articulações."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from puralib import *
open_blend(os.path.join(BLEND_DIR, 'pura_master.blend'))
ob = bpy.data.objects['pura_MASTER']
setup_render((900, 900)); add_lights()
shots = [('face_front', (0, -0.1, 0.74), 0.9, 0, 5), ('face_34', (0, -0.05, 0.74), 0.9, 40, 10), ('face_side', (0, -0.05, 0.74), 0.9, 90, 0), ('face_low', (0, -0.1, 0.70), 0.8, 15, -35),
         ('handL_palm', (0.34, 0.03, 0.31), 0.5, -70, -10), ('handL_back', (0.34, 0.03, 0.31), 0.5, 100, 10), ('handL_front', (0.34, 0.03, 0.31), 0.5, 0, 0), ('handR_palm', (-0.34, 0.03, 0.31), 0.5, 70, -10),
         ('torso_front', (0, 0.03, 0.48), 1.0, 0, 0), ('armpit', (0.15, 0.06, 0.52), 0.7, 20, -30), ('crotch', (0, 0.05, 0.27), 0.8, 0, -45), ('feet', (0, 0.0, 0.08), 0.9, 30, 20),
         ('head_back', (0, 0.0, 0.76), 0.9, 180, 10), ('head_top', (0, -0.02, 0.76), 0.9, 0, 80), ('mouth', (0, -0.17, 0.65), 0.4, 20, -15), ('eye', (0.055, -0.15, 0.755), 0.35, 15, 0),
         ('tail_back', (0.1, 0.2, 0.2), 1.0, 170, 15), ('tail_side', (0.1, 0.2, 0.2), 1.0, 100, 10), ('ear', (0.13, -0.02, 0.86), 0.45, 30, 10), ('back', (0, 0.05, 0.45), 1.0, 180, 5)]
ps = []
for n, c, d, az, el in shots:
    cam = view_cam(n, c, d * 2.2, az, el, lens=100)
    p = f'{TMP}/cu_{n}.png'; render_to(p, cam); ps.append(p)
montage(ps[:8], f'{EVID}/02_master_closeups_a.jpg', cols=4, labels=[s[0] for s in shots[:8]])
montage(ps[8:], f'{EVID}/02_master_closeups_b.jpg', cols=4, labels=[s_[0] for s_ in shots[8:]])
