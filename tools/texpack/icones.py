#!/usr/bin/env python3
# CTR Renaissance - pacote de ícones HD (HUD, letras, armas, menus) e retratos dos pilotos.
# Uso: icones.py <pasta REN_ICONDUMP> <pasta com retratos renderizados> <assets_hd/icones>
# Ícones: os desenhos da cópia do jogador, ampliados 4x com contorno refeito (alfa 0 / 128 semitransparente / 255).
# Retratos: modelos HD do projeto (tools/retratos.py) numa moldura; pilotos sem modelo HD usam o desenho original ampliado.
import sys, os, re, glob, subprocess, tempfile, shutil
import numpy as np, cv2
dump, rend, out = sys.argv[1:4]
SO_RETRATOS = "--retratos" in sys.argv  # só troca os retratos; o resto da pasta fica como está
root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WHO = {32: "crash", 33: "cortex", 34: "tiny", 35: "coco", 36: "ngin", 37: "dingo", 38: "polar", 39: "pura",
       40: "roo", 41: "papu", 42: "joe", 43: "pinstripe", 44: "tropy", 53: "penta", 54: "fake", 55: "oxide"}
# cor do fundo (RGB) de cada retrato
TINT = {"oxide": (60, 70, 150), "crash": (40, 110, 200), "cortex": (190, 150, 30), "tiny": (60, 140, 90), "coco": (210, 90, 150), "ngin": (150, 60, 50), "dingo": (90, 130, 40), "polar": (40, 150, 190), "pura": (120, 70, 180),
        "roo": (200, 60, 50), "papu": (70, 130, 60), "joe": (120, 60, 160), "pinstripe": (60, 110, 60), "tropy": (170, 110, 40), "penta": (60, 150, 200), "fake": (70, 70, 80), "capivara": (235, 175, 20)}
P = 4
if not SO_RETRATOS:
    shutil.rmtree(out, ignore_errors=True)
os.makedirs(out, exist_ok=True)
who = {}
for l in open(dump + "/tabela.txt"):
    i, h = l.split()
    if int(i) in range(32, 45) or int(i) in (53, 54, 55):
        who[h] = int(i)


def card(rgb, a, tint):
    """Portrait (float RGB, alpha 0..1, 256x256) over its framed background."""
    N = 256
    y, x = np.mgrid[0:N, 0:N] / (N - 1.0)
    d = np.clip(1.15 - np.hypot(x - 0.5, y - 0.42) * 1.25, 0.15, 1)[..., None]
    bg = np.array(tint, float) * d
    ray = 0.5 + 0.5 * np.sin(np.arctan2(y - 0.55, x - 0.5) * 14)
    bg = bg * (0.90 + 0.14 * (ray > 0.5))[..., None]
    sh = np.roll(cv2.GaussianBlur(a.astype(np.float32), (0, 0), 7), (6, 5), (0, 1))[..., None]
    im = bg * (1 - 0.55 * sh)
    im = im * (1 - a[..., None]) + rgb * a[..., None]
    # rounded frame
    r, q = 0.11, np.maximum(np.abs(np.stack([x, y], -1) - 0.5) - (0.5 - 0.11), 0)
    e = (r - np.hypot(q[..., 0], q[..., 1])) * N
    e = np.where((q > 0).any(-1), e, np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y)) * N)
    f = np.clip((9 - e) / 1.5, 0, 1)[..., None]
    fr = np.array([18, 18, 26.0]) + np.clip(1 - np.abs(e - 5.5) / 1.6, 0, 1)[..., None] * np.array([215, 180, 90.0])
    im = im * (1 - f) + fr * f
    return np.dstack([np.clip(im, 0, 255), np.where(e > 0.8, 255, 0)]).astype(np.uint8)


def lettering(a):
    """Letters and track maps have two or three grey tones: each tone's outline is redrawn smooth, 12x."""
    K, h, w = 12, a.shape[0], a.shape[1]
    g = np.where(a[..., 3] > 0, a[..., :3].astype(int).max(-1), -1)
    lv = sorted(set(g[g >= 0].tolist()))
    # tones closer than 24 are the same one
    tones = [t for k, t in enumerate(lv) if k == 0 or t - lv[k - 1] >= 24]

    def smooth(m):
        m = cv2.copyMakeBorder(m.astype(np.float32), 3, 3, 3, 3, cv2.BORDER_REPLICATE)
        m = cv2.resize(m, None, fx=K, fy=K, interpolation=cv2.INTER_LINEAR)
        return cv2.GaussianBlur(m, (0, 0), K * 0.55)[3 * K:-3 * K, 3 * K:-3 * K]
    im = np.full((h * K, w * K), float(tones[0]))
    for t in tones[1:]:
        f = np.clip((smooth(g >= t - 12) - 0.5) * 5 + 0.5, 0, 1)
        im = im * (1 - f) + t * f
    v, o = smooth(g >= 0), smooth(a[..., 3] == 255)
    al = np.where(v < 0.45, 0, np.where(o >= 0.5 * v, 255, 128))
    return np.dstack([im, im, im, al]).astype(np.uint8)


def is_lettering(a):
    c = a[a[..., 3] > 0][:, :3].astype(int)
    return len(c) and (c.max(1) - c.min(1)).max() < 12 and len(np.unique(c[:, 0])) <= 4 and (a[..., 3] == 255).any()


items = []
tin, tout = tempfile.mkdtemp(), tempfile.mkdtemp()
for f in sorted(glob.glob(dump + "/*.rgba")):
    h, w, hh = re.match(r"([0-9a-f]+)_(\d+)x(\d+)\.", os.path.basename(f)).groups()
    w, hh = int(w), int(hh)
    a = np.fromfile(f, np.uint8).reshape(hh, w, 4)
    if SO_RETRATOS or a[..., 3].max() == 0 or who.get(h) in WHO:
        if h in who:
            items.append((h, None))
        continue
    rgb = a[..., 2::-1].copy()
    hole = a[..., 3] == 0
    if hole.any():
        _, lab = cv2.distanceTransformWithLabels(hole.astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        lut = np.zeros((lab.max() + 1, 3), np.uint8)
        lut[lab[~hole]] = rgb[~hole]
        rgb = lut[lab]
    cv2.imwrite("%s/%s.png" % (tin, h), cv2.copyMakeBorder(rgb, P, P, P, P, cv2.BORDER_REPLICATE))
    items.append((h, a))
if not SO_RETRATOS:
  subprocess.run([os.path.join(root, "tools/gpu_livre.sh")])
  subprocess.run([os.path.join(root, "local_data/realesrgan/realesrgan-ncnn-vulkan"), "-i", tin, "-o", tout, "-n", "realesrgan-x4plus-anime", "-s", "4", "-f", "png"],
               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
heads = {}
for n in TINT:
    p = "%s/%s.png" % (rend, n)
    if os.path.exists(p):
        i = cv2.resize(cv2.imread(p, -1), (256, 256), interpolation=cv2.INTER_AREA).astype(float)
        hs = cv2.cvtColor(np.clip(i[..., 2::-1], 0, 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(float)
        hs[..., 1] = np.clip(hs[..., 1] * 1.22, 0, 255)
        heads[n] = card(cv2.cvtColor(hs.astype(np.uint8), cv2.COLOR_HSV2RGB).astype(float), i[..., 3] / 255, TINT[n])
nr = nl = 0
if "capivara" in heads:  # piloto secreto: não tem desenho no jogo, usa nome próprio
    cv2.imwrite(out + "/capivara.png", cv2.cvtColor(heads["capivara"], cv2.COLOR_RGBA2BGRA))
for h, a in items:
    name = WHO.get(who.get(h))
    if name in heads:
        im = heads[name]
        nr += 1
    elif a is None:  # portrait not rendered here: the game package already brings it
        continue
    elif is_lettering(a):
        im = lettering(a)
        nl += 1
    else:
        up = cv2.imread("%s/%s.png" % (tout, h)) if a is not None else None
        if up is None:
            continue
        hh, w = a.shape[:2]
        up = up[P * 4:(P + hh) * 4, P * 4:(P + w) * 4].astype(np.float32)
        src = cv2.resize(cv2.imread("%s/%s.png" % (tin, h))[P:P + hh, P:P + w], (w * 4, hh * 4), interpolation=cv2.INTER_CUBIC).astype(np.float32)
        soft = w < 100 and not (a[..., 3] == 255).any()  # smoke, fire, glow: no edges to invent
        if soft:
            k = cv2.copyMakeBorder(cv2.imread("%s/%s.png" % (tin, h)), 0, 0, 0, 0, cv2.BORDER_REPLICATE)
            up = cv2.GaussianBlur(cv2.resize(k, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC), (0, 0), 3.0)[P * 4:(P + hh) * 4, P * 4:(P + w) * 4].astype(np.float32)
        else:
            up = np.clip(up + cv2.GaussianBlur(src, (0, 0), 5) - cv2.GaussianBlur(up, (0, 0), 5), 0, 255)

        def mask(m):
            m = cv2.copyMakeBorder(m.astype(np.float32), 2, 2, 2, 2, cv2.BORDER_REPLICATE)
            m = cv2.GaussianBlur(cv2.resize(m, (m.shape[1] * 4, m.shape[0] * 4), interpolation=cv2.INTER_CUBIC), (0, 0), 2.4)
            return m[8:-8, 8:-8]
        o, v = mask(a[..., 3] == 255), mask(a[..., 3] > 0)
        al = np.where(v < 0.5, 0, np.where(o >= 0.5 * v, 255, 128))
        if h in who:  # a driver without an HD model: same frame, original drawing
            im = card(cv2.resize(up[..., ::-1], (256, 256), interpolation=cv2.INTER_CUBIC).astype(float), cv2.resize((al == 255).astype(np.float32), (256, 256)), (90, 90, 110))
        else:
            im = np.dstack([up[..., ::-1], al]).astype(np.uint8)
    cv2.imwrite("%s/%s.png" % (out, h), cv2.cvtColor(im, cv2.COLOR_RGBA2BGRA))
shutil.rmtree(tin)
shutil.rmtree(tout)
print("ícones: %d imagens (%d retratos HD, %d letras e mapas)" % (len(os.listdir(out)), nr, nl))
