#!/bin/bash
# Pacote público: builds/CTR-Renaissance-<versão>-linux e o .tar.gz. Uso: empacotar_publico.sh [versão]
# Leva só o que o projeto criou, mais a pasta "preparo", que faz no computador do jogador, com o disco dele, o que
# depende das imagens do jogo: texturas, ícones, cenários lvl00-02 e lvl04-16 e as prévias das pistas.
# PYPORTATIL = pasta do python-build-standalone já com numpy, opencv-python-headless, scipy e pillow.
set -euo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"; V="${1:-0.0.2}"; N="CTR-Renaissance-$V-linux"; O="$R/builds/$N"; H="$R/assets_hd"
E="$R/source/build-publico/ctr_native"; [ -x "$E" ] || { echo "rode antes tools/compilar_publico.sh"; exit 1; }
[ ! -e "$O" ] || { echo "já existe: $O (apague ou renomeie antes)"; exit 1; }
mkdir -p "$O/assets" "$O/assets_hd/cenarios/lvl03/tiles" "$O/assets_hd/icones" "$O/assets_hd/videos"
copia() { cp -al "$@" 2>/dev/null || cp -r "$@"; }   # ligação física quando dá: não ocupa disco
for d in coco cortex crash dingo ngin polar pura tiny kart01 kart_{coco,cortex,dingo,ngin,polar,pura,tiny}; do
  mkdir -p "$O/assets_hd/$d"; copia "$H/$d/runtime" "$H/$d/textures" "$O/assets_hd/$d/"; rm -f "$O/assets_hd/$d/runtime/${d}_view.glb"
done
copia "$H/atores" "$H/telas" "$O/assets_hd/"; copia "$H/cenarios/materiais" "$O/assets_hd/cenarios/"
for f in cena.bin ceu.png colisores.txt mundo.bin mundo; do copia "$H/cenarios/lvl03/$f" "$O/assets_hd/cenarios/lvl03/"; done
copia "$H"/cenarios/lvl03/tiles/120_* "$O/assets_hd/cenarios/lvl03/tiles/"      # linha de largada, pintada por programa
copia "$H/videos/lvl03.rmj" "$O/assets_hd/videos/"
while read -r i; do copia "$H/icones/$i" "$O/assets_hd/icones/"; done < "$R/tools/icones_publicos.txt"   # letras, botões e retratos do projeto
cp "$E" "$O/"; strip --strip-debug "$O/ctr_native"
cp "$R"/tools/launcher/{Jogar-CTR-Renaissance.sh,CTR-Renaissance.desktop} "$O/"; cp -r "$R/tools/launcher/som32" "$O/"
cp "$R/tools/launcher/LEIA-ME-publico.txt" "$O/LEIA-ME.txt"; cp "$R/source/LICENSE" "$R/source/THIRD_PARTY_NOTICES.md" "$O/"
cp "$R/assets_src/font/OFL.txt" "$O/OFL-LilitaOne.txt"; cp "$R/assets_src/font_bangers/OFL.txt" "$O/OFL-Bangers.txt"
"$R/tools/preparo/montar.sh" "$O/preparo" "${PYPORTATIL:-$R/local_data/pyportatil/python}"
echo 'Copie para esta pasta a imagem do SEU disco de Crash Team Racing (NTSC-U, SCUS-94426), com o nome ctr-u.bin.' > "$O/assets/COLOQUE-AQUI-ctr-u.bin.txt"
( cd "$O" && find . -type f ! -name MANIFESTO.sha256 -print0 | sort -z | xargs -0 sha256sum > MANIFESTO.sha256 )
[ -n "${SO_PASTA:-}" ] && exit 0   # para testar antes de compactar
cd "$R/builds"; tar --owner=0 --group=0 --numeric-owner -cf - "$N" | gzip -1 > "$N.tar.gz"; sha256sum "$N.tar.gz" | tee "$N.tar.gz.sha256"; ls -la "$N.tar.gz"
