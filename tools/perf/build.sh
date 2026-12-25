#!/bin/sh
cd "$(dirname "$0")/../../Prehistoric"
rm -f Binaries/Linux/libUnrealEditor-Sapien-*.so
exec ~/UnrealEngine/Engine/Build/BatchFiles/Linux/Build.sh SapienEditor Linux Development "$PWD/Sapien.uproject" -waitmutex
