"""Parte 5a — escala do personagem para o kart, coleção REF_KART (kart LOD1) e rig de controle IK.
Entrada: blender/polar_skinned.blend  Saída: blender/polar_seated.blend + working/seat_setup.json
A escala é aplicada nos dados (malhas e armadura ficam com escala 1; 'root' na origem do kart)."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from polarlib import *
from rigtools import *
import kartref

CHAR_SCALE = float(os.environ.get('CHAR_SCALE', 1.62))          # altura em pé = 0.919 * 1.62 = 1.49 unidades do kart (kart = 2.0 de comprimento); filhote: menor que Crash (1.50) e Cortex (1.65)

open_blend(os.path.join(BLEND_DIR, 'polar_skinned.blend'))
rig = bpy.data.objects['polar_rig']
ORDER = list(rig['joint_order'])
S = CHAR_SCALE
M = Matrix.Scale(S, 4)
for o in bpy.data.objects:
    if o.type == 'MESH':
        o.data.transform(M); o.data.update()
rig.data.transform(M)
rig['char_scale'] = S
bpy.context.view_layer.update()
arm = rig.data

# ---------------------------------------------------------------- kart de referência (kart_rig.json + GLB LOD1 do mesmo diretório)
K = kartref.load()
col, parts, kpath = kartref.append_kart_lod1('REF_KART')
meas = kartref.body_probes(parts)
print('KART source', K['source'], 'json', K['path'], 'glb', kpath, 'parts', list(parts))
wc = K['wheel_center']; wa = K['wheel_axis']
tube_r = K['tube_radius']; R_mid = K['wheel_radius']; R_out = R_mid + tube_r
sw = parts.get('steering_wheel')
print('wheel center', wc, 'axis', wa, 'R_mid', R_mid, 'tube_r', tube_r)

ctl = bpy.data.collections.new('CTRL'); bpy.context.scene.collection.children.link(ctl)


def empty(name, matrix=None, parent=None, size=0.05, kind='PLAIN_AXES'):
    e = bpy.data.objects.new(name, None); ctl.objects.link(e)
    e.empty_display_type = kind; e.empty_display_size = size
    e.rotation_mode = 'QUATERNION'
    if parent:
        e.parent = parent
    if matrix is not None:
        bpy.context.view_layer.update()
        e.matrix_world = matrix
    return e


# volante: Z local = eixo da coluna (apontando para o piloto), X local = +X do kart
zx = wa.normalized(); xx = Vector((1, 0, 0)); xx = (xx - zx * xx.dot(zx)).normalized(); yx = zx.cross(xx)
Mw = Matrix((xx, yx, zx)).transposed().to_4x4(); Mw.translation = wc
wheel = empty('CTRL_wheel', Mw, size=0.2, kind='CIRCLE')
wheel['rest_matrix'] = [list(r) for r in Mw]
bpy.context.view_layer.update()
if sw:
    mw = sw.matrix_world.copy(); sw.parent = wheel; sw.matrix_parent_inverse = wheel.matrix_world.inverted(); sw.matrix_world = mw

# pegadas no aro
GRIP_ELEV = math.radians(14)     # um pouco acima de 9h/3h
PALM_TILT = math.radians(35)     # palma virada para dentro e um pouco para a frente
tup = yx if yx.z > 0 else -yx    # direção "12h" no plano do volante
info = {'char_scale': S, 'kart_source': K['source'], 'kart_rig_json': os.path.relpath(K['path'], ROOT), 'kart_glb': os.path.relpath(kpath, ROOT) if kpath else None,
        'wheel_center': list(wc), 'wheel_axis': list(wa), 'wheel_R_mid': R_mid, 'tube_r': tube_r}
for sfx, sg in (('_l', 1), ('_r', -1)):
    rhat = (xx * sg * math.cos(GRIP_ELEV) + tup * math.sin(GRIP_ELEV)).normalized()
    tube_c = wc + rhat * R_mid
    n1 = (-rhat * math.cos(PALM_TILT) - zx * math.sin(PALM_TILT)).normalized()       # normal da palma: da palma para o centro do tubo
    f1 = (-zx - n1 * (-zx).dot(n1)).normalized()                                      # dedos para a frente (afastando do piloto)
    palm = tube_c - n1 * (tube_r + 0.012 * S)
    F1 = Matrix((n1, f1, n1.cross(f1))).transposed().to_4x4(); F1.translation = palm
    g = empty('GRIP' + sfx, F1, parent=wheel, size=0.04, kind='ARROWS')
    # moldura da palma em repouso -> offset para a matriz do osso da mão
    gb = arm.bones['grip' + sfx]; hb = arm.bones['hand' + sfx]
    n0 = (gb.tail_local - gb.head_local).normalized()
    f0 = (hb.tail_local - hb.head_local); f0 = (f0 - n0 * f0.dot(n0)).normalized()
    F0 = Matrix((n0, f0, n0.cross(f0))).transposed().to_4x4(); F0.translation = gb.head_local
    OFF = F0.inverted() @ hb.matrix_local
    bpy.context.view_layer.update()
    gh = empty('GRIPHAND' + sfx, g.matrix_world @ OFF, parent=g, size=0.03)
    bpy.context.view_layer.update()
    ik = empty('IK_hand' + sfx, gh.matrix_world.copy(), size=0.06, kind='CUBE')
    c = ik.constraints.new('COPY_TRANSFORMS'); c.name = 'on_wheel'; c.target = gh
    pole = empty('POLE_elbow' + sfx, Matrix.Translation((sg * 0.75, 0.25, 0.35)), size=0.05, kind='SPHERE')
    fk = empty('IK_foot' + sfx, arm.bones['foot' + sfx].matrix_local.copy(), size=0.06, kind='CUBE')
    pk = empty('POLE_knee' + sfx, Matrix.Translation(arm.bones['shin' + sfx].head_local + Vector((sg * 0.1, -1.0, 0.0))), size=0.05, kind='SPHERE')
    info['palm_offset' + sfx] = [list(r) for r in OFF]
    info['grip_rest' + sfx] = list(palm)

# restrições IK nos ossos de deformação (alvos = empties; os ossos continuam sendo só os de deformação)
bpy.context.view_layer.update()


def pole_angle(base, ikb, pole_loc):
    pn = (ikb.tail_local - base.head_local).cross(pole_loc - base.head_local)
    ppa = pn.cross(base.tail_local - base.head_local)
    bx = base.x_axis if hasattr(base, 'x_axis') else base.matrix_local.to_3x3().col[0]
    ang = bx.angle(ppa)
    if bx.cross(ppa).angle(base.tail_local - base.head_local) < 1:
        ang = -ang
    return ang


activate(rig)
for sfx, sg in (('_l', 1), ('_r', -1)):
    for chain_end, base, tgt, pole, hand in (('forearm', 'upperarm', 'IK_hand', 'POLE_elbow', 'hand'), ('shin', 'thigh', 'IK_foot', 'POLE_knee', 'foot')):
        pb = rig.pose.bones[chain_end + sfx]
        c = pb.constraints.new('IK'); c.name = 'IK'
        c.target = bpy.data.objects[tgt + sfx]; c.pole_target = bpy.data.objects[pole + sfx]
        c.chain_count = 2; c.use_stretch = False; c.iterations = 200
        c.pole_angle = pole_angle(arm.bones[base + sfx], arm.bones[chain_end + sfx], bpy.data.objects[pole + sfx].matrix_world.translation)
        hb = rig.pose.bones[hand + sfx]
        c2 = hb.constraints.new('COPY_ROTATION'); c2.name = 'IKrot'; c2.target = bpy.data.objects[tgt + sfx]
        c2.target_space = 'WORLD'; c2.owner_space = 'WORLD'
        for b in (base, chain_end):
            p2 = rig.pose.bones[b + sfx]
            p2.ik_stretch = 0
        print(chain_end + sfx, 'pole angle', round(math.degrees(c.pole_angle), 1))

# medidas do assento a partir da geometria (conferência do hip_point)
if 'down' in meas:
    prof = {f'{y:.2f}': meas['down'](0.0, y) for y in np.arange(-0.4, 0.45, 0.05)}
    backp = {f'{z:.2f}': meas['back'](0.0, z) for z in np.arange(0.30, 0.80, 0.05)}
    info['seat_profile_x0_z_by_y'] = prof; info['backrest_x0_y_by_z'] = backp
info['kart_hip_point'] = list(K['hip']); info['kart_seat_z'] = K['seat_z']; info['kart_floor_z'] = K['floor_z']; info['kart_floor_y_range'] = list(K['floor_y_range'])
info['kart_pedal_l'] = list(K['pedal_l']) if K['pedal_l'] else None; info['kart_pedal_r'] = list(K['pedal_r']) if K['pedal_r'] else None
info['kart_pedal_n_l'] = list(K['pedal_n_l']) if K['pedal_n_l'] else None
info['kart_grip_l'] = list(K['grip_l']); info['kart_grip_r'] = list(K['grip_r']); info['kart_backrest_top_z'] = K['backrest_top_z']
json.dump(info, open(os.path.join(WORK, 'seat_setup.json'), 'w'), indent=1)
for k_, v in info.items():
    if 'profile' not in k_ and 'backrest' not in k_ and 'offset' not in k_:
        print('INFO', k_, v)
print('seat', info.get('seat_profile_x0_z_by_y')); print('back', info.get('backrest_x0_y_by_z'))
save_blend(os.path.join(BLEND_DIR, 'polar_seated.blend'))
