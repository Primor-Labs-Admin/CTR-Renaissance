#!/bin/bash
# Espera a placa de vídeo ficar livre: outro projeto mede FPS nela e segura /tmp/presto-furioso-gpu.lock.
# Só observa a trava (nunca cria, apaga ou encerra nada). Ocupada = flock preso ou PID vivo escrito no arquivo.
L=/tmp/presto-furioso-gpu.lock
ocupada() {
  [ -e "$L" ] || return 1
  if [ -f "$L" ]; then
    flock -n -s "$L" true 2>/dev/null || return 0
    p="$(grep -oE '[0-9]{2,}' "$L" 2>/dev/null | head -1)"; [ -n "$p" ] && [ -d "/proc/$p" ] && return 0
    return 1
  fi
  return 0
}
while ocupada; do sleep 5; done
