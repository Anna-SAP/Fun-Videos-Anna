#!/usr/bin/env python3
"""Instance masks of every person in every frame of a clip (YOLO11x-seg, CPU).

  seg_persons.py VIDEO OUT_PREFIX [--model yolo11x-seg.pt] [--imgsz 960] [--frames A-B]

Writes
  OUT_PREFIX.npz    masks [K, H, W/8] bit-packed, frame [K] (index of the frame each mask belongs to),
                    fdiff [frames] mean abs difference to the previous frame (to find hard cuts)
  OUT_PREFIX.json   per instance: frame, area, box, confidence, mean R/G/B inside the mask
Who is who (the woman in the blue outfit, the man in red) is decided afterwards by assign_roles.py,
which knows the shot list; here every person is just an instance.
"""
import argparse
import json
import subprocess

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('video')
ap.add_argument('out')
ap.add_argument('--model', default='yolo11x-seg.pt')
ap.add_argument('--imgsz', type=int, default=960)
ap.add_argument('--conf', type=float, default=0.25)
ap.add_argument('--frames', default='')
a = ap.parse_args()

from ultralytics import YOLO  # noqa: E402
import cv2  # noqa: E402

pr = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                     '-of', 'csv=p=0', a.video], capture_output=True, text=True).stdout.strip().split(',')
W, H = int(pr[0]), int(pr[1])
vf = []
first = 0
if a.frames:
    lo, hi = map(int, a.frames.split('-'))
    vf = ['-vf', f"select='between(n\\,{lo}\\,{hi})'", '-fps_mode', 'passthrough']
    first = lo
dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', a.video, *vf, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                       stdout=subprocess.PIPE)
model = YOLO(a.model)
masks, fidx, meta = [], [], []
fdiff, prev_small = [], None
k = 0
while True:
    b = dec.stdout.read(W * H * 3)
    if len(b) < W * H * 3:
        break
    f = np.frombuffer(b, np.uint8).reshape(H, W, 3)
    sm = cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (160, 90), interpolation=cv2.INTER_AREA).astype(np.float32)
    fdiff.append(0.0 if prev_small is None else float(np.abs(sm - prev_small).mean()))
    prev_small = sm
    r = model.predict(f, imgsz=a.imgsz, classes=[0], conf=a.conf, retina_masks=True, verbose=False)[0]
    if r.masks is not None:
        ms = r.masks.data.cpu().numpy() > 0.5
        for m, box, cf in zip(ms, r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()):
            if m.shape != (H, W):
                m = cv2.resize(m.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST) > 0
            area = int(m.sum())
            if area < 400:
                continue
            px = f[m].astype(np.float32)
            masks.append(np.packbits(m, axis=1))
            fidx.append(first + k)
            meta.append({'frame': first + k, 'area': area, 'conf': round(float(cf), 3),
                         'box': [round(float(v), 1) for v in box],
                         'rgb': [round(float(px[:, 2].mean()), 2), round(float(px[:, 1].mean()), 2),
                                 round(float(px[:, 0].mean()), 2)]})
    k += 1
    if k % 100 == 0:
        print(k, flush=True)
np.savez(a.out + '.npz', masks=np.array(masks), frame=np.array(fidx, np.int32), n_frames=k, first=first,
         fdiff=np.array(fdiff, np.float32))
json.dump(meta, open(a.out + '.json', 'w'))
print('frames', k, 'instances', len(meta))
