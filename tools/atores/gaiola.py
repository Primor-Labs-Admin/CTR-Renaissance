# CTR Renaissance - atores que seguem a animação de um modelo clássico ("gaiola").
# O jogo anima os modelos por vértice. Cada osso do modelo HD guarda um grupo de vértices clássicos e, a cada quadro,
# recebe o movimento rígido desse grupo (calculado no jogo, renaissance/ren_cage.c). Aqui a malha HD é posta na pose de
# um quadro de referência e gravada com os pesos e os grupos.
import struct
import numpy as np
from scipy.sparse import coo_matrix, diags


def carregar(p):
    """Arquivo de REN_CAGEDUMP -> triângulos, cores, quadros (vértices), chaves (animação, quadro)."""
    L = open(p).read().split('\n'); n = int(L[0].split()[1])
    T = [l.split() for l in L[1:1 + n]]
    tri = np.array([[int(x) for x in t[:3]] for t in T]); c = np.array([[int(x, 16) for x in t[3:]] for t in T])
    col = np.stack([c & 255, (c >> 8) & 255, (c >> 16) & 255], -1).mean(1)
    F, K, i = [], [], 1 + n
    while i < len(L) and L[i].startswith('frame'):
        _, a, k, m = L[i].split(); m = int(m)
        F.append(np.array([l.split() for l in L[i + 1:i + 1 + m]], float)); K.append((int(a), int(k))); i += 1 + m
    return tri, col, np.array(F), K


def rigido(P, Q, w=None):
    """Rotação R e translação t que levam P a Q (mínimos quadrados)."""
    w = np.ones(len(P)) if w is None else w; w = w / w.sum()
    a, b = w @ P, w @ Q
    U, _, V = np.linalg.svd(((P - a) * w[:, None]).T @ (Q - b))
    R = V.T @ np.diag([1, 1, np.sign(np.linalg.det(V.T @ U.T))]) @ U.T
    return R, b - R @ a


def girar(a, b):
    """Menor rotação que leva a direção a na direção b."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b); v = np.cross(a, b); c = a @ b
    if c < -0.9999:
        return -np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def dist_seg(V, a, b):
    d = b - a; t = np.clip((V - a) @ d / max(d @ d, 1e-12), 0, 1)
    return np.linalg.norm(V - a - t[:, None] * d, axis=1)


def suavizar(W, T, n, passos):
    """Espalha os pesos pela superfície."""
    i = np.concatenate([T[:, 0], T[:, 1], T[:, 2]]); j = np.concatenate([T[:, 1], T[:, 2], T[:, 0]])
    A = coo_matrix((np.ones(len(i) * 2), (np.r_[i, j], np.r_[j, i])), shape=(n, n)).tocsr(); A.data[:] = 1
    A = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    for _ in range(passos):
        W = 0.5 * W + 0.5 * (A @ W)
    return W


def normais(V, T, solda=1e-5):
    """Normais suaves, somando também entre vértices na mesma posição (costuras de UV)."""
    N = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); O = np.zeros_like(V)
    for k in range(3):
        np.add.at(O, T[:, k], N)
    s = max(np.ptp(V, axis=0).max() * solda, 1e-9)
    _, g = np.unique(np.round(V / s).astype(np.int64), axis=0, return_inverse=True); g = g.ravel()
    S = np.zeros((g.max() + 1, 3)); np.add.at(S, g, O); O = S[g]
    return O / np.maximum(np.linalg.norm(O, axis=1, keepdims=True), 1e-20)


def soldar_uv(V, T, UV, extra=None):
    """Um vértice por par (posição, UV)."""
    c = np.concatenate([T.reshape(-1, 1).astype(np.int64), np.round(UV.reshape(-1, 2) * 65536).astype(np.int64)], 1)
    _, a, inv = np.unique(c, axis=0, return_index=True, return_inverse=True)
    org = T.reshape(-1)[a]
    return V[org], inv.reshape(-1, 3), UV.reshape(-1, 2)[a], org


def gravar(p, textura, V, N, UV, T, W, grupos, ref, material=(0.5, 0.0)):
    """grupos: por osso, lista de (vértice clássico, peso); ref: posições clássicas no quadro de referência."""
    J = np.argsort(-W, axis=1)[:, :4]; w = np.take_along_axis(W, J, 1)
    if w.shape[1] < 4:
        z = 4 - w.shape[1]; J = np.pad(J, ((0, 0), (0, z))); w = np.pad(w, ((0, 0), (0, z)))
    w = w / w.sum(1, keepdims=True)
    with open(p, 'wb') as f:
        f.write(b'RCG1' + textura.encode().ljust(32, b'\0') + struct.pack('<4I2f', len(V), T.size, len(grupos), len(ref), *material))
        a = np.zeros(len(V), np.dtype([('p', '<3f4'), ('n', '<3f4'), ('u', '<2f4'), ('j', '4u1'), ('w', '<4f4')]))
        a['p'], a['n'], a['u'], a['j'], a['w'] = V, N, UV, J, w
        f.write(a.tobytes()); f.write(T.astype('<u4').tobytes())
        for g in grupos:
            f.write(struct.pack('<I', len(g)))
            for i, q in g:
                f.write(struct.pack('<If3f', i, q, *ref[i]))


def animar(V, W, grupos, ref, Q):
    """Mesma conta do jogo, para conferir aqui."""
    O = np.zeros_like(V); H = np.c_[V, np.ones(len(V))]
    for b, g in enumerate(grupos):
        i = [x[0] for x in g]; q = np.array([x[1] for x in g])
        R, t = rigido(ref[i], Q[i], q)
        O += W[:, b:b + 1] * (V @ R.T + t)
    return O
