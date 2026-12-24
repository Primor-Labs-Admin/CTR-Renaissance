#!/usr/bin/env python3
# Recebe os quadros crus do jogo e guarda como JPEG de 800x450 seguidos: <saida> = [tamanho u32][jpeg]...
import re, struct, sys
import cv2, numpy as np
w, h = map(int, re.search(r"-s (\d+)x(\d+)", " ".join(sys.argv)).groups())
with open(sys.argv[-1], "wb") as f:
    while True:
        b = sys.stdin.buffer.read(w * h * 4)
        if len(b) < w * h * 4: break
        im = cv2.cvtColor(np.frombuffer(b, np.uint8).reshape(h, w, 4)[::-1], cv2.COLOR_RGBA2BGR)
        j = cv2.imencode(".jpg", cv2.resize(im, (800, 450), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes()
        f.write(struct.pack("<I", len(j)) + j)
