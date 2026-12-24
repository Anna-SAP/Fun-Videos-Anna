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
mkdir -p work/gen work/comp
[ "$GEN" -ef "work/gen/$NAME.mp4" ] || cp "$GEN" "work/gen/$NAME.mp4"
python3 scripts/seg_persons.py "work/gen/$NAME.mp4" "work/gen/$NAME" --model work/models/yolo11x-seg.pt --imgsz 960 | tail -n 1
LAG=$(python3 scripts/find_lag.py "$NAME" "work/gen/$NAME.mp4")
echo "lag $LAG"
python3 scripts/assign_roles.py "work/gen/$NAME" --like work/seg/src.roles.npz --first "$FIRST" --last "$LAST" --lag "$LAG" | tail -n 1
if [ "$FINE" = "--fine" ]; then
  python3 scripts/seg_sam2.py "work/gen/$NAME.mp4" "work/gen/$NAME.roles.npz" "work/gen/$NAME.roles.npz" \
      --first "$FIRST" --lag "$LAG" --range "$FIRST-$LAST" --model work/models/sam2.1_t.pt | grep '^{' | cut -c1-200
fi
python3 scripts/composite.py "$NAME" "work/gen/$NAME.mp4" --lag "$LAG" | grep -v '^  fit\|^  comp'
NEXT=$(python3 -c "
import sys; sys.path.insert(0,'scripts'); from segments import SEGMENTS
n=[s[0] for s in SEGMENTS]; i=n.index('$NAME'); print(n[i+1] if i+1<len(n) else '')")
[ -z "$NEXT" ] || python3 scripts/chain.py "$NEXT"
