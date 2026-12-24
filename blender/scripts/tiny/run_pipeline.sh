#!/usr/bin/env bash
# Pipeline completo e reproduzível do personagem Tiny Tiger a partir do GLB original.
#
# Uso:
#   bash blender/scripts/tiny/run_pipeline.sh                      # tudo, do GLB original (kart01 provisório)
#   bash blender/scripts/tiny/run_pipeline.sh 08                   # refaz só assento + animações + export + validação
#   bash blender/scripts/tiny/run_pipeline.sh 08 assets_hd/kart_tiny/runtime/kart_tiny_rig.json
#                                                                  # idem, sentando o Tiny no kart indicado
#   bash blender/scripts/tiny/run_pipeline.sh assets_hd/kart_tiny/runtime/kart_tiny_rig.json
#                                                                  # atalho: um caminho .json sozinho = etapa 08 com esse kart
#
# O kart é lido de <kart>_rig.json (wheels, steering_wheel, seat.hip_point, pedals) e a geometria de referência
# de <kart>_lod1.glb na mesma pasta. Sem argumento usa assets_hd/kart01/runtime/kart01_rig.json ("kart01 provisório").
# Variáveis opcionais: TINY_SCALE (escala do personagem, padrão 1.50), MP4=0 (pula os vídeos de conferência).
set -e
cd "$(dirname "$0")/../../.."
D=blender/scripts/tiny
B="blender -b --factory-startup --python"
FROM=${1:-01}
KART=${2:-}
if [[ "$FROM" == *.json ]]; then KART="$FROM"; FROM=08; fi
if [[ -n "$KART" && ! -f "$KART" ]]; then echo "kart_rig.json não encontrado: $KART" >&2; exit 2; fi
if [[ -n "$KART" ]]; then export KART_RIG_JSON="$(realpath "$KART")"; fi
rm -f assets_hd/tiny/runtime/READY            # READY só volta no fim, se a validação passar
run() { n=${1%%_*}; n=${n:0:2}; if [[ "$n" < "$FROM" ]]; then return; fi; echo "=== $1 ${*:2}"; $B $D/$1 -- "${@:2}" 2>&1 | grep -E "^(Trace|  File|[A-Za-z]+Error|Error|ERRORS|MAX|COLL|KART|CALIB|SEAT|REST|GLB|FINAL|REIMPORT|VIEW)" || true; }
run 01_inspect.py            # inspeção do original + extração da textura
run 02_clean.py              # solda/limpeza -> tiny_master.blend
run 02c_measure.py           # vistas com grade métrica (medidas das articulações)
run 03_lods.py               # LOD0..3 -> tiny_lods.blend
run 03b_lod_compare.py
run 04_bake.py               # normal/AO/posição
run 05_maps.py               # basecolor/normal/ORM/FX
run 05b_maps_preview.py
run 06_rig.py                # armadura -> tiny_rig.blend
run 06b_rig_preview.py
run 07_weights.py            # pesos -> tiny_skinned.blend
run 07b_rom.py blender/tiny_skinned.blend LOD1
if [[ -n "$KART" ]]; then
  run 08_seat_setup.py "$KART_RIG_JSON"   # escala + kart de referência (JSON + GLB) + rig de controle IK -> tiny_seated.blend
else
  run 08_seat_setup.py
fi
run 09_anims.py              # animações + bake -> tiny_anim.blend
run 09c_collide.py           # interseções personagem x kart
run 09d_seat_closeups.py baked sit_idle 0
if [[ "${MP4:-1}" == "0" ]]; then run 09b_preview.py baked all 6; else run 09b_preview.py baked all 6 mp4; fi
run 10_export.py             # GLBs + tiny_rig.json + tiny_prepared.blend
run 11_validate.py           # validação + reimportação
run 11b_view_check.py        # confere tiny_view.glb reimportado
run 12_finalize.py           # cria READY se a validação passou
