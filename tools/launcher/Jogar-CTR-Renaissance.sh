#!/bin/bash
# Crash Team Racer Renaissance — lançador. Dê dois cliques neste arquivo (ou no atalho .desktop).
cd "$(dirname "$(readlink -f "$0")")" || exit 1
avisar() {
  if command -v zenity >/dev/null 2>&1; then zenity --error --title="Crash Team Racer Renaissance" --text="$1" 2>/dev/null
  elif command -v kdialog >/dev/null 2>&1; then kdialog --error "$1" 2>/dev/null
  else echo "$1"; fi
}
if [ ! -f assets/ctr-u.bin ]; then
  # procura a imagem do disco em lugares comuns e cria um atalho (não copia nem altera o original)
  for c in "$HOME/Downloads/ctr-native-master/build/assets/ctr-u.bin" "$HOME/Downloads/ctr-native-master/assets/ctr-u.bin" "$HOME/Downloads/ctr-u.bin" "$HOME/ctr-u.bin"; do
    if [ -f "$c" ]; then ln -s "$c" assets/ctr-u.bin; break; fi
  done
fi
if [ ! -f assets/ctr-u.bin ]; then
  avisar "Falta a imagem do disco.\n\nCopie o arquivo ctr-u.bin (seu disco original de Crash Team Racing, NTSC-U) para a pasta:\n$(pwd)/assets"
  exit 1
fi
# Som: o jogo é de 32 bits. Se o sistema não tem o PulseAudio de 32 bits, usa o que vem na pasta som32.
tem_pulse32() {
  local d
  for d in /usr/lib/i386-linux-gnu /lib/i386-linux-gnu /usr/lib32 /usr/lib; do
    [ -e "$d/libpulse.so.0" ] && [ "$(head -c 5 "$d/libpulse.so.0" | od -An -tu1 | awk '{print $5}')" = 1 ] && return 0
  done
  return 1
}
if [ -d som32 ] && ! tem_pulse32; then
  export LD_LIBRARY_PATH="$PWD/som32${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
# Primeira vez no pacote público: faz as partes HD a partir do disco do jogador.
if [ $# -eq 0 ] && [ -x preparo/preparar.sh ] && [ ! -f assets_hd/.preparado ]; then
  ./preparo/preparar.sh; [ $? -eq 1 ] && exit 0
fi
exec ./ctr_native "$@"
