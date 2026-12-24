"""Etapa 06: mede o rig (rodas, volante, banco, pedais) na geometria do MASTER e grava working/rig_measure.json
(espaço do kart no Blender: Z cima, frente -Y, esquerda +X) + renders com marcadores em evidence/.
"""
import bpy, bmesh, sys, os, json, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(__file__))
from kartlib import *

bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f'{NAME}_master.blend'))
info = json.load(open(os.path.join(WORK, 'split_info.json')))['kart']
objs = {o.name: o for o in bpy.data.collections['MASTER'].objects}
dg = bpy.context.evaluated_depsgraph_get()
body = objs['body']
bvh = BVHTree.FromObject(body, dg)          # corpo tem origem em (0,0,0): coordenadas locais = kart
rig = {}

# ------------------------------------------------------------------ rodas
rig['wheels'] = {}
for k, w in info['wheels'].items():
    rig['wheels'][k] = {'center': w['center'], 'radius': w['radius'], 'width': w['width'], 'x_in': w['x_in'], 'x_out': w['x_out']}
W = rig['wheels']
rig['wheelbase'] = abs((W['rl']['center'][1] + W['rr']['center'][1]) / 2 - (W['fl']['center'][1] + W['fr']['center'][1]) / 2)
rig['track_front'] = abs(W['fl']['center'][0] - W['fr']['center'][0])
rig['track_rear'] = abs(W['rl']['center'][0] - W['rr']['center'][0])

# ------------------------------------------------------------------ volante
sw = info['steering_wheel']
c = Vector(sw['hub_center']); ax = Vector(sw['axis']).normalized(); R = sw['rim_radius']
e1 = Vector((1, 0, 0)); e1 = (e1 - ax * e1.dot(ax)).normalized()       # 9 horas do piloto = +X (esquerda)
up = ax.cross(e1)                                                      # 12 horas no plano do aro
if up.z < 0: up = -up
def grip(sign):
    pos = c + e1 * (R * sign); radial = e1 * sign
    nrm = (radial * 0.8 + ax * 0.6).normalized()                       # palma: por fora do aro e do lado do piloto
    return {'pos': list(pos), 'normal': list(nrm), 'radial': list(radial)}
rig['steering_wheel'] = {'center': list(c), 'axis': list(ax), 'radius': R, 'tube_radius': sw['tube_radius'],
                         'up_in_plane': list(up), 'grip_l': grip(1), 'grip_r': grip(-1),
                         'column_tilt_from_vertical_deg': math.degrees(math.acos(ax.z))}

# ------------------------------------------------------------------ banco
def down(x, y, z0=1.5):
    h = bvh.ray_cast(Vector((x, y, z0)), Vector((0, 0, -1)))
    return h[0]
# perfil central (x=0) visto de cima, só na zona do banco
ys = np.arange(-0.15, 0.62, 0.005)
prof = []
for y in ys:
    zs = []
    for x in (-0.04, -0.02, 0.0, 0.02, 0.04):
        h = down(x, y)
        if h is not None: zs.append(h.z)
    prof.append(np.median(zs) if zs else np.nan)
prof = np.array(prof)
# assento: trecho mais baixo e quase plano entre a borda dianteira e o encosto
seat_zone = (ys > -0.08) & (ys < 0.30)
z_c = float(np.nanpercentile(prof[seat_zone], 20))
flat = seat_zone & (np.abs(prof - z_c) < 0.025)
y_flat = ys[flat]
y_front, y_back = float(y_flat.min()), float(y_flat.max())
z_cushion = float(np.nanmedian(prof[flat]))
# encosto: raios horizontais para trás (+Y) a várias alturas
bk = []
for z in np.arange(z_cushion + 0.10, z_cushion + 0.42, 0.01):
    hy = []
    for x in (-0.04, -0.02, 0.0, 0.02, 0.04):
        h = bvh.ray_cast(Vector((x, y_front + 0.02, z)), Vector((0, 1, 0)))
        if h[0] is not None and h[0].y < 0.75: hy.append(h[0].y)
    if hy: bk.append((z, float(np.median(hy))))
bk = np.array(bk)
A = np.c_[bk[:, 0], np.ones(len(bk))]
slope, y0 = np.linalg.lstsq(A, bk[:, 1], rcond=None)[0]        # y = slope*z + y0  (encosto reclina para trás)
back_dir = Vector((0, slope, 1)).normalized()                  # direção ao longo do encosto (para cima)
back_normal = Vector((0, -1, slope)).normalized()              # normal saindo do encosto (para frente e para cima)
back_angle = math.degrees(math.atan(slope))
y_back_at_hip = slope * (z_cushion + 0.10) + y0
# largura interna entre as abas laterais, à altura do quadril
def width_at(y, z):
    r = bvh.ray_cast(Vector((0, y, z)), Vector((1, 0, 0))); l = bvh.ray_cast(Vector((0, y, z)), Vector((-1, 0, 0)))
    return (r[0].x if r[0] is not None else None, l[0].x if l[0] is not None else None)
HIP_UP = 0.09
hip_y = y_back_at_hip - 0.11                                    # centro da pelve ~11 cm à frente do encosto
hip = Vector((0.0, hip_y, z_cushion + HIP_UP))
# varre alturas: as abas laterais do banco são baixas; usa a menor largura encontrada entre +2 e +8 cm do assento
ws = []
for dz in (0.02, 0.03, 0.04, 0.05, 0.06, 0.08):
    for dy in (-0.05, 0.0, 0.05):
        a_, b_ = width_at(hip_y + dy, z_cushion + dz)
        if a_ is not None and b_ is not None and a_ < 0.35 and b_ > -0.35: ws.append((a_ - b_, a_, b_, dz))
print('WIDTHS', [(round(w[0], 3), w[3]) for w in ws])
ws.sort()
wr, wl = (ws[len(ws) // 2][1], ws[len(ws) // 2][2]) if ws else (None, None)
# altura das abas: raios de cima ao lado do quadril
bol = [down(sx * (abs(wr) + 0.03), hip_y) for sx in (1, -1)] if wr is not None else []
bolster_top = float(np.mean([b.z for b in bol if b is not None])) if bol else None
rig['seat'] = {'hip_point': list(hip), 'back_normal': list(back_normal), 'back_dir_up': list(back_dir),
               'seat_plane_z': z_cushion, 'cushion_front_y': y_front, 'cushion_back_y': y_back,
               'backrest_angle_deg': back_angle, 'backrest_point': [0.0, float(slope * (z_cushion + 0.25) + y0), z_cushion + 0.25],
               'backrest_top_z': float(bk[:, 0].max()), 'inner_width': (wr - wl) if wr is not None and wl is not None else None,
               'inner_x_left': wr, 'inner_x_right': wl, 'bolster_top_z': bolster_top, 'hip_height_above_cushion': HIP_UP}
print('SEAT', json.dumps(rig['seat'], indent=1))

# ------------------------------------------------------------------ pedais / apoio dos pés
# mapa de profundidade olhando para a frente (-Y) a partir de um plano logo à frente do banco
y_start = y_front - 0.06
hits = []
for x in np.arange(-0.30, 0.3001, 0.006):
    for z in np.arange(0.10, 0.46, 0.006):
        h = bvh.ray_cast(Vector((x, y_start, z)), Vector((0, -1, 0)))
        if h[0] is not None: hits.append((x, z, h[0].y, h[1].x, h[1].y, h[1].z))
hits = np.array(hits)
np.save(os.path.join(TMP, 'pedal_depth.npy'), hits)
PEDAL_X = (0.07, 0.175); PEDAL_Z = (0.19, 0.345); PEDAL_Y = (-0.50, -0.27)   # janela de busca (medida no mapa de profundidade)
ped = {}
for side, sgn in (('l', 1), ('r', -1)):
    # o pedal é a placa voltada para o piloto (normal com +Y) sob o bico, entre a coluna central e os tubos do chassi
    m = ((hits[:, 0] * sgn > PEDAL_X[0]) & (hits[:, 0] * sgn < PEDAL_X[1]) & (hits[:, 1] > PEDAL_Z[0]) & (hits[:, 1] < PEDAL_Z[1])
         & (hits[:, 2] > PEDAL_Y[0]) & (hits[:, 2] < PEDAL_Y[1]) & (hits[:, 4] > 0.5))
    p = hits[m]
    ymed = np.median(p[:, 2]); p = p[np.abs(p[:, 2] - ymed) < 0.04]
    n = Vector(p[:, 3:6].mean(0)).normalized()
    ped[side] = {'pos': [float(p[:, 0].mean()), float(p[:, 2].mean()), float(p[:, 1].mean())], 'normal': list(n),
                 'x_range': [float(p[:, 0].min()), float(p[:, 0].max())], 'z_range': [float(p[:, 1].min()), float(p[:, 1].max())], 'n_hits': int(len(p))}
rig['pedals'] = ped
# assoalho sob os pés
fl = []
for x in (-0.14, -0.10, 0.10, 0.14):
    for y in np.arange(y_front - 0.30, y_front - 0.02, 0.02):
        h = bvh.ray_cast(Vector((x, y, z_cushion + 0.02)), Vector((0, 0, -1)))
        if h[0] is not None: fl.append(h[0].z)
rig['footrest_plane'] = {'z': float(np.median(fl)), 'normal': [0, 0, 1], 'y_min': float(min(ped['l']['pos'][1], ped['r']['pos'][1])), 'y_max': y_front}
print('PEDALS', json.dumps(rig['pedals'], indent=1)); print('FLOOR', rig['footrest_plane'])

# folga do cockpit
swc = c; rim_low = c - up * R
rig['cockpit_clearance'] = {
    'steering_rim_lowest_point': list(rim_low),
    'thigh_gap_z': float(rim_low.z - z_cushion),
    'hip_to_wheel_center_dist': float((hip - c).length),
    'hip_to_pedal_dist_l': float((hip - Vector(ped['l']['pos'])).length), 'hip_to_pedal_dist_r': float((hip - Vector(ped['r']['pos'])).length),
    'seat_front_to_pedal_y': float(y_front - ped['l']['pos'][1])}
print('CLEAR', rig['cockpit_clearance'])
allv = np.concatenate([np.array([(o.matrix_world @ v.co)[:] for v in o.data.vertices]) for o in objs.values()])
rig['bbox_min'] = allv.min(0).tolist(); rig['bbox_max'] = allv.max(0).tolist(); rig['length'] = float(allv[:, 1].max() - allv[:, 1].min())
json.dump(rig, open(os.path.join(WORK, 'rig_measure.json'), 'w'), indent=1)

# ------------------------------------------------------------------ render com marcadores
img = bpy.data.images.load(os.path.join(WORK, 'basecolor_orig.png'))
m = bpy.data.materials.new('tex'); m.use_nodes = True; nt = m.node_tree
t = nt.nodes.new('ShaderNodeTexImage'); t.image = img; nt.links.new(t.outputs[0], nt.nodes['Principled BSDF'].inputs['Base Color'])
for o in objs.values(): o.data.materials.clear(); o.data.materials.append(m)
def emat(name, col):
    mm = bpy.data.materials.new(name); mm.use_nodes = True; n = mm.node_tree; n.nodes.clear()
    o = n.nodes.new('ShaderNodeOutputMaterial'); e = n.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (*col, 1); e.inputs[1].default_value = 3
    n.links.new(e.outputs[0], o.inputs[0]); return mm
def marker(name, pos, col, r=0.022, nrm=None):
    me = bpy.data.meshes.new(name); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = pos; me.materials.append(emat(name, col))
    if nrm is not None:
        me2 = bpy.data.meshes.new(name + '_n'); bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=r * 0.35, radius2=0.0, depth=0.12); bm.to_mesh(me2); bm.free()
        o2 = bpy.data.objects.new(name + '_n', me2); bpy.context.scene.collection.objects.link(o2)
        o2.location = Vector(pos) + Vector(nrm) * 0.06; o2.rotation_euler = Vector(nrm).to_track_quat('Z', 'Y').to_euler(); me2.materials.append(emat(name + 'n', col))
S = rig['steering_wheel']
marker('grip_l', S['grip_l']['pos'], (1, 0, 0), nrm=S['grip_l']['normal']); marker('grip_r', S['grip_r']['pos'], (0, 1, 0), nrm=S['grip_r']['normal'])
marker('sw_c', S['center'], (1, 0, 1), 0.015, nrm=S['axis'])
marker('hip', rig['seat']['hip_point'], (0, 1, 1), 0.03, nrm=rig['seat']['back_normal'])
marker('backrest', rig['seat']['backrest_point'], (1, 0.5, 0), 0.015, nrm=rig['seat']['back_normal'])
marker('ped_l', ped['l']['pos'], (1, 0, 0), nrm=ped['l']['normal']); marker('ped_r', ped['r']['pos'], (0, 1, 0), nrm=ped['r']['normal'])
for k, w in W.items(): marker('w_' + k, w['center'], (1, 1, 0), 0.02)
setup_render('BLENDER_EEVEE', (1000, 750), 16); setup_world(1.0); three_point()
ps = []
V = {'drv': ((0.0, 0.75, 1.15), (0, -0.25, 0.35), 40, None), 'side': ((4, -0.05, 0.4), (0, -0.05, 0.4), 50, 1.6),
     'top': ((0, -0.1, 4), (0, -0.1001, 0), 50, 1.5), 'q': ((1.1, -0.2, 1.3), (0, -0.2, 0.35), 35, None),
     'feet': ((0.0, 0.05, 0.42), (0, -0.5, 0.22), 22, None), 'cut': ((4, -0.05, 0.4), (0, -0.05, 0.4), 50, 1.6)}
for n, (l, tg, lens, ortho) in V.items():
    cam = add_camera(n, Vector(l), Vector(tg), lens=lens, ortho=ortho)
    if n == 'cut': cam.data.clip_start = 4.0 - 0.02     # corte no plano central x=0.02
    p = f'{TMP}/rig_{n}.png'; render_to(p, cam); ps.append(p)
contact_sheet(ps, ev('04_rig_marcadores.jpg'), cols=3)
