# Posture video overlay — saved spec

Status: **ON HOLD. Waiting for the video upload.** Nothing has been built yet. All questions answered.

## Original request (verbatim)

> Put at the beginning of the video title don't make this mistake! All capital letters
> Hold it for 2.5 seconds
>
> Now till 14 sec draw the red line from my hips all the way to my neck and make it red color two point and correct posture
> Also put on the middle right side of the video
> CORE (white color) inactive (in -red color active black color )
> just under this make
> LOWER BACK overactive (over red color and active black color )
>
> After 14 sec change the color of the line that is on the spine to green and also change the curve how the video goes and keep it till the end
>
> Put titles at the same place
> CORE active ( core white active green color )
> LOWER BACK neutral (lb white neutral green )
>
> Just save this for now don't do anything I will continue when I come back home to upload a video

## Timeline (agreed)

| Time | Element | Details |
|---|---|---|
| 0.0 s – 2.5 s | Title, **on its own** | `DON'T MAKE THIS MISTAKE!`, all capital letters, center-right of the screen. Appears right at the start; nothing else on screen yet |
| 2.5 s – 14 s | Spine line | **Red** line from the hips up to the neck, with 2 points (one at the hips, one at the neck). **Follows the body** as it moves |
| 2.5 s – 14 s | Label 1 (middle right) | `CORE` in white + `INACTIVE`, where `IN` is red and `ACTIVE` is black |
| 2.5 s – 14 s | Label 2 (directly under label 1) | `LOWER BACK` in white + `OVERACTIVE`, where `OVER` is red and `ACTIVE` is black |
| 14 s – end | Spine line | Changes to **green**, and its curve follows the spine as it moves in the video |
| 14 s – end | Label 1 (same place) | `CORE` in white + `ACTIVE` in green |
| 14 s – end | Label 2 (same place) | `LOWER BACK` in white + `NEUTRAL` in green |

## Answers to the open questions (from the user)

1. Red line for 0–14 s: **follow the body** (not a fixed straight line).
2. Title position: **"center right"**, read as the center-right of the screen.
   If the user meant the middle of the screen, move it there.
3. Black text (`ACTIVE` in `INACTIVE` / `OVERACTIVE`): **yes, outline it** so it stays readable on a dark background.
4. **The title appears first, on its own**; the line and labels come in after it (from 2.5 s).
5. The user will upload the **full-size original video**. Keep the output at the same resolution and frame rate, and keep the original audio.

## Build notes (checked in the cloud container on 2026-12-08)

- `ffmpeg` is installed.
- Body tracking: MediaPipe Pose Landmarker works here. Setup:
  - `apt-get install -y libegl1 libgles2`
  - `pip install mediapipe opencv-python-headless` (mediapipe 1.3.0 worked)
  - Model: `https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task` (downloads fine)
  - Run it in VIDEO mode; ask for segmentation masks so the green curve can follow the actual line of the back.
- Getting the video in:
  - Best: the user attaches it in the chat. This session has an uploads folder (`/mnt/user-data/uploads`).
  - If the app won't take a file that big: a Google Drive or Dropbox link set to "anyone with the link".
    Those sites are blocked by the current network settings, so the user will have to approve access when the link arrives.

## Next step

Upload the video, then build the overlay to this spec.
