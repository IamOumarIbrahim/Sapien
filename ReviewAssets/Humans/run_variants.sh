#!/bin/bash
# build all six clay bodies: ./run_variants.sh [quick]
cd "$(dirname "$0")"; mkdir -p Clay
for w in Man Woman; do for t in 1 2 3; do blender -b --python build_variants.py -- $w $t $1 > Clay/${w}_T$t.log 2>&1; echo "$w $t rc=$?"; done; done
echo DONE
