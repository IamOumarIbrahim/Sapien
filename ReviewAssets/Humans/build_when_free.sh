#!/bin/bash
cd ~/Sapien
while pgrep -f "Binaries/Linux/UnrealEditor.*Sapien.uproject" >/dev/null; do sleep 10; done
rm -f Prehistoric/Binaries/Linux/libUnrealEditor-Sapien-*.so
~/UnrealEngine/Engine/Build/BatchFiles/Linux/Build.sh SapienEditor Linux Development $PWD/Prehistoric/Sapien.uproject -waitmutex
echo BUILD_RC=$?
