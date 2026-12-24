#!/bin/bash
# Volta curta em Clássico e HD, lado a lado: comparar.sh <posição na lista do arcade> <pasta de saída>
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
[ -f "$2/c$1/c7.png" ] || "$ROOT/tools/volta_pista.sh" "$2/c$1" classic "$1"
"$ROOT/tools/volta_pista.sh" "$2/t$1" hd "$1"
grep -a 'shader\|scenery: level' "$2/t$1/log.txt"
python3 - "$2" "$1" <<'P'
import sys, cv2, numpy as np
d, p = sys.argv[1:]
cv2.imwrite("%s/par%s.png" % (d, p), np.vstack([np.hstack([cv2.resize(cv2.imread("%s/%s%s/c%d.png" % (d, m, p, k)), (640, 360), interpolation=3) for k in ks for m in "ct"]) for ks in ((1, 2), (3, 4), (5, 6), (7, 0))]))
P
