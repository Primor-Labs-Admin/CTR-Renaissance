# Junta os desenhos do HUD numa folha: python3 tools/hud_atlas.py <pasta dos png> <saida.png>  (ordem = enum RenHudIcon em ren_hud.c)
import sys, os
from PIL import Image, ImageFilter, ImageEnhance, ImageDraw
L = ['relogio', 'wumpa', 'brilho', 'caixa_tempo', 'caveira', 'coracao', 'cristal', 'trofeu', 'chave', 'reliquia', 'turbo', 'bomba', 'missil', 'tnt', 'pocao_verde', 'escudo_verde', 'aku', 'despertador', 'orbe', 'bomba3', 'missil3', 'invisivel', 'motor', 'nitro', 'pocao_vermelha', 'escudo_azul', 'uka']
C = 256; f = Image.new('RGBA', (C * 8, C * 4), (0, 0, 0, 0))
for i, n in enumerate(L):
    if n == 'brilho':
        import math
        q = Image.new('L', (C * 2, C * 2), 0); d = ImageDraw.Draw(q)
        for k in range(16):
            a = k * math.pi / 8; r = C * (.96 if k % 2 == 0 else .68); w = .13
            d.polygon([(C + r * math.cos(a), C + r * math.sin(a)), (C + C * .3 * math.cos(a + w * 2), C + C * .3 * math.sin(a + w * 2)), (C + C * .3 * math.cos(a - w * 2), C + C * .3 * math.sin(a - w * 2))], fill=200)
        q = q.filter(ImageFilter.GaussianBlur(9)).resize((C, C)); g = Image.radial_gradient('L').resize((C, C)).point(lambda v: max(0, 255 - int(v * 1.9)))
        from PIL import ImageChops
        o = Image.new('RGBA', (C, C), (255, 226, 90, 0)); o.putalpha(ImageChops.lighter(ImageChops.multiply(q, g.point(lambda v: min(255, int(v * 1.6)))), g))
    else:
        im = Image.open(os.path.join(sys.argv[1], n + '.png')).convert('RGBA'); b = im.getbbox(); im = im.crop(b); k = (C - 34) / max(im.size); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        r, g, bb, a = im.split(); rgb = ImageEnhance.Color(Image.merge('RGB', (r, g, bb))).enhance(1.32); rgb = ImageEnhance.Contrast(rgb).enhance(1.12); im = Image.merge('RGBA', (*rgb.split(), a))
        t = Image.new('RGBA', (C, C), (0, 0, 0, 0)); t.paste(im, ((C - im.width) // 2, (C - im.height) // 2))
        s = t.getchannel('A').point(lambda v: 255 if v > 70 else 0).filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(1.3)); o = Image.new('RGBA', (C, C), (14, 18, 34, 0)); o.putalpha(s); o.alpha_composite(t)
    f.paste(o, ((i % 8) * C, (i // 8) * C))
f.save(sys.argv[2], optimize=True)
