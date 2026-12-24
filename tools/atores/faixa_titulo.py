#!/usr/bin/env python3
# Título: faixa vermelha do logotipo em HD, com o nome do projeto, presa ao movimento da faixa clássica (banner.rcs).
# O nome fica só aqui e em REN_GAME_TITLE (source/include/platform/renaissance.h).
# Uso: faixa_titulo.py <pasta REN_CAGEDUMP> <assets_hd/atores>
import os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gaiola import carregar
LINHA1, LINHA2 = 'CRASH TEAM RACER', 'RENAISSANCE'
cage, out = sys.argv[1:3]; G = 25; ALT = 1.85                                  # ALT: altura da faixa em relação à clássica (duas linhas)
fonte = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../assets_src/font_bangers/Bangers-Regular.ttf')
W, H, HF = 4096, 1024, 512; rng = np.random.default_rng(1)
# ---------------------------------------------------------------- arte
y = np.linspace(0, 1, HF)[:, None]; trama = np.asarray(Image.fromarray((rng.random((H, W)) * 255).astype('u1')).filter(ImageFilter.GaussianBlur(1.2)), float) / 255 - .5
b = np.zeros((H, W, 3)); b[:HF] = np.array([188, 16, 26]) * (1 - .35 * np.abs(2 * y - 1) ** 3)[..., None]; b[HF:] = [150, 10, 20]; b *= (1 + trama * .22)[..., None]
for a in (0, HF):
    for q in (a + 16, a + HF - 26): b[q:q + 10] = np.array([226, 160, 52]) * (1 + trama[q:q + 10] * .3)[..., None]
im = Image.fromarray(np.clip(b, 0, 255).astype('u1')); alt = Image.new('L', (W, H), 128)
def texto(s, tam, cy, cima, baixo, esp, cont):
    f = ImageFont.truetype(fonte, tam); larg = sum(f.getlength(c) for c in s) + esp * (len(s) - 1); x = (W - larg) / 2; m = Image.new('L', (W, H)); c = Image.new('L', (W, H)); dm, dc = ImageDraw.Draw(m), ImageDraw.Draw(c); bb = f.getbbox('H'); y0 = cy - (bb[1] + bb[3]) / 2
    for ch in s: dm.text((x, y0), ch, 255, f); dc.text((x, y0), ch, 255, f, stroke_width=cont); x += f.getlength(ch) + esp
    im.paste((40, 4, 8), (0, 0), c); im.paste((40, 4, 8), (7, 9), c)
    r = np.clip((np.arange(H) - (cy - (bb[3] - bb[1]) / 2)) / (bb[3] - bb[1]), 0, 1)[:, None, None]; g = np.broadcast_to(np.array(cima) * (1 - r) + np.array(baixo) * r, (H, W, 3)); im.paste(Image.fromarray(g.astype('u1')), (0, 0), m); alt.paste(230, (0, 0), m); print(s, 'largura', round(larg), 'de', W)
texto(LINHA1, 292, 182, (255, 255, 255), (232, 224, 214), 92, 13); texto(LINHA2, 178, 398, (255, 236, 120), (255, 164, 20), 170, 11)
im.save(f'{out}/banner_basecolor.jpg', quality=93)
h = np.asarray(alt.filter(ImageFilter.GaussianBlur(4)), float) / 255 * 5 + trama * .8; gy, gx = np.gradient(h); n = np.stack([-gx, gy, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); Image.fromarray(((n * .5 + .5) * 255).astype('u1')).save(f'{out}/banner_normal.png')
orm = np.zeros((H, W, 3), 'u1'); orm[..., 0] = 255; orm[..., 1] = np.where(np.asarray(alt) > 180, 95, 170); Image.fromarray(orm).save(f'{out}/banner_orm.jpg', quality=92)
# ---------------------------------------------------------------- movimento: colunas (cima, baixo) da faixa clássica
t, c, F, K = carregar(f'{cage}/banner.txt'); F = np.asarray(F); r = F[0]; branco = c[:, 1] > 20; p = np.unique(t[branco]); p = p[np.argsort(r[p, 0])]
pares = [sorted(p[i:i + 2], key=lambda k: -r[k, 1]) for i in range(0, len(p), 2)]; cima, baixo = np.array(pares).T; assert len(cima) == 25 and np.ptp(r[p, 0].reshape(-1, 2), axis=1).max() < 1.5
def malha(cs, bs):
    """[quadro][t][s][3] a partir das colunas, com a faixa alongada para baixo"""
    A, B = F[:, cs], F[:, bs]; B = A + (B - A) * ALT; q = np.linspace(0, len(cs) - 1, G); i = np.minimum(q.astype(int), len(cs) - 2); w = (q - i)[None, :, None]; A = A[:, i] * (1 - w) + A[:, i + 1] * w; B = B[:, i] * (1 - w) + B[:, i + 1] * w
    v = np.linspace(0, 1, G)[None, :, None, None]; return A[:, None] * (1 - v) + B[:, None] * v
def espelho(ids):
    V = np.unique(t[~branco]); return [V[np.argmin(np.linalg.norm(r[V] - (r[i] * [-1, 1, 1] + [.6, 0, 0]), axis=1))] for i in ids]
dob, pon = ([4, 3, 1], [5, 2, 0]), ([1, 57, 59, 66, 68, 69], [0, 58, 60, 62, 64, 65])
faces = [malha(cima, baixo)] + [malha(q[0][::-1], q[1][::-1]) for q in (dob, pon)] + [malha(espelho(q[0]), espelho(q[1])) for q in (dob, pon)]
V, I, n0 = [], [], 0
def folha(face, st, uv, frente):
    global n0
    A, B = st.shape[:2]; k = np.arange(A * B).reshape(A, B) + n0; v = np.zeros((A * B, 13)); v[:, 0] = face; v[:, 1:3] = st.reshape(-1, 2); v[:, 3] = .15 * frente; v[:, 6] = frente; v[:, 7:9] = uv.reshape(-1, 2); V.append(v)
    q = np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4); I.extend([q[:, [0, 2, 1]], q[:, [0, 3, 2]]]); n0 += A * B
def painel(face, s0, s1, tt, uv, inv=False):
    """tt(s) devolve o começo e o fim em t: permite o corte em V da ponta"""
    s = np.linspace(s0, s1, 49); a, z = tt(s); w = np.linspace(0, 1, 9)[:, None]; st = np.stack([np.broadcast_to(s, (9, 49)), a * (1 - w) + z * w], -1)
    u = uv(st)
    if inv: st = st * [-1, 1] + [1, 0]                                  # lado esquerdo: colunas de fora para dentro
    for fr in (1, -1): folha(face, st, u, fr)
painel(0, 0, 1, lambda s: (s * 0, s * 0 + 1), lambda q: np.stack([q[..., 0], q[..., 1] * .5 * .996 + .001], -1))
for i in (1, 2, 3, 4):
    uv = lambda q, i=i: np.stack([(i - 1) * .24 + .01 + q[..., 0] * (.1 if i % 2 else .2), .5 + .002 + q[..., 1] * .496], -1)
    if i % 2: painel(i, 0, 1, lambda s: (s * 0, s * 0 + 1), uv, i < 3)
    else: painel(i, 0, .6, lambda s: (s * 0, s * 0 + 1), uv, i < 3); painel(i, .6, 1, lambda s: (s * 0, .5 - (s - .6) / .4 * .42), uv, i < 3); painel(i, .6, 1, lambda s: (.5 + (s - .6) / .4 * .42, s * 0 + 1), uv, i < 3)
Q = np.stack(faces, 1); v = np.concatenate(V); i = np.concatenate(I).ravel(); print(len(v), 'vértices', len(i) // 3, 'triângulos', Q.shape, abs(Q).max())
with open(f'{out}/banner.rcs', 'wb') as f:
    f.write(b'RCS1' + b'#banner'.ljust(32, b'\0') + struct.pack('<6I2f', len(v), len(i), Q.shape[1], G, Q.shape[0], 0, .7, 0.))
    a = np.zeros(len(v), [('f', '<u4'), ('p', '<f4', 3), ('n', '<f4', 3), ('uv', '<f4', 2), ('c', 'u1', 4)]); a['f'] = v[:, 0]; a['p'] = v[:, 1:4]; a['n'] = v[:, 4:7]; a['uv'] = v[:, 7:9]; f.write(a.tobytes()); f.write(i.astype('<u4').tobytes()); f.write(np.round(Q * 32).astype('<i2').tobytes())
