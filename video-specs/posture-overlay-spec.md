# Posture video overlay — saved spec

Status: **Built** from IMG_6903.mov (uploaded 2026-12-08). Scripts and how to rerun them: [`posture-overlay/`](posture-overlay/README.md).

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

## What was built

- Video: seated dumbbell shoulder press, filmed from the side, 25.2 s, 2160x3840, 59.94 fps, HDR (HLG / Dolby Vision 8.4).
- The user asked mid-build: **don't change video quality and size**. The output keeps 2160x3840, 59.94 fps
  and 10-bit HDR (HLG). It is HEVC at CRF 14 (about 55–60 Mbit/s, visually lossless), and the
  original audio is copied untouched. The Dolby Vision layer is not carried over, so it plays as HLG HDR.
- Title: Inter Display Black, 150 px, white, three lines (`DON'T` / `MAKE THIS` / `MISTAKE!`),
  right-aligned at x=2075, centered at y=1620 (the empty wall between the dumbbell and the knees).
- Labels: same font, 104 px, same place, as four lines (`CORE` / status, then `LOWER BACK` / status),
  so they fit beside the body. Red #FF2D2D, green #28D75A. All text has a soft shadow. The red-phase
  status words have a white outline (needed for the black `ACTIVE`, applied to the whole word for consistency).
- Line: 24 px along the back, set 24 px in from the edge so it sits on the shirt. Dots of radius 30 with
  a white ring at the hips and at the base of the neck.
- Cuts are instant at 2.5 s (title out, line and labels in) and at 14.0 s (red to green).

## Revision 2 (user feedback on the first render)

> Don't make this mistake- make this thing across the whole video
> And another titles put color behind the letters because it cannot be very visible because of the background I put them slightly more on the left towards the center

- Title: shown for the **whole video**, so it moved off the middle right (it would collide with the labels).
  It is one line across the top (box ~93% of the width, centered at y=470, Inter Display Black 138 px),
  white text on a dark box (black, 80%). It is alone for 0–2.5 s, then the line and labels join it.
- Labels: each line has its own rounded **background box**. White words (`CORE`, `LOWER BACK`) are on dark boxes (black, 80%).
  The colored words are on white boxes: `IN`/`OVER` red and `ACTIVE` black, later `ACTIVE`/`NEUTRAL` green.
  The text green on white is a little deeper (#00B950) so it reads; the line stays #28D75A. The white outline is no longer needed.
- Labels moved **towards the center**: the block is left-aligned starting at x=1310, right next to the body, instead of
  right-aligned at the frame edge. Still at the middle right, same place in both phases, 104 px.

## Revision 3 (user feedback on the second render)

> Everything is good instead of don't make this mistake park
> Make it big big letters across whole video for 2sed and put some color behind the letters then after 2sec just move it and make it smaller toward the top part of the video
> Everything else is good

- Title, 0 – 2.0 s: **big letters across the frame**, on three lines (`DON'T` / `MAKE THIS` / `MISTAKE!`).
  Inter Display Black 319 px, white, each line on its own **red box** (#E62328). The block is centered at y=1750,
  and the widest box (`MAKE THIS`) is 92% of the frame width.
- 2.0 – 2.5 s: it **shrinks to 36% and slides up** to the top center (block centered at y=590) in one smooth
  ease-in/ease-out move. It arrives just as the line and labels come in at 2.5 s.
- 2.5 s – end: the title stays small at the top, about 115 px letters, ~720 px wide.
- Nothing else changed: the line, labels, colors, the 14 s red-to-green switch, and the video quality and size.

## Revision 4 (user feedback on the third render)

> Red color is kinda too much for a thumbnail
> Make it light gold white and smaller so it can visable when I put it

The user sent a phone screenshot of the first frame. The `MAKE THIS` box ran off both sides of the screen:
a phone that fills its tall screen with a 9:16 video crops about 9% off each side.

- Title boxes are **light gold** (#F5DEA0) instead of red. The letters are now **black** so they read on the light box.
- The gold box is drawn at 2x SDR white (~300 nits on an HDR screen). At the normal graphics level (SDR white = 75% HLG),
  phones that turn the HDR video into SDR made the gold look khaki. In the user's screenshot, white showed as light gray for the same reason.
  The labels and line stay at the normal level.
- **Smaller**: the widest box is 68% of the frame width (was 92%), with 236 px letters (was 319 px). It now sits inside the
  middle 82% that a phone screen shows, with room on both sides. It is still centered at y=1750, and the face stays visible above it.
- The move to the top (2.0 – 2.5 s) and the small title at the top are the same as before: 115 px letters, centered at y=590.
