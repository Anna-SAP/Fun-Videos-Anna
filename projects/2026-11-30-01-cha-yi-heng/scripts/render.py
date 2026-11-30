#!/usr/bin/env python3
"""Render.

  render.py --preview T1,T2,...          single frames to work/preview/p_<time>.jpg
  render.py --shots                      list the shots (start frame, time, bar/beat)
  render.py --all [N]                    every missing shot to work/segments/sNN.mkv with N processes
  render.py --only 3,4                   re-render these shot numbers
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEG = os.path.join(ROOT, 'work', 'segments')


def render_shot(i):
    import film
    from grid import FPS, NFRAMES
    a = film.STARTS[i]
    b = film.STARTS[i + 1] if i + 1 < len(film.STARTS) else NFRAMES
    out = os.path.join(SEG, 's%02d.mkv' % i)
    tmp = out.replace('.mkv', '.tmp.mkv')
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1080x1920', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '12', '-pix_fmt', 'yuv420p', '-threads', '2', tmp], stdin=subprocess.PIPE)
    t0 = time.time()
    for f in range(a, b):
        p.stdin.write(film.frame(f).tobytes())
    p.stdin.close()
    p.wait()
    os.replace(tmp, out)
    return i, b - a, time.time() - t0


if __name__ == '__main__':
    if sys.argv[1] == '--preview':
        import film
        from PIL import Image
        os.makedirs(os.path.join(ROOT, 'work', 'preview'), exist_ok=True)
        for s in sys.argv[2].split(','):
            t = float(s)
            t0 = time.time()
            fr = film.frame(int(round(t * 30)))
            Image.fromarray(fr).save(os.path.join(ROOT, 'work', 'preview', 'p_%07.2f.jpg' % t), quality=92)
            print('%.2f  %.2fs' % (t, time.time() - t0), flush=True)
    elif sys.argv[1] == '--shots':
        import film
        from grid import beats
        for i, (s, fn, args) in enumerate(film.SHOTS):
            b = beats(s)
            print('s%02d  frame %5d  %8.3f s  bar %2d beat %.2f  %s%s' % (i, film.STARTS[i], s, int(b // 4) + 1, b % 4 + 1, fn.__name__, args))
    else:
        import film
        from multiprocessing import Pool
        os.makedirs(SEG, exist_ok=True)
        if sys.argv[1] == '--only':
            todo = [int(x) for x in sys.argv[2].split(',')]
            n = int(sys.argv[3]) if len(sys.argv) > 3 else 4
        else:
            n = int(sys.argv[2]) if len(sys.argv) > 2 else 4
            todo = [i for i in range(len(film.SHOTS)) if not os.path.exists(os.path.join(SEG, 's%02d.mkv' % i))]
        # longest shots first so the pool stays busy
        from grid import NFRAMES
        ln = lambda i: (film.STARTS[i + 1] if i + 1 < len(film.STARTS) else NFRAMES) - film.STARTS[i]
        todo.sort(key=ln, reverse=True)
        with Pool(n) as pool:
            for i, nf, dt in pool.imap_unordered(render_shot, todo):
                print('s%02d  %4d frames  %6.1f s  (%.2f s/frame)' % (i, nf, dt, dt / max(1, nf)), flush=True)
