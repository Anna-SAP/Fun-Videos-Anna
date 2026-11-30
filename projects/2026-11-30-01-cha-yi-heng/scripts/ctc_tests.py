#!/usr/bin/env python3
"""Hypothesis tests on the unclear passages: force candidate phrases through the CTC emissions over the same
window and compare mean posteriors (higher = fits better). Phrases are given in pinyin / Latin letters only."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctc
def run(label, units, t0, t1):
    ids = [ctc.romanise_py(u) for u in units]
    out = []
    for src in ('voc', 'mix'):
        r = ctc.align(ids, t0, t1, src)
        if r is None:
            out.append(src + ': -'); continue
        out.append('%s: mean %.2f  [%s]' % (src, np.mean([x[2] for x in r]), ' '.join('%s@%.2f(%.2f)' % (u, x[0], x[2]) for u, x in zip(units, r))))
    print('%-34s %6.1f-%6.1f  %s' % (label, t0, t1, '\n' + ' ' * 50 + ''.join(out[1:]) if False else '  ||  '.join(out)))
ZYH = ['zhe', 'yi', 'heng']; SWYG = ['suan', 'wo', 'yi', 'ge']; CMI = ['count', 'me', 'in']
print('--- 219.3-222.1')
run('zhe yi heng + suan wo yi ge', ZYH + SWYG, 219.3, 222.1)
run('count me in + suan wo yi ge', CMI + SWYG, 219.3, 222.1)
run('suan wo yi ge only', SWYG, 219.3, 222.1)
run('zhe yi heng', ZYH, 219.3, 220.45)
run('count me in', CMI, 219.3, 220.45)
print('--- 222.1-224.5')
run('count me in', CMI, 222.1, 224.5)
run('suan wo yi ge', SWYG, 222.1, 224.5)
run('zhe yi heng', ZYH, 222.1, 224.5)
print('--- 224.4-227.5')
run('zai tian yi heng ye suan wo yi ge', ['zai', 'tian', 'yi', 'heng', 'ye'] + SWYG, 224.4, 227.5)
print('--- 216.8-218.9')
run('suan wo yi ge', SWYG, 216.8, 218.9)
print('--- outro')
G = ['gui', 'yu', 'yu', 'zhong']
run('gui yu yu zhong', G, 237.3, 239.05)
run('gui yu yu zhong x2', G + G, 237.3, 239.05)
run('gui yu', ['gui', 'yu'], 237.3, 239.05)
run('gui yu (call)', ['gui', 'yu'], 239.0, 241.3)
run('gui yu yu zhong (call?)', G, 239.0, 241.3)
run('zai', ['zai'], 241.2, 242.7)
run('zai', ['zai'], 244.3, 245.2)
run('gui yu yu zhong + gui yu', G + ['gui', 'yu'], 237.3, 241.3)
