#!/bin/bash
# Monta a pasta "preparo" do pacote público: Python portátil, ampliador, ferramentas e licenças.
# Uso: montar.sh <destino> <python portátil já com numpy, opencv, scipy e pillow>
set -euo pipefail
R="$(cd "$(dirname "$0")/../.." && pwd)"; O="$1"; PY="$2"; F="$O/ferramentas"
mkdir -p "$F/tools/texpack" "$F/tools/cenario" "$F/local_data/realesrgan/models" "$F/assets_src/font_bangers" "$O/lib64" "$O/licencas"
cp "$R"/tools/preparo/{preparar.py,preparar.sh,ampliador.py,quadros.py,ffmpeg,prova.png} "$O/"
cp "$R"/tools/texpack/{ampliar,icones}.py "$F/tools/texpack/"; cp "$R"/tools/cenario/{ladrilhos,reconstruir}.py "$F/tools/cenario/"
printf '#!/bin/sh\nexit 0\n' > "$F/tools/gpu_livre.sh"; chmod +x "$F/tools/gpu_livre.sh"
E="$R/local_data/realesrgan"; cp "$E/realesrgan-ncnn-vulkan" "$F/local_data/realesrgan/realesrgan-ncnn-vulkan.bin"
cp "$E"/models/realesrgan-x4plus{,-anime}.{bin,param} "$F/local_data/realesrgan/models/"
cp -L /usr/lib/x86_64-linux-gnu/{libvulkan.so.1,libgomp.so.1} "$O/lib64/"
cp "$R"/tools/preparo/licencas/* "$O/licencas/"
cp -r "$PY" "$O/python"
cd "$O/python"; rm -rf share include lib/pkgconfig lib/python3.12/{test,idlelib,ensurepip,turtledemo,lib2to3} lib/python3.12/site-packages/{pip,pip-*,scipy/*/tests,numpy/*/tests} bin/{pip*,idle*,2to3*,pydoc*,python3*-config,f2py*,numpy-config}
find . -name __pycache__ -prune -exec rm -rf {} +
