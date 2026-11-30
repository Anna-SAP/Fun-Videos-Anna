#!/bin/bash
# pv.sh OUT.jpg T1,T2,...  -> render previews and tile them
cd "$(dirname "$0")/.."
python3 scripts/render.py --preview "$2" | tr '\n' ' '
files=""
for t in $(echo "$2" | tr ',' ' '); do files="$files work/preview/p_$(printf '%07.2f' $t).jpg"; done
python3 scripts/sheet.py "$1" ${3:-4} ${4:-480} $files
