#!/bin/sh
# shot.sh name [extra -Sapien... args]  -> Saved/Views/name.png
N=$1; shift
i=0; while pgrep -f "^[^ ]*UnrealEditor(-Cmd)? .*Sapien.uproject" >/dev/null && [ $i -lt 60 ]; do sleep 5; i=$((i+1)); done   # one GPU user at a time
rm -f /home/oumar/Sapien/Prehistoric/Saved/Views/$N.png
timeout 400 /home/oumar/UnrealEngine/Engine/Binaries/Linux/UnrealEditor /home/oumar/Sapien/Prehistoric/Sapien.uproject -game -windowed -ResX=1600 -ResY=900 -nosound -unattended -SapienView=$N -SapienWait=25 "$@" > /tmp/shot_$N.log 2>&1
ls /home/oumar/Sapien/Prehistoric/Saved/Views/$N.png
