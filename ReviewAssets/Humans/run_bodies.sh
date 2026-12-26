#!/bin/bash
# rebuild clay bodies: ./run_bodies.sh "Man:1 Woman:1"
cd "$(dirname "$0")"
for wt in $1; do w=${wt%:*}; t=${wt#*:}; blender -b --python-exit-code 1 --python build_variants.py -- $w $t quick > Clay/${w}_T$t.log 2>&1; echo "$w T$t rc=$?"; done
echo BODIES_DONE
