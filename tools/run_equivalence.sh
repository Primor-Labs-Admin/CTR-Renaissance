#!/bin/bash
# Roda cada cenário duas vezes (CLASSIC e RENAISSANCE HD) com as MESMAS entradas
# e compara, quadro a quadro, o estado da simulação gravado pelo jogo.
# Uso: tools/run_equivalence.sh [pasta_de_saida]
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-/tmp/ctr-renaissance/equiv}"
BIN="$ROOT/source/build"
mkdir -p "$OUT"
REPORT="$OUT/resultado.tsv"
printf "cenario\tquadros\tidentico\tprimeira_divergencia\ttempos_de_volta_D0_classico\ttempos_de_volta_D0_hd\n" > "$REPORT"
for sc in race_full_crash race_full_crash_adversario cup_probe vs2p_duas_voltas timetrial_ghost; do
  for mode in classic hd; do
    rm -rf "$BIN/memcards"
    "$ROOT/tools/gpu_livre.sh"  # outro projeto pode estar medindo FPS
    ( cd "$BIN" && ./ctr_native --ren-headless --ren-turbo --ren-mode $mode --ren-size 640x480 \
        --ren-script "$ROOT/tests/scripts/$sc.txt" --ren-trace "$OUT/$sc.$mode.trace" > "$OUT/$sc.$mode.log" 2>&1 )
  done
  frames=$(wc -l < "$OUT/$sc.classic.trace")
  if cmp -s "$OUT/$sc.classic.trace" "$OUT/$sc.hd.trace"; then same=SIM; first="-"; else same=NAO; first=$(cmp "$OUT/$sc.classic.trace" "$OUT/$sc.hd.trace" 2>&1 | sed 's/.*linha //'); fi
  laps() { awk '{ if (match($0, /\| D0 [^|]*/)) { d=substr($0,RSTART,RLENGTH); if (match(d,/lap=[0-9]+/)) lap=substr(d,RSTART+4,RLENGTH-4); if (match(d,/lt=[0-9]+/)) lt=substr(d,RSTART+3,RLENGTH-3); if (prev!="" && lap!=prev && lap>prev) printf "%s ", plt; prev=lap; plt=lt } }' "$1"; }
  printf "%s\t%s\t%s\t%s\t%s\t%s\n" "$sc" "$frames" "$same" "$first" "$(laps "$OUT/$sc.classic.trace")" "$(laps "$OUT/$sc.hd.trace")" >> "$REPORT"
  grep -a "HD stats" "$OUT/$sc.hd.log" | sed "s/^/  $sc: /"
done
column -t -s $'\t' "$REPORT"
