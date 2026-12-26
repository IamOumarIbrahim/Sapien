set -e
cd "$(dirname "$0")"
blender -b --python-exit-code 1 --python build_fp_consume.py > build.log 2>&1
grep -E "CHECK|BUILD" build.log
blender -b --python-exit-code 1 --python joints.py 2>&1 | grep -E "^ROM|Error"
blender -b --python-exit-code 1 --python review.py > review.log 2>&1
python3 sheets.py
