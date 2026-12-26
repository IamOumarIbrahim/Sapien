cd "$(dirname "$0")"
for g in Man Woman; do for i in 0 1 2 3 4 5 6 7 8; do blender -b --python-exit-code 1 --python dress.py -- ${g}_T1 $i $i 1 ${g}_set$i clay > /tmp/d_${g}$i.log 2>&1 || { echo FAIL $g $i; grep -B8 -m3 Error /tmp/d_${g}$i.log; exit 1; }; grep -E "^DRESS|^WARN" /tmp/d_${g}$i.log; done; python3 sheet.py Attire/sheet_${g}.png front,back Attire/${g}_set*; done
