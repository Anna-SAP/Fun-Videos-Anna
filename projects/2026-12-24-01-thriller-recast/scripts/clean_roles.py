#!/usr/bin/env python3
"""clean_roles.py IN.roles.npz OUT.roles.npz [--range A-B]

Tidy the woman / man masks frame by frame (vlib.clean_pair): stray specks dropped, pinholes filled, no pixel
claimed by both. Frames outside --range are copied unchanged. Prints what changed.

Only for tracked masks (seg_sam2.py), which do not overlap to begin with. The per-frame detector's masks do
overlap where the two people touch, and this would hand all of the shared area to the man."""
import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vlib import clean_pair, pack, unpack  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('src')
ap.add_argument('dst')
ap.add_argument('--range')
a = ap.parse_args()
r = dict(np.load(a.src))
n = len(r['woman'])
lo, hi = (0, n - 1) if not a.range else map(int, a.range.split('-'))
W, M = r['woman'].copy(), r['man'].copy()
changed = moved = 0
worst = (0, None)
for f in range(lo, hi + 1):
    w, m = unpack(W[f]), unpack(M[f])
    w2, m2 = clean_pair(w, m)
    d = int((w2 != w).sum() + (m2 != m).sum())
    if d:
        changed += 1
        moved += d
        if d > worst[0]:
            worst = (d, f)
        W[f], M[f] = pack(w2), pack(m2)
r['woman'], r['man'] = W, M
np.savez_compressed(a.dst, **r)
print(f'{a.dst}: frames {lo}..{hi}: {changed} frames changed, {moved} mask pixels in all, most in frame {worst[1]} ({worst[0]} px)')
