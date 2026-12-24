#!/usr/bin/env bash
# Pipeline completo e reproduzível do piloto N. Gin a partir do GLB original.
#
# Uso:  bash blender/scripts/ngin/run_pipeline.sh [etapa_inicial] [kart_rig.json]
#   etapa_inicial : 01 (padrão, refaz tudo) ... 12.  Use 08 para refazer SÓ assento + animações + exports.
#   kart_rig.json : kart em que o piloto senta (mesmas chaves do kart01_rig.json). O GLB <prefixo>_lod1.glb
#                   do mesmo diretório é usado como geometria de referência.
#                   Sem o argumento: usa assets_hd/kart_ngin/runtime/kart_ngin_rig.json se ele E o READY do
#                   kart existirem; senão assets_hd/kart01/runtime/kart01_rig.json ("kart01 provisório").
#
# Exemplo, quando o kart do N. Gin existir:
#   bash blender/scripts/ngin/run_pipeline.sh 08 assets_hd/kart_ngin/runtime/kart_ngin_rig.json
#
# Ajustes finos opcionais por variável de ambiente (etapas 08/09): CHAR_SCALE (1.70), PEL_DY (-0.10: a mochila
# obriga a sentar à frente do ponto de quadril do kart), PEL_DZ, PEL_PITCH (2), FOOT_X (0.135), FOOT_YAW (5),
# FOOT_PITCH (0), LEG_EXT (0.90).
set -e
cd "$(dirname "$0")/../../.."
D=blender/scripts/ngin
B="blender -b --factory-startup --python"
FROM=${1:-01}
if [ -n "$2" ]; then
  [ -f "$2" ] || { echo "kart_rig.json não encontrado: $2"; exit 1; }
  export KART_RIG="$(realpath "$2")"
elif [ -z "$KART_RIG" ] && [ -f assets_hd/kart_ngin/runtime/kart_ngin_rig.json ] && [ -f assets_hd/kart_ngin/runtime/READY ]; then
  export KART_RIG="$(realpath assets_hd/kart_ngin/runtime/kart_ngin_rig.json)"
fi
echo "kart: ${KART_RIG:-assets_hd/kart01/runtime/kart01_rig.json (padrão, provisório)}"
rm -f assets_hd/ngin/runtime/READY assets_hd/ngin/working/validation_report.json   # o READY nunca pode sair de uma validação antiga
run() { n=${1%%_*}; n=${n:0:2}; if [[ "$n" < "$FROM" ]]; then return; fi; echo "=== $1 ${*:2}"; $B $D/$1 -- "${@:2}" 2>&1 | grep -E "^(Trace|  File|[A-Za-z]+Error|Error|ERRORS|MAX|DEPTH|KART|REST|GLB|FINAL|SEAT)" | cut -c1-400 || true; }
run 01_inspect.py            # inspeção do original + extração da textura
run 02_clean.py              # solda/limpeza -> ngin_master.blend
run 02c_measure.py            # vistas ortográficas com grade (medição das articulações)
run 03_lods.py               # LOD0..3 -> ngin_lods.blend
run 03b_lod_compare.py
run 04_bake.py               # normal/AO/posição
run 05_maps.py               # basecolor/normal/ORM/FX
run 05b_maps_preview.py
run 06_rig.py                # armadura -> ngin_rig.blend
run 06b_rig_preview.py
run 07_weights.py            # pesos -> ngin_skinned.blend
run 07b_rom.py blender/ngin_skinned.blend LOD1
run 08_seat_setup.py         # escala + kart de referência + rig de controle IK -> ngin_seated.blend
run 09_anims.py              # animações + bake -> ngin_anim.blend
run 09c_collide.py           # interseções personagem x kart
run 09b_preview.py baked all 6 mp4
run 09d_seat_closeups.py     # close-ups mãos/volante, pés/assoalho, mochila/encosto
run 10_export.py             # GLBs + ngin_rig.json + ngin_prepared.blend
run 11_validate.py           # validação + reimportação
run 11b_view_check.py        # confere ngin_view.glb reimportado
run 12_finalize.py           # cria READY se a validação passou
