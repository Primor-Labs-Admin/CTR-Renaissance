#!/bin/bash
# Monta o pacote jogável em builds/CTR-Renaissance-<VERSAO>-linux/ (VERSAO=R07 por padrão) (sem imagem de disco, sem saves).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/builds/CTR-Renaissance-${VERSAO:-R07}-linux"
# pasta de compilação: BUILD=... ou a do Ubuntu, se existir (source/build é a antiga, do CachyOS)
BUILD="${BUILD:-$ROOT/source/build-ubuntu}"
[ -x "$BUILD/ctr_native" ] || BUILD="$ROOT/source/build"
[ -x "$BUILD/ctr_native" ] || { echo "compile primeiro (ctr_native)"; exit 1; }
echo "compilação: $BUILD"
# o que é do jogador (saves, configuração, ligação com o disco) atravessa a atualização do pacote
KEEP="$(mktemp -d "$ROOT/builds/.jogador.XXXXXX")"
for f in memcards renaissance.ini assets/ctr-u.bin; do
  if [ -e "$OUT/$f" ] || [ -L "$OUT/$f" ]; then mkdir -p "$KEEP/$(dirname "$f")"; mv "$OUT/$f" "$KEEP/$f"; fi
done
rm -rf "$OUT"
mkdir -p "$OUT/assets" "$OUT/assets_hd"
cp "$BUILD/ctr_native" "$OUT/"
strip --strip-debug "$OUT/ctr_native"   # tira os dados de depuração, que guardam o caminho da pasta de quem compilou
# entra todo conjunto HD que o pipeline marcou como pronto (arquivo READY)
for dir in "$ROOT"/assets_hd/*/; do
  d="$(basename "$dir")"
  [ -f "$dir/runtime/READY" ] || { echo "fora do pacote (sem READY): $d"; continue; }
  mkdir -p "$OUT/assets_hd/$d"
  cp -r "$dir/runtime" "$OUT/assets_hd/$d/"
  cp -r "$dir/textures" "$OUT/assets_hd/$d/"
  rm -f "$OUT/assets_hd/$d/runtime/${d}_view.glb"   # só para visualização no Blender
  echo "no pacote: $d"
done
# cenários HD reconstruídos (cena.bin por pista) e props originais (escuna, cápsula, marcos...)
if [ -d "$ROOT/assets_hd/cenarios" ]; then cp -r "$ROOT/assets_hd/cenarios" "$OUT/assets_hd/"; echo "no pacote: cenarios"; fi
# pacote de texturas HD do cenário (gerado da cópia do jogo de quem joga)
if [ -f "$ROOT/assets_hd/texturas/indice.txt" ]; then cp -r "$ROOT/assets_hd/texturas" "$OUT/assets_hd/"; echo "no pacote: texturas"; fi
# ícones, letras e retratos HD (tools/texpack/icones.py)
if [ -d "$ROOT/assets_hd/icones" ]; then cp -r "$ROOT/assets_hd/icones" "$OUT/assets_hd/"; echo "no pacote: icones"; fi
# personagens das cenas (abertura e título), prévias das pistas e telas de abertura
for d in atores videos telas; do
  if [ -d "$ROOT/assets_hd/$d" ]; then cp -r "$ROOT/assets_hd/$d" "$OUT/assets_hd/"; echo "no pacote: $d"; fi
done
# bibliotecas/arquivos que a build original coloca ao lado do executável
find "$BUILD" -maxdepth 1 -type f \( -name '*.so*' -o -name '*.txt' -o -name '*.md' \) ! -name 'CMakeCache.txt' ! -name 'compile_commands*' ! -name 'renaissance.ini' -exec cp {} "$OUT/" \; 2>/dev/null || true
cp "$ROOT/tools/launcher/Jogar-CTR-Renaissance.sh" "$OUT/"
cp "$ROOT/tools/launcher/CTR-Renaissance.desktop" "$OUT/"
cp -r "$ROOT/tools/launcher/som32" "$OUT/"   # PulseAudio de 32 bits, para sistemas que só têm o de 64
cp "$ROOT/tools/launcher/LEIA-ME.txt" "$OUT/"
chmod +x "$OUT/Jogar-CTR-Renaissance.sh" "$OUT/CTR-Renaissance.desktop" "$OUT/ctr_native"
cat > "$OUT/assets/COLOQUE-AQUI-ctr-u.bin.txt" <<'T'
Copie para esta pasta a imagem do SEU disco original de Crash Team Racing (NTSC-U),
com o nome ctr-u.bin. Ela não é distribuída com este pacote.
T
( cd "$OUT" && find . -type f ! -name MANIFESTO.sha256 -print0 | sort -z | xargs -0 sha256sum > MANIFESTO.sha256 )
cp -a "$KEEP/." "$OUT/"; rm -rf "$KEEP"
chmod 755 "$OUT"   # a pasta temporária acima é fechada (700) e passaria isso adiante
du -sh "$OUT"; find "$OUT" \( -iname '*.bin' ! -name cena.bin ! -name mundo.bin ! -name ctr-u.bin \) -o -iname '*.mcd' -o -iname '*.ctrstates' | sed 's/^/ATENCAO arquivo proibido: /'
