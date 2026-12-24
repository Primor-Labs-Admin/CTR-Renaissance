#!/bin/bash
# Percorre as pistas do modo arcade (N descidas na lista a partir de Crash Cove), dá ~1 volta no piloto
# automático em HD e extrai os retângulos de textura usados (REN_TEXDUMP). Uso: extrair_pistas.sh <dump> <primeira> <ultima>
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; DUMP="$1"; A="${2:-0}"; B="${3:-17}"
mkdir -p "$DUMP" "$DUMP/_fotos"
for n in $(seq $A $B); do
  S="$DUMP/_fotos/roteiro_$n.txt"
  { echo "until menu 0 200000"; echo "wait 300"; echo "tap START 8 150"; echo "tap START 8 150"; echo "tap DOWN 8 40"; echo "tap DOWN 8 40"
    echo "tap CROSS 8 100"; echo "tap CROSS 8 100"; echo "tap CROSS 8 100"; echo "tap CROSS 8 120"; echo "tap CROSS 8 120"; echo "wait 60"
    for i in $(seq 1 $n); do echo "tap DOWN 8 40"; done
    echo "wait 30"; echo "shot menu_$n"; echo "tap CROSS 8 120"; echo "tap CROSS 8 120"; echo "until ingame 0 6000"; echo "until go 0 3000"; echo "autopilot on"
    for k in 1 2 3 4 5 6; do echo "wait 500"; echo "shot p${n}_$k"; done; echo "wait 4"; echo "exit"; } > "$S"
  rm -rf "$ROOT/source/build/memcards"
  "$ROOT/tools/gpu_livre.sh"  # outro projeto pode estar medindo FPS
  ( cd "$ROOT/source/build" && REN_TEXDUMP="$DUMP" timeout 900 ./ctr_native --ren-headless --ren-turbo --ren-mode hd --ren-size 960x540 \
      --ren-script "$S" --ren-shots "$DUMP/_fotos" > "$DUMP/_fotos/log_$n.txt" 2>&1 )
  python3 -c "
import cv2,glob,os
for f in glob.glob('$DUMP/_fotos/*.ppm'): cv2.imwrite(f[:-4]+'.jpg',cv2.imread(f)); os.remove(f)"
  echo "pista $n: $(grep -a 'dumped' "$DUMP/_fotos/log_$n.txt" | tail -1)"
done
