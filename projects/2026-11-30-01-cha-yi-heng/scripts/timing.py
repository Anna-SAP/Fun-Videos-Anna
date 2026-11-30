#!/usr/bin/env python3
"""Per-character times for every sung line -> work/audio/lyric_timing.json (times only, no lyric text).

Start (T0) and last-syllable onset (T1) follow the brief's table, with the corrections below read off the
separated-vocal spectrogram (work/qc/spec/on*.png) and the CTC alignment. Characters in between take the CTC
onsets (vocal stem), squeezed monotonically between T0 and T1.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lines

# line starts that were more than 0.1 s off (or marked ≈ in the brief): key -> (new T0, note)
FIX_T0 = {
    'A4': 43.42,    # table 43.16 sits in the gap after the previous line's last syllable; plosive at 43.42
    'P2': 74.02,    # table 73.89 is the breath; voiced onset 74.02
    'P3': 79.90,    # table 79.71 is the breath; voiced onset 79.90
    'C1c': 95.57,   # table 95.37 is the breath; voiced 95.55-95.60 (chorus 2/3 place it at +0.20 as well)
    'D1': 111.73,   # male voice enters at 111.72-111.75, table 111.86
    'G1': 174.12,   # table 173.92; aspirated onset 174.12, voiced 174.18
    'R1': 216.92,   # reply: the glide into the note starts 216.92, table 217.10 is where it lands
    'R3': 224.68,   # ≈224.8 in the brief; first syllable 224.65-224.70
    'E1c': 158.15,  # ≈158.2
    'G4': 186.87,   # ≈186.9
    'O3': 239.08,
    'O5': 244.56,   # brief 244.53; breath burst rises 244.55-244.58
}
FIX_T1 = {'G3': 186.54, 'O3': 239.78, 'E1a': 153.97}
LINEAR = {'R1', 'E1a', 'O2', 'R2a', 'R2b'}      # CTC unreliable under the vocoder / low harmony: space evenly   # O3: second note (F4) starts 239.78 and rings to ~241.2

# lines confirmed by this pass that the brief had as "to be confirmed": inserted into the table
EXTRA = [
    ('R2a', 60, (0, 1), 'F', 219.50, 220.12, None),   # the three-syllable phrase: sung
    ('R2b', 60, (1, 2), 'F', 220.46, 221.46, None),
    ('O2', 65, (0, 1), 'F', 237.47, 238.50, None),    # breathy; first of the two bracketed phrases only
]


def table():
    T = [list(r) for r in lines.TABLE]
    for e in EXTRA:
        T.append(list(e))
    for r in T:
        if r[0] in FIX_T0:
            r[4] = FIX_T0[r[0]]
        if r[0] in FIX_T1:
            r[5] = FIX_T1[r[0]]
    T.sort(key=lambda r: r[4])
    return T


def build():
    ctc = json.load(open('work/audio/ctc_chars.json'))
    out = {}
    for key, ln, (a, b), v, t0, t1, hold in table():
        if key == 'O2':
            chars = [c for c in lines._file()[ln - 1].strip().strip('()').split()[0]]
        else:
            chars = [c for c in ''.join(lines.text(ln, a, b)) if '一' <= c <= '鿿']
        n = len(chars)
        c = (ctc.get(key) or {}).get('voc')
        if c and len(c) == n and key not in LINEAR:
            on = [x[0] for x in c]
        else:
            on = None
        if t1 is None:
            t1 = on[-1] if on else t0 + 0.3 * (n - 1)
        if n == 1:
            ts = [t0]
        elif on and on[-1] > on[0]:
            ts = [t0 + (o - on[0]) / (on[-1] - on[0]) * (t1 - t0) for o in on]
        else:
            ts = [t0 + (t1 - t0) * i / (n - 1) for i in range(n)]
        for i in range(1, n):
            ts[i] = max(ts[i], ts[i - 1] + 0.06)
        ts[-1] = max(t1, ts[-2] + 0.06) if n > 1 else t0
        out[key] = {'line': ln, 'slice': [a, b], 'voice': v, 't0': round(t0, 3), 't1': round(t1, 3), 'hold': hold,
                    'n': n, 'on': [round(x, 3) for x in ts]}
    json.dump(out, open('work/audio/lyric_timing.json', 'w'), indent=0)
    return out


if __name__ == '__main__':
    o = build()
    for k, v in o.items():
        print(k, v['voice'], v['n'], v['t0'], v['t1'], v['hold'], ' '.join('%.2f' % x for x in v['on']))
