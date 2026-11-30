"""The finish: frosted glass for the filtered passages, glow, CRT scan lines, slight colour fringing, grain."""
import cv2
import numpy as np

W, H = 1080, 1920
INK = np.array([0.012, 0.018, 0.035], np.float32)       # near-black ink blue (R, G, B)
CYAN = np.array([0.30, 1.00, 0.78], np.float32)         # what the system can see
AMBER = np.array([1.00, 0.83, 0.58], np.float32)        # what it has not counted, and what she writes
RED = np.array([0.86, 0.17, 0.10], np.float32)          # the ruled lines, and the last character

_yy = np.arange(H, dtype=np.float32)[:, None]
_xx = np.arange(W, dtype=np.float32)[None, :]
_scan = (1.0 - 0.10 * (np.arange(H) % 3 == 0)).astype(np.float32)[:, None, None]
_vig = (1.0 - 0.38 * np.clip((((_xx - W / 2) / (W * 0.72)) ** 2 + ((_yy - H / 2) / (H * 0.66)) ** 2), 0, 1) ** 1.3)[..., None].astype(np.float32)
_rng = np.random.RandomState(7)
_grain = _rng.normal(0, 1, (H + 256, W + 256)).astype(np.float32)
_frostn = cv2.GaussianBlur(_rng.normal(0, 1, (H // 4, W // 4)).astype(np.float32), (0, 0), 1.2)
_frostn = cv2.resize(_frostn, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]


def bloom(img, amount, thr=0.68):
    if amount <= 0.01:
        return img
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    hi = np.maximum(small - thr, 0)
    a = cv2.GaussianBlur(hi, (0, 0), 4)
    b = cv2.GaussianBlur(hi, (0, 0), 14)
    g = cv2.resize(a * 0.9 + b * 0.9, (W, H), interpolation=cv2.INTER_LINEAR)
    return img + g * amount


def finish(img, f, glow=1.0, frost=0.0, grain=1.0, scan=1.0, fringe=1.0):
    """img: float32 H x W x 3 (RGB, 0..1+). f: frame number (seeds the grain). Returns uint8 RGB."""
    if frost > 0.01:
        # behind frosted glass: soften, lift the blacks to a milky ink blue, clip the highlights, lose saturation
        sig = 2.6 * frost
        soft = cv2.GaussianBlur(img, (0, 0), sig)
        img = img + (soft - img) * min(1.0, frost * 1.0)
        g = img.mean(2, keepdims=True)
        img = g + (img - g) * (1 - 0.35 * frost)
        img = np.minimum(img, 1.0 - 0.28 * frost)
        img = img * (1 - 0.16 * frost) + (INK * 3.2 + 0.012 * _frostn) * frost
    img = bloom(img, glow * (1 - frost))
    if fringe > 0:
        r = np.roll(img[..., 0], 2, axis=1)
        b = np.roll(img[..., 2], -2, axis=1)
        img = np.dstack([img[..., 0] * (1 - 0.6 * fringe) + r * 0.6 * fringe, img[..., 1], img[..., 2] * (1 - 0.6 * fringe) + b * 0.6 * fringe])
    img = img * (1 - (1 - _scan) * scan)
    img = img * _vig
    img = img + INK * 0.55
    ox, oy = (f * 97) % 256, (f * 61) % 256
    n = _grain[oy:oy + H, ox:ox + W, None]
    lum = np.clip(img.mean(2, keepdims=True), 0, 1)
    img = img + n * (0.018 + 0.03 * np.sqrt(lum)) * grain
    img = np.clip(img, 0, 1) ** (1 / 1.0)
    return (img * 255.0 + 0.5).astype(np.uint8)
