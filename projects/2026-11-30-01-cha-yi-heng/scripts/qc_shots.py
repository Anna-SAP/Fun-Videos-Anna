#!/usr/bin/env python3
"""Every cut in the shot list, checked in the finished film.

  qc_shots.py FILM

For each shot start in film.SHOTS: the frame it lands on, how far that frame is from the nearest beat of the
measured grid (in frames; rounding alone gives up to 0.5), and whether the picture really changes on exactly
that frame: the difference between frame f-1 and f against the differences one frame earlier and later.
Scene detection misses dark-to-dark cuts; this reads the frames at the places the shot list says.
"""
import os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film
from grid import BEAT, FPS, T1, beats
path = sys.argv[1]


# decode the whole film once at 108 x 192, so frames are addressed by number and no seek rounding is involved
proc = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vf', 'scale=108:192', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'], capture_output=True)
ALL = np.frombuffer(proc.stdout, np.uint8).reshape(-1, 192, 108)
print(len(ALL), 'frames decoded')


def frames(f0, n):
    return ALL[f0:f0 + n].astype(np.float32)


bad = 0
for i, (s, fn, args) in enumerate(film.SHOTS[1:], 1):
    f = film.STARTS[i]
    b = beats(f / FPS)
    off = (f / FPS - (T1 + round(b) * BEAT)) * FPS
    x = frames(f - 2, 4)                       # f-2, f-1, f, f+1
    d = [float(np.abs(x[k + 1] - x[k]).mean()) for k in range(3)]
    ok_cut = d[1] > 2.0 * max(d[0], d[2], 0.15)
    on_grid = abs(off) <= 0.51
    flag = '' if (ok_cut and on_grid) else ('   <-- ' + ('not on a beat ' if not on_grid else '') + ('' if ok_cut else 'no clear change on this frame'))
    bad += bool(flag)
    nb = int(round(b))
    print('s%02d frame %5d %8.3f s  bar %2d beat %d  %+5.2f frames | change before %5.2f  AT CUT %6.2f  after %5.2f%s' % (
        i, f, f / FPS, nb // 4 + 1, nb % 4 + 1, off, d[0], d[1], d[2], flag))
print(len(film.SHOTS) - 1, 'cuts,', bad, 'flagged')
