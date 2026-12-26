#!/bin/sh
# Opens the model lab (see Source/Sapien/Lab/SapienModelLab.h). Extra flags are passed through.
exec /home/oumar/UnrealEngine/Engine/Binaries/Linux/UnrealEditor "$(dirname "$(realpath "$0")")/Sapien.uproject" \
  "/Engine/Maps/Entry?SapienLab?SapienPlay" -game -windowed -ResX=1600 -ResY=900 "$@"
