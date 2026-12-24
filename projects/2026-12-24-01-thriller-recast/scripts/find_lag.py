#!/usr/bin/env python3
"""find_lag.py NAME GEN.mp4  ->  prints how many frames the generated clip runs behind its upload clip.

Compares small luma pictures of every source frame of the segment with the generated frames at lags -3..7 and
takes the lag with the smallest mean difference (the picture mean is removed, so a brightness shift does not
count). Mixed transition frames are left out. The whole picture is compared: the replaced person is a small
part of it and moves the same way anyway."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from composite import find_lag  # noqa: E402
from segments import BLENDS, seg  # noqa: E402
from vlib import H, SRC, W, probe, read_yuv  # noqa: E402

name, gen = sys.argv[1], sys.argv[2]
_, first, last, pad = seg(name)
Yo = read_yuv(SRC, first, last)[0]
gi = probe(gen)
Yg = read_yuv(gen, scale=None if (gi['width'], gi['height']) == (W, H) else (W, H))[0]
trust = [np.ones((H, W), bool)] * len(Yo)
lag, scores, win = find_lag(Yo, Yg, trust, pad, [(first + i) in BLENDS for i in range(len(Yo))])
print(lag)
print(scores, win, file=sys.stderr)
