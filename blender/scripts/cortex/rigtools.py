"""Utilitários de pose/pesos compartilhados pelos scripts do rig do Cortex."""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion


def rest_q(rig, name):
    return rig.data.bones[name].matrix_local.to_quaternion()


def set_rot_world(rig, name, q_world):
    """Aplica ao osso uma rotação q_world expressa nos eixos da armadura em repouso (carregados pelo pai)."""
    pb = rig.pose.bones[name]
    r = rest_q(rig, name)
    pb.rotation_mode = 'QUATERNION'
    pb.rotation_quaternion = r.inverted() @ q_world @ r


def rot(rig, name, axis, deg, accumulate=True):
    """Gira o osso 'deg' graus em torno de 'axis' (eixos da armadura em repouso)."""
    pb = rig.pose.bones[name]
    r = rest_q(rig, name)
    q = Quaternion(Vector(axis).normalized(), math.radians(deg))
    ql = r.inverted() @ q @ r
    pb.rotation_mode = 'QUATERNION'
    pb.rotation_quaternion = (ql @ pb.rotation_quaternion) if accumulate else ql


def bone_dir(rig, name):
    b = rig.data.bones[name]
    return (b.tail_local - b.head_local).normalized()


def aim(rig, name, target_dir, amount=1.0):
    """Gira o osso para que sua direção de repouso aponte para target_dir (eixos da armadura em repouso)."""
    d = bone_dir(rig, name)
    q = d.rotation_difference(Vector(target_dir).normalized())
    if amount != 1.0:
        q = Quaternion().slerp(q, amount)
    pb = rig.pose.bones[name]
    r = rest_q(rig, name)
    pb.rotation_mode = 'QUATERNION'
    pb.rotation_quaternion = r.inverted() @ q @ r @ pb.rotation_quaternion
    return q


def reset_pose(rig):
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)


def palm_normal(rig, sfx):
    return bone_dir(rig, 'grip' + sfx)


def curl_fingers(rig, sfx, amount, thumb=None, names=('index', 'middle', 'ring', 'pinky')):
    """amount 0..1: fecha os dedos em direção à palma. Eixo = direção do dedo x normal da palma."""
    n = palm_normal(rig, sfx)
    for f in names:
        d = bone_dir(rig, f + '1' + sfx)
        ax = d.cross(n).normalized()
        rot(rig, f + '1' + sfx, ax, 75 * amount)
        rot(rig, f + '2' + sfx, ax, 85 * amount)
    t = amount if thumb is None else thumb
    d = bone_dir(rig, 'thumb1' + sfx)
    # polegar: fecha em direção à palma e aos outros dedos
    idx = bone_dir(rig, 'index1' + sfx)
    ax = d.cross(n).normalized()
    ax2 = d.cross(idx).normalized()
    rot(rig, 'thumb1' + sfx, ax, 35 * t)
    rot(rig, 'thumb1' + sfx, ax2, 30 * t)
    rot(rig, 'thumb2' + sfx, ax, 55 * t)


def get_weights(ob, names):
    nv = len(ob.data.vertices)
    idx = {g.index: names.index(g.name) for g in ob.vertex_groups if g.name in names}
    W = np.zeros((nv, len(names)), np.float32)
    for v in ob.data.vertices:
        for g in v.groups:
            j = idx.get(g.group)
            if j is not None:
                W[v.index, j] = g.weight
    return W


def limit_normalize(W, k=4, eps=1e-4):
    W = np.where(W < eps, 0, W)
    if W.shape[1] > k:
        part = np.argpartition(-W, k, axis=1)[:, :k]
        M = np.zeros_like(W, dtype=bool)
        np.put_along_axis(M, part, True, axis=1)
        W = np.where(M, W, 0)
    s = W.sum(1, keepdims=True)
    return W / np.maximum(s, 1e-12)


def set_weights(ob, names, W):
    ob.vertex_groups.clear()
    for n in names:
        ob.vertex_groups.new(name=n)
    vi, bi = np.nonzero(W > 0)
    w = W[vi, bi]
    # agrupa por (osso, peso arredondado) para reduzir chamadas
    for j in np.unique(bi):
        m = bi == j
        g = ob.vertex_groups[names[j]]
        vv = vi[m]; ww = w[m]
        for a, b_ in zip(vv.tolist(), ww.tolist()):
            g.add((a,), b_, 'REPLACE')


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def seg_param(p, a, b):
    """parâmetro t (não limitado) e distância ao segmento a-b para pontos p (N,3)."""
    a = np.asarray(a, np.float64); b = np.asarray(b, np.float64)
    ab = b - a; L2 = float(ab @ ab)
    t = ((p - a) @ ab) / L2
    tc = np.clip(t, 0, 1)
    d = np.linalg.norm(p - (a + tc[:, None] * ab), axis=1)
    return t, d


def laplacian_smooth(W, edges, iters=2, lam=0.5, lock=None):
    from scipy.sparse import coo_matrix
    nv = W.shape[0]
    A = coo_matrix((np.ones(len(edges) * 2, np.float32), (np.r_[edges[:, 0], edges[:, 1]], np.r_[edges[:, 1], edges[:, 0]])), shape=(nv, nv)).tocsr()
    deg = np.maximum(np.asarray(A.sum(1)).ravel(), 1)
    for _ in range(iters):
        Wn = (A @ W) / deg[:, None]
        Wn = W + lam * (Wn - W)
        if lock is not None:
            Wn[lock] = W[lock]
        W = Wn
    return W


def transfer_weights(src_ob, W, dst_ob):
    """Interpola pesos do ponto mais próximo da superfície de origem (baricêntrico)."""
    from mathutils.bvhtree import BVHTree
    from mathutils.geometry import barycentric_transform
    me = src_ob.data
    me.calc_loop_triangles()
    verts = [v.co.copy() for v in me.vertices]
    tris = [tuple(t.vertices) for t in me.loop_triangles]
    bvh = BVHTree.FromPolygons(verts, tris)
    nv = len(dst_ob.data.vertices)
    out = np.zeros((nv, W.shape[1]), np.float32)
    tri_idx = np.zeros((nv, 3), np.int64); bary = np.zeros((nv, 3), np.float64)
    for v in dst_ob.data.vertices:
        loc, nrm, fi, dist = bvh.find_nearest(v.co)
        a, b, c = tris[fi]
        pa, pb_, pc = verts[a], verts[b], verts[c]
        # baricêntricas
        v0, v1, v2 = pb_ - pa, pc - pa, loc - pa
        d00, d01, d11, d20, d21 = v0.dot(v0), v0.dot(v1), v1.dot(v1), v2.dot(v0), v2.dot(v1)
        den = d00 * d11 - d01 * d01
        if abs(den) < 1e-20:
            u, w_, vv = 1.0, 0.0, 0.0
        else:
            vv = (d11 * d20 - d01 * d21) / den; w_ = (d00 * d21 - d01 * d20) / den; u = 1 - vv - w_
        tri_idx[v.index] = (a, b, c); bary[v.index] = (u, vv, w_)
    bary = np.clip(bary, 0, 1); bary /= bary.sum(1, keepdims=True)
    for k in range(3):
        out += W[tri_idx[:, k]] * bary[:, k:k + 1].astype(np.float32)
    return out


def implicit_smooth(W, edges, lam, region):
    """Difusão implícita dos pesos dentro de 'region' (máscara booleana), com o resto fixo (Dirichlet).
    Resolve (I + lam*L) X = W; comprimento de difusão ~ sqrt(lam) arestas."""
    from scipy.sparse import coo_matrix, identity
    from scipy.sparse.linalg import splu
    nv = W.shape[0]
    A = coo_matrix((np.ones(len(edges) * 2), (np.r_[edges[:, 0], edges[:, 1]], np.r_[edges[:, 1], edges[:, 0]])), shape=(nv, nv)).tocsr()
    deg = np.asarray(A.sum(1)).ravel()
    idx = np.nonzero(region)[0]
    if len(idx) == 0:
        return W
    Ain = A[idx][:, idx]; Aout = A[idx][:, np.nonzero(~region)[0]]
    d = np.maximum(deg[idx], 1)
    from scipy.sparse import diags
    Mx = identity(len(idx), format='csc') + lam * (identity(len(idx), format='csc') - diags(1.0 / d) @ Ain)
    rhs = W[idx] + lam * (diags(1.0 / d) @ (Aout @ W[~region]))
    X = splu(Mx.tocsc()).solve(np.asarray(rhs))
    out = W.copy(); out[idx] = X
    return out
