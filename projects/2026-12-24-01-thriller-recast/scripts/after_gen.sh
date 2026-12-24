#!/bin/bash
# after_gen.sh NAME GEN.mp4 [--fine]
# Everything that happens to one generated segment once it has been downloaded:
#   people in the generated clip -> who is who (by overlap with the source's masks) -> composite onto the
#   source -> the link frame for the next segment.  --fine also tracks both people through every shot of the
#   generated clip (slow on a CPU: about 5 s per frame); without it the per-frame detector's masks are used.
set -euo pipefail
cd "$(dirname "$0")/.."
NAME=$1; GEN=$2; FINE=${3:-}
read -r FIRST LAST PAD <<<"$(python3 -c "
import sys; sys.path.insert(0,'scripts'); from segments import seg; n,f,l,p=seg('$NAME'); print(f,l,p)")"
G=${GEN_DIR:-work/gen}; C=${COMP_DIR:-work/comp}      # other folders for a dry run
export COMP_DIR="$C"
mkdir -p "$G" "$C"
[ "$GEN" -ef "$G/$NAME.mp4" ] || cp "$GEN" "$G/$NAME.mp4"
python3 scripts/seg_persons.py "$G/$NAME.mp4" "$G/$NAME" --model work/models/yolo11x-seg.pt --imgsz 960 | tail -n 1
LAG=$(python3 scripts/find_lag.py "$NAME" "$G/$NAME.mp4" 2>/dev/null)
echo "lag $LAG"
python3 scripts/assign_roles.py "$G/$NAME" --like work/seg/src.roles.npz --first "$FIRST" --last "$LAST" --lag "$LAG" | tail -n 1
if [ "$FINE" = "--fine" ]; then
  python3 scripts/seg_sam2.py "$G/$NAME.mp4" "$G/$NAME.roles.npz" "$G/$NAME.roles.npz" \
      --first "$FIRST" --lag "$LAG" --range "$FIRST-$LAST" --model work/models/sam2.1_t.pt | grep '^{' | cut -c1-200
fi
python3 scripts/composite.py "$NAME" "$G/$NAME.mp4" --lag "$LAG" --out "$C" | grep -v '^  fit\|^  comp'
NEXT=$(python3 -c "
import sys; sys.path.insert(0,'scripts'); from segments import SEGMENTS
n=[s[0] for s in SEGMENTS]; i=n.index('$NAME'); print(n[i+1] if i+1<len(n) else '')")
[ -z "$NEXT" ] || python3 scripts/chain.py "$NEXT"
