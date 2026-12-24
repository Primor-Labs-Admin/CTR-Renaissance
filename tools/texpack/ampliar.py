#!/usr/bin/env python3
# Amplia (4x) os retângulos extraídos com REN_TEXDUMP e monta o pacote de texturas HD.
# Uso: ampliar.py <pasta_dump> <pasta_pacote> [modelo]
import sys, os, glob, subprocess, cv2, numpy as np, tempfile
dump, out = sys.argv[1], sys.argv[2]
model = sys.argv[3] if len(sys.argv) > 3 else "realesrgan-x4plus"
root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
esr = os.path.join(root, "local_data/realesrgan/realesrgan-ncnn-vulkan")
PAD = 4
os.makedirs(out, exist_ok=True)
tmp_in = tempfile.mkdtemp(); tmp_out = tempfile.mkdtemp()
items = []
for f in sorted(glob.glob(dump + "/*.ppm")):
    name = os.path.basename(f)[:-4]
    h, x, y, w, hh = name.split("_")
    im = cv2.imread(f)
    im = cv2.copyMakeBorder(im, PAD, PAD, PAD, PAD, cv2.BORDER_REPLICATE)
    cv2.imwrite(os.path.join(tmp_in, name + ".png"), im)
    items.append((name, h, int(x), int(y), int(w), int(hh)))
subprocess.run([esr, "-i", tmp_in, "-o", tmp_out, "-n", model, "-s", "4", "-f", "png"], check=True,
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
lines = []
for name, h, x, y, w, hh in items:
    up = cv2.imread(os.path.join(tmp_out, name + ".png"))
    if up is None:
        continue
    up = up[PAD * 4:PAD * 4 + hh * 4, PAD * 4:PAD * 4 + w * 4]
    # keep the original colour balance: match the mean colour of the 4x nearest version
    src = cv2.resize(cv2.imread(os.path.join(dump, name + ".ppm")), (w * 4, hh * 4), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    upf = up.astype(np.float32)
    upf += cv2.GaussianBlur(src, (0, 0), 6) - cv2.GaussianBlur(upf, (0, 0), 6)
    cv2.imwrite(os.path.join(out, name + ".png"), np.clip(upf, 0, 255).astype(np.uint8))
    lines.append(f"{h} {x} {y} {w} {hh} {name}.png")
open(os.path.join(out, "indice.txt"), "w").write("\n".join(lines) + "\n")
subprocess.run(["rm", "-rf", tmp_in, tmp_out])
print(len(lines), "imagens em", out)
