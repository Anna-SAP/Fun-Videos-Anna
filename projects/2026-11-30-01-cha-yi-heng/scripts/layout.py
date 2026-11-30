"""Where every handwritten character goes and when it is written.

Her lines are written top to bottom in columns of at most five cells, columns running right to left, on one
continuous strip of ruled paper. A view shows seven columns of that strip; it changes only on a cut.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lines
import timing as _timing
from grid import cut_at

CELL = 150
ROWS = 5
# how each line breaks into columns (character counts). Lines not listed are one column.
SPLIT = {
    'I1': [2, 3, 3, 5], 'I2': [4, 5],
    'A1': [3, 4, 5], 'A2': [4, 2, 3, 3], 'A3': [5, 3, 3], 'A4': [5, 4, 2],
    'B1': [4, 4, 4], 'B2': [4, 3, 4], 'B3': [5, 3, 3], 'B4': [3, 4, 4],
    'P1': [5, 4, 4], 'P2': [2, 5, 3], 'P3': [2, 3, 3, 4],
    'C1d': [3, 3], 'C1g': [3, 3], 'E1d': [3, 3], 'E1g': [3, 3], 'F1d': [3, 3], 'F1g': [3, 3],
    'D5': [3, 3, 4, 4], 'D6': [3, 3, 3, 3], 'Q1': [2, 4, 5], 'Q2': [4, 3, 4],
    'G1': [4, 3, 4, 4], 'G2': [5, 3, 3], 'G3': [4, 4], 'G4': [3, 3, 4], 'G5': [3, 3, 4],
    'R3': [4, 5], 'O1': [3, 3, 4, 4],
}
# lines that share one view (the view is cut in at the first line's cut)
GROUPS = [['I1'], ['I2'], ['A1'], ['A2'], ['A3'], ['A4'], ['B1'], ['B2'], ['B3'], ['B4'], ['P1'], ['P2'], ['P3'],
          ['C1a', 'C1b'], ['C1c', 'C1d'], ['C1e', 'C1f'], ['C1g', 'C1h'],
          ['D5'], ['D6'], ['Q1'], ['Q2'],
          ['E1a', 'E1b'], ['E1c', 'E1d'], ['E1e', 'E1f'], ['E1g', 'E1h'],
          ['G1'], ['G2'], ['G3'], ['G4'],
          ['R2a', 'R2b', 'R3'], ['O1']]
SKIP_WRITE = {'E1a'}      # sung by the low voice under her held note: the terminal prints it, she does not write it


def chars_of(key, T):
    v = T[key]
    if key == 'O2':
        return list(lines._file()[v['line'] - 1].strip().strip('()').split()[0])
    return [c for c in ''.join(lines.text(v['line'], *v['slice'])) if '一' <= c <= '鿿']


def windows(v):
    """Writing window (a, b) per character: starts at the line start, squeezed so the last character is done
    as the last syllable opens. A held last syllable keeps its final stroke for the hold (see film.py)."""
    on, t0, t1, n = v['on'], v['t0'], v['t1'], v['n']
    if n == 1:
        return [(t0, t0 + 0.45)]
    gaps = sorted(on[i + 1] - on[i] for i in range(n - 1))
    d_last = min(0.45, max(0.2, gaps[len(gaps) // 2]))
    E = on[-1] + d_last
    k = (t1 - t0) / (E - t0)
    m = lambda x: t0 + (x - t0) * k
    out = []
    for i in range(n):
        a = m(on[i])
        b = m(on[i + 1]) if i + 1 < n else t1
        out.append((a, a + min((b - a) * 0.92, 0.75)))
    return out


def build():
    T = json.load(open(os.path.join(os.path.dirname(__file__), '..', 'work', 'audio', 'lyric_timing.json')))
    items, views = [], []
    col = 0
    for g in GROUPS:
        gcols0 = col
        for key in g:
            v = T[key]
            ch = chars_of(key, T)
            sp = SPLIT.get(key, [len(ch)])
            assert sum(sp) == len(ch), (key, sp, len(ch))
            win = windows(v)
            i = 0
            for n in sp:
                for r in range(n):
                    if key not in SKIP_WRITE:
                        items.append({'key': key, 'ch': ch[i], 'i': i, 'col': col, 'row': r, 'a': win[i][0], 'b': win[i][1],
                                      'last': i == len(ch) - 1, 'hold': v['hold'], 't1': v['t1']})
                    i += 1
                if key not in SKIP_WRITE:
                    col += 1
        first = T[g[0]]['t0'] if g[0] not in SKIP_WRITE else T[g[1]]['t0']
        views.append({'keys': g, 'cut': cut_at(T[g[0]]['t0']), 'c0': gcols0, 'n': col - gcols0})
    return T, items, views


if __name__ == '__main__':
    T, items, views = build()
    for v in views:
        print(v['keys'], 'cut %.3f' % v['cut'], 'cols', v['c0'], v['n'])
    print(len(items), 'characters', items[-1]['col'] + 1, 'columns')
