#!/usr/bin/env python3
# Abertura: arte da caixa (cor, relevo, oclusão/rugosidade), desenhada por programa no desenho da caixa original:
# tábuas, X de ripas, placa NAUGHTY DOG com a pata, plaquinha do endereço, seta e pregos.
# Uso: caixa_arte.py <pasta de saída> <pasta de fontes>.  Atlas 4096x3072: (0,0) lateral, (2048,0) topo/fundo, (0,2048) tampa 2048x896.
import sys, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
out = sys.argv[1]; N = 2048
FN = '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'
FM = '/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf'
rng = np.random.default_rng(7)
def ruido(h, w, a, b):
    """ruído suave com 'a' células na vertical e 'b' na horizontal"""
    return cv2.resize(rng.random((max(a, 2), max(b, 2))).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
def madeira(w=2600, h=520):
    """tábua ao longo de x: tom 0..1 e relevo dos veios"""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    torto = ruido(h, w, 4, 7) * 90 + ruido(h, w, 9, 16) * 26
    for _ in range(3):                                                  # nós
        cx, cy, r = rng.uniform(0, w), rng.uniform(.15, .85) * h, rng.uniform(14, 34); d = np.hypot((x - cx) / 3.2, y - cy)
        torto += 70 * np.exp(-(d / (r * 1.8)) ** 2) * np.sign(y - cy + 1e-3)
    fase = (y + torto) / rng.uniform(17, 24)
    anel = np.abs((fase % 1) * 2 - 1) ** 2.2
    fibra = ruido(h, w, h // 2, 34) * .55 + ruido(h, w, h, 90) * .45
    mancha = ruido(h, w, 3, 6)
    risco = np.clip((ruido(h, w, h // 3, 14) - .80) * 6, 0, 1)            # fendas finas e compridas
    return np.clip(.62 - .34 * anel * (.5 + fibra) + .30 * (fibra - .5) + .22 * (mancha - .5) - .45 * risco, 0, 1), -anel * .5 - risco * 1.6 + (fibra - .5) * .5
MAD = [madeira() for _ in range(7)]
CLARA = np.array([[92, 34, 8], [196, 92, 24], [238, 146, 56]], np.float32); ESCURA = np.array([[44, 10, 4], [122, 38, 14], [164, 62, 26]], np.float32)
def rampa(t, C):
    t = t[..., None] * 2; return np.where(t < 1, C[0] + (C[1] - C[0]) * t, C[1] + (C[2] - C[1]) * (t - 1))
class Tela:
    def __init__(s, w, h, fundo=-5.):
        s.w, s.h = w, h; s.cor = np.zeros((h, w, 3), np.float32); s.alt = np.full((h, w), fundo, np.float32); s.det = np.zeros((h, w), np.float32); s.rug = np.full((h, w), .72, np.float32)
        s.y, s.x = np.mgrid[0:h, 0:w].astype(np.float32)
    def tabua(s, cx, cy, comp, larg, ang, altura, cores, tom=1., m=None, chanfro=9, irregular=5):
        """ripa centrada em (cx,cy) px, comprimento/largura px, ângulo em graus (horário na tela)"""
        c, n = np.cos(np.radians(ang)), np.sin(np.radians(ang)); a = (s.x - cx) * c + (s.y - cy) * n; b = -(s.x - cx) * n + (s.y - cy) * c
        M = MAD[rng.integers(len(MAD))] if m is None else MAD[m]; H, W = M[0].shape; ox, oy = rng.uniform(min(comp, W - 2) / 2, W - 1 - min(comp, W - 2) / 2), rng.uniform(min(larg, H - 2) / 2 + 3, H - 4 - min(larg, H - 2) / 2)   # sem emenda
        t = cv2.remap(M[0], np.clip(a + ox, 0, W - 1).astype(np.float32), np.clip(b + oy, 0, H - 1).astype(np.float32), cv2.INTER_LINEAR); r = cv2.remap(M[1], np.clip(a + ox, 0, W - 1).astype(np.float32), np.clip(b + oy, 0, H - 1).astype(np.float32), cv2.INTER_LINEAR)
        borda = np.minimum(comp / 2 - np.abs(a), larg / 2 - np.abs(b) + irregular * (np.sin(a / 61 + ox) + np.sin(a / 23 + oy)) * .3)
        k = borda > 0; q = np.clip(borda / chanfro, 0, 1)
        cor = rampa(np.clip(t + .10 * (1 - q), 0, 1), cores) * tom * (.55 + .45 * q)[..., None]
        s.cor[k] = cor[k]; s.alt[k] = (altura - .9 * (1 - q) ** 2)[k]; s.det[k] = (r * .30)[k]; s.rug[k] = (.62 + .25 * (1 - t))[k]
        return a, b, k
    def prego(s, cx, cy, r=30):
        d = np.hypot(s.x - cx, s.y - cy); k = d < r; q = np.sqrt(np.clip(1 - (d / r) ** 2, 0, 1)); base = np.array([206, 104, 34], np.float32)
        som = (d >= r) & (d < r * 1.35); s.cor[som] *= .45
        s.cor[k] = (base * (.50 + .55 * q[..., None]))[k]; s.alt[k] += (q * 1.6)[k]; s.det[k] = 0; s.rug[k] = .40
    def colar(s, img, cx, cy, ang, altura, rug):
        """cola uma figura RGBA (PIL) girada"""
        im = img.rotate(-ang, expand=True, resample=Image.BICUBIC); p = np.zeros((s.h, s.w, 4), np.float32); x0, y0 = int(cx - im.width / 2), int(cy - im.height / 2)
        A = np.asarray(im, np.float32); xa, ya = max(x0, 0), max(y0, 0); xb, yb = min(x0 + im.width, s.w), min(y0 + im.height, s.h)
        p[ya:yb, xa:xb] = A[ya - y0:yb - y0, xa - x0:xb - x0]; al = p[..., 3:] / 255
        s.cor = s.cor * (1 - al) + p[..., :3] * al; k = al[..., 0] > .5
        if altura is not None: s.alt[k] = altura; s.det[k] = 0
        s.rug[k] = rug
    def fechar(s, esc):
        """sombra de contato pelo relevo; devolve cor, normal, orm. esc = px por unidade do jogo"""
        ao = np.ones((s.h, s.w), np.float32)
        for r in (10, 28, 70):
            ao *= 1 - np.clip((cv2.GaussianBlur(s.alt, (0, 0), r) - s.alt) * .17, 0, .55)
        z = (cv2.GaussianBlur(s.alt, (0, 0), 1.6) + s.det) * esc * .55
        gx = cv2.Sobel(z, cv2.CV_32F, 1, 0, ksize=3) / 8; gy = cv2.Sobel(z, cv2.CV_32F, 0, 1, ksize=3) / 8
        n = np.stack([-gx, -gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=2, keepdims=True)      # x direita, y baixo
        return np.clip(s.cor * (.55 + .45 * ao[..., None]), 0, 255), n * .5 + .5, np.stack([ao, s.rug, np.zeros_like(ao)], -1)
def letras(txt, alt, cor, fonte=FN, aperto=.80, salto=.07):
    f = ImageFont.truetype(fonte, alt); L = []
    for i, ch in enumerate(txt):
        b = f.getbbox(ch); im = Image.new('RGBA', (b[2] - b[0] + 8, b[3] - b[1] + 8)); ImageDraw.Draw(im).text((4 - b[0], 4 - b[1]), ch, fill=cor, font=f, stroke_width=2, stroke_fill=cor)
        im = im.resize((int(im.width * aperto), int(im.height * (1 + salto * (-1) ** i)))); L.append(im.rotate([-3, 2, 3, -2][i % 4], expand=True, resample=Image.BICUBIC))
    return L
def placa():
    """NAUGHTY (preto no branco) + pata + DOG (branco no preto)"""
    w, h = 1700, 250; S = Image.new('RGBA', (w, h)); d = ImageDraw.Draw(S)
    d.polygon([(0, 14), (w - 2, 2), (w - 12, h - 8), (8, h - 1)], fill=(12, 10, 12, 255))
    d.polygon([(12, 26), (1078, 15), (1074, h - 21), (20, h - 14)], fill=(246, 244, 238, 255))
    x = 26
    for im in letras('NAUGHTY', 226, (14, 12, 14, 255), aperto=.94): S.alpha_composite(im, (int(x), int(h / 2 - im.height / 2))); x += im.width * .92
    x = 1304
    for im in letras('DOG', 226, (246, 244, 238, 255), aperto=.74): S.alpha_composite(im, (int(x), int(h / 2 - im.height / 2))); x += im.width * .92
    return S, x
def pata(t=312):
    e = 4; im = Image.new('RGBA', (t * e, t * e)); d = ImageDraw.Draw(im); T = t * e
    P = [(.50, .68, .25, .21, 0), (.20, .42, .105, .145, -24), (.40, .22, .105, .155, -8), (.63, .22, .105, .155, 10), (.83, .43, .105, .145, 26)]
    for passe, folga, cor in ((0, .045, (12, 8, 10, 255)), (1, 0, (214, 20, 28, 255)), (2, -.035, (244, 52, 48, 255))):
        for cx, cy, rx, ry, a in P:
            q = Image.new('RGBA', (T, T)); ImageDraw.Draw(q).ellipse([T * (cx - rx - folga), T * (cy - ry - folga), T * (cx + rx + folga), T * (cy + ry + folga)], fill=cor)
            im.alpha_composite(q.rotate(-a, center=(T * cx, T * cy), resample=Image.BICUBIC))
    return im.resize((t, t), Image.LANCZOS)
def lateral():
    s = Tela(N, N); F = 256; ph = (N - 2 * F + 40) / 6
    for i in range(6): s.tabua(N / 2, F - 20 + ph * (i + .5), N, ph - 8, 0, -5, ESCURA, rng.uniform(.82, 1.08), irregular=0, chanfro=12)
    L = 2 * 1.2 * N / 2
    s.tabua(N / 2, N / 2, L, 250, 45, -2.4, CLARA, .94); s.tabua(N / 2, N / 2, L, 250, -45, -1.6, CLARA, 1.0)
    s.tabua(F / 2, N / 2, N - 2 * F + 6, F, 90, 0, CLARA, 1.0); s.tabua(N - F / 2, N / 2, N - 2 * F + 6, F, 90, 0, CLARA, .97)
    s.tabua(N / 2, F / 2, N, F, 0, 0, CLARA, 1.02); s.tabua(N / 2, N - F / 2, N, F, 0, 0, CLARA, 1.02)
    for x in (F / 2, N - F / 2):
        for y in (F / 2, N - F / 2): s.prego(x, y, 34)
    # seta "este lado para cima"
    im = Image.new('RGBA', (190, 210), (16, 12, 12, 255)); d = ImageDraw.Draw(im); o = (226, 122, 40, 255)
    d.polygon([(95, 18), (166, 96), (122, 96), (122, 150), (68, 150), (68, 96), (24, 96)], fill=o); d.rectangle([40, 168, 150, 188], fill=o); s.colar(im, F / 2, F + 135, 0, None, .7)
    # plaquinha do endereço
    s.tabua(1060, 1440, 1010, 128, 8, .1, CLARA, 1.08)
    f = ImageFont.truetype(FM, 86); im = Image.new('RGBA', (1000, 130)); ImageDraw.Draw(im).text((500, 60), 'www.naughtydog.com', fill=(26, 12, 8, 245), font=f, anchor='mm'); s.colar(im, 1060, 1440, 8, None, .7)
    S, fim = placa(); a = -9.; c, n = np.cos(np.radians(a)), np.sin(np.radians(a)); s.colar(S, 1040, 985, a, 1.0, .42); print('DOG termina em', fim, 'de', S.width)
    k = 1168 - S.width / 2; s.colar(pata(), 1040 + k * c, 985 + k * n - 6, a, 1.3, .35)
    im = Image.new('RGBA', (70, 70)); d = ImageDraw.Draw(im); d.ellipse([4, 4, 65, 65], outline=(20, 10, 8, 255), width=5); d.text((35, 34), 'R', fill=(20, 10, 8, 255), font=ImageFont.truetype(FN, 40), anchor='mm'); s.colar(im, 1925, 930, 0, None, .7)
    return s.fechar(N / 128)
def quadrado():
    s = Tela(N, N, -2.4); F = 236; ph = (N - 2 * F + 40) / 6
    for i in range(6): s.tabua(N / 2, F - 20 + ph * (i + .5), N, ph - 8, 0, -2.4, ESCURA, rng.uniform(.9, 1.15), irregular=0, chanfro=12)
    s.tabua(F / 2, N / 2, N - 2 * F + 6, F, 90, 0, CLARA, 1.0); s.tabua(N - F / 2, N / 2, N - 2 * F + 6, F, 90, 0, CLARA, .97)
    s.tabua(N / 2, F / 2, N, F, 0, 0, CLARA, 1.02); s.tabua(N / 2, N - F / 2, N, F, 0, 0, CLARA, 1.02); s.tabua(N / 2, N / 2, N - 2 * F + 30, 220, 90, -1, CLARA, .95)
    for x in (F / 2, N - F / 2):
        for y in (F / 2, N - F / 2): s.prego(x, y, 34)
    return s.fechar(N / 128)
def tampa():
    h = 896; s = Tela(N, h, -1.2); F = 200; pw = (N - 2 * F + 40) / 7
    for i in range(7): s.tabua(F - 20 + pw * (i + .5), h / 2, h, pw - 8, 90, -1.2, ESCURA, rng.uniform(1.0, 1.35), irregular=0, chanfro=12)
    s.tabua(N / 2, F / 2, N, F, 0, 0, CLARA, 1.05); s.tabua(N / 2, h - F / 2, N, F, 0, 0, CLARA, 1.05); s.tabua(F / 2, h / 2, h, F, 90, .1, CLARA, 1.12); s.tabua(N - F / 2, h / 2, h, F, 90, .1, CLARA, 1.12)
    for x in (F / 2, N - F / 2):
        for y in (F / 2, h - F / 2): s.prego(x, y, 28)
    return s.fechar(N / 128)
T = [np.zeros((3072, 4096, 3), np.float32) for _ in range(3)]; T[1][:] = (.5, .5, 1); T[2][:] = (1, .8, 0)
for (x, y), a in (((0, 0), lateral()), ((N, 0), quadrado()), ((0, N), tampa())):
    for t, i in zip(T, a): t[y:y + i.shape[0], x:x + i.shape[1]] = i
Image.fromarray(np.uint8(np.clip(T[0], 0, 255))).save(f'{out}/caixa_basecolor.jpg', quality=92)
Image.fromarray(np.uint8(T[1] * 255 + .5)).save(f'{out}/caixa_normal.png')
Image.fromarray(np.uint8(np.clip(T[2], 0, 1) * 255 + .5)).save(f'{out}/caixa_orm.jpg', quality=90)
