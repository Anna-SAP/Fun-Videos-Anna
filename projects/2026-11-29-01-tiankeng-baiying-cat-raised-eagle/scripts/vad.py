#!/usr/bin/env python3
"""List where someone is speaking in the separated dialogue stem, with the transcribed words in each stretch.

Run in the work directory. Needs sep/htdemucs/src44/vocals.wav (Demucs, --two-stems vocals) and asr.json
(Whisper verbose_json with word timestamps). Used to set the in/out points of every spoken clip in edl.py:
Whisper's word times drift by a few tenths of a second, the energy envelope of the stem does not.
"""
import json

import numpy as np
import soundfile as sf

v, sr = sf.read('sep/htdemucs/src44/vocals.wav')
v = v.mean(1)
hop = int(sr * 0.01)
n = len(v) // hop
db = 20 * np.log10(np.array([np.sqrt(np.mean(v[i * hop:(i + 1) * hop] ** 2)) for i in range(n)]) + 1e-9)
act = db > -42
segs, i = [], 0
while i < n:
    if act[i]:
        j = i
        while j < n and (act[j] or act[j:j + 18].sum() > 0):      # bridge gaps under 0.18 s
            j += 1
        segs.append((i * 0.01, j * 0.01))
        i = j
    else:
        i += 1
words = json.load(open('asr.json'))['words']
for a, b in segs:
    if b - a <= 0.1:
        continue
    w = ''.join(x['word'] for x in words if a - 0.25 <= x['start'] < b)
    print(f'{a:7.2f}-{b:7.2f} peak {db[int(a * 100):int(b * 100)].max():6.1f} dB  {w}')
