#!/bin/sh
# import.sh Flint,BerryBush
cd "$(dirname "$0")"
SAPIEN_ITEMS="$1" timeout 580 /home/oumar/UnrealEngine/Engine/Binaries/Linux/UnrealEditor-Cmd /home/oumar/Sapien/Prehistoric/Sapien.uproject -NullRHI -nosound -unattended -nop4 -ExecutePythonScript="$PWD/import_items_ue.py" > /tmp/imp.log 2>&1
echo "exit $?"; grep -E 'SAPIEN_IMPORT|LogPython: Error' /tmp/imp.log | cut -c30-300
