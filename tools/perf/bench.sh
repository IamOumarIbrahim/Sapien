#!/bin/sh
# Usage: tools/perf/bench.sh <label> [extra engine args]
P="$(cd "$(dirname "$0")/../../Prehistoric" && pwd)"
LABEL="$1"; shift
rm -rf "$P/Saved/Benchmark/$LABEL"
timeout 580 ~/UnrealEngine/Engine/Binaries/Linux/UnrealEditor "$P/Sapien.uproject" -game -windowed -ResX=1600 -ResY=900 \
  -nosound -unattended -SapienBenchmark -BenchLabel="$LABEL" -abslog="/tmp/bench_$LABEL.log" "$@" >/dev/null 2>&1
echo "exit $?"
cat "$P/Saved/Benchmark/$LABEL/results.csv"
