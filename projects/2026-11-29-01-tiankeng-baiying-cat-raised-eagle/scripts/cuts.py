#!/usr/bin/env python3
"""Find the cut frames of the source and where its burned-in subtitle sits.

Run in the work directory, after decoding the source to constant 25 fps raw RGB:
  ffmpeg -i source.mp4 -vf fps=25 -pix_fmt rgb24 -f rawvideo src_720x406_25.rgb

A cut is a frame whose mean absolute difference from the previous one (on a 4x decimated frame) is above 12
and more than 4x the median of the six differences before it. Found 59 cuts; ffmpeg's scene filter at 0.25
missed the one at 30.48 s.
"""
import numpy as np

W, H = 720, 406
m = np.memmap('src_720x406_25.rgb', dtype=np.uint8, mode='r').reshape(-1, H, W, 3)
print('frames', len(m))
small = m[:, ::4, ::4, :].astype(np.int16)
d = np.abs(small[1:] - small[:-1]).mean((1, 2, 3))
np.save('framediff.npy', d)
cuts = [i + 1 for i in range(len(d)) if d[i] > 12 and d[i] > 4 * max(np.median(d[max(0, i - 6):i]), 0.5)]
print('cuts (frame:seconds):')
print(' '.join(f'{c}:{c / 25:.2f}' for c in cuts))
# subtitle band: rows and columns holding near-white pixels, on frames known to carry a subtitle
for t in (10.5, 22.0, 29.5, 56.0, 94.0, 100.0, 118.0, 135.5, 189.0):
    g = m[int(t * 25)].astype(np.int16).min(2)
    rows = (g > 200).sum(1)
    ys = np.where(rows[300:] > 4)[0] + 300
    xs = np.where((g[350:400] > 200).sum(0) > 0)[0]
    print(t, 'rows', ys.min(), ys.max(), 'cols', xs.min(), xs.max())
