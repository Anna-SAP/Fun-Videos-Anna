"""Measure an offline render of the generative BGM: level over time, clipping, crest factor, a
spectrogram image, and whether onsets line up with the 168 BPM step grid.
usage: python3 analyze_bgm.py in.pcm out_prefix [t0]"""
import sys, numpy as np
from PIL import Image, ImageDraw

SR = 44100
pcm = np.fromfile(sys.argv[1], dtype='<i2').astype(np.float32) / 32768.0
x = pcm.reshape(-1, 2)
mono = x.mean(1)
t0 = float(sys.argv[3]) if len(sys.argv) > 3 else 0.1
dur = len(mono) / SR
print(f"duration {dur:.1f}s  peak {np.abs(x).max():.3f}  clipped samples {(np.abs(x) > 0.999).sum()}")

# level per second (RMS dBFS) and a crude K-weight-free loudness
win = SR
rms = [20 * np.log10(np.sqrt(np.mean(mono[i:i + win] ** 2)) + 1e-9) for i in range(0, len(mono) - win, win)]
print("RMS dBFS per 5 s:", " ".join(f"{np.mean(rms[i:i+5]):.0f}" for i in range(0, len(rms), 5)))
print(f"overall RMS {20*np.log10(np.sqrt(np.mean(mono**2))+1e-9):.1f} dBFS, crest {20*np.log10(np.abs(mono).max()/np.sqrt(np.mean(mono**2))):.1f} dB")
silent = sum(1 for r in rms if r < -45)
print("near-silent seconds:", silent)

# spectral balance
spec = np.abs(np.fft.rfft(mono[: SR * 60] * np.hanning(min(len(mono), SR * 60))))
freqs = np.fft.rfftfreq(min(len(mono), SR * 60), 1 / SR)
bands = [(20, 60), (60, 150), (150, 400), (400, 1000), (1000, 3000), (3000, 8000), (8000, 16000)]
tot = (spec ** 2).sum()
print("band energy %:", " ".join(f"{a}-{b}:{100*(spec[(freqs>=a)&(freqs<b)]**2).sum()/tot:.1f}" for a, b in bands))

# onset strength vs the 16th-note grid at 168 BPM
hop = 256
frames = np.lib.stride_tricks.sliding_window_view(mono, 1024)[::hop]
mag = np.abs(np.fft.rfft(frames * np.hanning(1024), axis=1))
flux = np.maximum(0, np.diff(np.log1p(mag * 10), axis=0)).sum(1)
ft = (np.arange(len(flux)) * hop + 512) / SR
step = 60 / 168 / 4
phase = ((ft - t0) / step) % 1.0
strong = flux > np.percentile(flux, 97)
ph = phase[strong]
dev = np.minimum(ph, 1 - ph) * step * 1000
print(f"strong onsets: {strong.sum()}, median distance to 16th grid {np.median(dev):.1f} ms, 90th pct {np.percentile(dev,90):.1f} ms")

# spectrogram image (log-frequency), 2 px per 0.1 s
nfft = 2048; hop2 = SR // 20
frames = np.lib.stride_tricks.sliding_window_view(mono, nfft)[::hop2]
S = np.abs(np.fft.rfft(frames * np.hanning(nfft), axis=1)).T
f = np.fft.rfftfreq(nfft, 1 / SR)
H = 300
logf = np.geomspace(30, 16000, H)
idx = np.searchsorted(f, logf).clip(0, len(f) - 1)
img = 20 * np.log10(S[idx] + 1e-6)
img = np.clip((img - img.max() + 80) / 80, 0, 1)[::-1]
rgb = (np.stack([img ** 0.7, img ** 1.4, img ** 3 * 0.6 + img * 0.3], -1) * 255).astype(np.uint8)
im = Image.fromarray(rgb).resize((rgb.shape[1] * 2 // 2, H))
d = ImageDraw.Draw(im)
for s in range(0, int(dur), 10):
    d.line([(s * 20, H - 10), (s * 20, H)], fill=(255, 255, 255))
im.save(sys.argv[2] + '_spec.png')
# level strip
lv = Image.new('RGB', (len(rms) * 4, 120), (12, 12, 16)); dl = ImageDraw.Draw(lv)
for i, r in enumerate(rms):
    h = int(np.clip((r + 60) / 60, 0, 1) * 110)
    dl.rectangle([i * 4, 120 - h, i * 4 + 2, 120], fill=(255, 90, 110))
lv.save(sys.argv[2] + '_level.png')
print('wrote', sys.argv[2] + '_spec.png')
