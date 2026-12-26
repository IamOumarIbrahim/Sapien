#!/bin/sh
# waits for running game shots, then builds SapienEditor
while pgrep -f "^[^ ]*UnrealEditor .*Sapien.uproject" >/dev/null || pgrep -f "^[^ ]*(bash|sh) .*BatchFiles/Linux/Build.sh" >/dev/null; do sleep 5; done
cd /home/oumar/Sapien/Prehistoric && rm -f Binaries/Linux/libUnrealEditor-Sapien-*.so
/home/oumar/UnrealEngine/Engine/Build/BatchFiles/Linux/Build.sh SapienEditor Linux Development $PWD/Sapien.uproject -waitmutex > /tmp/items_build.log 2>&1
echo "DONE $?" >> /tmp/items_build.log
