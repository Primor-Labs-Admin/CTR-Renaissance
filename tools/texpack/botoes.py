#!/usr/bin/env python3
# CTR Renaissance - botões dentro dos textos do jogo com as letras do controle Xbox (A confirma, B volta).
# Uso: botoes.py <assets_hd/icones>   (rodar depois de icones.py; os nomes são o hash do desenho original)
import os, sys
from PIL import Image, ImageDraw, ImageFont
raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
fonte = os.path.join(raiz, "assets_src/font_bangers/Bangers-Regular.ttf")
BOTOES = {"967115440badc873": "A", "737f170459e7ec5e": "A", "b6cb253f0b4e0499": "B", "634af0afb8287630": "B",
          "39c3debfa4871aff": "X", "e4b000add769e658": "X", "92865dad80ad4f51": "Y", "988d679446587758": "Y"}
COR = {"A": (46, 160, 46), "B": (208, 40, 32), "X": (40, 96, 210), "Y": (226, 168, 20)}
for h, letra in BOTOES.items():
    antigo = Image.open(f"{sys.argv[1]}/{h}.png")
    n = 512
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((8, 8, n - 8, n - 8), fill=(10, 12, 18, 255))
    d.ellipse((44, 44, n - 44, n - 44), fill=COR[letra] + (255,))
    d.text((n / 2, n / 2 + 6), letra, font=ImageFont.truetype(fonte, 380), fill=(255, 255, 255, 255), anchor="mm")
    w, a = antigo.size if antigo.size[0] > 200 else (antigo.size[0] * 2, antigo.size[1] * 2)
    im.resize((w, a), Image.LANCZOS).save(f"{sys.argv[1]}/{h}.png")
