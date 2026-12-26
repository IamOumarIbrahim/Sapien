#!/bin/sh
cd "$(dirname "$0")"
for n in stone fibre cord; do nice blender -b --python-exit-code 1 --python $n.py -- clay > /tmp/clay_$n.log 2>&1; echo "$n $?"; done
echo DONE
