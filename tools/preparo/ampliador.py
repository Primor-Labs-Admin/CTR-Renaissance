#!/usr/bin/env python3
# Fica no lugar de realesrgan-ncnn-vulkan e aceita os mesmos -i -o -n -s. Com Vulkan, chama o programa original,
# imagem por imagem: juntar as miúdas em folhas grandes muda o resultado (as vizinhas vazam) e não ganha tempo.
# Sem Vulkan (CTR_SEM_VULKAN=1), amplia com um filtro comum: mais simples, mas funciona em qualquer computador.
import os, sys
aqui = os.path.dirname(os.path.abspath(__file__))
if not os.environ.get("CTR_SEM_VULKAN"):
    b = aqui + "/realesrgan-ncnn-vulkan.bin"; os.execv(b, [b] + sys.argv[1:])
import cv2, numpy as np
a = dict(zip(sys.argv[1::2], sys.argv[2::2])); s = int(a.get("-s", 4))
for f in sorted(os.listdir(a["-i"])):
    if not f.lower().endswith((".png", ".jpg")): continue
    im = cv2.imread(a["-i"] + "/" + f)
    if im is None: continue
    g = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
    g += (g - cv2.GaussianBlur(g, (0, 0), 2.0)) * 0.6
    cv2.imwrite(a["-o"] + "/" + os.path.splitext(f)[0] + ".png", np.clip(g, 0, 255).astype(np.uint8))
