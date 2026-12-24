"""Close-ups do MASTER limpo (rosto, mãos, pés, tronco) + cortes transversais para estudar articulações."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from cocolib import *
open_blend(os.path.join(BLEND_DIR, 'coco_master.blend'))
ob = bpy.data.objects['coco_MASTER']
setup_render((900, 900)); add_lights()
shots = [('face_front', (0, -0.1, 0.72), 0.9, 0, 5), ('face_34', (0, -0.05, 0.72), 0.9, 40, 10), ('face_side', (0, -0.05, 0.72), 0.9, 90, 0), ('face_low', (0, -0.08, 0.70), 0.8, 15, -35),
         ('handL_palm', (0.31, 0.01, 0.33), 0.6, 200, -10), ('handL_back', (0.31, 0.01, 0.33), 0.6, 20, 20), ('handL_top', (0.31, 0.01, 0.33), 0.6, 90, 60), ('handR_back', (-0.31, 0.01, 0.33), 0.6, -20, 20),
         ('torso_front', (0, 0.03, 0.47), 1.2, 0, 0), ('armpit', (0.13, 0.04, 0.52), 0.7, 20, -30), ('crotch', (0, 0.03, 0.30), 0.8, 0, -45), ('feet', (0, 0.0, 0.08), 0.9, 30, 20),
         ('head_back', (0, 0.08, 0.74), 1.0, 180, 10), ('head_top', (0, 0.05, 0.76), 1.0, 0, 80), ('ponytail_left', (0.08, 0.12, 0.75), 1.0, 110, 5), ('eye', (0.05, -0.10, 0.69), 0.4, 15, 0)]
ps = []
for n, c, d, az, el in shots:
    cam = view_cam(n, c, d * 2.2, az, el, lens=100)
    p = f'{TMP}/cu_{n}.png'; render_to(p, cam); ps.append(p)
montage(ps[:8], f'{EVID}/02_master_closeups_a.jpg', cols=4, labels=[s[0] for s in shots[:8]])
montage(ps[8:], f'{EVID}/02_master_closeups_b.jpg', cols=4, labels=[s[0] for s in shots[8:]])
