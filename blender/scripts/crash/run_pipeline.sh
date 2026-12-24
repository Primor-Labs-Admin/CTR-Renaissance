#!/usr/bin/env bash
# Pipeline completo e reproduzível do personagem Crash a partir do GLB original.
# Uso: bash blender/scripts/crash/run_pipeline.sh [etapa_inicial]   (ex.: 08 para refazer só assento+animações+exports)
set -e
cd "$(dirname "$0")/../../.."
D=blender/scripts/crash
B="blender -b --factory-startup --python"
FROM=${1:-01}
run() { n=${1%%_*}; if [[ "$n" < "$FROM" ]]; then return; fi; echo "=== $1 ${*:2}"; $B $D/$1 -- "${@:2}" 2>&1 | grep -E "^(Trace|  File|[A-Za-z]+Error|Error|ERRORS|MAX|COLL|KART|REST|GLB|FINAL)" || true; }
run 01_inspect.py            # inspeção do original + extração da textura
run 02_clean.py              # solda/limpeza -> crash_master.blend
run 02b_closeups.py
run 03_lods.py               # LOD0..3 -> crash_lods.blend
run 03b_lod_compare.py
run 04_bake.py               # normal/AO/posição
run 05_maps.py               # basecolor/normal/ORM/FX
run 05b_maps_preview.py
run 06_rig.py                # armadura -> crash_rig.blend
run 06b_rig_preview.py
run 07_weights.py            # pesos -> crash_skinned.blend
run 07b_rom.py blender/crash_skinned.blend LOD1
run 08_seat_setup.py         # escala + kart de referência + rig de controle IK -> crash_seated.blend
run 09_anims.py              # animações + bake -> crash_anim.blend
run 09c_collide.py           # interseções personagem x kart
run 09b_preview.py baked all 6 mp4
run 10_export.py             # GLBs + crash_rig.json + crash_prepared.blend
run 11_validate.py           # validação + reimportação
run 11b_view_check.py        # confere crash_view.glb reimportado
run 12_finalize.py           # cria READY se a validação passou
