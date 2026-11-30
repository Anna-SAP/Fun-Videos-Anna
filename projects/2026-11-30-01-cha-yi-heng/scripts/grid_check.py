#!/usr/bin/env python3
"""Verify the stated beat grid (92.00 BPM, bar 1 beat 1 at 0.085 s) against onset energy.
  grid_check.py MONO22K.wav
Prints the best-fit BPM / phase from a comb search around the stated values, and per-section drift."""
import sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import stft
sr, x = wavfile.read(sys.argv[1]); x = x.astype(np.float32) / 32768
f, t, Z = stft(x, sr, nperseg=1024, noverlap=1024 - 128)   # hop 5.8 ms
M = np.log1p(40 * np.abs(Z))
flux = np.maximum(0, np.diff(M, axis=1)).sum(0); tt = t[1:]
lo = np.maximum(0, np.diff(M[f < 150], axis=1)).sum(0)
def score(env, bpm, ph, t0=0, t1=1e9):
    beat = 60 / bpm
    n = np.arange(0, int((tt[-1] - ph) / beat))
    bt = ph + n * beat; bt = bt[(bt >= t0) & (bt < t1)]
    return np.interp(bt, tt, env).mean()
best = max(((score(lo, b, p), b, p) for b in np.arange(91.8, 92.2, 0.005) for p in np.arange(0.0, 0.653, 0.004)))
print('low-band comb best: bpm %.3f phase %.3f s  (score %.2f; stated 92.000 / 0.085 -> %.2f)' % (best[1], best[2], best[0], score(lo, 92, .085)))
best = max(((score(flux, b, p), b, p) for b in np.arange(91.8, 92.2, 0.005) for p in np.arange(0.0, 0.653, 0.004)))
print('full-band comb best: bpm %.3f phase %.3f s' % (best[1], best[2]))
beat = 60 / 92
for a, b in [(28, 70), (70, 112), (112, 154), (154, 190), (198, 237)]:
    bp = max(((score(lo, 92, p, a, b), p) for p in np.arange(-0.1, 0.3, 0.002)))
    print('section %3d-%3d s: best phase %.3f s' % (a, b, bp[1]))
