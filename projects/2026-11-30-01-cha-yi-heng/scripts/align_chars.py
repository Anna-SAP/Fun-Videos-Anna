#!/usr/bin/env python3
"""Per-character times: force every line (toneless pinyin) through the MMS CTC emissions of the vocal stem and
the mix inside [T0-0.45, next T0+0.25]. Prints first/last character onsets beside the brief's table and writes
work/audio/ctc_chars.json {key: {"voc": [[start,end,score]...], "mix": [...]}} (no lyric text)."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctc, lines
from pypinyin import lazy_pinyin
T = lines.TABLE
out = {}
for i, (key, ln, (a, b), v, t0, t1, hold) in enumerate(T):
    chars = [c for c in ''.join(lines.text(ln, a, b)) if '一' <= c <= '鿿']
    py = lazy_pinyin(''.join(chars))
    ids = [ctc.romanise_py(p) for p in py]
    nxt = T[i + 1][4] if i + 1 < len(T) else 245.3
    end = min(nxt + 0.25, (hold or 1e9) + 0.6, t0 + 12)
    if hold: end = max(end, min(nxt + .25, hold + .3))
    res = {}
    for src in ('voc', 'mix'):
        r = ctc.align(ids, t0 - 0.45, end, src)
        res[src] = [[round(x[0], 3), round(x[1], 3), round(x[2], 3)] for x in r] if r else None
    out[key] = res
    f = lambda r, j: ('%7.2f' % r[j][0]) if r else '   -   '
    print('%-4s %s n=%2d  T0 %7.2f  voc %s (%+.2f)  mix %s (%+.2f) | T1 %s  voc %s mix %s' % (
        key, v, len(chars), t0, f(res['voc'], 0), (res['voc'][0][0] - t0) if res['voc'] else 9, f(res['mix'], 0),
        (res['mix'][0][0] - t0) if res['mix'] else 9, ('%7.2f' % t1) if t1 else '   -   ', f(res['voc'], -1), f(res['mix'], -1)))
json.dump(out, open('work/audio/ctc_chars.json', 'w'))
