#!/bin/bash
# Compila o executável do pacote público (Linux, 32 bits, glibc 2.38 ou mais nova) em source/build-publico.
set -euo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"; F="-m32 -include $R/tools/compat/glibc_math.h -ffile-prefix-map=$R=."
cmake -S "$R/source" -B "$R/source/build-publico" -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_C_FLAGS="$F" -DCMAKE_EXE_LINKER_FLAGS="-m32"
cmake --build "$R/source/build-publico" -j"$(nproc)"
objdump -T "$R/source/build-publico/ctr_native" | grep -o 'GLIBC_[0-9.]*' | sort -Vu | tail -1
