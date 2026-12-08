"""Step 2: sharp body outline around the back, every frame.

Runs MediaPipe's selfie_multiclass_256x256 segmenter on one fixed crop around the torso
(the camera is static). Saves WORK/person.npy (frames, h, w) uint8 = confidence that a
pixel is hair, skin or clothes, and WORK/crop.json with the crop box (1080x1920 pixels).

    python track_outline.py VIDEO WORK
"""
import json, subprocess, sys, numpy as np, mediapipe as mp
from mediapipe.tasks.python import vision, BaseOptions

src, work = sys.argv[1], sys.argv[2]
W, H = 1080, 1920
lmk = np.load(f'{work}/landmarks.npy'); N = len(lmk)
hip = (lmk[:, 23, :2] + lmk[:, 24, :2]) / 2; sho = (lmk[:, 11, :2] + lmk[:, 12, :2]) / 2
ear = (lmk[:, 7, :2] + lmk[:, 8, :2]) / 2; nose = lmk[:, 0, :2]
u = sho - hip; Lt = np.linalg.norm(u, axis=1, keepdims=True); u = u / Lt
n = np.stack([u[:, 1], -u[:, 0]], 1); n *= -np.sign(np.sum(n * (nose - (sho + ear) / 2), 1))[:, None]
s_ear = np.sum((ear - hip) * u, 1, keepdims=True) / Lt
pts = np.concatenate([hip + s * Lt * u + d * Lt * n for s in (0, 1.0 + 0.5 * (s_ear - 1.0)) for d in (-0.1, 0.55)])
(x0, y0), (x1, y1) = np.percentile(pts, 0.5, axis=0) - 30, np.percentile(pts, 99.5, axis=0) + 30
x0, y0, x1, y1 = int(max(x0, 0)), int(max(y0, 0)), int(min(x1, W)), int(min(y1, H))
seg = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
    base_options=BaseOptions(model_asset_path=f'{work}/models/selfie_multiclass_256x256.tflite'),
    output_confidence_masks=True, output_category_mask=False))
cmd = ['ffmpeg', '-v', 'error', '-i', src, '-an', '-sn', '-dn',
       '-vf', f'scale={W}:{H}:in_color_matrix=bt2020:in_range=tv:out_range=pc,format=rgb24',
       '-fps_mode', 'passthrough', '-f', 'rawvideo', '-']
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=W * H * 3 * 2)
person = np.lib.format.open_memmap(f'{work}/person.npy', mode='w+', dtype=np.uint8, shape=(N, y1 - y0, x1 - x0))
i = 0
while i < N:
    buf = p.stdout.read(W * H * 3)
    if len(buf) < W * H * 3:
        break
    crop = np.ascontiguousarray(np.frombuffer(buf, np.uint8).reshape(H, W, 3)[y0:y1, x0:x1])
    cm = [m.numpy_view().reshape(y1 - y0, x1 - x0)
          for m in seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=crop)).confidence_masks]
    person[i] = (np.clip(cm[1] + cm[2] + cm[3] + cm[4], 0, 1) * 255).astype(np.uint8)  # hair+skin+face+clothes
    i += 1
p.kill(); seg.close(); person.flush()
json.dump({'crop': [x0, y0, x1, y1], 'frames': i}, open(f'{work}/crop.json', 'w'))
print('frames', i, 'crop', x0, y0, x1, y1)
