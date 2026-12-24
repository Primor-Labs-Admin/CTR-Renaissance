#!/bin/bash
# Compila, desenha um gerador ao lado da referência e grava PNG. Uso: tools/procview/ver.sh <id> [saida.png] [opções do procview]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; BIN="${PROCVIEW_DIR:-/tmp/ctr-renaissance/procview}"; ID="$1"; OUT="${2:-$BIN/$ID.png}"; shift; [ $# -gt 0 ] && shift
"$ROOT/tools/procview/build.sh" "$BIN" > /dev/null
(cd "$ROOT" && "$BIN/procview" "$ID" --out "$BIN/$ID.ppm" "$@")
ffmpeg -v error -y -i "$BIN/$ID.ppm" -update 1 "$OUT" && rm -f "$BIN/$ID.ppm" && echo "imagem: $OUT"
