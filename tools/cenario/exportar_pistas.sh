#!/bin/bash
# Exporta a geometria e os ladrilhos de textura das pistas (cópia do próprio jogador) para local_data/levels.
# Uso: exportar_pistas.sh [posições na lista do arcade; padrão 0..16]
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; OUT="$ROOT/local_data/levels"; mkdir -p "$OUT"
[ $# -eq 0 ] && set -- $(seq 0 16)
T="$(mktemp -d)"
for n in "$@"; do
  { printf 'until menu 0 200000\nwait 300\ntap START 8 150\ntap START 8 150\ntap DOWN 8 40\ntap DOWN 8 40\ntap CROSS 8 100\ntap CROSS 8 100\ntap CROSS 8 100\ntap CROSS 8 120\nwait 60\ntap CROSS 8 120\nwait 60\n'
    for i in $(seq 1 $n); do echo 'tap DOWN 8 40'; done
    printf 'tap CROSS 8 120\ntap CROSS 8 120\nuntil ingame 0 6000\nuntil countdown 0 3000\nwait 10\nexit\n'; } > "$T/r.txt"
  "$ROOT/tools/gpu_livre.sh"
  rm -rf "$ROOT/source/build/memcards"
  ( cd "$ROOT/source/build" && REN_LEVEL_EXPORT="$OUT" REN_NO_SCENE=1 timeout 300 ./ctr_native --ren-headless --ren-turbo --ren-mode hd --ren-size 640x360 --ren-script "$T/r.txt" --ren-shots "$T" 2>&1 | grep -a 'level export' )
done
rm -rf "$T"
