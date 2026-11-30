#!/usr/bin/env python3
"""Check each line start in lines.TABLE against the separated vocal: the onset is where the vocal's 5 ms RMS
first climbs through (floor + 12 dB) after having been near the floor. Prints table time, measured onset, diff."""
import os, sys
import numpy as np
from scipy.io import wavfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lines
sr, x = wavfile.read('work/audio/vocals22k.wav'); x = x.astype(np.float32) / 32768
H = 110
n = len(x) // H
rms = np.sqrt((x[:n * H].reshape(n, H) ** 2).mean(1) + 1e-12)
db = 20 * np.log10(rms + 1e-9)
k = 5; db = np.convolve(db, np.ones(k) / k, 'same')
T = np.arange(n) * H / sr
peak = np.percentile(db, 99)
for key, ln, sl, v, t0, t1, h in lines.TABLE:
    w = (T > t0 - 0.9) & (T < t0 + 0.6)
    seg, ts = db[w], T[w]
    # last quiet point before t0+0.3
    thr = peak - 30
    above = seg > thr
    # find rising crossings
    cr = [ts[i] for i in range(1, len(seg)) if above[i] and not above[i - 1]]
    best = min(cr, key=lambda c: abs(c - t0)) if cr else None
    lvl_before = db[(T > t0 - 0.25) & (T < t0 - 0.05)].mean() - peak
    lvl_after = db[(T > t0 + 0.02) & (T < t0 + 0.2)].mean() - peak
    print('%-4s %s %7.2f  onset %s  diff %s   level before %5.1f after %5.1f dB  all crossings %s' % (
        key, v, t0, '%7.2f' % best if best else '   -   ', '%+5.2f' % (best - t0) if best else '  -  ', lvl_before, lvl_after,
        ' '.join('%.2f' % c for c in cr)))
