"""The sung lines: where each one sits in the lyric file and when it is sung.

Lyric text is never written here; it is read from the user's lyric file (work/src/lyrics.txt) by line number.
Times: T0 = line start, T1 = onset of the last syllable (from the brief's table, corrected against the
separated-vocal spectrogram where they were off by more than 0.1 s; see storyboard.md).
Each entry: key, lyric-file line (1-based), slice of that line's space-separated phrases, voice, T0, T1, [hold end]
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
LYRICS = os.path.join(HERE, '..', 'work', 'src', 'lyrics.txt')


def _file():
    return open(LYRICS, encoding='utf-8').read().split('\n')


def text(lineno, a=None, b=None):
    """Phrases a..b (space separated) of lyric-file line `lineno`, without brackets."""
    s = _file()[lineno - 1].strip()
    s = re.sub(r'\(.*?\)', '', s).strip()
    ph = s.split()
    return ph[a:b]


# key, file line, phrase slice, voice (F/M/V=vocoder reply), t0, t1(last syllable onset), hold end (or None)
TABLE = [
    ('I1', 2, (0, 3), 'F', 7.84, 15.19, None),
    ('I2', 3, (0, 2), 'F', 17.30, 23.17, None),
    ('A1', 6, (0, 2), 'F', 29.08, 31.45, None),
    ('A2', 7, (0, 2), 'F', 33.62, 36.49, None),
    ('A3', 8, (0, 2), 'F', 38.81, 42.68, None),
    ('A4', 9, (0, 2), 'F', 43.16, 46.98, None),
    ('B1', 12, (0, 3), 'F', 49.27, 52.22, None),
    ('B2', 13, (0, 2), 'F', 53.77, 57.34, None),
    ('B3', 14, (0, 2), 'F', 59.02, 62.34, None),
    ('B4', 15, (0, 2), 'F', 63.48, 67.47, None),
    ('P1', 18, (0, 3), 'F', 69.41, 73.37, None),
    ('P2', 19, (0, 3), 'F', 73.89, 77.97, None),
    ('P3', 20, (0, 3), 'F', 79.71, 85.81, 89.0),
    ('C1a', 23, (0, 1), 'F', 90.33, None, None), ('C1b', 23, (1, 2), 'F', 92.85, None, None),
    ('C1c', 24, (0, 1), 'F', 95.37, None, None), ('C1d', 24, (1, 2), 'F', 97.06, None, None),
    ('C1e', 25, (0, 1), 'F', 100.75, None, None), ('C1f', 25, (1, 2), 'F', 102.86, None, None),
    ('C1g', 26, (0, 1), 'F', 105.90, None, None), ('C1h', 26, (1, 2), 'F', 108.22, None, 111.9),
    ('D1', 29, (0, 2), 'M', 111.86, 114.62, None),
    ('D2', 30, (0, 2), 'M', 116.13, 119.70, None),
    ('D3', 31, (0, 2), 'M', 121.61, 125.44, None),
    ('D4', 32, (0, 4), 'M', 126.86, 130.21, None),
    ('D5', 33, (0, 2), 'F', 131.98, 135.61, None),
    ('D6', 34, (0, 2), 'F', 137.17, 140.83, None),
    ('Q1', 37, (0, 2), 'F', 142.47, 145.76, None),
    ('Q2', 38, (0, 3), 'F', 147.76, 151.00, 154.0),
    ('E1a', 41, (0, 1), 'M', 152.9, None, None), ('E1b', 41, (1, 2), 'F', 155.47, None, None),
    ('E1c', 42, (0, 1), 'F', 158.2, None, None), ('E1d', 42, (1, 2), 'F', 159.70, None, None),
    ('E1e', 43, (0, 1), 'F', 163.28, None, None), ('E1f', 43, (1, 2), 'F', 165.48, None, None),
    ('E1g', 44, (0, 1), 'F', 168.52, None, None), ('E1h', 44, (1, 2), 'F', 170.76, None, 174.0),
    ('G1', 47, (0, 2), 'F', 173.92, 178.40, None),
    ('G2', 48, (0, 2), 'F', 179.99, 182.19, None),
    ('G3', 49, (0, 2), 'F', 184.27, 186.5, None),
    ('G4', 50, (0, 2), 'F', 186.9, 190.07, None),
    ('G5', 51, (0, 2), 'F', 190.77, 193.99, 198.35),
    ('F1b', 56, (1, 2), 'F', 199.93, None, None),
    ('F1c', 57, (0, 1), 'F', 202.56, None, None), ('F1d', 57, (1, 2), 'F', 204.05, None, None),
    ('F1e', 58, (0, 1), 'F', 207.63, None, None), ('F1f', 58, (1, 2), 'F', 209.80, None, None),
    ('F1g', 59, (0, 1), 'F', 212.87, None, None), ('F1h', 59, (1, 2), 'F', 215.15, None, None),
    ('R1', 60, (1, 2), 'V', 217.1, 218.5, None),
    ('R3', 61, (0, 2), 'F', 224.8, 226.88, None),
    ('O1', 64, (0, 3), 'F', 229.94, 234.72, 236.7),
    ('O3', 66, (0, 1), 'F', 239.06, 239.39, 240.1),
    ('O4', 67, (0, 1), 'F', 241.35, None, None),
    ('O5', 67, (0, 1), 'F', 244.53, None, 244.95),
]

if __name__ == '__main__':
    for k, ln, (a, b), v, t0, t1, h in TABLE:
        print(k, v, t0, t1, h, ' '.join(text(ln, a, b)))
