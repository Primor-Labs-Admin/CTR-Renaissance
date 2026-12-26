#!/usr/bin/env python3
"""Converte a textura de cor de um conjunto HD em paleta de cartoon.

Entrada:  assets_hd/<id>/textures/<id>_basecolor.jpg   (nunca é alterada)
Saída:    assets_hd/<id>/textures/<id>_basecolor_toon.jpg  e  _toon_2k.jpg

Passos:
 1. remove parte da iluminação pintada na textura (sombras/brilhos largos), dividindo a
    luminância pela sua versão de baixa frequência;
 2. alisa o ruído mantendo as bordas (tons chapados, sem "sujeira" da geração por IA);
 3. reforça a croma de forma perceptual (mais nos tons apagados, menos nos já saturados),
    limpa os pretos e levanta os meios-tons.
Uso: cartoonize_texture.py <id> [--kart]
"""
import sys, os, cv2, numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ident = sys.argv[1]; is_kart = "--kart" in sys.argv or ident.startswith("kart")
tdir = os.path.join(ROOT, "assets_hd", ident, "textures")
src = os.path.join(tdir, f"{ident}_basecolor.jpg")
img = cv2.imread(src, cv2.IMREAD_COLOR)
assert img is not None, src
h, w = img.shape[:2]
f = img.astype(np.float32) / 255.0
lin = np.power(f, 2.2)

# 1. de-light (parcial): luminância / baixa frequência
lum = lin @ np.array([0.0722, 0.7152, 0.2126], np.float32)
mask = (lum > 0.002).astype(np.float32)                     # ignora o fundo preto do atlas
k = (w // 16) | 1
low = cv2.GaussianBlur(lum * mask, (k, k), 0) / np.maximum(cv2.GaussianBlur(mask, (k, k), 0), 1e-3)
strength = 0.30 if is_kart else 0.45
gain = np.power(np.clip(np.mean(lum[mask > 0]) / np.maximum(low, 0.02), 0.5, 2.2), strength)
lin = np.clip(lin * gain[..., None], 0, 1)

# 2. alisamento que preserva bordas, em espaço perceptual
srgb = np.power(lin, 1 / 2.2)
u8 = np.clip(srgb * 255 + 0.5, 0, 255).astype(np.uint8)
small = cv2.resize(u8, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
for _ in range(2):
    small = cv2.bilateralFilter(small, 9, 28 if is_kart else 40, 7)
flat = cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255.0
detail = srgb - cv2.GaussianBlur(srgb, (0, 0), 2.0)       # devolve um pouco do desenho fino (linhas, costuras)
srgb = np.clip(flat + detail * 0.55, 0, 1)

# 3. croma e tons, em Lab
lab = cv2.cvtColor(srgb.astype(np.float32), cv2.COLOR_BGR2Lab)
L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
C = np.sqrt(a * a + b * b)
# croma: ganho forte e global, com joelho para não estourar o que já é vivo; neutros (cinza, preto, branco) ficam neutros
CROMA = {"papu": 1.30, "tropy": 1.35, "capivara": 1.40, "pinstripe": 1.45, "joe": 1.60}  # peles e cobres que ficariam laranja demais
gainc = CROMA.get(ident, 1.85) if not is_kart else 2.0
Cn = C * gainc
Cn = np.where(Cn > 88.0, 88.0 + (Cn - 88.0) * 0.4, Cn)
boost = np.where(C > 1e-3, Cn / np.maximum(C, 1e-3), 1.0) * np.clip(C / 5.0, 0, 1) + (1 - np.clip(C / 5.0, 0, 1))
a *= boost; b *= boost
Ln = L / 100.0
Ln = np.where(Ln < 0.5, 0.5 * np.power(Ln * 2, 0.74 if is_kart else 0.80), 1 - 0.5 * np.power((1 - Ln) * 2, 1.08))  # levanta sombras, segura altas luzes
L[:] = np.clip(Ln * 100.0, 0, 100)
out = np.clip(cv2.cvtColor(cv2.merge([L, a, b]), cv2.COLOR_Lab2BGR), 0, 1)
out *= mask[..., None] * 0.999 + 0.001
o8 = np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)
cv2.imwrite(os.path.join(tdir, f"{ident}_basecolor_toon.jpg"), o8, [cv2.IMWRITE_JPEG_QUALITY, 93])
cv2.imwrite(os.path.join(tdir, f"{ident}_basecolor_toon_2k.jpg"), cv2.resize(o8, (w // 2, h // 2), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 93])
print(ident, "toon ok", w, h)
