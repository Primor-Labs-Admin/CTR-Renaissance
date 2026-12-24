#!/bin/bash
# Mede o tempo de quadro (incluindo GPU, via glFinish) de uma volta idêntica em CLASSIC e em HD.
# Uso: tools/perf_compare.sh [LARGURAxALTURA] [pasta_de_saida]
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SIZE="${1:-1920x1080}"; OUT="${2:-/tmp/ctr-renaissance/perf}"; BIN="${BIN:-$ROOT/source/build-ubuntu}"
mkdir -p "$OUT"
for mode in classic hd; do
  rm -rf "$BIN/memcards"
  "$ROOT/tools/gpu_livre.sh"  # outro projeto pode estar medindo FPS
  ( cd "$BIN" && /usr/bin/time -f "%M" -o "$OUT/$mode.maxrss" ./ctr_native --ren-headless --ren-turbo --ren-mode $mode --ren-size $SIZE \
      --ren-script "$ROOT/tests/scripts/perf_volta.txt" --ren-timing "$OUT/$mode.timing" > "$OUT/$mode.log" 2>&1 )
  go=$(grep -a 'mark go' "$OUT/$mode.log" | sed 's/.*frame //')
  python3 - "$OUT/$mode.timing" "$go" "$mode" "$(cat $OUT/$mode.maxrss)" <<'P'
import sys
rows=[l.split() for l in open(sys.argv[1])]
go=int(sys.argv[2]); t=sorted(float(m) for f,m in rows if int(f)>go)
n=len(t); mean=sum(t)/n
pct=lambda p: t[min(n-1,int(n*p))]
print(f"{sys.argv[3]:8s} quadros={n} media={mean:.3f} ms ({1000/mean:.0f} fps sem limite) P50={pct(.5):.3f} P95={pct(.95):.3f} P99={pct(.99):.3f} max={t[-1]:.3f} ms  RAM pico={int(sys.argv[4])/1024:.0f} MiB")
P
  grep -a 'HD stats\|HD assets: total\|HD GPU' "$OUT/$mode.log" | sed 's/^/           /'
done
