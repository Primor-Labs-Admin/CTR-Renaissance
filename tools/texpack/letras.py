#!/usr/bin/env python3
# CTR Renaissance - letras do placar e dos menus redesenhadas com a fonte Bangers (OFL, assets_src/font_bangers)
# e molduras inclinadas dos retratos. Troca só as imagens de assets_hd/icones; o jogo continua pintando a cor.
# Uso: letras.py <pasta REN_ICONDUMP> <assets_hd/retratos> <assets_hd/icones>     (depois de icones.py)
import sys, os, re, glob
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
dump, rend, out = sys.argv[1:4]
root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TTF = os.path.join(root, "assets_src/font_bangers/Bangers-Regular.ttf")
CH = {i: str(i) for i in range(10)}
CH.update({10 + i: chr(65 + i) for i in range(26)})
CH.update({0x24: "'", 0x25: "!", 0x26: ":", 0x27: ",", 0x29: "=", 0x2A: "-", 0x2B: "%", 0x2C: ".", 0x2D: "+", 0x2E: "?", 0x2F: "_", 0x30: "/"})
WHO = {32: "crash", 33: "cortex", 34: "tiny", 35: "coco", 36: "ngin", 37: "dingo", 38: "polar", 39: "pura"}
TINT = {"crash": (40, 110, 200), "cortex": (190, 150, 30), "tiny": (60, 140, 90), "coco": (210, 90, 150), "ngin": (150, 60, 50), "dingo": (90, 130, 40), "polar": (40, 150, 190), "pura": (120, 70, 180)}
ids = {}
for l in open(dump + "/tabela.txt"):
    i, h = l.split()
    ids.setdefault(h, int(i))


def glyph(c, a, K, line, wide=1.75):
    """Bangers glyph in the very box of the original drawing: same ink box, so spacing and alignment stay."""
    H, W = a.shape[0] * K, a.shape[1] * K
    v = a[..., 3] > 0
    ys, xs = np.nonzero(v)
    x0, x1, y0, y1 = xs.min() * K, (xs.max() + 1) * K, ys.min() * K, (ys.max() + 1) * K
    f = ImageFont.truetype(TTF, 600)
    b = f.getbbox(c)
    im = Image.new("L", (b[2] - b[0] + 20, b[3] - b[1] + 20))
    ImageDraw.Draw(im).text((10 - b[0], 10 - b[1]), c, 255, font=f)
    g = np.array(im)[10:-10, 10:-10]
    w, h = max(1, int(x1 - x0 - 2 * line)), max(1, int(y1 - y0 - 2 * line))
    # fills the original box, at most `wide` times wider than the font draws it
    gw = int(np.clip(g.shape[1] * h / g.shape[0] * wide, 1, w)) if c not in "-_=" else w
    g = cv2.resize(g, (gw, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    m = np.zeros((H, W), np.float32)
    ox = int(x0 + line + (w - gw) / 2)
    m[int(y0 + line):int(y0 + line) + h, ox:ox + gw] = g
    d = cv2.distanceTransform((m < 0.5).astype(np.uint8), cv2.DIST_L2, 5)
    al = np.where(d <= line, 255, 0)
    top = a[v][:, :3].max()
    t = np.clip((np.arange(H)[:, None] - y0) / max(y1 - y0, 1), 0, 1)
    fill = top * (1.0 - 0.10 * t)
    # thin light along the upper edge of the letter
    up = np.clip(m - np.roll(m, int(K * 0.45), 0), 0, 1)
    fill = np.clip(fill * (1 + 0.55 * up), 0, 255)
    c3 = np.repeat((8 * (1 - m) + fill * m)[..., None], 3, 2)
    return np.dstack([c3, al]).astype(np.uint8)


def frame(rgb, a, tint):
    """Portrait in a slanted cut frame: light rim, black outline."""
    N = 256
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    q = np.array([[26, 14], [246, 6], [232, 238], [8, 250]], np.float32)
    pol = np.zeros((N * 4, N * 4), np.uint8)
    cv2.fillPoly(pol, [np.round(q * 4).astype(np.int32)], 255)
    e = cv2.resize(cv2.distanceTransform(pol, cv2.DIST_L2, 5), (N, N), interpolation=cv2.INTER_AREA) / 4
    d = np.clip(1.25 - np.hypot(x / N - 0.5, y / N - 0.40) * 1.35, 0.12, 1)[..., None]
    im = np.array(tint, float) * d * 1.1
    sh = np.roll(cv2.GaussianBlur(a.astype(np.float32), (0, 0), 7), (6, 5), (0, 1))[..., None]
    im = im * (1 - 0.55 * sh)
    im = im * (1 - a[..., None]) + rgb * a[..., None]
    st = lambda lo, hi: np.clip((e - lo) / (hi - lo), 0, 1)[..., None]
    rim = np.array([150, 200, 235.0]) * (1.1 - 0.5 * y / N)[..., None]
    im = rim * (1 - st(17, 18.5)) + im * st(17, 18.5)
    im = np.array([12, 12, 18.0]) * (1 - st(9, 10.5)) + im * st(9, 10.5)
    return np.dstack([np.clip(im, 0, 255), np.where(e > 0.8, 255, 0)]).astype(np.uint8)


n = r = 0
heads = {}
for f in sorted(glob.glob(dump + "/*.rgba")):
    h, w, hh = re.match(r"([0-9a-f]+)_(\d+)x(\d+)\.", os.path.basename(f)).groups()
    i = ids.get(h, -1)
    a = np.fromfile(f, np.uint8).reshape(int(hh), int(w), 4)
    im = None
    if i in (25, 26, 27, 28):
        im = glyph(str(i - 24), a, 12, 14)
    elif 5000 <= i < 5049 and i - 5000 in CH:
        im = glyph(CH[i - 5000], a, 12, 11)
    elif 6000 <= i < 6049 and i - 6000 in CH:
        im = glyph(CH[i - 6000], a, 16, 9, 3.0)
    elif i in WHO:
        k = WHO[i]
        if k not in heads:
            p = "%s/%s.png" % (rend, k)
            if not os.path.exists(p):
                continue
            s = cv2.resize(cv2.imread(p, -1), (256, 256), interpolation=cv2.INTER_AREA).astype(float)
            hs = cv2.cvtColor(np.clip(s[..., 2::-1], 0, 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(float)
            hs[..., 1] = np.clip(hs[..., 1] * 1.22, 0, 255)
            heads[k] = frame(cv2.cvtColor(hs.astype(np.uint8), cv2.COLOR_HSV2RGB).astype(float), s[..., 3] / 255, TINT[k])
        im = heads[k]
        r += 1
    if im is not None:
        cv2.imwrite("%s/%s.png" % (out, h), cv2.cvtColor(im, cv2.COLOR_RGBA2BGRA))
        n += 1
print("letras e molduras: %d imagens (%d retratos)" % (n, r))
