#!/usr/bin/env bash
# Pipeline completo e reproduzível do personagem Dingodile a partir do GLB original.
#
# Uso:  bash blender/scripts/dingo/run_pipeline.sh [etapa_inicial] [kart_rig.json]
#   etapa_inicial : 01 (padrão, refaz tudo) ... 12.  Use 08 para refazer SÓ assento + animações + exports.
#   kart_rig.json : kart em que o piloto senta (mesmas chaves do kart01_rig.json). O GLB <prefixo>_lod1.glb
#                   do mesmo diretório é usado como geometria de referência.
#                   Padrão: assets_hd/kart_dingo/runtime/kart_dingo_rig.json se ele e o READY existirem;
#                   senão assets_hd/kart01/runtime/kart01_rig.json ("kart01 provisório").
#
# Exemplo:
#   bash blender/scripts/dingo/run_pipeline.sh 08 assets_hd/kart_dingo/runtime/kart_dingo_rig.json
#
# Ajustes finos opcionais por variável de ambiente (etapas 08/09): CHAR_SCALE (1.70), PEL_DY (-0.04), PEL_DZ (0.02),
# FOOT_X (0.175), FOOT_YAW (14), FOOT_PITCH (0), LEG_EXT (0.96), TAIL_WP (pontos de passagem da cauda sentada).
# MP4=1 gera também os mp4 dos clipes (lento).
set -e
cd "$(dirname "$0")/../../.."
D=blender/scripts/dingo
B="blender -b --factory-startup --python"
FROM=${1:-01}
if [ -n "$2" ]; then
  [ -f "$2" ] || { echo "kart_rig.json não encontrado: $2"; exit 1; }
  export KART_RIG="$(realpath "$2")"
fi
echo "kart: ${KART_RIG:-padrão (kart_dingo se pronto; senão kart01 provisório)}"
rm -f assets_hd/dingo/runtime/READY
run() { n=${1%%_*}; n=${n:0:2}; if [[ "$n" < "$FROM" ]]; then return; fi; echo "=== $1 ${*:2}"; $B $D/$1 -- "${@:2}" 2>&1 | grep -E "^(Trace|  File|[A-Za-z]+Error|Error|ERRORS|MAX|DEPTH|KART|REST|GLB|FINAL|SEAT|REIMPORT)" | cut -c1-400 || true; }
run 01_inspect.py            # inspeção do original + extração da textura
run 02_clean.py              # solda/limpeza -> dingo_master.blend
run 02c_measure.py           # vistas com grade para medir articulações
run 03_lods.py               # LOD0..3 -> dingo_lods.blend
run 03b_lod_compare.py
run 04_bake.py               # normal/AO/posição
run 05_maps.py               # basecolor/normal/ORM/FX
run 05b_maps_preview.py
run 06_rig.py                # armadura -> dingo_rig.blend
run 06b_rig_preview.py
run 07_weights.py            # pesos -> dingo_skinned.blend
run 07b_rom.py blender/dingo_skinned.blend LOD1
run 08_seat_setup.py         # escala + kart de referência + rig de controle IK -> dingo_seated.blend
run 09_anims.py              # animações + bake -> dingo_anim.blend
run 09c_collide.py           # interseções personagem x kart
run 09b_preview.py baked all 6 ${MP4:+mp4}
run 09d_seat_closeups.py baked sit_idle 0   # closes da pose sentada (mãos, pés, quadril, cauda)
run 10_export.py             # GLBs + dingo_rig.json + dingo_prepared.blend
run 11_validate.py           # validação + reimportação
run 11b_view_check.py        # confere dingo_view.glb reimportado
run 12_finalize.py           # cria READY se a validação passou
