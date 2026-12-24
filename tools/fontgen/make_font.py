#!/usr/bin/env python3
"""Gera o atlas de fonte em campo de distancia (SDF) usado pelo menu do CTR Renaissance.

Uso: python3 -I tools/fontgen/make_font.py assets_src/font/LilitaOne-Regular.ttf source/renaissance/ren_font_data.inc
     python3 -I tools/fontgen/make_font.py assets_src/font_bangers/Bangers-Regular.ttf source/renaissance/ren_font_bangers.inc "Bangers" _B 72 8
     (nome da fonte, sufixo dos simbolos, tamanho e alcance; a segunda reusa a struct RenFontGlyph da primeira)
"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

EM = 48          # tamanho final do glifo no atlas (px)
SS = 4           # superamostragem
SPREAD = 6       # alcance do campo de distancia (px finais)
ATLAS_W = 512
NAME, SUF = "Lilita One", ""
if len(sys.argv) > 3:
    NAME, SUF, EM, SPREAD = sys.argv[3], sys.argv[4], int(sys.argv[5]), int(sys.argv[6])
    ATLAS_W = 1024
CHARS = [chr(c) for c in range(32, 127)] + list("áàâãéêíóôõúçÁÀÂÃÉÊÍÓÔÕÚÇ×º°")


def main():
    ttf, out = sys.argv[1], sys.argv[2]
    font = ImageFont.truetype(ttf, EM * SS)
    ascent, descent = font.getmetrics()
    glyphs = []
    x = y = 0
    row_h = 0
    cells = []
    for ch in CHARS:
        l, t, r, b = font.getbbox(ch)
        adv = font.getlength(ch) / SS
        if r <= l or b <= t:
            glyphs.append((ord(ch), 0, 0, 0, 0, 0.0, 0.0, adv))
            continue
        pad = SPREAD * SS
        w, h = r - l + 2 * pad, b - t + 2 * pad
        img = Image.new("L", (w, h), 0)
        ImageDraw.Draw(img).text((pad - l, pad - t), ch, font=font, fill=255)
        a = np.asarray(img) > 127
        d = ndimage.distance_transform_edt(a) - ndimage.distance_transform_edt(~a)
        # reduz para a resolucao final pela media de blocos
        fw, fh = -(-w // SS), -(-h // SS)
        dd = np.full((fh * SS, fw * SS), d.min())
        dd[:h, :w] = d
        dd = dd.reshape(fh, SS, fw, SS).mean(axis=(1, 3)) / SS
        sdf = np.clip(0.5 + dd / (2.0 * SPREAD), 0.0, 1.0)
        cell = (sdf * 255.0 + 0.5).astype(np.uint8)
        if x + fw > ATLAS_W:
            x = 0
            y += row_h
            row_h = 0
        cells.append((x, y, cell))
        glyphs.append((ord(ch), x, y, fw, fh, l / SS - SPREAD, t / SS - SPREAD, adv))
        x += fw
        row_h = max(row_h, fh)
    atlas_h = 1
    while atlas_h < y + row_h:
        atlas_h *= 2
    atlas = np.zeros((atlas_h, ATLAS_W), np.uint8)
    for cx, cy, cell in cells:
        atlas[cy:cy + cell.shape[0], cx:cx + cell.shape[1]] = cell
    # compacta por repeticao (valor, contagem) para o arquivo-fonte ficar pequeno
    flat = atlas.reshape(-1)
    rle = []
    i = 0
    while i < len(flat):
        j = i
        while j < len(flat) and flat[j] == flat[i] and j - i < 255:
            j += 1
        rle += [int(flat[i]), j - i]
        i = j
    with open(out, "w") as f:
        f.write(f"// Gerado por tools/fontgen/make_font.py a partir de {NAME} (SIL Open Font License 1.1).\n")
        f.write("// Nao editar a mao.\n")
        f.write(f"#define REN_FONT_EM{SUF} {EM}\n#define REN_FONT_SPREAD{SUF} {SPREAD}\n")
        f.write(f"#define REN_FONT_ASCENT{SUF} {ascent / SS:.3f}f\n#define REN_FONT_DESCENT{SUF} {descent / SS:.3f}f\n")
        f.write(f"#define REN_FONT_ATLAS_W{SUF} {ATLAS_W}\n#define REN_FONT_ATLAS_H{SUF} {atlas_h}\n")
        f.write(f"#define REN_FONT_GLYPHS{SUF} {len(glyphs)}\n")
        body = "" if SUF else " { unsigned short code, x, y, w, h; float ox, oy, adv; }"
        f.write(f"static const struct RenFontGlyph{body} s_renFontGlyphs{SUF}[REN_FONT_GLYPHS{SUF}] = {{\n")
        for g in glyphs:
            f.write("\t{%d, %d, %d, %d, %d, %.3ff, %.3ff, %.3ff},\n" % g)
        f.write("};\n")
        f.write(f"#define REN_FONT_RLE_BYTES{SUF} {len(rle)}\n")
        f.write(f"static const unsigned char s_renFontRle{SUF}[REN_FONT_RLE_BYTES{SUF}] = {{\n")
        for k in range(0, len(rle), 32):
            f.write("\t" + ",".join(str(v) for v in rle[k:k + 32]) + ",\n")
        f.write("};\n")
    print("atlas", ATLAS_W, atlas_h, "glifos", len(glyphs), "rle", len(rle))


main()
