#!/usr/bin/env bash
# Pipeline completo e reproduzível do personagem Polar a partir do GLB original.
#
# Uso:  bash blender/scripts/polar/run_pipeline.sh [etapa_inicial] [kart_rig.json]
#   etapa_inicial : 01 (padrão, refaz tudo) ... 12.  Use 08 para refazer SÓ assento + animações + exports.
#   kart_rig.json : kart em que o piloto senta (mesmas chaves do kart01_rig.json). O GLB <prefixo>_lod1.glb
#                   do mesmo diretório é usado como geometria de referência.
#                   Padrão: assets_hd/kart_polar/runtime/kart_polar_rig.json se existir junto com READY;
#                   senão assets_hd/kart01/runtime/kart01_rig.json (kart do Crash, PROVISÓRIO para o Polar).
#
# Exemplo, quando o kart do Polar existir:
#   bash blender/scripts/polar/run_pipeline.sh 08 assets_hd/kart_polar/runtime/kart_polar_rig.json
#
# Ajustes finos opcionais por variável de ambiente (etapas 08/09): CHAR_SCALE (1.62), PEL_DY (-0.09), PEL_DZ (0.04),
# FOOT_X (0.118), FOOT_YAW (4), FOOT_PITCH (-28), LEG_EXT (0.90), FULL_LOCK (65), HEEL_GAP (0.008).
set -e
cd "$(dirname "$0")/../../.."
D=blender/scripts/polar
B="blender -b --factory-startup --python"
FROM=${1:-01}
if [ -n "$2" ]; then
  [ -f "$2" ] || { echo "kart_rig.json não encontrado: $2"; exit 1; }
  export KART_RIG="$(realpath "$2")"
fi
# sem 2º argumento: usa o kart próprio do Polar se ele já estiver pronto (rig.json + READY); senão o kart01 provisório
if [ -z "$KART_RIG" ] && [ -f assets_hd/kart_polar/runtime/kart_polar_rig.json ] && [ -f assets_hd/kart_polar/runtime/READY ]; then
  export KART_RIG="$(realpath assets_hd/kart_polar/runtime/kart_polar_rig.json)"
fi
echo "kart: ${KART_RIG:-assets_hd/kart01/runtime/kart01_rig.json (padrão, provisório)}"
rm -f assets_hd/polar/runtime/READY
run() { n=${1%%_*}; n=${n:0:2}; if [[ "$n" < "$FROM" ]]; then return; fi; echo "=== $1 ${*:2}"; $B $D/$1 -- "${@:2}" 2>&1 | grep -E "^(Trace|  File|[A-Za-z]+Error|Error|ERRORS|MAX|DEPTH|KART|REST|GLB|FINAL|SEAT)" | cut -c1-400 || true; }
run 01_inspect.py            # inspeção do original + extração da textura
run 02_clean.py              # solda/limpeza -> polar_master.blend
run 02b_closeups.py
run 03_lods.py               # LOD0..3 -> polar_lods.blend
run 03b_lod_compare.py
run 04_bake.py               # normal/AO/posição
run 05_maps.py               # basecolor/normal/ORM/FX
run 05b_maps_preview.py
run 06_rig.py                # armadura -> polar_rig.blend
run 06b_rig_preview.py
run 07_weights.py            # pesos -> polar_skinned.blend
run 07b_rom.py blender/polar_skinned.blend LOD1
run 08_seat_setup.py         # escala + kart de referência + rig de controle IK -> polar_seated.blend
run 09_anims.py              # animações + bake -> polar_anim.blend
run 09c_collide.py           # interseções personagem x kart
run 09b_preview.py baked all 6 mp4
run 10_export.py             # GLBs + polar_rig.json + polar_prepared.blend
run 11_validate.py           # validação + reimportação
run 11b_view_check.py        # confere polar_view.glb reimportado
run 12_finalize.py           # cria READY se a validação passou
