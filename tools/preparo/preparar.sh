#!/bin/bash
# Prepara (ou refaz, com --refazer) as partes HD tiradas do seu disco. Aceita --texto para rodar sem janela.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
PYTHONDONTWRITEBYTECODE=1 exec ./python/bin/python3 preparar.py "$@"
