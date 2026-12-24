"""Parte 5b — pose sentada + todas as animações, autoradas no rig de controle IK (empties + restrições)
e BAKEADAS para os ossos de deformação (FK, 30 fps, chave visual).
Entrada: blender/tiny_seated.blend  Saída: blender/tiny_anim.blend + working/anim_bake.npz + working/anim_info.json
Uso: 09_anims.py [-- clip1,clip2]   (sem argumentos: todos)"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from tinylib import *
from rigtools import *

open_blend(os.path.join(BLEND_DIR, 'tiny_seated.blend'))
rig = bpy.data.objects['tiny_rig']; arm = rig.data
ORDER = list(rig['joint_order'])
S = float(rig['char_scale'])
SEAT = json.load(open(os.path.join(WORK, 'seat_setup.json')))
E = {n: bpy.data.objects[n] for n in ('CTRL_wheel', 'GRIP_l', 'GRIP_r', 'GRIPHAND_l', 'GRIPHAND_r', 'IK_hand_l', 'IK_hand_r', 'POLE_elbow_l', 'POLE_elbow_r',
                                      'IK_foot_l', 'IK_foot_r', 'POLE_knee_l', 'POLE_knee_r')}
WHEEL_REST = Matrix([list(r) for r in E['CTRL_wheel']['rest_matrix']])
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
REST = {n: arm.bones[n].matrix_local.copy() for n in ORDER}
HEAD = {n: arm.bones[n].head_local.copy() for n in ORDER}
FPS = 30

# ------------------------------------------------------------------ parâmetros do assento (espaço Blender do kart)
# Medidos por raios na carroceria do kart de referência (08_seat_setup.py) + JSON do kart. Nada aqui é fixo do kart01:
# trocar o kart_rig.json refaz tudo.
prof = SEAT.get('seat_profile_x0_z_by_y') or {}
backp = SEAT.get('backrest_x0_y_by_z') or {}
KHIP = Vector(SEAT['kart_hip_point'])
KSEAT = SEAT.get('kart_seat') or {}
def _near(d, key, default):
    """valor do perfil mais próximo da coordenada pedida (None se não houver)"""
    best = None
    for k_, v_ in d.items():
        if v_ is None:
            continue
        if best is None or abs(float(k_) - key) < abs(float(best[0]) - key):
            best = (k_, v_)
    return best[1] if best else default
seat_z = _near(prof, KHIP.y, KSEAT.get('seat_plane_y', KHIP.z - 0.09))          # almofada sob o quadril
PEL_Z = seat_z + float(os.environ.get('PEL_UP', 0.020)) + 0.066 * S              # o Tiny é mais largo que o banco: fica ~2 cm acima da almofada, na altura das abas
back_y = _near(backp, PEL_Z + 0.03, KHIP.y + 0.11)                               # encosto na altura da pelve
PEL_Y = back_y - float(os.environ.get('PEL_BACK', 0.088)) * S                    # costas (0,09 nativo atrás da pelve) encostadas
floor_z = min([v_ for k_, v_ in prof.items() if v_ is not None and float(k_) < KHIP.y - 0.10] or [seat_z - 0.18])   # assoalho do poço dos pés
PEL = Vector((0, PEL_Y, PEL_Z))
ANKLE_H = HEAD['foot_l'].z                      # altura do tornozelo acima da sola (já escalada)
PED_L = Vector(SEAT['kart_pedal_l']); PED_R = Vector(SEAT['kart_pedal_r'])
# pés dentro do poço: a planta (sob a articulação dos dedos) apoiada na face do pedal, calcanhar logo acima do assoalho.
# A bota do Tiny (0,37) é mais comprida que o poço do kart01 (~0,30): o pé fica inclinado, biqueira para cima.
PED_N = {}
for _s, _k in (('_l', 'normal_l'), ('_r', 'normal_r')):
    _n = (SEAT.get('kart_pedals_raw') or {}).get(_k)
    PED_N[_s] = Vector((_n[0], -_n[2], _n[1])).normalized() if _n else Vector((0, 0.875, 0.484))
    if PED_N[_s].y < 0:
        PED_N[_s] = -PED_N[_s]                      # face do pedal voltada para o piloto
FOOT = {}
LEG_LEN = (HEAD['shin_l'] - HEAD['thigh_l']).length + (HEAD['foot_l'] - HEAD['shin_l']).length
for _s, _sg, _ped in (('_l', 1, PED_L), ('_r', -1, PED_R)):
    A0 = HEAD['foot' + _s]; T0 = HEAD['toe' + _s]
    e0 = Vector((T0.x, T0.y, 0.0)) - A0                      # planta sob a articulação dos dedos, relativa ao tornozelo
    h0 = Vector((A0.x, A0.y + 0.069 * S, 0.0)) - A0          # ponta de trás do salto
    tgt = _ped + PED_N[_s] * float(os.environ.get('PEDAL_GAP', 0.010))
    hip = PEL + (HEAD['thigh' + _s] - HEAD['pelvis'])
    best = None
    for th in range(8, 66, 1):
        R = Matrix.Rotation(math.radians(-th), 3, 'X')
        ank = tgt - R @ e0
        heel = ank + R @ h0
        if heel.z <= floor_z + 0.012:
            break
        best = (th, ank, heel)
    if best is None:
        best = (8, tgt - Matrix.Rotation(math.radians(-8), 3, 'X') @ e0, None)
    th, ank, heel = best
    d = ank - hip
    if d.length > 0.965 * LEG_LEN:                           # pedal fora de alcance: tornozelo no limite da perna, na direção do pedal
        ank = hip + d.normalized() * 0.965 * LEG_LEN
        print('PEDAL fora de alcance', _s, round(d.length, 3), '>', round(0.965 * LEG_LEN, 3))
    FOOT[_s] = {'pos': ank, 'pitch': -float(th), 'pedal': tgt}
    print('FOOT', _s, 'tornozelo', tuple(round(v, 3) for v in ank), 'inclinação', th, 'alcance', round(d.length, 3), '/', round(LEG_LEN, 3))
FOOT_X, FOOT_Y, FOOT_Z = FOOT['_l']['pos']
KBODY = next((o for o in bpy.data.collections['REF_KART'].objects if 'body' in o.name.lower()), None) if 'REF_KART' in bpy.data.collections else None
print('SEAT pelvis', PEL, 'foot', FOOT_X, FOOT_Y, FOOT_Z, 'floor', floor_z, 'seat_z', seat_z, 'back_y', back_y)
PAULDRON_FOLLOW = float(os.environ.get('PAULDRON_FOLLOW', 0.20))
ELBOW = [float(v) for v in os.environ.get('ELBOW', '0.90,0.30,0.00').split(',')]      # alvo-polo dos cotovelos (lado esquerdo)
FULL_LOCK = float(os.environ.get('FULL_LOCK', 70.0))
STEER_P = float(os.environ.get('STEER_P', 7.0)); STEER_R = float(os.environ.get('STEER_R', 10.0))
HAS = lambda n: n in rig.pose.bones


def Q(axis, deg):
    return Quaternion(Vector(axis), math.radians(deg))


def pyr(p=0, y=0, r=0):
    """pitch (+ = para a frente), yaw (+ = para a esquerda), roll (+ = inclina para a esquerda), em graus, eixos do kart."""
    return Q(Z, y) @ Q(X, p) @ Q(Y, r)


def base_pose():
    """Estado neutro sentado (volante centrado). Cada animação modifica uma cópia.
    O Tiny já é corcunda em repouso: o tronco inclina pouco e a cabeça levanta para olhar a pista."""
    return {
        'seated': True,
        'pel_pos': PEL.copy(), 'pel': [-4.0, 0, 0],            # leve reclinação no encosto
        'spine': [6.0, 0, 0], 'chest': [7.0, 0, 0], 'neck': [-6.0, 0, 0], 'head': [-12.0, 0, 0],
        'clav_l': [3.0, 14.0], 'clav_r': [3.0, 14.0],           # (sobe, avança) graus
        'ear_l': [0, 0], 'ear_r': [0, 0], 'hair': [0, 0], 'brow_l': 0.0, 'brow_r': 0.0,
        'wheel': 0.0,
        'hand_l': None, 'hand_r': None,                         # None = no volante; senão dict(pos, rot, w)
        'elbow_l': Vector((ELBOW[0], ELBOW[1], ELBOW[2])), 'elbow_r': Vector((-ELBOW[0], ELBOW[1], ELBOW[2])),
        'curl_l': 0.80, 'curl_r': 0.80, 'thumb_l': 0.55, 'thumb_r': 0.55,
        'foot_l': {'pos': FOOT['_l']['pos'].copy(), 'pitch': FOOT['_l']['pitch'], 'yaw': 0.0},
        'foot_r': {'pos': FOOT['_r']['pos'].copy(), 'pitch': FOOT['_r']['pitch'], 'yaw': 0.0},
        'knee_l': Vector((0.50, -0.6, 2.0)), 'knee_r': Vector((-0.50, -0.6, 2.0)),
        'toe_l': 0.0, 'toe_r': 0.0,
        'arm_fk': None,                                         # em pé: dict por lado
        'pauldron': PAULDRON_FOLLOW,
    }


ARM_REST = {sfx: bone_dir(rig, 'upperarm' + sfx) for sfx in ('_l', '_r')}
def stand_pose():
    b = base_pose()
    b.update({'seated': False, 'pel_pos': HEAD['pelvis'].copy(), 'pel': [0, 0, 0], 'spine': [0, 0, 0], 'chest': [0, 0, 0], 'neck': [0, 0, 0], 'head': [0, 0, 0],
              'clav_l': [0, 0], 'clav_r': [0, 0], 'curl_l': 0.15, 'curl_r': 0.15, 'thumb_l': 0.1, 'thumb_r': 0.1,
              'foot_l': {'pos': HEAD['foot_l'].copy(), 'pitch': 0.0, 'yaw': 0.0}, 'foot_r': {'pos': HEAD['foot_r'].copy(), 'pitch': 0.0, 'yaw': 0.0},
              'knee_l': HEAD['shin_l'] + Vector((0.25, -1.5, 0)), 'knee_r': HEAD['shin_r'] + Vector((-0.25, -1.5, 0)),
              # braços: perto da pose de repouso (os braços do Tiny não fecham mais que isso sem entrar no tronco)
              'arm_fk': {'_l': {'dir': ARM_REST['_l'].copy(), 'elbow': 6.0, 'hand': [0, 0, 0]}, '_r': {'dir': ARM_REST['_r'].copy(), 'elbow': 6.0, 'hand': [0, 0, 0]}}})
    return b


def set_world_rot(name, q):
    set_rot_world(rig, name, q)


def apply(st):
    reset_pose(rig)
    # pelve
    pb = rig.pose.bones['pelvis']
    rq = REST['pelvis'].to_quaternion()
    d = st['pel_pos'] - HEAD['pelvis']
    pb.location = rq.inverted() @ d
    set_world_rot('pelvis', pyr(*st['pel']))
    for n in ('spine', 'chest', 'neck', 'head'):
        set_world_rot(n, pyr(*st[n]))
    for sfx, sg in (('_l', 1), ('_r', -1)):
        up, fwd = st['clav' + sfx]
        set_world_rot('clavicle' + sfx, Q(Y, -up * sg) @ Q(Z, -fwd * sg))
        ep, er = st['ear' + sfx]
        set_world_rot('ear' + sfx, Q(X, ep) @ Q(Y, er))
        if HAS('brow' + sfx):
            b = rig.pose.bones['brow' + sfx]
            b.location = REST['brow' + sfx].to_quaternion().inverted() @ Vector((0, 0, st['brow' + sfx] * S))
        h_ = st.get('hand' + sfx)
        g_ = st.get('grip' + sfx, (1.0 if h_ is None else 1.0 - h_.get('w', 1.0)) if not st.get('arm_fk') else 0.0)
        set_fingers(sfx, st['curl' + sfx], st['thumb' + sfx], g_, st.get('open' + sfx, 0.0))
        rot(rig, 'toe' + sfx, X, st['toe' + sfx])
    if HAS('hair'):
        hp, hr = st['hair']
        set_world_rot('hair', Q(X, hp) @ Q(Y, hr))
    # volante
    E['CTRL_wheel'].matrix_world = WHEEL_REST @ Matrix.Rotation(math.radians(st['wheel']), 4, 'Z')
    fk = st.get('arm_fk')
    for sfx, sg in (('_l', 1), ('_r', -1)):
        ik = rig.pose.bones['forearm' + sfx].constraints['IK']; cr = rig.pose.bones['hand' + sfx].constraints['IKrot']
        ikc = E['IK_hand' + sfx].constraints['on_wheel']
        if fk:
            ik.mute = True; cr.mute = True
            a = fk[sfx]
            aim(rig, 'upperarm' + sfx, a['dir'])
            if a.get('twist'):
                rot(rig, 'upperarm' + sfx, bone_dir(rig, 'upperarm' + sfx), a['twist'])       # torção em torno do próprio osso (antes do aim, eixos de repouso)
            # cotovelo dobra levando a mão para a frente (eixo = direção do braço x normal da palma)
            axd = bone_dir(rig, 'forearm' + sfx).cross(palm_normal(rig, sfx)).normalized()
            rot(rig, 'forearm' + sfx, axd, a['elbow'])
            set_world_rot('hand' + sfx, pyr(*a.get('hand', [0, 0, 0])))
        else:
            ik.mute = False; cr.mute = False
            h = st['hand' + sfx]
            if h is None:
                ikc.influence = 1.0
            else:
                ikc.influence = 1.0 - h.get('w', 1.0)
                m = (Matrix.Translation(h['pos']) @ h['rot'].to_matrix().to_4x4())
                E['IK_hand' + sfx].matrix_basis = m
            E['POLE_elbow' + sfx].matrix_world = Matrix.Translation(st['elbow' + sfx])
        for c_ in list(rig.pose.bones['shin' + sfx].constraints) + list(rig.pose.bones['foot' + sfx].constraints):
            c_.mute = False
        f = st['foot' + sfx]
        fr = (Q(Z, f['yaw']) @ Q(X, f['pitch']) @ Q(Y, f.get('roll', 0.0))).to_matrix().to_4x4() @ REST['foot' + sfx].to_quaternion().to_matrix().to_4x4()
        fr.translation = f['pos']
        E['IK_foot' + sfx].matrix_world = fr
        E['POLE_knee' + sfx].matrix_world = Matrix.Translation(st['knee' + sfx])
    bpy.context.view_layer.update()
    # ombreiras: acompanham uma fração do balanço do braço em relação à clavícula (placa presa ao ombro)
    k = st.get('pauldron', PAULDRON_FOLLOW)
    for sfx in ('_l', '_r'):
        if not HAS('pauldron' + sfx):
            continue
        ua = rig.pose.bones['upperarm' + sfx]; cl = rig.pose.bones['clavicle' + sfx]
        dc = (cl.matrix @ REST['clavicle' + sfx].inverted()).to_quaternion()
        cur = dc.inverted() @ (ua.tail - ua.head).normalized()
        q = ARM_REST[sfx].rotation_difference(cur)
        set_world_rot('pauldron' + sfx, Quaternion().slerp(q, k))
    bpy.context.view_layer.update()


GRIPFIT = {}
def fit_grip():
    """Ajusta o fechamento de cada dedo para envolver o aro do volante sem atravessá-lo (pose neutra)."""
    wc = Vector(SEAT['wheel_center']); wa = Vector(SEAT['wheel_axis']).normalized(); Rm = SEAT['wheel_R_mid']; tr = SEAT['tube_r']
    def torus_d(p):
        v = p - wc; z = v.dot(wa); rho = (v - wa * z).length
        if _wbvh is not None:                      # aro real (não é um toro perfeito): distância à superfície + raio do tubo
            loc, nor, _i, dist = _wbvh.find_nearest(p)
            if loc is not None:
                return (tr - dist) if (p - loc).dot(nor) < 0 else (dist + tr)
        return math.hypot(rho - Rm, z)
    _wo = next((o for o in bpy.data.collections['REF_KART'].objects if 'steering' in o.name.lower()), None) if 'REF_KART' in bpy.data.collections else None
    _wbvh = None
    if _wo is not None:
        from mathutils.bvhtree import BVHTree as _B
        _m = _wo.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); _m.calc_loop_triangles()
        _wbvh = _B.FromPolygons([_wo.matrix_world @ v.co for v in _m.vertices], [tuple(t.vertices) for t in _m.loop_triangles])
    st = base_pose(); st['grip_l'] = st['grip_r'] = 0.0; st['curl_l'] = st['curl_r'] = 0.0; st['thumb_l'] = st['thumb_r'] = 0.0
    apply(st)
    for sfx in ('_l', '_r'):
        n = palm_normal(rig, sfx)
        for f in ('fingers', 'thumb'):
            fr = (0.021 if f == 'thumb' else 0.024) * S
            need = tr + fr * 1.0
            b1 = rig.pose.bones[f + '1' + sfx]; b2 = rig.pose.bones[f + '2' + sfx]
            d = bone_dir(rig, f + '1' + sfx); ax = d.cross(n).normalized()
            def ok(a1, a2):
                rot(rig, f + '1' + sfx, ax, a1, accumulate=False); rot(rig, f + '2' + sfx, ax, a2, accumulate=False)
                bpy.context.view_layer.update()
                pts = [b1.head.lerp(b1.tail, t) for t in (0.2, 0.4, 0.6, 0.8, 1.0)] + [b2.head.lerp(b2.tail, t) for t in (0.25, 0.5, 0.75, 1.0)]
                return min(torus_d(p_) for p_ in pts) >= need
            best = (0.0, 0.0)
            mx1, mx2 = (55, 60) if f != 'thumb' else (35, 45)
            for a1 in range(mx1, -1, -5):
                if not ok(a1, 0):
                    continue
                a2b = 0
                for a2 in range(mx2, -1, -5):
                    if ok(a1, a2):
                        a2b = a2; break
                best = (float(a1), float(a2b)); break
            GRIPFIT[f + sfx] = best
            rot(rig, f + '1' + sfx, ax, best[0], accumulate=False); rot(rig, f + '2' + sfx, ax, best[1], accumulate=False)
    print('GRIPFIT', GRIPFIT)


def set_fingers(sfx, curl, thumb, grip, opn=0.0):
    """Tiny: bloco único de dedos (fingers1/2) + polegar. Em repouso a mão já é uma garra meio fechada."""
    n = palm_normal(rig, sfx)
    for f in ('fingers', 'thumb'):
        d = bone_dir(rig, f + '1' + sfx); ax = d.cross(n).normalized()
        if f == 'thumb':
            c1, c2 = 25 * thumb, 35 * thumb
        else:
            c1, c2 = 45 * curl, 50 * curl
        g1, g2 = GRIPFIT.get(f + sfx, (c1, c2))
        a1 = (c1 + (g1 - c1) * grip) * (1 - opn) - 18 * opn; a2 = (c2 + (g2 - c2) * grip) * (1 - opn) - 22 * opn     # abrir = estender um pouco além da garra
        rot(rig, f + '1' + sfx, ax, a1, accumulate=False); rot(rig, f + '2' + sfx, ax, a2, accumulate=False)


def hand_free(sfx, pos, palm, fingers, w=1.0):
    """Alvo livre da mão: posição do centro da palma, normal da palma e direção dos dedos (espaço do kart)."""
    n1 = Vector(palm).normalized(); f1 = Vector(fingers); f1 = (f1 - n1 * f1.dot(n1)).normalized()
    F1 = Matrix((n1, f1, n1.cross(f1))).transposed().to_4x4(); F1.translation = Vector(pos)
    M = F1 @ Matrix(SEAT['palm_offset' + sfx])
    return {'pos': M.translation.copy(), 'rot': M.to_quaternion(), 'w': w}


# ------------------------------------------------------------------ funções de tempo
TAU = 2 * math.pi
def sn(u, n=1, ph=0.0):
    return math.sin(TAU * (n * u - ph))
def ss(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)
def pulse(u, a, b, c, d):
    """0 até a, sobe até b, 1 até c, desce até d"""
    return ss(a, b, u) * (1 - ss(c, d, u))
def spring(t, freq, damp):
    """resposta amortecida que começa em 0, pico cedo, volta a 0"""
    return math.exp(-damp * t) * math.sin(TAU * freq * t)
def add(st, key, vals):
    st[key] = [a + b for a, b in zip(st[key], vals)]
def lean(st, p=0, y=0, r=0, head_comp=0.6):
    """Distribui uma inclinação do tronco por pelve/coluna/peito e compensa parte na cabeça."""
    add(st, 'pel', [p * 0.2, y * 0.15, r * 0.25]); add(st, 'spine', [p * 0.4, y * 0.4, r * 0.4]); add(st, 'chest', [p * 0.4, y * 0.45, r * 0.35])
    add(st, 'neck', [-p * head_comp * 0.4, 0, -r * head_comp * 0.4]); add(st, 'head', [-p * head_comp * 0.6, 0, -r * head_comp * 0.6])
def ears(st, pitch=0, roll=0, hair=None, asym=0.0):
    add(st, 'ear_l', [pitch * (1 + asym), roll]); add(st, 'ear_r', [pitch * (1 - asym), -roll])
    add(st, 'hair', [pitch * 0.8 if hair is None else hair, 0])
def breathe(st, u, amp=1.0, n=1):
    b = sn(u, n)
    add(st, 'chest', [-1.3 * amp * b, 0, 0]); add(st, 'spine', [-0.5 * amp * b, 0, 0])
    add(st, 'clav_l', [1.6 * amp * b, 0]); add(st, 'clav_r', [1.6 * amp * b, 0])
    add(st, 'head', [0.9 * amp * sn(u, n, 0.12), 0, 0])
    st['pel_pos'] = st['pel_pos'] + Vector((0, 0, 0.0015 * S * amp * b))

# ------------------------------------------------------------------ clipes sentados
def c_sit_idle(u):
    st = base_pose(); breathe(st, u)
    add(st, 'head', [0.6 * sn(u, 2, 0.1), 1.6 * sn(u, 1, 0.3), 0.8 * sn(u, 1, 0.55)])
    add(st, 'neck', [0, 0.8 * sn(u, 1, 0.22), 0])
    ears(st, pitch=1.5 * sn(u, 2, 0.25) + 1.0 * sn(u, 1, 0.4), roll=0.8 * sn(u, 1, 0.5), asym=0.3)
    add(st, 'spine', [0, 0, 0.5 * sn(u, 1, 0.7)])
    return st

def steer(st, amt):
    """amt: +1 = esquerda total (volante a FULL_LOCK graus). Os ombros do Tiny ficam altos e os braços são curtos:
    o tronco inclina para o lado da curva para a mão de baixo continuar alcançando o aro."""
    st['wheel'] = FULL_LOCK * amt
    lean(st, p=STEER_P * abs(amt), y=5.0 * amt, r=STEER_R * amt, head_comp=0.5)
    st['pel_pos'] = st['pel_pos'] + Vector((0.012 * amt, -0.010 * abs(amt), 0))
    add(st, 'head', [0, 9.0 * amt, 3.0 * amt]); add(st, 'neck', [0, 4.0 * amt, 0])
    # ombros acompanham as mãos: virando à esquerda a mão esquerda desce e a direita sobe/avança
    add(st, 'clav_l', [-9.0 * amt, -2.0 * amt + 6.0 * max(amt, 0)]); add(st, 'clav_r', [9.0 * amt, 2.0 * amt + 6.0 * max(-amt, 0)])
    st['elbow_l'] = st['elbow_l'] + Vector((0.05, 0.10, -0.15)) * max(amt, 0) + Vector((0.10, -0.05, 0.22)) * max(-amt, 0)
    st['elbow_r'] = st['elbow_r'] + Vector((-0.05, 0.10, -0.15)) * max(-amt, 0) + Vector((-0.10, -0.05, 0.22)) * max(amt, 0)
    ears(st, roll=-2.0 * amt)
    return st

def c_steer_left(u):
    return steer(base_pose(), 1.0)
def c_steer_right(u):
    return steer(base_pose(), -1.0)

def c_accel(u):
    st = base_pose()
    lean(st, p=-7.0, head_comp=0.2); add(st, 'head', [-5.0, 0, 0])
    st['pel_pos'] = st['pel_pos'] + Vector((0, 0.012, -0.004))
    st['foot_r']['pitch'] += 9.0; st['foot_r']['pos'] = st['foot_r']['pos'] + Vector((0, -0.012, 0.006))
    add(st, 'clav_l', [2, -6]); add(st, 'clav_r', [2, -6])
    ears(st, pitch=-10.0, hair=-8.0)
    st['brow_l'] = st['brow_r'] = -0.004
    return st

def c_brake(u):
    st = base_pose()
    lean(st, p=10.0, head_comp=0.25); add(st, 'head', [5.0, 0, 0]); add(st, 'neck', [3.0, 0, 0])
    st['pel_pos'] = st['pel_pos'] + Vector((0, -0.022, 0.0))
    add(st, 'clav_l', [7, 4]); add(st, 'clav_r', [7, 4])
    st['elbow_l'] = st['elbow_l'] + Vector((0.12, 0.0, 0.10)); st['elbow_r'] = st['elbow_r'] + Vector((-0.12, 0.0, 0.10))
    st['foot_l']['pitch'] += 9.0; st['foot_l']['pos'] = st['foot_l']['pos'] + Vector((0, -0.012, 0.006))
    ears(st, pitch=12.0, hair=10.0)
    st['brow_l'] = st['brow_r'] = 0.006
    return st

def drift(st, d):
    """d: +1 = derrapando para a esquerda."""
    steer(st, 0.55 * d)
    lean(st, p=2.0, y=6.0 * d, r=11.0 * d, head_comp=0.55)
    add(st, 'head', [1.0, 17.0 * d, 2.0 * d]); add(st, 'neck', [0, 5.0 * d, 0])
    # ombro de fora sobe
    if d > 0:
        add(st, 'clav_r', [12.0, 4.0]); add(st, 'clav_l', [-3.0, 0])
    else:
        add(st, 'clav_l', [12.0, 4.0]); add(st, 'clav_r', [-3.0, 0])
    st['pel_pos'] = st['pel_pos'] + Vector((0.012 * d, 0, 0))
    ears(st, pitch=-4.0, roll=-5.0 * d)
    st['brow_l'] += 0.004 * (d > 0); st['brow_r'] += 0.004 * (d < 0)
    return st

def c_drift_left(u):
    return drift(base_pose(), 1.0)
def c_drift_right(u):
    return drift(base_pose(), -1.0)

def c_turbo(u):
    st = base_pose()
    v = sn(u, 6); v2 = sn(u, 5, 0.3); v3 = sn(u, 3, 0.1)
    lean(st, p=-9.0 + 0.5 * v, head_comp=0.15); add(st, 'head', [-8.0 + 0.9 * v2, 0.5 * v3, 0.7 * v])
    st['pel_pos'] = st['pel_pos'] + Vector((0.0012 * v2, 0.014 + 0.0015 * v, -0.004 + 0.0015 * v3))
    add(st, 'clav_l', [5 + 0.8 * v, -8]); add(st, 'clav_r', [5 - 0.8 * v, -8])
    st['elbow_l'] = st['elbow_l'] + Vector((0.06, 0, 0.06)); st['elbow_r'] = st['elbow_r'] + Vector((-0.06, 0, 0.06))
    add(st, 'ear_l', [-24.0 + 4.0 * sn(u, 4, 0.1) + 2.0 * sn(u, 7, 0.4), 3.0 * sn(u, 5)]); add(st, 'ear_r', [-24.0 + 4.0 * sn(u, 4, 0.35) + 2.0 * sn(u, 7, 0.1), -3.0 * sn(u, 5, 0.5)])
    add(st, 'hair', [-20.0 + 5.0 * sn(u, 5, 0.2), 3.0 * sn(u, 4)])
    st['brow_l'] = st['brow_r'] = 0.007
    st['foot_r']['pitch'] += 9.0; st['foot_r']['pos'] = st['foot_r']['pos'] + Vector((0, -0.012, 0.006))
    return st

def c_jump(u):
    st = base_pose()
    st['pel_pos'] = st['pel_pos'] + Vector((0, 0, 0.028))
    lean(st, p=-3.0, head_comp=0.3); add(st, 'head', [-6.0, 0, 0]); add(st, 'chest', [-3.0, 0, 0])
    add(st, 'clav_l', [10, 0]); add(st, 'clav_r', [10, 0])
    st['elbow_l'] = st['elbow_l'] + Vector((0.25, 0.0, 0.28)); st['elbow_r'] = st['elbow_r'] + Vector((-0.25, 0.0, 0.28))
    ears(st, pitch=14.0, hair=10.0)
    for s in ('foot_l', 'foot_r'):
        st[s]['pos'] = st[s]['pos'] + Vector((0, 0.02, 0.03)); st[s]['pitch'] += 10
    st['brow_l'] = st['brow_r'] = 0.008
    return st

def c_fall(u):
    st = base_pose()
    st['pel_pos'] = st['pel_pos'] + Vector((0, -0.008, 0.016))
    lean(st, p=5.0, head_comp=0.0); add(st, 'head', [11.0, 0, 0]); add(st, 'neck', [4.0, 0, 0])
    add(st, 'clav_l', [6, 5]); add(st, 'clav_r', [6, 5])
    st['elbow_l'] = st['elbow_l'] + Vector((0.14, 0, 0.14)); st['elbow_r'] = st['elbow_r'] + Vector((-0.14, 0, 0.14))
    ears(st, pitch=-16.0, hair=-12.0)
    for s in ('foot_l', 'foot_r'):
        st[s]['pos'] = st[s]['pos'] + Vector((0, 0.0, 0.015)); st[s]['pitch'] -= 8
    return st

def c_land(u):
    st = base_pose(); t = u * 12 / 30.0
    w = (1 - ss(0.75, 1.0, u))
    k = (ss(0.0, 0.22, u) * (1 - ss(0.22, 0.8, u))) * 1.0            # compressão: pico no frame ~3
    reb = spring(max(t - 0.09, 0), 3.2, 7.0) * w                     # rebote amortecido
    st['pel_pos'] = st['pel_pos'] + Vector((0, 0, -0.022 * k + 0.006 * reb))
    lean(st, p=10.0 * k - 3.0 * reb, head_comp=0.0)
    add(st, 'head', [14.0 * ss(0.0, 0.3, u) * (1 - ss(0.3, 0.85, u)) - 4.0 * reb, 0, 0])
    add(st, 'clav_l', [-6 * k + 3 * reb, 0]); add(st, 'clav_r', [-6 * k + 3 * reb, 0])
    st['elbow_l'] = st['elbow_l'] + Vector((0.10, 0, -0.10)) * k; st['elbow_r'] = st['elbow_r'] + Vector((-0.10, 0, -0.10)) * k
    lag = ss(0.08, 0.38, u) * (1 - ss(0.38, 0.95, u))
    ears(st, pitch=24.0 * lag - 6.0 * reb, hair=20.0 * lag)
    return st

def c_hit(u):
    st = base_pose(); t = u * 20 / 30.0
    w = 1 - ss(0.7, 1.0, u)
    a = spring(t, 2.6, 5.5) * w              # corpo
    h = spring(max(t - 0.035, 0), 2.6, 4.2) * w   # cabeça atrasa e chicoteia mais
    e = spring(max(t - 0.08, 0), 2.6, 3.6) * w
    imp = ss(0.0, 0.08, u) * (1 - ss(0.08, 0.5, u))
    lean(st, p=-10.0 * a, r=5.0 * a, head_comp=0.0)
    add(st, 'head', [-30.0 * h, 8.0 * h, 10.0 * h]); add(st, 'neck', [-10.0 * h, 0, 0])
    st['pel_pos'] = st['pel_pos'] + Vector((0.008 * a, 0.006 * a, 0.012 * imp))
    add(st, 'clav_l', [12 * imp, -8 * a]); add(st, 'clav_r', [12 * imp, -8 * a])
    st['elbow_l'] = st['elbow_l'] + Vector((0.2, 0, 0.2)) * imp; st['elbow_r'] = st['elbow_r'] + Vector((-0.2, 0, 0.2)) * imp
    ears(st, pitch=38.0 * e, roll=6.0 * e, hair=32.0 * e, asym=0.25)
    st['brow_l'] = st['brow_r'] = 0.010 * imp
    for s, sg in (('foot_l', 1), ('foot_r', -1)):
        st[s]['pos'] = st[s]['pos'] + Vector((0, 0.01, 0.03)) * imp
    return st

def c_spin(u):
    st = base_pose()
    # cabeça rolando em círculo, corpo cambaleando com atraso
    add(st, 'head', [9.0 * sn(u, 1, 0.25) + 2.0, 6.0 * sn(u, 2, 0.1), 13.0 * sn(u, 1)]); add(st, 'neck', [4.0 * sn(u, 1, 0.2), 0, 5.0 * sn(u, 1, -0.05)])
    lean(st, p=4.0 * sn(u, 1, 0.12) + 2.0, r=6.0 * sn(u, 1, -0.12), y=3.0 * sn(u, 1, 0.4), head_comp=0.0)
    st['pel_pos'] = st['pel_pos'] + Vector((0.008 * sn(u, 1, -0.1), 0.004 * sn(u, 1, 0.15), 0))
    add(st, 'clav_l', [4.0 * sn(u, 1, 0.1), 0]); add(st, 'clav_r', [-4.0 * sn(u, 1, 0.1), 0])
    add(st, 'ear_l', [10.0 * sn(u, 1, 0.38), 9.0 * sn(u, 1, 0.14)]); add(st, 'ear_r', [10.0 * sn(u, 1, 0.42), 9.0 * sn(u, 1, 0.18)])
    add(st, 'hair', [9.0 * sn(u, 1, 0.4), 9.0 * sn(u, 1, 0.16)])
    st['brow_l'] = 0.006 + 0.004 * sn(u, 2); st['brow_r'] = 0.006 + 0.004 * sn(u, 2, 0.25)
    st['wheel'] = 14.0 * sn(u, 1, 0.3)
    return st

def c_recover(u):
    st = base_pose(); t = u
    w = 1 - ss(0.72, 1.0, t)
    shake = math.sin(TAU * 3.0 * t) * (1 - ss(0.0, 0.75, t)) * ss(0.0, 0.08, t)
    slump = (1 - ss(0.0, 0.5, t))
    lean(st, p=7.0 * slump, head_comp=0.0); add(st, 'head', [9.0 * slump, 24.0 * shake, 5.0 * shake * 0.5])
    add(st, 'neck', [0, 7.0 * shake, 0])
    # re-pega: dedos abrem e fecham
    op = pulse(t, 0.25, 0.42, 0.5, 0.7)
    st['open_l'] = 0.6 * op; st['open_r'] = 0.6 * pulse(t, 0.33, 0.5, 0.58, 0.78)
    add(st, 'clav_l', [6 * op, 0]); add(st, 'clav_r', [6 * pulse(t, 0.33, 0.5, 0.58, 0.78), 0])
    lagt = max(t - 0.06, 0)
    eshake = math.sin(TAU * 3.0 * lagt) * (1 - ss(0.0, 0.8, lagt))
    add(st, 'ear_l', [8.0 * slump, 14.0 * eshake]); add(st, 'ear_r', [8.0 * slump, 14.0 * eshake]); add(st, 'hair', [6.0 * slump, 12.0 * eshake])
    st['brow_l'] = st['brow_r'] = 0.006 * pulse(t, 0.3, 0.5, 0.6, 0.9)
    return st

VPALM = lambda sg: tuple(float(v) * (sg if i == 0 else 1) for i, v in enumerate(os.environ.get('VPALM', '-0.9,-0.4,0.1').split(',')))
def c_victory(u):
    st = base_pose()
    b = sn(u, 2)                      # dois socos no ar por ciclo
    b_lag = sn(u, 2, 0.08); b_lag2 = sn(u, 2, 0.16)
    up = 0.5 + 0.5 * b
    st['pel_pos'] = st['pel_pos'] + Vector((0.006 * sn(u, 1), 0, 0.012 * (0.5 + 0.5 * b_lag)))
    lean(st, p=-5.0 - 3.0 * b_lag, r=4.0 * sn(u, 1), y=5.0 * sn(u, 1, 0.1), head_comp=0.3)
    add(st, 'head', [-8.0 - 5.0 * b_lag2, 7.0 * sn(u, 1, 0.15), 5.0 * sn(u, 1, 0.2)])
    add(st, 'clav_l', [10 + 8 * up, -4]); add(st, 'clav_r', [10 + 8 * (0.5 + 0.5 * sn(u, 2, 0.5)), -4])
    sh = st['pel_pos'] + Vector((0, 0.03, 0.42 * S / 1.65))
    # punhos alternados acima da cabeça
    for sfx, sg, ph in (('_l', 1, 0.0), ('_r', -1, 0.5)):
        k = 0.5 + 0.5 * sn(u, 2, ph * 0.5 + 0.02)
        pos = Vector((sg * (0.60 - 0.05 * k), PEL_Y - 0.20 - 0.04 * k, PEL_Z + 0.55 + 0.33 * k)) + Vector((0.01 * sn(u, 1), 0, 0))
        st['hand' + sfx] = hand_free(sfx, pos, palm=VPALM(sg), fingers=(sg * 0.1, -0.1, 1.0))
        st['elbow' + sfx] = Vector((sg * 1.6, 0.25, 0.75 + 0.2 * k))
        st['curl' + sfx] = 1.0; st['thumb' + sfx] = 0.9
    st['pauldron'] = 0.5
    ears(st, pitch=-8.0 * b_lag2 + 4.0, roll=4.0 * sn(u, 1, 0.3), hair=-10.0 * b_lag2)
    st['brow_l'] = st['brow_r'] = 0.008 + 0.003 * b
    for s, sg, ph in (('foot_l', 1, 0.0), ('foot_r', -1, 0.5)):
        k = 0.5 + 0.5 * sn(u, 2, ph * 0.5 + 0.1)
        st[s]['pos'] = st[s]['pos'] + Vector((0, 0, 0.018 * k)); st[s]['pitch'] += 8 * k
    return st

def c_defeat(u):
    st = base_pose()
    lean(st, p=6.0 + 1.0 * sn(u, 1), head_comp=0.0)
    add(st, 'head', [12.0 + 2.0 * sn(u, 1, 0.1), 11.0 * sn(u, 1, 0.2), 3.0 * sn(u, 1, 0.3)]); add(st, 'neck', [5.0, 4.0 * sn(u, 1, 0.14), 0])
    add(st, 'clav_l', [-8 + 1.0 * sn(u, 1), 10]); add(st, 'clav_r', [-8 + 1.0 * sn(u, 1), 10])
    st['pel_pos'] = st['pel_pos'] + Vector((0, -0.012, -0.004 + 0.0015 * sn(u, 1)))
    # mão esquerda fica no volante; a direita cai sobre a coxa
    st['hand_r'] = hand_free('_r', Vector((-0.25, PEL_Y - 0.21, PEL_Z + 0.150)) + Vector((0, 0, 0.002 * sn(u, 1))), palm=(0.25, -0.1, -1.0), fingers=(0.25, -1.0, -0.1))
    st['elbow_r'] = Vector((-1.3, 0.5, 0.45)); st['curl_r'] = 0.35; st['thumb_r'] = 0.2
    st['elbow_l'] = st['elbow_l'] + Vector((0.05, 0, -0.14))
    add(st, 'ear_l', [20.0 + 2.5 * sn(u, 1, 0.3), 12.0 + 3.0 * sn(u, 1, 0.36)]); add(st, 'ear_r', [20.0 + 2.5 * sn(u, 1, 0.34), -12.0 + 3.0 * sn(u, 1, 0.4)])
    add(st, 'hair', [14.0 + 2.0 * sn(u, 1, 0.3), 3.0 * sn(u, 1, 0.38)])
    st['brow_l'] = st['brow_r'] = 0.007
    return st

def c_present(u):
    st = base_pose(); breathe(st, u, amp=0.8, n=3)
    look = pulse(u, 0.03, 0.2, 0.74, 0.93)             # olha para a câmera (frente-esquerda-acima)
    sway = sn(u, 3, 0.05) * look
    lean(st, p=-7.0 * look, y=11.0 * look, r=3.5 * sway, head_comp=0.0)
    add(st, 'head', [-15.0 * look + 1.5 * sn(u, 3, 0.2) * look, 24.0 * look, 6.0 * look + 3.0 * sway]); add(st, 'neck', [-5.0 * look, 8.0 * look, 0])
    st['pel_pos'] = st['pel_pos'] + Vector((0.006 * sway, 0, 0.004 * look))
    wv = pulse(u, 0.10, 0.27, 0.68, 0.90)              # mão direita sai do volante e acena
    wave = sn(u, 5, 0.1) * pulse(u, 0.22, 0.3, 0.64, 0.74)
    pos = Vector((-0.58 - 0.07 * wave, PEL_Y - 0.20, PEL_Z + 0.72 + 0.02 * abs(wave)))
    st['hand_r'] = hand_free('_r', pos, palm=(0.85 + 0.1 * wave, -0.5, 0.0), fingers=(-0.20 - 0.50 * wave, 0, 1.0), w=wv)
    st['elbow_r'] = st['elbow_r'].lerp(Vector((-1.6, 0.15, 0.75)), wv)
    st['pauldron'] = PAULDRON_FOLLOW + (0.45 - PAULDRON_FOLLOW) * wv
    st['curl_r'] = 0.80 - 0.72 * wv; st['thumb_r'] = 0.55 - 0.45 * wv
    add(st, 'clav_r', [12.0 * wv, -8.0 * wv]); add(st, 'clav_l', [3.0 * look, 0])
    st['elbow_l'] = st['elbow_l'] + Vector((0.30, 0.05, -0.30)) * look
    ears(st, pitch=5.0 * look + 3.0 * sn(u, 3, 0.3) * look, roll=3.0 * sway, asym=0.4)
    st['brow_l'] = 0.009 * look; st['brow_r'] = 0.004 * look + 0.004 * pulse(u, 0.3, 0.4, 0.5, 0.6)
    return st

# ------------------------------------------------------------------ clipes em pé
def stand_common(st, u, bob=0.0):
    return st

def c_stand_idle(u):
    st = stand_pose(); b = sn(u, 1)
    st['pel_pos'] = st['pel_pos'] + Vector((0.006 * sn(u, 1, 0.25) * S / 1.65, 0, (-0.010 + 0.004 * b) * S / 1.65))
    add(st, 'pel', [0, 0, 1.2 * sn(u, 1, 0.25)]); add(st, 'spine', [1.0 - 0.6 * b, 0, -1.0 * sn(u, 1, 0.25)]); add(st, 'chest', [1.0 - 1.4 * b, 1.0 * sn(u, 1, 0.4), 0])
    add(st, 'head', [1.0 * sn(u, 1, 0.15), 3.0 * sn(u, 1, 0.45), 1.2 * sn(u, 1, 0.6)])
    add(st, 'clav_l', [1.8 * b, 0]); add(st, 'clav_r', [1.8 * b, 0])
    for sfx, sg in (('_l', 1), ('_r', -1)):
        a = st['arm_fk'][sfx]
        a['dir'] = ARM_REST[sfx] + Vector((sg * 0.02 * sn(u, 1, 0.2), -0.04 + 0.025 * sn(u, 1, 0.3 + 0.1 * sg), 0))
        a['elbow'] = 10.0 + 3.0 * sn(u, 1, 0.35)
    ears(st, pitch=2.0 * sn(u, 2, 0.2) + 1.0 * sn(u, 1, 0.5), roll=1.0 * sn(u, 1, 0.6), asym=0.4)
    return st

def c_stand_victory(u):
    st = stand_pose()
    n = 4                                  # 4 batidas em 90 quadros
    bt = sn(u, n); bl = sn(u, n, 0.07); bl2 = sn(u, n, 0.14)
    side = sn(u, n / 2)                     # balanço de quadril esquerda/direita (2 ciclos)
    side_l = sn(u, n / 2, 0.06)
    hz = (-0.030 - 0.022 * bt) * S / 1.65
    st['pel_pos'] = st['pel_pos'] + Vector((0.030 * side * S / 1.65, -0.005, hz))
    add(st, 'pel', [0, 6.0 * side, -7.0 * side]); add(st, 'spine', [-2.0, -3.0 * side_l, 6.0 * side_l]); add(st, 'chest', [-4.0 - 2.0 * bl, -5.0 * side_l, 5.0 * side_l])
    add(st, 'head', [-6.0 - 4.0 * bl2, 8.0 * sn(u, n / 2, 0.15), -5.0 * sn(u, n / 2, 0.12)])
    add(st, 'clav_l', [14, 0]); add(st, 'clav_r', [14, 0])
    for sfx, sg, ph in (('_l', 1, 0.0), ('_r', -1, 0.5)):
        k = 0.5 + 0.5 * sn(u, n / 2, ph + 0.05)           # braços alternam: um sobe enquanto o outro dobra
        a = st['arm_fk'][sfx]
        a['dir'] = Vector((sg * (0.62 - 0.14 * k), -0.12 - 0.05 * k, 0.40 + 0.55 * k))
        a['elbow'] = 70.0 - 50.0 * k + 6.0 * bl
        a['hand'] = [0, 0, 0]
        st['curl' + sfx] = 1.0; st['thumb' + sfx] = 0.9
        # pés alternados: levanta o pé do lado oposto ao quadril
        lift = max(0.0, sn(u, n / 2, ph + 0.25)) ** 1.5
        f = st['foot' + sfx]
        f['pos'] = f['pos'] + Vector((sg * 0.012 * lift, -0.02 * lift, 0.075 * lift * S / 1.65)); f['pitch'] = 22.0 * lift
        st['toe' + sfx] = -10.0 * lift
    ears(st, pitch=-9.0 * bl2 + 3.0, roll=5.0 * sn(u, n / 2, 0.2), hair=-10.0 * bl2)
    st['brow_l'] = st['brow_r'] = 0.009
    st['pauldron'] = 0.5
    return st

def c_stand_defeat(u):
    st = stand_pose(); b = sn(u, 1)
    st['pel_pos'] = st['pel_pos'] + Vector((0, 0.004, (-0.022 + 0.003 * b) * S / 1.65))
    add(st, 'pel', [4.0, 0, 0]); add(st, 'spine', [10.0 + 1.0 * b, 0, 0]); add(st, 'chest', [13.0 + 1.2 * b, 0, 0])
    add(st, 'neck', [8.0, 4.0 * sn(u, 1, 0.14), 0]); add(st, 'head', [18.0 + 2.0 * sn(u, 1, 0.1), 12.0 * sn(u, 1, 0.2), 3.0 * sn(u, 1, 0.3)])
    add(st, 'clav_l', [-9, 8]); add(st, 'clav_r', [-9, 8])
    for sfx, sg in (('_l', 1), ('_r', -1)):
        a = st['arm_fk'][sfx]
        a['dir'] = Vector((sg * 0.46, -0.20 + 0.02 * sn(u, 1, 0.3), -0.88)); a['elbow'] = 8.0 + 2.0 * sn(u, 1, 0.4)
        st['curl' + sfx] = 0.3
    add(st, 'ear_l', [22.0 + 2.5 * sn(u, 1, 0.3), 14.0 + 3.0 * sn(u, 1, 0.36)]); add(st, 'ear_r', [22.0 + 2.5 * sn(u, 1, 0.34), -14.0 + 3.0 * sn(u, 1, 0.4)])
    add(st, 'hair', [14.0 + 2.0 * sn(u, 1, 0.3), 3.0 * sn(u, 1, 0.38)])
    st['brow_l'] = st['brow_r'] = 0.007
    return st

CLIPS = [  # nome, quadros, loop, mãos no volante, função
    ('sit_idle', 60, True, True, c_sit_idle), ('steer_left', 1, False, True, c_steer_left), ('steer_right', 1, False, True, c_steer_right),
    ('accel', 1, False, True, c_accel), ('brake', 1, False, True, c_brake), ('drift_left', 1, False, True, c_drift_left), ('drift_right', 1, False, True, c_drift_right),
    ('turbo', 30, True, True, c_turbo), ('jump', 1, False, True, c_jump), ('fall', 1, False, True, c_fall), ('land', 12, False, True, c_land), ('hit', 20, False, True, c_hit),
    ('spin', 30, True, True, c_spin), ('recover', 20, False, True, c_recover), ('victory', 60, True, False, c_victory), ('defeat', 60, True, False, c_defeat),
    ('present', 90, True, False, c_present), ('stand_idle', 60, True, False, c_stand_idle), ('stand_victory', 90, True, False, c_stand_victory), ('stand_defeat', 60, True, False, c_stand_defeat)]

fit_grip()

if __name__ == '__main__':
    only = args()[0].split(',') if args() else None
    # ------------------------------------------------------------------ bake
    C = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))       # Blender -> glTF (x, z, -y)
    PARENT = {n: (arm.bones[n].parent.name if arm.bones[n].parent else None) for n in ORDER}
    RESTL = {n: (REST[PARENT[n]].inverted() @ REST[n] if PARENT[n] else REST[n]) for n in ORDER}
    out = {}; info = {}
    if rig.animation_data is None:
        rig.animation_data_create()
    max_err = 0.0
    t0 = time.time()
    for name, nfr, loop, on_wheel, fn in CLIPS:
        if only and name not in only:
            continue
        nkeys = 1 if nfr == 1 else nfr + 1                    # loops e one-shots: quadro N incluído (N == 0 nos loops)
        Rg = np.zeros((nkeys, len(ORDER), 4)); Tg = np.zeros((nkeys, len(ORDER), 3)); Sg = np.ones((nkeys, len(ORDER), 3))
        basis = []
        errs = [0.0]; ferrs = []; wheel_ang = []; twist = [0.0]
        rig.animation_data.action = None
        for f in range(nkeys):
            u = (f / nfr) if nfr > 1 else 0.0
            if loop and f == nfr:
                u = 0.0
            st = fn(u)
            apply(st)
            wheel_ang.append(float(st['wheel']))
            for sfx in ('_l', '_r'):
                hq = (REST['hand' + sfx].inverted() @ REST['forearm' + sfx]).to_quaternion() @ (rig.pose.bones['forearm' + sfx].matrix.inverted() @ rig.pose.bones['hand' + sfx].matrix).to_quaternion()
                tw_ = abs(math.degrees(2 * math.atan2(hq.y, hq.w))); tw_ = min(tw_, 360 - tw_)
                twist.append(tw_)
            mats = {n: rig.pose.bones[n].matrix.copy() for n in ORDER}
            # erro do IK das mãos/pés
            if not st.get('arm_fk'):
                for sfx in ('_l', '_r'):
                    errs.append((mats['hand' + sfx].translation - E['IK_hand' + sfx].matrix_world.translation).length)
            for sfx in ('_l', '_r'):
                ferrs.append((mats['foot' + sfx].translation - E['IK_foot' + sfx].matrix_world.translation).length)
            fb = {}
            for j, n in enumerate(ORDER):
                L = (mats[PARENT[n]].inverted() @ mats[n]) if PARENT[n] else mats[n]
                fb[n] = RESTL[n].inverted() @ L
                G = L if PARENT[n] else C @ L
                t, r, s = G.decompose()
                Rg[f, j] = (r.x, r.y, r.z, r.w); Tg[f, j] = t; Sg[f, j] = s
            basis.append(fb)
        # continuidade de sinal dos quaternions
        for j in range(len(ORDER)):
            for f in range(1, nkeys):
                if np.dot(Rg[f, j], Rg[f - 1, j]) < 0:
                    Rg[f, j] = -Rg[f, j]
        out[name + '__R'] = Rg.astype(np.float32); out[name + '__T'] = Tg.astype(np.float32)
        info[name] = {'frames': nfr, 'keys': nkeys, 'loop': loop, 'hands_on_wheel': on_wheel, 'fps': FPS, 'duration': (nkeys - 1) / FPS,
                      'wheel_deg': wheel_ang, 'ik_max_err': float(max(errs)), 'ik_foot_max_err': float(max(ferrs)), 'scale_dev': float(np.abs(Sg - 1).max()), 'wrist_twist_max_deg': round(max(twist), 1)}
        max_err = max(max_err, max(errs), max(ferrs))
        # ação bakeada no Blender (FK nos ossos de deformação)
        old = bpy.data.actions.get(name)
        if old:
            bpy.data.actions.remove(old)
        act = bpy.data.actions.new(name); act.use_fake_user = True
        rig.animation_data.action = act
        for pbn in ('forearm', 'hand', 'shin', 'foot'):
            for sfx in ('_l', '_r'):
                for c in rig.pose.bones[pbn + sfx].constraints:
                    c.mute = True
        prevq = {}
        for f, fb in enumerate(basis):
            for n in ORDER:
                pb = rig.pose.bones[n]
                t, r, s = fb[n].decompose()
                if n in prevq and prevq[n].dot(r) < 0:
                    r.negate()
                prevq[n] = r.copy()
                pb.rotation_quaternion = r; pb.keyframe_insert('rotation_quaternion', frame=f)
                if n in ('root', 'pelvis', 'brow_l', 'brow_r'):
                    pb.location = t; pb.keyframe_insert('location', frame=f)
        act.frame_range = (0, max(nkeys - 1, 1)) if hasattr(act, 'frame_range') else None
        try:
            act.use_frame_range = True; act.frame_start = 0; act.frame_end = max(nkeys - 1, 0); act.use_cyclic = loop
        except Exception as ex:
            print('frame range', ex)
        print(f'CLIP {name:14s} keys {nkeys:3d} ik_err mãos {max(errs):.4f} pés {max(ferrs):.4f} scale_dev {info[name]["scale_dev"]:.5f} torção punho {max(twist):.0f}° t={time.time() - t0:.0f}s', flush=True)
    if not only:
        # pose de repouso em TRS local glTF (para conferir contra os nós exportados)
        reset_pose(rig); rig.animation_data.action = None
        for pb in rig.pose.bones:
            for c_ in pb.constraints:
                c_.mute = True
        bpy.context.view_layer.update()
        Rr = np.zeros((1, len(ORDER), 4)); Tr = np.zeros((1, len(ORDER), 3))
        for j, n in enumerate(ORDER):
            G = RESTL[n] if PARENT[n] else C @ RESTL[n]
            t, r, s_ = G.decompose()
            Rr[0, j] = (r.x, r.y, r.z, r.w); Tr[0, j] = t
        out['REST__R'] = Rr.astype(np.float32); out['REST__T'] = Tr.astype(np.float32)
        np.savez_compressed(os.path.join(WORK, 'anim_bake.npz'), order=np.array(ORDER), **out)
        # pose de referência sentada (sit_idle quadro 0): posições no espaço do kart
        apply(c_sit_idle(0.0))
        ref = {n: list(rig.pose.bones[n].matrix.translation) for n in ('pelvis', 'head', 'hand_l', 'hand_r', 'foot_l', 'foot_r', 'grip_l', 'grip_r', 'toe_l', 'toe_r', 'upperarm_l', 'upperarm_r', 'forearm_l', 'forearm_r', 'pauldron_l', 'pauldron_r')}
        ref['head_top'] = list((rig.pose.bones['ear_l'].tail + rig.pose.bones['ear_r'].tail) / 2)       # ponta das orelhas (ponto mais alto)
        json.dump({'clips': info, 'sit_ref_blender': ref, 'pelvis_seat': list(PEL), 'char_scale': S}, open(os.path.join(WORK, 'anim_info.json'), 'w'), indent=1)
        reset_pose(rig)
        E['CTRL_wheel'].matrix_world = WHEEL_REST
        # as ações bakeadas são FK puro: as restrições IK ficam SILENCIADAS no arquivo salvo (reative para re-autorar)
        for pb in rig.pose.bones:
            for c_ in pb.constraints:
                c_.mute = True
        rig.animation_data.action = bpy.data.actions['sit_idle']
        bpy.context.scene.frame_start = 0; bpy.context.scene.frame_end = 60; bpy.context.scene.render.fps = FPS
        save_blend(os.path.join(BLEND_DIR, 'tiny_anim.blend'))
    print('MAX IK ERR', max_err)
