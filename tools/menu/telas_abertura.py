#!/usr/bin/env python3
# CTR Renaissance - telas de abertura (Sony e copyright) com o mesmo texto do jogo em letras de alta definição.
# Uso: telas_abertura.py <fonte.ttf> <assets_hd/telas>
import os, sys
from PIL import Image, ImageDraw, ImageFont
ttf, out = sys.argv[1:3]
os.makedirs(out, exist_ok=True)
W, H = 2880, 2160
TELAS = [
    (150, [(0.375, "Sony Computer Entertainment"), (0.505, "America"), (0.680, "Presents")]),
    (92, [(0.222 + 0.0966 * i, t) for i, t in enumerate([
        "CTR (Crash Team Racing) Game © 1999 Sony Computer",
        "Entertainment America Inc.  Source Code © 1999",
        "Naughty Dog, Inc. Developed by Naughty Dog, Inc.",
        "CTR (Crash Team Racing) and related characters TM and",
        "© 1999 Universal Interactive Studios, Inc. Licensed by",
        "Universal Interactive Studios Licensing, Inc. All Rights",
        "reserved."])]),
]
for n, (size, lines) in enumerate(TELAS):
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(ttf, size)
    for y, t in lines:
        assert d.textlength(t, font=f) < W * 0.96, t
        d.text((W / 2, y * H), t, (255, 255, 255), font=f, anchor="mm")
    im.save(f"{out}/abertura_{n}.png", optimize=True)

# terceira tela, exibida enquanto a caixa da abertura carrega: a versão e quem a fez
raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
marca = os.path.join(out, "capivara_eletrica.png")
if os.path.exists(marca):
    TITULO = "Crash Team Racer Renaissance"   # mesma grafia de REN_GAME_TITLE (include/platform/renaissance.h)
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    logo = Image.open(marca).convert("RGBA")
    lw = 1150
    logo = logo.resize((lw, round(logo.height * lw / logo.width)), Image.LANCZOS)
    im.paste(logo, ((W - lw) // 2, 600), logo)
    f = ImageFont.truetype(ttf, 104)
    d.text((W / 2, 1370), "Produção e direção criativa: Capivara Elétrica", (255, 255, 255), font=f, anchor="mm")
    g = ImageFont.truetype(os.path.join(raiz, "assets_src/font_bangers/Bangers-Regular.ttf"), 210)
    d.text((W / 2, 1640), TITULO, (255, 190, 30), font=g, anchor="mm", stroke_width=10, stroke_fill=(190, 40, 10))
    im.save(f"{out}/abertura_2.png", optimize=True)
