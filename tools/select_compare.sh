#!/bin/bash
# Tela de seleção dos 8 pilotos em CLASSIC e HD, lado a lado, com medição de saturação/brilho dos modelos.
# Uso: tools/select_compare.sh <saida.png>
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; T=/tmp/ctr-renaissance/selcmp; rm -rf $T; mkdir -p $T/classic $T/hd
for m in classic hd; do rm -rf "$ROOT/source/build/memcards"; (cd "$ROOT/source/build" && ./ctr_native --ren-headless --ren-turbo --ren-mode $m --ren-size 1920x1080 --ren-script "$ROOT/tests/scripts/select_todos.txt" --ren-shots $T/$m > $T/$m.log 2>&1); done
python3 - "$T" "$1" <<'P'
import sys, glob, os, cv2, numpy as np
T, out = sys.argv[1], sys.argv[2]; rows = []
for f in sorted(glob.glob(T + "/classic/*.ppm")):
    n = os.path.basename(f); a = cv2.imread(f); b = cv2.imread(T + "/hd/" + n)
    a = a[150:610, 400:1520]; b = b[150:610, 400:1520]
    bgmask = (np.abs(a.astype(int) - b.astype(int)).sum(2) < 12)
    # fundo = gradiente por linha: pixel é "modelo" se difere do valor de fundo da sua linha
    def stats(img):
        bg = np.median(img[:, :40], axis=1, keepdims=True)
        m = (np.abs(img.astype(int) - bg.astype(int)).sum(2) > 40); m[390:] = False
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(float)
        col = m & (hsv[..., 1] > 40)          # só pixels coloridos contam para saturação
        return hsv[..., 1][col].mean() / 2.55, hsv[..., 2][m].mean() / 2.55, np.percentile(hsv[..., 2][m], 90) / 2.55
    sa, sb = stats(a), stats(b)
    print(f"{n[:-4]:10s} classico: sat={sa[0]:.0f} brilho={sa[1]:.0f} p90={sa[2]:.0f} | hd: sat={sb[0]:.0f} brilho={sb[1]:.0f} p90={sb[2]:.0f}")
    rows.append(np.hstack([cv2.resize(a, (560, 230)), cv2.resize(b, (560, 230))]))
g = [np.hstack(rows[i:i + 2]) for i in range(0, len(rows), 2)]
cv2.imwrite(out, np.vstack(g))
P
