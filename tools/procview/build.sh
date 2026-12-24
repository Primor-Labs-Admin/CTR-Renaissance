#!/bin/bash
# Gera o registro dos geradores procedurais e compila o visualizador/medidor.
# Uso: tools/procview/build.sh [pasta_de_saida]   (padrão: /tmp/ctr-renaissance/procview)
#   PROC_ONLY="gen_a.c gen_b.c"  -> compila só esses arquivos (para trabalhar sem depender dos outros)
# Cada gerador fica em source/renaissance/proc/gen_<grupo>.c com uma ou mais linhas
#   REN_PROC_GEN(id, "REFERENCIA.glb", altura)
set -euo pipefail
if [ "${1:-}" = "--jogo" ]; then
  # registro usado pelo jogo: só os arquivos listados em source/renaissance/proc/JOGO.txt
  P="$(cd "$(dirname "$0")/../.." && pwd)/source/renaissance/proc"; L="$(grep -v '^#' "$P/JOGO.txt" | grep -v '^$')"
  {
    echo "// GERADO por tools/procview/build.sh --jogo a partir de JOGO.txt. Nao editar."
    echo "#define REN_PROC_GEN(id, ref, h) internal void RenProcGen_##id(RenProc *b, unsigned seed, int lod)"
    for f in $L; do echo "#include \"$f\""; done
    echo "global_variable const RenProcGenDef g_renProcGens[] = {"
    (cd "$P" && grep -h -o '^REN_PROC_GEN([^)]*)' $L) | sed -E 's/^REN_PROC_GEN\(([A-Za-z0-9_]+), *("[^"]*"), *([0-9.]+)f?\)/    {"\1", \2, \3f, RenProcGen_\1},/'
    echo "};"
  } > "$P/ren_proc_registry.inc"
  echo "ok: $P/ren_proc_registry.inc"; exit 0
fi
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; P="$ROOT/source/renaissance/proc"; OUT="${1:-/tmp/ctr-renaissance/procview}"; mkdir -p "$OUT"
if [ -n "${PROC_ONLY:-}" ]; then FILES=""; for f in $PROC_ONLY; do FILES="$FILES $P/$f"; done; else FILES="$(ls "$P"/gen_*.c | sort)"; fi
{
  echo "// GERADO por tools/procview/build.sh a partir das linhas REN_PROC_GEN dos arquivos gen_*.c. Nao editar."
  echo "#define REN_PROC_GEN(id, ref, h) internal void RenProcGen_##id(RenProc *b, unsigned seed, int lod)"
  for f in $FILES; do echo "#include \"$f\""; done
  echo "global_variable const RenProcGenDef g_renProcGens[] = {"
  grep -h -o '^REN_PROC_GEN([^)]*)' $FILES | sed -E 's/^REN_PROC_GEN\(([A-Za-z0-9_]+), *("[^"]*"), *([0-9.]+)f?\)/    {"\1", \2, \3f, RenProcGen_\1},/'
  echo "};"
} > "$OUT/ren_proc_registry.inc"
gcc -O2 -std=gnu11 -Wall -Wextra -Wno-unused-function -Wno-unused-parameter -I"$OUT" -o "$OUT/procview" "$ROOT/tools/procview/procview.c" -lm
echo "ok: $OUT/procview ($(grep -c 'RenProcGen_' "$OUT/ren_proc_registry.inc") geradores)"
