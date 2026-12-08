"""Step 1: body tracking on every frame.

Decodes the video upright at 1080x1920 and runs MediaPipe Pose Landmarker (VIDEO mode).
Saves WORK/landmarks.npy: (frames, 33, 3) = x, y in 1080x1920 pixels, visibility.

    python track_pose.py VIDEO WORK
"""
import subprocess, sys, numpy as np, mediapipe as mp
from mediapipe.tasks.python import vision, BaseOptions

src, work = sys.argv[1], sys.argv[2]
W, H, FPS = 1080, 1920, 60000 / 1001
cmd = ['ffmpeg', '-v', 'error', '-i', src, '-an', '-sn', '-dn',
       '-vf', f'scale={W}:{H}:in_color_matrix=bt2020:in_range=tv:out_range=pc,format=rgb24',
       '-fps_mode', 'passthrough', '-f', 'rawvideo', '-']
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=W * H * 3 * 2)
lm = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
    base_options=BaseOptions(model_asset_path=f'{work}/models/pose_landmarker_full.task'),
    running_mode=vision.RunningMode.VIDEO, num_poses=1))
out = []
while True:
    buf = p.stdout.read(W * H * 3)
    if len(buf) < W * H * 3:
        break
    rgb = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    r = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)),
                            int(round(len(out) * 1000 / FPS)))
    row = np.full((33, 3), np.nan, np.float32)
    if r.pose_landmarks:
        row[:] = [(L.x * W, L.y * H, L.visibility) for L in r.pose_landmarks[0]]
    out.append(row)
p.wait(); lm.close()
np.save(f'{work}/landmarks.npy', np.array(out))
print('frames', len(out), 'with a person', int(np.isfinite(np.array(out)[:, 0, 0]).sum()))
