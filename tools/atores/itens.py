# CTR Renaissance - itens da corrida (caixas, fruta, míssil, bomba, frasco, orbe) no lugar dos modelos clássicos.
# itens.py <malhas de glb_malha.py> <pasta dos GLB e imagens> <modelos.pkl> <assets_hd/atores>
# Cada item é um corpo rígido: um osso preso aos vértices clássicos que não se deformam. O que o original anima por conta
# própria (chama do míssil, raios do orbe, bolhas do frasco) continua sendo o clássico (RCG2: lista de triângulos trocados).
# Caixas: os GLB trazem só a frente. O relevo dela vira uma grade e a imagem vira a textura, nas seis faces de um cubo.
import os, sys, json, struct, pickle, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
sys.path.insert(0, __file__.rsplit('/', 1)[0]); import gaiola as G
malhas, fontes, pk, out = sys.argv[1:5]; M = pickle.load(open(pk, 'rb'))


def classico(n):
    return M[n][0][2]


def fixos(l):
    A = l['anim'][0][2]; return np.abs(A - A[0]).max((0, 2)) < .5


def grava(n, tex, V, N, UV, T, mat, guarda=False, todos=False):
    L = classico(n); ref = L[0]['anim'][0][2][0]
    f = np.ones(len(ref), bool) if todos else fixos(L[0]); g = [[(int(i), 1.) for i in np.flatnonzero(f)]]
    p = f'{out}/{n}.rcg'; G.gravar(p, tex, V, N, UV, T, np.ones((len(V), 1)), g, ref, mat)
    if guarda:
        h = np.concatenate([fixos(l)[l['tri']].all(1) for l in L[:2]]).astype(np.uint8)
        if n == 'rocket':   # o brilho atrás do foguete nasce do centro dele e fica
            h = np.concatenate([np.ptp(l['anim'][0][2][:, t], axis=0).max() < .5 for l in L[:2] for t in l['tri']] if 0 else [[np.abs(l['anim'][0][2][:, t] - l['anim'][0][2][0][t]).max() < .5] for l in L[:2] for t in l['tri']]).astype(np.uint8)
        b = bytearray(open(p, 'rb').read()); b[:4] = b'RCG2'; b += struct.pack('<2I', 0, len(h)) + h.tobytes(); open(p, 'wb').write(b)
        print('  triângulos trocados', h.sum(), 'de', len(h))
    print(n, len(T), 'triângulos', V.min(0).round(), V.max(0).round())


def objeto(nome):
    d = np.load(f'{malhas}/{nome}.npz'); V, T, UV, _ = G.soldar_uv(d['v'].astype(float), d['t'], d['uv'].astype(float))
    UV = UV.copy(); UV[:, 1] = 1 - UV[:, 1]
    return V, T, UV


def textura(nome, arq, lado=1024, f=None):
    im = np.array(Image.open(f'{malhas}/{nome}.png').convert('RGB').resize((lado, lado), Image.LANCZOS))
    Image.fromarray(f(im) if f else im).save(f'{out}/{arq}', quality=93)


def giro_y(a):
    c, s = np.cos(a), np.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def vermelho(im):                                                       # frasco vermelho: só o líquido e o vidro mudam
    h = cv2.cvtColor(im, cv2.COLOR_RGB2HSV); m = (h[..., 0] > 38) & (h[..., 0] < 95) & (h[..., 1] > 45)
    h[..., 0] = np.where(m, np.clip((h[..., 0].astype(int) - 60) // 6, 0, 4), h[..., 0]).astype(np.uint8)
    return cv2.cvtColor(h, cv2.COLOR_HSV2RGB)


def itens():
    V, T, UV = objeto('Fruta_Wumpa'); V = V * 74; V[:, 1] += 66 - V[:, 1].mean()
    textura('Fruta_Wumpa', 'item_fruta.jpg')
    grava('fruit', 'item_fruta.jpg', V, G.normais(V, T), UV, T, (.34, 0.), todos=True)
    W = V - [0, 66, 0]; grava('fruitdisp', 'item_fruta.jpg', W, G.normais(W, T), UV, T, (.34, 0.), todos=True)
    V, T, UV = objeto('Bomba'); b = V[V[:, 1] < .1]; V = (V - (b.min(0) + b.max(0)) / 2 * [1, 0, 1] - [0, b[:, 1].min() + .33, 0]) * 108
    textura('Bomba', 'item_bomba.jpg'); grava('bomb', 'item_bomba.jpg', V, G.normais(V, T), UV, T, (.32, .15), todos=True)
    V, T, UV = objeto('Missil'); V = V * 122 + [1, 2, 34]
    textura('Missil', 'item_missil.jpg'); grava('rocket', 'item_missil.jpg', V, G.normais(V, T), UV, T, (.34, .45), guarda=True)
    V, T, UV = objeto('Frasco_Pocao'); V = (V - [0, V[:, 1].min(), -.03]) * 84
    textura('Frasco_Pocao', 'item_frasco_verde.jpg'); textura('Frasco_Pocao', 'item_frasco_vermelho.jpg', f=vermelho)
    for n, t in (('beakergreen', 'item_frasco_verde.jpg'), ('beakerred', 'item_frasco_vermelho.jpg')):
        grava(n, t, V, G.normais(V, T), UV, T, (.16, .0), guarda=True)
    l = classico('warpball')[0]; q = l['anim'][0][2][0][fixos(l)]; c = (q.min(0) + q.max(0)) / 2; h = np.ptp(q, axis=0)
    print('disco do orbe', q.min(0), q.max(0))
    V, T, UV = objeto('Orbe_Choque'); V = V * h[1] * 1.12 + c
    textura('Orbe_Choque', 'item_orbe.jpg', f=lambda i: np.clip(i * 1.12, 0, 255).astype(np.uint8)); grava('warpball', 'item_orbe.jpg', V, G.normais(V, T), UV, T, (.3, .2), guarda=True)


def dois_lados(V, T, UV, gira):
    """o verso dos GLB sai liso ou sem cor: usa a frente dos dois lados (gira: meia volta, para o texto continuar legível; senão, espelho)"""
    m = (V[:, 2].min() + V[:, 2].max()) / 2
    if gira:                                                             # ficha: o esmalte é rebaixado, o corte passa logo atrás dele
        q = V[T]; n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); A = np.linalg.norm(n, axis=1) + 1e-12; r = np.hypot(q[:, :, 0].mean(1), q[:, :, 1].mean(1)) < .6 * V[:, 0].max(); f = r & (n[:, 2] / A > .7)
        z = q[f][:, :, 2].mean(1); o = np.argsort(z); c = np.cumsum(A[f][o]); m = z[o][np.searchsorted(c, c[-1] * .04)] - .004 * np.ptp(V[:, 0]); print('corte da ficha', V[:, 2].min(), m, V[:, 2].max()); T = T[n[:, 2] / A > -.3]
    T = T[V[T][:, :, 2].max(1) > m]; u, i = np.unique(T, return_inverse=True); T = i.reshape(-1, 3); V = V[u].copy(); UV = UV[u]
    V[:, 2] = np.maximum(V[:, 2] - m, 0); W = V * ([-1, 1, -1] if gira else [1, 1, -1]); n = len(V)
    return np.concatenate([V, W]), np.concatenate([T, (T if gira else T[:, ::-1]) + n]), np.concatenate([UV, UV])


def premios():
    V, T, UV = objeto('Trofeu'); e = 72.8 / np.ptp(V[:, 1]); a, b = V.min(0), V.max(0); print('troféu proporção', b - a)
    V = (V - (a + b) / 2 * [1, 0, 1] - [0, a[1], 0]) * e + [.1, -31.1, 0]
    textura('Trofeu', 'item_trofeu.jpg', f=lambda i: np.clip(i * [1.42, 1.36, 1.2], 0, 255).astype(np.uint8)); grava('trophylow', 'item_trofeu.jpg', V, G.normais(V, T), UV, T, (.3, .0), todos=True)
    V, T, UV = objeto('Chave_Chefe'); a, b = V.min(0), V.max(0); print('chave', b - a)
    V = (V - (a + b) / 2) * (147.7 / np.ptp(V[:, 1])) + [3.4, -1.4, 0]
    textura('Chave_Chefe', 'item_chave.jpg', f=lambda i: np.clip(i * [1.35, 1.28, 1.15], 0, 255).astype(np.uint8)); grava('key', 'item_chave.jpg', V, G.normais(V, T), UV, T, (.3, .0), todos=True)
    V, T, UV = objeto('Reliquia'); a, b = V.min(0), V.max(0); V = (V - (a + b) / 2) * (127 / np.ptp(V[:, 1])) + [.1, -.2, 0]; Q = classico('relic')[0]['anim'][0][2][0]
    def cor(m):                                                          # só as pedras mudam de cor; o friso continua dourado
        def f(im):
            h = cv2.cvtColor(im, cv2.COLOR_RGB2HSV).astype(int); p = (h[..., 0] > 85) & (h[..., 0] < 135) & (h[..., 1] > 50); v = h[..., 2]
            if m == 1: n = np.stack([np.full_like(v, 23), np.clip(h[..., 1] * 1.02, 0, 235), np.clip(v * 1.25 + 25, 0, 255)], -1)
            elif m == 2: n = np.stack([h[..., 0] * 0 + 105, h[..., 1] // 9, np.clip(v * .95 + 62, 0, 255)], -1)
            else: n = np.stack([h[..., 0], h[..., 1], np.clip(v * 1.2, 0, 255)], -1)
            o = im.copy() if m != 2 else np.clip(im * 1.1, 0, 255).astype(np.uint8); o[p] = cv2.cvtColor(n.astype(np.uint8), cv2.COLOR_HSV2RGB)[p]; return o
        return f
    for m, n in enumerate(('relic', 'relic_ouro', 'relic_platina')):
        t = f'item_{n}.jpg'; textura('Reliquia', t, f=cor(m)); G.gravar(f'{out}/{n}.rcg', t, V, G.normais(V, T), UV, T, np.ones((len(V), 1)), [[(i, 1.) for i in range(len(Q))]], Q, (.22, .0))
    print('relíquia', len(T), V.min(0).round(), V.max(0).round())

    V, T, UV = objeto('Ficha_CTR'); a, b = V.min(0), V.max(0); V, T, UV = dois_lados(V - (a + b) / 2, T, UV, True); V = V * (64 / np.ptp(V[:, 1])) * [1, 1, 1]; V[:, 2] *= 10 / np.ptp(V[:, 2]); Q = classico('token')[0]['anim'][0][2][0]
    def esmalte(h0, s, g):                                               # o vermelho do fundo vira a cor da taça; o ouro fica
        def f(im):
            h = cv2.cvtColor(im, cv2.COLOR_RGB2HSV).astype(int); p = ((h[..., 0] < 8) | (h[..., 0] > 168)) & (h[..., 1] > 130); o = np.clip(im * [1.35, 1.28, 1.15], 0, 255).astype(np.uint8)
            n = np.stack([np.full_like(h[..., 0], h0), np.clip(h[..., 1] * s, 0, 255), np.clip(h[..., 2] * g, 0, 255)], -1).astype(np.uint8); o[p] = cv2.cvtColor(n, cv2.COLOR_HSV2RGB)[p]; return o
        return f
    for n, c in (('token', (0, 1, 1.15)), ('token_verde', (60, .95, .95)), ('token_azul', (112, .95, 1.2)), ('token_amarelo', (28, 1, 1.35)), ('token_roxo', (143, .9, 1.05))):
        t = f'item_{n}.jpg'; textura('Ficha_CTR', t, f=esmalte(*c)); G.gravar(f'{out}/{n}.rcg', t, V, G.normais(V, T), UV, T, np.ones((len(V), 1)), [[(i, 1.) for i in range(len(Q))]], Q, (.3, .0))
    print('ficha', len(T), V.min(0).round(), V.max(0).round())
    L = pickle.load(open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[3])), 'letras.pkl'), 'rb'))
    for n in 'ctr':
        if not os.path.exists(f'{malhas}/Letra_{n.upper()}.npz'): print('falta a letra', n); continue
        V, T, UV = objeto(f'Letra_{n.upper()}'); V, T, UV = dois_lados(V, T, UV, False); a, b = V.min(0), V.max(0); Q = L[n][0]; A, B = Q.min(0), Q.max(0); e = (B - A) / (b - a); e[2] = 46 / (b - a)[2]
        V = (V - (a + b) / 2) * e + (A + B) / 2; t = f'item_letra_{n}.jpg'; textura(f'Letra_{n.upper()}', t, f=lambda i: np.clip(i * 1.2, 0, 255).astype(np.uint8))
        G.gravar(f'{out}/{n}.rcg', t, V, G.normais(V, T), UV, T, np.ones((len(V), 1)), [[(i, 1.) for i in range(len(Q))]], Q, (.35, .0)); print('letra', n, len(T), V.min(0).round(), V.max(0).round())


def acoplados():
    """motor, garrafa e relógio: aparecem no kart (ren_acoplado.c); tamanho 1, base na origem"""
    for nome, n, tex, mat in (('Super_Motor', 'kart_motor', 'item_motor.jpg', (.34, .35)), ('Garrafa_Turbo', 'kart_garrafa', 'item_garrafa.jpg', (.36, .1)), ('Relogio_NTropy', 'kart_relogio', 'item_relogio.jpg', (.4, .1))):
        V, T, UV = objeto(nome); a, b = V.min(0), V.max(0); V = (V - [(a[0] + b[0]) / 2, a[1], (a[2] + b[2]) / 2]) / (b - a).max()
        textura(nome, tex, f=lambda i: np.clip(i * 1.15, 0, 255).astype(np.uint8)); r = np.array([[0., 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]])
        G.gravar(f'{out}/{n}.rcg', tex, V, G.normais(V, T), UV, T, np.ones((len(V), 1)), [[(i, 1.) for i in range(4)]], r, mat); print(n, len(T), V.min(0), V.max(0))


# ------------------------------------------------------------------ caixas
def frente(nome):
    """mapa de alturas da frente do GLB (0 fundo..1 frente), em 512 x 512, no retângulo da peça"""
    d = np.load(f'{malhas}/{nome}.npz'); V = d['v'].astype(float); T = d['t']; a, b = V.min(0), V.max(0); n = 512
    P = (V - a) / (b - a); x, y, z = P[:, 0] * (n - 1), (1 - P[:, 1]) * (n - 1), V[:, 2]; Z = np.full((n, n), a[2])
    for t in T:
        X, Y, D = x[t], y[t], z[t]; x0, x1, y0, y1 = int(X.min()), int(np.ceil(X.max())), int(Y.min()), int(np.ceil(Y.max()))
        e = (X[1] - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (Y[1] - Y[0])
        if abs(e) < 1e-9: continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        u = ((gx - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (gy - Y[0])) / e; v = ((X[1] - X[0]) * (gy - Y[0]) - (gx - X[0]) * (Y[1] - Y[0])) / e
        m = (u >= -.01) & (v >= -.01) & (u + v <= 1.01); D = D[0] + u * (D[1] - D[0]) + v * (D[2] - D[0])
        q = Z[gy[m], gx[m]]; Z[gy[m], gx[m]] = np.maximum(q, D[m])
    return Z, b[1] - a[1]


def recorte(arq, lado=1024):
    """imagem sem o fundo branco, no retângulo da peça"""
    im = np.array(Image.open(f'{fontes}/{arq}').convert('RGB')); m = (im.min(-1) < 215)
    li, co = np.flatnonzero(m.mean(1) > .30), np.flatnonzero(m.mean(0) > .30)
    im = im[li[0]:li[-1] + 1, co[0]:co[-1] + 1]; im = cv2.resize(im, (lado, lado), interpolation=cv2.INTER_AREA)
    claro = im.min(-1) > 225; borda = np.zeros_like(claro); k = lado // 28; borda[:k] = borda[-k:] = borda[:, :k] = borda[:, -k:] = True
    return cv2.inpaint(im, (cv2.dilate((claro & borda).astype(np.uint8), np.ones((5, 5)))), 5, cv2.INPAINT_TELEA)


def cubo(H, n=40, meio=54.5, fundo=11.):
    """H: relevo -1 (fundo) .. 0 (face) .. acima, mapa quadrado; seis faces costuradas nas quinas"""
    u = np.linspace(-1, 1, n + 1); a, b = np.meshgrid(u, u); px = ((a + 1) / 2 * (H.shape[1] - 1)).astype(int); py = ((1 - b) / 2 * (H.shape[0] - 1)).astype(int)
    h = H[py, px] * fundo; r = 2.2; q = np.maximum(np.abs(a), np.abs(b)); h = np.where(q > .999, -r, h)
    z = meio + h; x, y = a * meio, b * meio; k = np.minimum(1, z / np.maximum(np.maximum(np.abs(x), np.abs(y)), 1e-6)); x, y = x * k, y * k
    F = np.stack([x, y, z], -1).reshape(-1, 3); uv = np.stack([(a + 1) / 2, (1 - b) / 2], -1).reshape(-1, 2) * .996 + .002
    i = np.arange(n * (n + 1)).reshape(n, n + 1)[:, :-1].ravel(); t = np.concatenate([np.stack([i, i + 1, i + n + 2], 1), np.stack([i, i + n + 2, i + n + 1], 1)])
    R = [giro_y(k * np.pi / 2) for k in range(4)] + [np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]]), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])]
    V = np.concatenate([F @ r.T for r in R]) + [.5, 54.5, .5]; UV = np.concatenate([uv] * 6); T = np.concatenate([t + j * len(F) for j in range(6)])
    N = np.concatenate([G.normais(F, t) @ r.T for r in R])
    return V, N, UV, T


def relevo_glb(nome):
    Z, alt = frente(nome); topo = np.percentile(Z, 60); return np.clip(gaussian_filter((Z - topo) / alt * 109 / 11., 2.2), -1, .55)


def caixas():
    fr = recorte('Caixa_Fruta_HD_MASTER.jpeg'); te = recorte('Caixa_Tempo_HD_MASTER.jpeg')
    v = cv2.dilate((fr.min(-1) > 200).astype(np.uint8), np.ones((7, 7))) > 0; v[:120] = v[900:] = False; fr[v] = (38, 18, 8)   # o branco entre as ripas é fundo da foto
    def poe(n, arq, im, H, mat=(.62, 0.)):
        Image.fromarray(im).save(f'{out}/{arq}', quality=94); V, N, UV, T = cubo(H); grava(n, arq, V, N, UV, T, mat, todos=True)
    poe('crate_fruit', 'item_caixa_fruta.jpg', fr, relevo_glb('Caixa_Arma'))
    poe('crate_tnt', 'item_caixa_tnt.jpg', recorte('Caixa_TNT_HD_MASTER.jpeg'), relevo_glb('Caixa_TNT'))
    poe('crate_nitro', 'item_caixa_nitro.jpg', recorte('Caixa_Nitro_HD_MASTER.jpeg'), relevo_glb('Caixa_Nitro'))
    # caixa de tempo: moldura e X à frente, tábuas ao fundo, disco com o número
    n = 512; y, x = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1; q = np.maximum(abs(x), abs(y)); r = np.hypot(x, y)
    X = np.minimum(abs(x - y), abs(x + y)) / 2 ** .5 < .15; Ht = np.where(q > .70, 0., np.where(X, -.35, -.85)); Hq = Ht.copy()
    Ht = np.where(r < .47, -.05, Ht); Ht = gaussian_filter(np.where(r < .38, -.2, Ht), 5)
    fonte = '/usr/share/fonts/truetype/noto/NotoSans-Black.ttf'
    import glob
    fonte = (glob.glob('/usr/share/fonts/**/*Bangers*.ttf', recursive=True) + glob.glob('/usr/share/fonts/**/NotoSans-Black.ttf', recursive=True) + glob.glob('/usr/share/fonts/**/*Bold.ttf', recursive=True))[0]; print('fonte', fonte)
    def letra(im, s, tam, cor, contorno, traco):
        I = Image.fromarray(im); D = ImageDraw.Draw(I); f = ImageFont.truetype(fonte, tam); D.text((512, 512), s, font=f, fill=cor, stroke_width=traco, stroke_fill=contorno, anchor='mm')
        m = Image.new('L', (1024, 1024)); ImageDraw.Draw(m).text((512, 512), s, font=f, fill=255, stroke_width=traco // 2, anchor='mm'); return np.array(I), np.array(m)
    for k in (1, 2, 3):
        im, _ = letra(te, str(k), 330, (206, 24, 22), (120, 8, 8), 7); poe(f'crate_0{k}', f'item_caixa_tempo{k}.jpg', im, Ht)
    # caixa de arma: a mesma madeira, com tábuas no meio e um "?" grande em relevo
    w = te.copy(); tab = te[140:884, 160:864]; faixa = te[20:132, 170:854]                       # tábua da moldura, de cima
    for i, y0 in enumerate(range(150, 874, 121)):
        p = cv2.resize(faixa[:, ::-1] if i % 2 else faixa, (724, 119)); p = np.clip(p * np.array([.98, .80, .62]), 0, 255); p[:4] *= .4; p[-5:] *= .35
        a = min(p.shape[0], 874 - y0); w[y0:y0 + a, 150:874] = p[:a]
    s = np.zeros((1024, 1024), np.float32); s[150:874, 150:874] = 1; d = cv2.distanceTransform(s.astype(np.uint8), cv2.DIST_L2, 5); w = np.where(s[..., None] > 0, w * (.62 + .55 * np.clip(d / 34, 0, 1))[..., None], w).clip(0, 255).astype(np.uint8)
    im, m = letra(w, '?', 690, (255, 206, 40), (110, 40, 6), 16)
    g = np.clip(1.12 - np.mgrid[0:1024, 0:1024][0] / 1024 * .38, 0, 1.2); L = m > 200; im = im.astype(float); im[L] = im[L] * g[L][:, None]; im = np.clip(im, 0, 255).astype(np.uint8)
    Hq = np.where(q > .70, 0., -.7); Hq = np.where(cv2.resize(m, (512, 512)) > 90, .12, Hq); poe('crate_question', 'item_caixa_arma.jpg', im, gaussian_filter(Hq, 4))


def mapa():
    """cristal, gemas das taças, portas de madeira do mapa e faixa de largada"""
    claro = lambda k: (lambda i: np.clip(i.astype(float) * k, 0, 255).astype(np.uint8))
    V, T, UV = objeto('Cristal'); a, b = V.min(0), V.max(0); Q = classico('crystal')[0]['anim'][0][2][0]; A, B = Q.min(0), Q.max(0)
    V = (V - (a + b) / 2) * ((B - A)[1] / (b - a)[1]) + (A + B) / 2; textura('Cristal', 'item_cristal.jpg', f=claro(1.25)); grava('crystal', 'item_cristal.jpg', V, G.normais(V, T), UV, T, (.16, .0), todos=True)
    V, T, UV = objeto('Gema'); a, b = V.min(0), V.max(0); Q = classico('gem1')[0]['anim'][0][2][0]; A, B = Q.min(0), Q.max(0)
    V = (V - (a + b) / 2) * ((B - A)[0] / (b - a)[0]) + (A + B) / 2
    def pedra(h0, s, g):                                                 # a gema inteira muda de cor; os brilhos claros ficam claros
        def f(im):
            h = cv2.cvtColor(im, cv2.COLOR_RGB2HSV).astype(float); h[..., 0] = h0; h[..., 1] = np.clip(h[..., 1] * s, 0, 255); h[..., 2] = np.clip(h[..., 2] * g, 0, 255); return cv2.cvtColor(h.astype(np.uint8), cv2.COLOR_HSV2RGB)
        return f
    for n, c in (('gem1', (176, 1, 1.25)), ('gem1_verde', (62, .95, 1.05)), ('gem1_azul', (110, .95, 1.3)), ('gem1_amarelo', (26, 1, 1.4)), ('gem1_roxo', (143, .9, 1.2))):
        t = f'item_{n}.jpg'; textura('Gema', t, f=pedra(*c)); G.gravar(f'{out}/{n}.rcg', t, V, G.normais(V, T), UV, T, np.ones((len(V), 1)), [[(i, 1.) for i in range(len(Q))]], Q, (.16, .0))
    print('gema', len(T), V.min(0).round(), V.max(0).round())


def cenario():
    """cactos do Dingo Canyon: altura e pé do clássico, proporção do GLB"""
    for nome, n, r, k in (('Cacto_Saguaro', 'cactus_saguro', .45, 1.0), ('Cacto_Palma', 'cactus_short', .5, 1.0), ('Cacto_Agave', 'cactus_artichok', .5, 1.12)):
        V, T, UV = objeto(nome); a, b = V.min(0), V.max(0); Q = classico(n)[0]['anim'][0][2][0]; A, B = Q.min(0), Q.max(0)
        pe = Q[Q[:, 1] < A[1] + .12 * (B - A)[1]]; q = V[V[:, 1] < a[1] + .10 * (b - a)[1]]; c = (pe.min(0) + pe.max(0)) / 2; d = (q.min(0) + q.max(0)) / 2; e = k * (B - A)[1] / (b - a)[1]
        V = (V - [d[0], a[1], d[2]]) * e + [c[0], A[1], c[2]]; textura(nome, f'item_{n}.jpg', f=lambda i: np.clip(i * 1.15, 0, 255).astype(np.uint8))
        grava(n, f'item_{n}.jpg', V, G.normais(V, T), UV, T, (r, .0), todos=True)


def deserto():
    """lampião do Dragon Mines (pendurado: o topo fica no lugar do clássico) e caveira de boi do Dingo Canyon"""
    for nome, n, topo, mat in (('Lampiao', 'lantern', True, (.4, .3)), ('Caveira_Boi', 'cowskull', False, (.6, .0))):
        V, T, UV = objeto(nome); c, z = (1, 0) if topo else (np.cos(.95), -np.sin(.95)); V = V @ np.array([[1, 0, 0], [0, c, -z], [0, z, c]]).T   # caveira deitada, focinho para a frente
        a, b = V.min(0), V.max(0); Q = classico(n)[0]['anim'][0][2][0]; A, B = Q.min(0), Q.max(0); d = (b - a); D = B - A
        e = D[1] / d[1] if topo else D[0] / d[0]; print(nome, 'GLB', (d * e).round(), 'clássico', D.round())
        V = (V - (a + b) / 2) * e + (A + B) / 2; V[:, 1] += (B[1] - V[:, 1].max()) if topo else (A[1] - V[:, 1].min())
        textura(nome, f'item_{n}.jpg', f=lambda i: np.clip(i * 1.2, 0, 255).astype(np.uint8)); grava(n, f'item_{n}.jpg', V, G.normais(V, T), UV, T, mat, todos=True)
    V, T, UV = objeto('Barril'); c = (V.min(0) + V.max(0)) / 2; e = V[abs(V[:, 0] - c[0]) > .4]; a, b = V.min(0), V.max(0); a[1:], b[1:] = e.min(0)[1:], e.max(0)[1:]; V = (V - (a + b) / 2) / (b - a) * [426, 386, 386]     # as bordas dão o centro e o raio
    r = np.hypot(V[:, 1], V[:, 2]); V[:, 1:] *= np.minimum(1, 196 / np.maximum(r, 1))[:, None]; V += [0, 1, 1]; textura('Barril', 'item_barrel.jpg', f=claro(1.15)); grava('barrel', 'item_barrel.jpg', V, G.normais(V, T), UV, T, (.5, .3), todos=True)


def com_luz(n, tex, V, UV, T, mat, luz):
    """troca o corpo e deixa o facho de luz clássico (RCG2); luz: teste do triângulo que fica"""
    Q = classico(n)[0]['anim'][0][2][0]; p = f'{out}/{n}.rcg'; G.gravar(p, tex, V, G.normais(V, T), UV, T, np.ones((len(V), 1)), [[(i, 1.) for i in range(len(Q))]], Q, mat)
    h = np.concatenate([[not luz(l['anim'][0][2][0][t]) for t in l['tri']] for l in classico(n)[:2]]).astype(np.uint8)
    b = bytearray(open(p, 'rb').read()); b[:4] = b'RCG2'; b += struct.pack('<2I', 0, len(h)) + h.tobytes(); open(p, 'wb').write(b); print(n, len(T), V.min(0).round(), V.max(0).round(), 'trocados', h.sum(), 'de', len(h))


def minas():
    """lâmpada suspensa e vagonete (com os fachos de luz do jogo) e bola de neve do Blizzard Bluff"""
    claro = lambda k: (lambda i: np.clip(i.astype(float) * k, 0, 255).astype(np.uint8))
    V, T, UV = objeto('Bola_de_Neve'); a, b = V.min(0), V.max(0); V = (V - (a + b) / 2) * (480 / (b - a)) + [1, 1, 1]
    textura('Bola_de_Neve', 'item_snowball.jpg', f=claro(1.1)); grava('snowball', 'item_snowball.jpg', V, G.normais(V, T), UV, T, (.7, .0), todos=True)
    V, T, UV = objeto('Lampada_Suspensa'); a, b = V.min(0), V.max(0); V = (V - [(a[0] + b[0]) / 2, 0, (a[2] + b[2]) / 2]) * 150; y = V[:, 1].copy(); aba = y[np.hypot(V[:, 0], V[:, 2]) > .46 * 150 * .97].mean()
    V[:, 1] = y - aba - 128; V[:, 1] += np.clip((y - .19 * 150) / (.05 * 150), 0, 1) * -V[:, 1].max()        # o cano estica até o ponto em que o clássico pendura
    textura('Lampada_Suspensa', 'item_hanginglamp.jpg', f=claro(1.15))
    for n in ('hanginglamp', 'introlamp'): com_luz(n, 'item_hanginglamp.jpg', V, UV, T, (.4, .2), lambda q: q[:, 1].min() < -180)
    V, T, UV = objeto('Vagonete'); a, b = V.min(0), V.max(0); V = (V - [(a[0] + b[0]) / 2, a[1], (a[2] + b[2]) / 2]) * [325, 334, 440]
    # a lanterna sobe inteira até onde nasce o facho; as tábuas vizinhas tapam o lugar dela
    q = V[T]; c = q.mean(1); d = lambda k: (abs(q[:, :, 0]) < 30).all(1) & (q[:, :, 1] > 118).all(1) & (q[:, :, 1] < 240).all(1) & (q[:, :, 2] > k).all(1); L = d(76); ruim = d(58) & ~L
    f = (c[:, 0] > -66) & (c[:, 0] < -26) & (c[:, 1] > 105) & (c[:, 1] < 238) & (c[:, 2] > 50) & ~ruim & ~L; pv, pt, pu = [V], [T[~L & ~ruim]], [UV]; print('lanterna', L.sum(), 'junção', ruim.sum(), 'tábuas', f.sum())
    zf = np.percentile(V[np.unique(T[(c[:, 1] > 236) & (c[:, 1] < 262)]), 2], 99); C = V.copy(); C[:, 2] = (V[:, 2] - V[:, 2].min()) * (277 / (zf - V[:, 2].min())) - 141; lamp = V * [1, 1, .75] + [0, 84, 132 - 76 * .75]; pv = [C]   # o corpo ocupa o fundo do clássico
    for W, sel in ((lamp, L), (C + [38, 0, -1], f), (C + [62, 0, -2], f)): pt.append(T[sel] + sum(map(len, pv))); pv.append(W); pu.append(UV)
    V, T, UV = np.concatenate(pv), np.concatenate(pt), np.concatenate(pu); u, i = np.unique(T, return_inverse=True); V, UV, T = V[u], UV[u], i.reshape(-1, 3)
    textura('Vagonete', 'item_minecart.jpg', f=claro(1.25))
    for n in ('minecart', 'introminecart'): com_luz(n, 'item_minecart.jpg', V, UV, T, (.55, .25), lambda q: q[:, 2].max() > 300)


def dentes():
    """porta de dentes do Tiger Temple: duas metades cortadas no zigue-zague dos dentes, cada uma desliza inteira para dentro da pedra"""
    from PIL import Image; import heapq
    V, T, UV = objeto('Porta_Dentes'); a, b = V.min(0), V.max(0); V = (V - (a + b) / 2) / (b - a); im = np.asarray(Image.open(f'{fontes}/Porta_Dentes_HD_MASTER.jpeg').convert('L')).astype(float)
    m = im < 235; X = np.flatnonzero(m.mean(0) > .3); Y = np.flatnonzero(m.mean(1) > .3); im = np.asarray(Image.fromarray(im[Y[0]:Y[-1], X[0]:X[-1]].astype(np.uint8)).resize((300, 300), 3)).astype(float)
    c = (im / 255) ** 2 + .02; D = np.full(c.shape, np.inf); D[150, 0] = 0; h = [(0., 150, 0)]; ant = {}          # caminho mais escuro da esquerda à direita: o vão entre os dentes
    while h:
        d, y, x = heapq.heappop(h)
        if d > D[y, x]: continue
        for i, j in ((0, 1), (1, 0), (-1, 0), (1, 1), (-1, 1), (0, -1)):
            if 110 < y + i < 200 and 0 <= x + j < 300 and d + c[y + i, x + j] < D[y + i, x + j]: D[y + i, x + j] = d + c[y + i, x + j]; ant[y + i, x + j] = (y, x); heapq.heappush(h, (D[y + i, x + j], y + i, x + j))
    y, x = 150, 299; via = [(y, x)]
    while (y, x) in ant and (y, x) != (150, 0): y, x = ant[y, x]; via.append((y, x))
    from scipy.ndimage import label
    livre = np.ones((300, 300), bool); via = np.array(via); livre[via[:, 0], via[:, 1]] = 0; r = label(livre)[0]; cima = r == r[0, 150]; Image.fromarray((im * .6 + 100 * cima).clip(0, 255).astype(np.uint8)).save('itens/dentes_corte.png')
    lado = lambda P: cima[((.5 - P[:, 1]) * 299).round().astype(int).clip(0, 299), ((P[:, 0] + .5) * 299).round().astype(int).clip(0, 299)]
    for k in range(3):          # triângulos em cima do corte se dividem em quatro
        q = lado(V[T].reshape(-1, 3)).reshape(-1, 3); w = V[T].mean(1); s = q.any(1) & ~q.all(1); M = T[s]; n = len(V); z = len(M)
        for i, j in ((0, 1), (1, 2), (2, 0)): V = np.concatenate([V, (V[M[:, i]] + V[M[:, j]]) / 2]); UV = np.concatenate([UV, (UV[M[:, i]] + UV[M[:, j]]) / 2])
        A, B, C = (np.arange(z) + n + z * i for i in range(3)); T = np.concatenate([T[~s], np.c_[M[:, 0], A, C], np.c_[A, M[:, 1], B], np.c_[C, B, M[:, 2]], np.c_[A, B, C]])
    N = G.normais(V, T); up = lado(V[T].mean(1)); pv = []; pt = []; pu = []; pw = []; Q = classico('teeth')[0]['anim'][0][2][0]
    for k, f in enumerate((up, ~up)):
        v, t, u = frente_verso(V, T[f], UV, -.35); pt.append(t + sum(map(len, pv))); pv.append(v); pu.append(u); pw.append(np.eye(2)[np.full(len(v), k)])
    V, T, UV, W = map(np.concatenate, (pv, pt, pu, pw)); V = V * [768, 768, 124] + [384, 384, -64]
    g = [[(int(i), 1.) for i in np.flatnonzero((abs(Q[:, 1] - y) < 2) & (abs(Q[:, 2] + 96) < 2))] for y in (413, 352)]
    textura('Porta_Dentes', 'item_teeth.jpg', f=lambda i: np.clip(i.astype(float) * 1.15, 0, 255).astype(np.uint8)); G.gravar(f'{out}/teeth.rcg', 'item_teeth.jpg', V, G.normais(V, T), UV, T, W, g, Q, (.75, .0)); print('dentes', len(T), [len(x) for x in g], V.min(0).round(), V.max(0).round())


def templo():
    """cano de fogo do Tiger Temple, cogumelo da Roo's Tubes e barris do Sewer Speedway e do N. Gin Labs"""
    claro = lambda k: (lambda i: np.clip(i.astype(float) * k, 0, 255).astype(np.uint8))
    for nome, n, mat, luz in (('Cano_de_Fogo', 'flamejet', (.8, .0), 1.15), ('Cogumelo', 'mushroom', (.7, .0), .8)):
        V, T, UV = objeto(nome); a, b = V.min(0), V.max(0); Q = classico(n)[0]['anim'][0][2][0]; A, B = Q.min(0), Q.max(0)
        V = (V - (a + b) / 2) / (b - a) * (B - A) + (A + B) / 2; textura(nome, f'item_{n}.jpg', f=claro(luz)); grava(n, f'item_{n}.jpg', V, G.normais(V, T), UV, T, mat, todos=True)
    V, T, UV = objeto('Barril'); a, b = V.min(0), V.max(0); e = V[abs(V[:, 0] - (a[0] + b[0]) / 2) > .4]; a[1:], b[1:] = e.min(0)[1:], e.max(0)[1:]; V = (V - (a + b) / 2) / (b - a) * [426, 386, 386]     # as bordas dão o centro e o raio
    r = np.hypot(V[:, 1], V[:, 2]); V[:, 1:] *= np.minimum(1, 196 / np.maximum(r, 1))[:, None]; textura('Barril', 'item_barrel.jpg', f=claro(1.15))
    for n, k in (('barrel', 1), ('drum', 641 / 426)): W = V * [k, 1, 1] + [0, 1, 1]; grava(n, 'item_barrel.jpg', W, G.normais(W, T), UV, T, (.5, .3), todos=True)
    # hélice da Hot Air Skyway: só as pás, o miolo é o motor desenhado na própria pista
    V, T, UV = objeto('Helice'); a, b = V.min(0), V.max(0); V = V - (a + b) / 2; V *= 1040 / np.hypot(V[:, 0], V[:, 1]).max(); T = T[np.hypot(V[T][:, :, 0], V[T][:, :, 1]).max(1) > 352]
    u, i = np.unique(T, return_inverse=True); T = i.reshape(-1, 3); V = V[u]; UV = UV[u]; V[:, 2] -= np.median(V[np.hypot(V[:, 0], V[:, 1]) > 600][:, 2]); textura('Helice', 'item_blades.jpg', f=claro(1.2)); grava('blades', 'item_blades.jpg', V, G.normais(V, T), UV, T, (.55, .2), todos=True)


def placa():
    """placa do Cortex Castle: a madeira do GLB com a seta vermelha do jogo, apontando para o mesmo lado na frente e no verso"""
    im = cv2.imread(f'{fontes}/Placa_Castelo_HD_MASTER.jpeg'); m = cv2.medianBlur(((im.min(2) < 225) * 255).astype(np.uint8), 9); y, x = np.nonzero(m); im = im[y.min():y.max() + 1, x.min():x.max() + 1]; im = cv2.resize(im, (1536, 1536), interpolation=cv2.INTER_AREA).astype(np.float32) * 1.25
    seta = np.array([(.13, .245), (.53, .245), (.53, .09), (.88, .345), (.53, .60), (.53, .445), (.13, .445)]) * 1536; k = np.zeros((1536, 1536), np.float32); cv2.fillPoly(k, [seta.astype(np.int32)], 1.); g = cv2.dilate(k, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (57, 57)))
    veio = (im.mean(2) / 95).clip(.45, 1.3)[..., None]
    for a, c in ((g, (20, 190, 245)), (k, (25, 22, 215))): a = cv2.GaussianBlur(a, (0, 0), 1.6)[..., None] * .96; im = im * (1 - a) + np.array(c, np.float32) * (.45 + .55 * veio) * a
    cv2.imwrite(f'{out}/item_castlesign.jpg', im.clip(0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 93])
    V, T, UV = objeto('Placa_Castelo'); Q = classico('castlesign')[0]['anim'][0][2][0]; A, B = Q.min(0), Q.max(0); a, b = V.min(0), V.max(0); V = (V - (a + b) / 2) / (b - a); q = V[T]; n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); T = T[(n[:, 2] > -.3 * np.linalg.norm(n, axis=1)) & (q[:, :, 2].max(1) > -.05)]
    u, i = np.unique(T, return_inverse=True); T = i.reshape(-1, 3); V = V[u]; V[:, 2] = np.maximum(V[:, 2], 0); UV = np.c_[V[:, 0] + .5, .5 - V[:, 1]]; V = V * (B - A) + (A + B) / 2 * [1, 1, 0]; k = len(V)
    V = np.concatenate([V, V * [1, 1, -1]]); T = np.concatenate([T, T[:, ::-1] + k]); UV = np.concatenate([UV, UV]); grava('castlesign', 'item_castlesign.jpg', V, G.normais(V, T), UV, T, (.8, .0), todos=True)


def frente_verso(V, T, UV, corte=.0):
    """só as faces viradas para a frente, repetidas no verso com meia volta (o desenho continua legível dos dois lados)"""
    q = V[T]; n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); T = T[n[:, 2] > corte * np.linalg.norm(n, axis=1)]
    u, i = np.unique(T, return_inverse=True); T = i.reshape(-1, 3); V = V[u]; UV = UV[u]; k = len(V)
    return np.concatenate([V, V * [-1, 1, -1]]), np.concatenate([T, T + k]), np.concatenate([UV, UV])


def mundo():
    """portas de madeira, rolo do portão dos chefes e faixa de largada"""
    claro = lambda k: (lambda i: np.clip(i.astype(float) * k, 0, 255).astype(np.uint8))
    V, T, UV = objeto('Porta_Aventura'); a, b = V.min(0), V.max(0); m = (a[0] + b[0]) / 2; T = T[V[T][:, :, 0].mean(1) < m]     # meia porta: dobradiça em x = 0, fechadura na ponta livre
    u, i = np.unique(T, return_inverse=True); T = i.reshape(-1, 3); V = V[u].copy(); UV = UV[u]; V[:, 0] = np.minimum(V[:, 0], m)
    q = V[T]; n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); zc = (np.percentile(V[:, 2], 5) + np.percentile(V[:, 2], 95)) / 2
    F = T[(n[:, 2] > -.2 * np.linalg.norm(n, axis=1)) & (V[T][:, :, 2].max(1) > zc)]; u, i = np.unique(F, return_inverse=True); F = i.reshape(-1, 3); f = V[u]; uf = UV[u]
    f = (f - [a[0], a[1], zc]) * [768 / (m - a[0]), 768 / (b[1] - a[1]), 1]; f[:, 2] = np.maximum(f[:, 2], 0) * 64 / f[:, 2].max(); w = f * [1, 1, -1]; k = len(f)
    V = np.concatenate([f, w]) + [0, 0, 64]; T = np.concatenate([F, F[:, ::-1] + k]); UV = np.concatenate([uf, uf])
    textura('Porta_Aventura', 'item_porta.jpg', f=claro(1.15))
    for n in ('door', 'door2', 'door3'): grava(n, 'item_porta.jpg', V, G.normais(V, T), UV, T, (.7, .0), todos=True)
    V, T, UV = objeto('Portao_Chefe'); T = T[V[T][:, :, 1].min(1) > .275]; u, i = np.unique(T, return_inverse=True); T = i.reshape(-1, 3); V = V[u]; UV = UV[u]
    a, b = V.min(0), V.max(0); V = (V - (a + b) / 2) / (b - a) * [768, 157, 157] + [2, .5, .5]; textura('Portao_Chefe', 'item_portao.jpg', f=claro(1.2)); grava('garagetop', 'item_portao.jpg', V, G.normais(V, T), UV, T, (.45, .5), todos=True)
    V, T, UV = objeto('Faixa_Largada'); a, b = V.min(0), V.max(0); V = (V - (a + b) / 2) / (b - a); V, T, UV = frente_verso(V, T, UV); Q = classico('startbanner')[0]['anim'][0][2][0]
    V = V * [1792, 363, 16] + [4, .5, 0]; x = np.linspace(-880, 890, 25); W = np.maximum(1 - abs(V[:, :1] - x) / (x[1] - x[0]), 0) + 1e-6
    g = [[(int(i), float(np.exp(-((Q[i, 0] - c) / 95) ** 2))) for i in np.flatnonzero(abs(Q[:, 0] - c) < 190)] for c in x]; print('ossos da faixa', [len(z) for z in g])
    textura('Faixa_Largada', 'item_faixa.jpg', f=claro(1.1)); G.gravar(f'{out}/startbanner.rcg', 'item_faixa.jpg', V, G.normais(V, T), UV, T, W, g, Q, (.75, .0)); print('faixa', len(T), V.min(0).round(), V.max(0).round())


for f in sys.argv[5:] or ['itens', 'premios', 'acoplados', 'caixas', 'mapa', 'cenario', 'deserto', 'minas', 'dentes', 'templo', 'placa', 'mundo']: globals()[f]()          # quinto argumento em diante: só essas partes
