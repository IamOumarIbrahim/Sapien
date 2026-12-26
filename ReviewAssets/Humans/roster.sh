#!/bin/bash
# tribes: name body top bottom skin   (tops/bottoms are indexed in dress.py)
cd "$(dirname "$0")"; rm -rf Tribes/Test
while read n b t p k; do
 blender -b --python-exit-code 1 --python dress.py -- $b $t $p $k $n final > /tmp/r_$n.log 2>&1 || echo "FAIL $n"
 grep -E "^DRESS|^WARN" /tmp/r_$n.log
done < <(grep -E "${ONLY:-.}" <<'L'
Highland_Man_A Man_T2 5 5 0
Highland_Man_B Man_T1 8 8 2
Highland_Woman_A Woman_T2 4 2 1
Highland_Woman_B Woman_T4 5 4 0
Temperate_Man_A Man_T1 2 2 1
Temperate_Man_B Man_T4 1 3 2
Temperate_Woman_A Woman_T4 0 0 1
Temperate_Woman_B Woman_T2 6 6 3
Coastal_Man_A Man_T4 3 1 3
Coastal_Man_B Man_T2 7 7 2
Coastal_Woman_A Woman_T3 3 4 3
Coastal_Woman_B Woman_T1 7 7 2
L
)
python3 sheet.py Tribes/roster.png front Tribes/*_*
python3 sheet.py Tribes/faces.png face Tribes/*_*
python3 sheet.py Tribes/poses.png pose Tribes/*_*
echo ROSTER_DONE
