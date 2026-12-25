#!/usr/bin/env bash
# Rebuilds the tree assets and weather materials from scratch.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
UE="${UE_ROOT:-$HOME/UnrealEngine}"
rm -rf "$ROOT/Content/Environment/Trees" "$ROOT/Content/Environment/Weather"
"$UE/Engine/Binaries/Linux/UnrealEditor" "$ROOT/Sapien.uproject" -ExecutePythonScript="$ROOT/ArtSource/WorldFX/build_world_fx_ue.py" \
  -RenderOffscreen -unattended -nosplash -nop4 -nosound > /tmp/sapien_fx.log 2>&1 || true
grep -E "SAPIEN_|LogPython: Error|Failed to compile|error:|Assertion failed|Traceback" /tmp/sapien_fx.log | cut -c1-300 | head -40
