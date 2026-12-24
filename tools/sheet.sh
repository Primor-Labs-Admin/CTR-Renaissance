#!/bin/bash
# Uso: sheet.sh SAIDA.png COLUNAS LARGURA_CELULA img1.ppm img2.ppm ...
# Monta uma folha de contato com rotulos (nome do arquivo) a partir de capturas.
out="$1"; cols="$2"; cw="$3"; shift 3
tmp=$(mktemp -d /tmp/sheet.XXXXXX)
i=0
for f in "$@"; do
  [ -f "$f" ] || continue
  n=$(basename "${f%.*}")
  ffmpeg -v error -y -i "$f" -vf "scale=${cw}:-2,drawtext=text='${n}':x=6:y=6:fontsize=18:fontcolor=yellow:box=1:boxcolor=black@0.6" "$tmp/$(printf %04d $i).png"
  i=$((i+1))
done
[ $i -gt 0 ] || { echo "sem imagens"; exit 1; }
rows=$(( (i + cols - 1) / cols ))
ffmpeg -v error -y -framerate 1 -i "$tmp/%04d.png" -vf "tile=${cols}x${rows}" -frames:v 1 -update 1 "$out"
rm -rf "$tmp"
echo "$out ($i imagens)"
