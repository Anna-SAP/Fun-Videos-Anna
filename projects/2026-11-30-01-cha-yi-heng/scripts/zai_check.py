#!/usr/bin/env python3
"""Who sings the two final 在? Compare both bursts (separated vocal) with reference passages:
band envelope (300 Hz - 10 kHz, 24 log bands), share of energy below 250 Hz, periodicity (autocorrelation)."""
import numpy as np
from scipy.io import wavfile
from scipy.signal import stft, correlate
sr, v = wavfile.read('work/audio/vocals.wav'); v = v.astype(np.float32).mean(1) / 32768
def seg(a, b): return v[int(a * sr):int(b * sr)]
def feat(s):
    f, t, Z = stft(s, sr, nperseg=4096, noverlap=3072); P = (np.abs(Z) ** 2).mean(1)
    bands = np.geomspace(300, 10000, 25)
    e = 10 * np.log10(np.array([P[(f >= bands[i]) & (f < bands[i + 1])].mean() for i in range(24)]) + 1e-14)
    low = P[(f > 70) & (f < 250)].sum() / P[(f > 70)].sum()
    w = s[:int(.35 * sr)] - s[:int(.35 * sr)].mean(); ac = correlate(w, w, 'full')[len(w) - 1:]; ac /= ac[0] + 1e-12
    lo, hi = int(sr / 600), int(sr / 70); j = lo + ac[lo:hi].argmax()
    return e, low, ac[j], sr / j
S = {'zai #1 241.36-241.95': (241.36, 241.95), 'zai #2 244.58-244.95': (244.58, 244.95), 'breathy female 237.47-238.0': (237.47, 238.0),
     'female verse 1 (29.1-31.0)': (29.1, 31.0), 'female chorus (100.8-104)': (100.8, 104.0), 'male verse 3 (112-115)': (112.0, 115.0),
     'male verse 3 (116.2-119.5)': (116.2, 119.5)}
F = {k: feat(seg(*ab)) for k, ab in S.items()}
for ref in ('zai #1 241.36-241.95', 'zai #2 244.58-244.95'):
    print('envelope correlation with', ref)
    for k, (e, low, pk, hz) in F.items():
        r = np.corrcoef(e, F[ref][0])[0, 1]
        print('   %-30s r = %.2f   energy below 250 Hz %4.1f%%   periodicity %.2f (at %.0f Hz)' % (k, r, 100 * low, pk, hz))
