#!/usr/bin/env bash
# Pipeline completo de um kart, reprodutível a partir do GLB original.
# Uso: blender/scripts/kart/run_all.sh                    -> kart01 (assets_hd/kart01/original/GLB0.glb), como antes
#      KART_ID=cortex blender/scripts/kart/run_all.sh     -> assets_hd/kart_cortex/original/kart_cortex_hi3d_original.glb
#      (ids do lote R04: cortex tiny coco ngin dingo polar pura; configuração por kart em kartcfg.py)
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$D/../../.." && pwd)"
B="blender -b --factory-startup --python"
export KART_ID="${KART_ID:-kart01}"
if [ "$KART_ID" = kart01 ]; then NAME=kart01; TMPD=/tmp/opencode/kart; else NAME="kart_$KART_ID"; TMPD="/tmp/opencode/$NAME"; fi
mkdir -p "$TMPD"
rm -f "$ROOT/assets_hd/$NAME/runtime/READY"
run() { echo "=== $*"; "$@" 2>&1 | grep -vE "^(Fra|Blender [0-9]|$)|INFO:|\| Saved:|Read blend|DeprecationWarning|use_nodes = True" || true; }
run python3 "$D/00_extract.py"            # textura original sem perdas -> working/
run $B "$D/02_split.py"                   # limpeza, espaço do kart, corte em peças -> working/<nome>_master.blend
run $B "$D/03_check_split.py"             # evidência: peças em cores
run $B "$D/04_lods.py"                    # LOD0..3 -> working/<nome>_lods.blend
run $B "$D/05_compare.py"                 # evidência: MASTER x LODs (cor e wireframe)
run $B "$D/06_rig.py"                     # medidas do rig + marcadores
run $B "$D/07_bake.py" -- 4096 64         # normal / AO / posição
run python3 "$D/08_textures.py"           # texturas finais + classificação de materiais
run $B "$D/09_assemble_export.py"         # blender/<nome>_prepared.blend + GLBs + rig.json
run $B "$D/10_preview.py"                 # evidência: PBR, MASTER x LOD0, articulação
blender -b --factory-startup --python "$D/11_validate.py" 2>&1 | grep -E "FALHA|VALID|tris" | grep -v INFO   # cria READY se tudo passar
test -f "$ROOT/assets_hd/$NAME/runtime/READY" && echo "PIPELINE OK" || { echo "PIPELINE FALHOU"; exit 1; }
