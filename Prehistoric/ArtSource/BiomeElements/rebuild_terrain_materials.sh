#!/usr/bin/env bash
# Removes the two terrain materials and builds them again (they cannot be rewritten while loaded).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
UE="${UE_ROOT:-$HOME/UnrealEngine}"
rm -f "$ROOT/Content/Environment/Materials/M_Terrain_BiomeBlend.uasset" "$ROOT/Content/Environment/Materials/M_Terrain_Water.uasset"
"$UE/Engine/Binaries/Linux/UnrealEditor-Cmd" "$ROOT/Sapien.uproject" -run=pythonscript \
  -script="$ROOT/ArtSource/BiomeElements/build_terrain_materials_ue.py" -AllowCommandletRendering -RenderOffscreen -unattended -nosplash > /tmp/sapien_mat.log 2>&1 || true
grep -E "TERRAIN_MATERIALS_OK|LogPython: Error|Failed to compile|error:|Assertion failed" /tmp/sapien_mat.log | head -20
