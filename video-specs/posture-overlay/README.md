# Posture overlay: seated dumbbell shoulder press (IMG_6903)

Draws the overlay described in [`../posture-overlay-spec.md`](../posture-overlay-spec.md) onto the
original iPhone video:

- 0 – 2 s: `DON'T MAKE THIS MISTAKE!` in big letters on three lines, black on light gold boxes,
  sized to stay inside a phone screen. 2 – 2.5 s: it shrinks and slides up to the top, where it
  stays, small, to the end.
- 2.5 – 14 s: a red line along the back from the hips to the base of the neck, with a dot at
  each end, following the body. Labels on the middle right, each word on its own background box:
  `CORE` (white on dark) / `INACTIVE` (`IN` red and `ACTIVE` black on white), then
  `LOWER BACK` / `OVERACTIVE` (`OVER` red).
- 14 s – end: the line turns green and keeps following the back. Same place: `CORE` / `ACTIVE`
  and `LOWER BACK` / `NEUTRAL`, with the status words green on white.

The output keeps the original 2160x3840 size, 59.94 fps, HDR (HLG, BT.2020, 10-bit HEVC) and
sound (copied, not re-encoded). The graphics are converted to HDR colors (SDR white = 75% HLG)
and blended into the frames, so nothing outside the graphics is altered. The title's gold boxes are
drawn twice as bright, so they stay light gold when a phone shows the video as SDR.

## Setup (Linux)

```sh
apt-get install -y ffmpeg libegl1 libgles2
python3 -m venv venv && ./venv/bin/pip install mediapipe opencv-python-headless scipy pillow
mkdir -p WORK/models
curl -o WORK/models/pose_landmarker_full.task \
  https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task
curl -o WORK/models/selfie_multiclass_256x256.tflite \
  https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite
```

The text uses Inter Display Black (`/usr/share/fonts/opentype/inter/`); change `FONT` in
`render.py` if it lives elsewhere.

## Run

```sh
./venv/bin/python track_pose.py    VIDEO.mov WORK   # body tracking, ~1.5 min
./venv/bin/python track_outline.py VIDEO.mov WORK   # sharp outline around the back, ~2.5 min
./venv/bin/python trace_back.py    WORK             # the line along the back
./venv/bin/python render.py VIDEO.mov WORK preview OUTDIR 1 5 17   # a few frames as PNG
./venv/bin/python render.py VIDEO.mov WORK full OUT.mp4            # ~10 min on 4 CPUs
```

Timings, colors, text, sizes and positions are constants at the top of `render.py`
(`T_BIG_END`, `T_TITLE_END`, `T_SWITCH`, `TITLE_FRAC`, `GOLD_BOX`, `GOLD_GAIN`, `SMALL_SIZE`, `RED`, `GREEN`,
`X_LEFT`, `Y_CENTER`, `LINE_W`, ...).

## Notes on the tracing

- The camera is on a tripod and the person is filmed from the side, facing right.
- MediaPipe's pose mask is too coarse and bleeds onto the black bench pad, and the shirt is
  as dark as the pad in the shade. So the back edge comes from the `selfie_multiclass`
  segmenter run on a crop around the torso.
- Near the neck that outline sometimes spills onto the headrest. Points that jump outward
  are replaced by a smooth fit of the upper back, and the top of the line gets extra
  smoothing over time.
