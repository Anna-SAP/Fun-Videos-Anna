#!/usr/bin/env python3
"""Cut the upload clips, frame-accurately, one source frame per uploaded frame at 24 fps.

  prepare_segments.py SOURCE.mp4 OUT_DIR [NAME ...]

For each segment in segments.py: take source frames first..last (a mixed transition frame inside the
range is replaced by the clean frame before it), append `pad` copies of the last frame, and encode them as a true 24 fps stream (near-lossless H.264, no audio). The frames are piped
as raw video into a second ffmpeg that is told the rate explicitly, so the file's time base, its
frame rate fields and its frame count all agree. Prints the frame count of every file.
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from segments import SEGMENTS, GEN_FPS, UPLOAD_SUBST, n_frames  # noqa: E402

W, H = 1280, 720
src, out_dir = sys.argv[1:3]
want = sys.argv[3:]
os.makedirs(out_dir, exist_ok=True)


def probe(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries',
                        'stream=nb_read_frames,r_frame_rate,avg_frame_rate,duration', '-of', 'default=nw=1:nk=1', path],
                       capture_output=True, text=True)
    return ' '.join(r.stdout.split())


for s in SEGMENTS:
    name, first, last, pad = s
    if want and name not in want:
        continue
    n = n_frames(s)
    out = os.path.join(out_dir, f'{name}_src{first}-{last}_pad{pad}_{n // GEN_FPS}s.mp4')
    dec = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-an', '-vf', f"select='between(n\\,{first}\\,{last})'",
                          '-fps_mode', 'passthrough', '-pix_fmt', 'yuv420p', '-f', 'rawvideo', '-'],
                         capture_output=True, check=True)
    fsz = W * H * 3 // 2
    raw = dec.stdout
    assert len(raw) == fsz * (last - first + 1), (name, len(raw) / fsz)
    for f, g in UPLOAD_SUBST.items():
        if first <= f <= last:
            raw = raw[:fsz * (f - first)] + raw[fsz * (g - first):fsz * (g - first + 1)] + raw[fsz * (f - first + 1):]
    assert len(raw) == fsz * (last - first + 1)
    raw += raw[-fsz:] * pad
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', f'{W}x{H}',
                    '-r', str(GEN_FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '12',
                    '-pix_fmt', 'yuv420p', '-color_range', 'tv', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                    '-colorspace', 'bt709', '-movflags', '+faststart', out], input=raw, check=True)
    print(os.path.basename(out), '->', probe(out), '| expect', n, f'frames ({os.path.getsize(out) / 1e6:.1f} MB)')
