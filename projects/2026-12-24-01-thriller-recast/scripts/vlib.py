"""Frame I/O and colour helpers shared by the compositing scripts.

Everything is done on raw decoded frames. Source pixels that are not edited are carried through as the
decoder's own YUV samples (never round-tripped through RGB), so outside the edited regions the frames
handed to the final encoder are identical to the decoded source.
"""
import json
import os
import subprocess

import cv2
import numpy as np

W, H = 1280, 720
ROOT = os.environ.get('WORK_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = f'{ROOT}/src/thriller_src.mp4'


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames', '-show_entries',
                          'stream=width,height,r_frame_rate,nb_read_frames,pix_fmt,color_space,color_range,duration',
                          '-of', 'json', path], capture_output=True, text=True, check=True).stdout
    s = json.loads(out)['streams'][0]
    num, den = s['r_frame_rate'].split('/')
    s['fps'] = float(num) / float(den)
    s['nb_read_frames'] = int(s['nb_read_frames'])
    return s


def read_yuv(path, first=None, last=None, w=W, h=H, scale=None):
    """Decode to planar YUV 4:2:0. Returns Y [n,h,w], U [n,h/2,w/2], V [n,h/2,w/2] (uint8, read-only views)."""
    vf = []
    if first is not None:
        vf.append(f"select='between(n\\,{first}\\,{last})'")
    if scale is not None:
        vf.append(f'scale={scale[0]}:{scale[1]}:flags=lanczos')
        w, h = scale
    cmd = ['ffmpeg', '-v', 'error', '-i', path]
    if vf:
        cmd += ['-vf', ','.join(vf)]
    cmd += ['-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-']
    out = subprocess.run(cmd, capture_output=True, check=True).stdout
    fs = w * h * 3 // 2
    n = len(out) // fs
    assert n * fs == len(out), (len(out), fs)
    a = np.frombuffer(out, np.uint8).reshape(n, fs)
    Y = a[:, :w * h].reshape(n, h, w)
    U = a[:, w * h:w * h + w * h // 4].reshape(n, h // 2, w // 2)
    V = a[:, w * h + w * h // 4:].reshape(n, h // 2, w // 2)
    return Y, U, V


# BT.709, limited range ------------------------------------------------------------------------------------
def yuv2bgr(Y, U, V):
    """One frame, uint8 planes -> float32 BGR in 0..255 (not clipped to integers)."""
    h, w = Y.shape
    y = (Y.astype(np.float32) - 16.0) * (255.0 / 219.0)
    cb = cv2.resize(U, (w, h), interpolation=cv2.INTER_LINEAR).astype(np.float32) - 128.0
    cr = cv2.resize(V, (w, h), interpolation=cv2.INTER_LINEAR).astype(np.float32) - 128.0
    cb *= 255.0 / 224.0
    cr *= 255.0 / 224.0
    out = np.empty((h, w, 3), np.float32)
    out[..., 2] = y + 1.5748 * cr
    out[..., 1] = y - 0.1873 * cb - 0.4681 * cr
    out[..., 0] = y + 1.8556 * cb
    return np.clip(out, 0, 255, out=out)


def bgr2yuv(img):
    """float BGR 0..255 -> uint8 planes (Y full size, U/V half size by 2x2 mean)."""
    b, g, r = img[..., 0], img[..., 1], img[..., 2]
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    cb = (b - y) / 1.8556
    cr = (r - y) / 1.5748
    Y = np.clip(np.rint(16.0 + y * (219.0 / 255.0)), 0, 255).astype(np.uint8)
    h, w = Y.shape
    cb = cv2.resize(cb, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    cr = cv2.resize(cr, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    U = np.clip(np.rint(128.0 + cb * (224.0 / 255.0)), 0, 255).astype(np.uint8)
    V = np.clip(np.rint(128.0 + cr * (224.0 / 255.0)), 0, 255).astype(np.uint8)
    return Y, U, V


def splice(Yo, Uo, Vo, img, changed):
    """Put `img` (float BGR) into the source planes only where `changed` (bool, full size) is set."""
    Yc, Uc, Vc = bgr2yuv(img)
    Y = np.where(changed, Yc, Yo)
    ch = cv2.resize(changed.astype(np.uint8), (changed.shape[1] // 2, changed.shape[0] // 2),
                    interpolation=cv2.INTER_AREA) > 0          # any changed luma sample in the 2x2 block
    return Y, np.where(ch, Uc, Uo), np.where(ch, Vc, Vo)


class YuvWriter:
    """Pipe planar YUV 4:2:0 frames into an encoder."""

    def __init__(self, path, fps, args, w=W, h=H, extra_inputs=()):
        cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', f'{w}x{h}',
               '-r', str(fps), '-i', '-', *extra_inputs, *args, path]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        self.n = 0

    def write(self, Y, U, V):
        self.p.stdin.write(Y.tobytes())
        self.p.stdin.write(U.tobytes())
        self.p.stdin.write(V.tobytes())
        self.n += 1

    def close(self):
        self.p.stdin.close()
        rc = self.p.wait()
        assert rc == 0, rc
        return self.n


LOSSLESS = ['-c:v', 'libx264', '-preset', 'veryfast', '-qp', '0', '-pix_fmt', 'yuv420p',
            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv']


def pack(m):
    return np.packbits(m, axis=-1)


def unpack(p, w=W):
    return np.unpackbits(p, axis=-1)[..., :w].astype(bool)


def ellipse(d):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d, d))


def soft_edge(mask, full=3.0, feather=6.0):
    """Binary mask -> alpha: 1 inside and up to `full` px outside, then a smooth fall to 0 over `feather` px."""
    dist = cv2.distanceTransform((~mask).astype(np.uint8), cv2.DIST_L2, 5)
    t = np.clip(1.0 - (dist - full) / feather, 0.0, 1.0)
    return (t * t * (3.0 - 2.0 * t)).astype(np.float32)


def _tidy(m, min_px, frac):
    """Drop islands and fill enclosed holes smaller than max(min_px, frac * largest piece)."""
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
    if n <= 1:
        return m.copy(), 0
    lim = max(min_px, frac * int(st[1:, cv2.CC_STAT_AREA].max()))
    keep = np.zeros(n, bool)
    keep[1:] = st[1:, cv2.CC_STAT_AREA] >= lim
    out = keep[lab]
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats((~out).astype(np.uint8), 4)
    h, w = m.shape
    fill = np.zeros(n2, bool)
    for k in range(1, n2):
        x, y, bw, bh, a = st2[k]
        fill[k] = a < lim and x > 0 and y > 0 and x + bw < w and y + bh < h
    out = out | fill[lab2]
    return out, lim


def clean_pair(woman, man, min_px=200, frac=0.004):
    """Tidy two tracked masks of one frame: no stray specks, no pinholes, no shared pixels.

    A speck of "man" inside the woman would leave a dot of the original woman in the finished frame, and a
    speck of "woman" inside the man would paste a dot of generated picture onto him. Pieces smaller than
    max(min_px, frac of that person's largest piece) are dropped, enclosed holes of that size are filled; a
    filled hole of the woman wins over the man (it was a speck of his mask), the rest of the man wins over her.
    """
    m2, _ = _tidy(man, min_px, frac)
    w2, _ = _tidy(woman & ~m2, min_px, frac)
    m2 = m2 & ~w2
    return w2, m2
