#!/bin/bash
# Grava uma volta (HD, 1920x1080) com 8 capturas e monta uma folha de contato.
# Uso: tools/volta_pista.sh <pasta_saida> [modo hd|classic] [n = descidas na lista a partir de Crash Cove]
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; OUT="$1"; MODE="${2:-hd}"; N="${3:-0}"
rm -rf "$OUT"; mkdir -p "$OUT"
{ cat <<'R'
until menu 0 200000
wait 300
tap START 8 150
tap START 8 150
tap DOWN 8 40
tap DOWN 8 40
tap CROSS 8 100
tap CROSS 8 100
tap CROSS 8 100
tap CROSS 8 120
wait 60
tap CROSS 8 120
wait 60
@DOWNS@tap CROSS 8 120
tap CROSS 8 120
until ingame 0 6000
until countdown 0 3000
wait 30
shot c0
until go 0 3000
autopilot on
wait 150
shot c1
wait 240
shot c2
wait 240
shot c3
wait 240
shot c4
wait 240
shot c5
wait 240
shot c6
wait 240
shot c7
wait 4
exit
R
} | python3 -c "import sys; print(sys.stdin.read().replace('@DOWNS@', 'tap DOWN 8 40\\n'*$N), end='')" > "$OUT/roteiro.txt"
rm -rf "$ROOT/source/build/memcards"
"$ROOT/tools/gpu_livre.sh"  # outro projeto pode estar medindo FPS
( cd "$ROOT/source/build" && ./ctr_native --ren-headless --ren-turbo --ren-mode $MODE --ren-size 1920x1080 --ren-script "$OUT/roteiro.txt" --ren-shots "$OUT" ${REN_EXTRA:-} > "$OUT/log.txt" 2>&1 )
python3 - "$OUT" <<'P'
import sys, cv2, numpy as np, glob, os
o = sys.argv[1]; fs = sorted(glob.glob(o + "/c*.ppm"))
ims = [cv2.resize(cv2.imread(f), (960, 540), interpolation=cv2.INTER_AREA) for f in fs]
for f in fs: cv2.imwrite(f[:-4] + ".png", cv2.imread(f)); os.remove(f)
rows = [np.hstack(ims[i:i + 2]) for i in range(0, len(ims) - 1, 2)]
cv2.imwrite(o + "/folha_a.png", np.vstack(rows[:2])); cv2.imwrite(o + "/folha_b.png", np.vstack(rows[2:]))
P
