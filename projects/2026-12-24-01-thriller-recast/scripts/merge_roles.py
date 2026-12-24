#!/usr/bin/env python3
"""merge_roles.py OUT.npz BASE.npz FILE=S2,S3[:clean] [FILE=S5[:clean] ...] [--no-band]

Put together one roles file from several tracking runs: the frames of the named shots are taken from the
named file, everything else from BASE. ":clean" tidies those frames on the way (vlib.clean_pair) - for runs
made before seg_sam2.py did that itself. --no-band empties the "woman passes behind the man" band of BASE:
with tracked masks both people are followed through such a moment and the man needs no exemption there.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from segments import SHOTS  # noqa: E402
from vlib import clean_pair, pack, unpack  # noqa: E402

args = [x for x in sys.argv[1:] if not x.startswith('--')]
out, base, parts = args[0], args[1], args[2:]
r = dict(np.load(base))
W, M = r['woman'].copy(), r['man'].copy()
span = {n: (s, e) for n, s, e, _ in SHOTS}
done = {}
for p in parts:
    f, spec = p.split('=')
    clean = spec.endswith(':clean')
    names = spec.replace(':clean', '').split(',')
    q = np.load(f)
    qw, qm = q['woman'], q['man']          # read once: indexing the archive decompresses the whole array
    for n in names:
        assert n not in done, f'{n} named twice'
        s, e = span[n]
        tidied = 0
        for k in range(s, e + 1):
            w, m = qw[k], qm[k]
            if clean:
                w0, m0 = unpack(w), unpack(m)
                assert not (w0 & m0).any(), f'{f}: frame {k} has pixels claimed by both; not a tracked run?'
                w1, m1 = clean_pair(w0, m0)
                tidied += int((w1 != w0).sum() + (m1 != m0).sum())
                w, m = pack(w1), pack(m1)
            W[k], M[k] = w, m
        done[n] = (os.path.basename(f), tidied)
r['woman'], r['man'] = W, M
if '--no-band' in sys.argv and 'band' in r:
    r['band'] = np.zeros_like(r['band'])
np.savez_compressed(out, **r)
for n, s, e, _ in SHOTS:
    src, t = done.get(n, ('(base)', 0))
    shared = max(int((unpack(W[k]) & unpack(M[k])).sum()) for k in range(s, e + 1))
    print(f'{n} {s}-{e}: from {src}' + (f', tidied {t} px' if t else '') + f', most pixels claimed by both: {shared}')
