#!/bin/bash
# Compila o executável do pacote público (Linux, 32 bits, glibc 2.38 ou mais nova) em source/build-publico.
# LIB32=<pasta>: bibliotecas de desenvolvimento de 32 bits (libX11.so, libXext.so...) fora das pastas do sistema.
set -euo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"; B="$R/source/build-publico"; L="${LIB32:+ -L$LIB32}"
F="-m32 -include $R/tools/compat/glibc_math.h -ffile-prefix-map=$R=."
cmake -S "$R/source" -B "$B" -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_C_FLAGS="$F" -DCMAKE_EXE_LINKER_FLAGS="-m32$L" ${LIB32:+-DCMAKE_LIBRARY_PATH="$LIB32"}
grep -q '^#define SDL_VIDEO_DRIVER_X11 1' -r "$B" --include=SDL_build_config.h || { echo "ERRO: a SDL ficou sem X11; faltam as bibliotecas de 32 bits (veja LIB32)"; exit 1; }
cmake --build "$B" -j"$(nproc)"
objdump -T "$B/ctr_native" | grep -o 'GLIBC_[0-9.]*' | sort -Vu | tail -1
