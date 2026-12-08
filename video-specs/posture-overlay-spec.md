# Posture video overlay — saved spec

Status: **ON HOLD. Waiting for the video upload.** Nothing has been built yet.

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

## Timeline (my reading of it)

| Time | Element | Details |
|---|---|---|
| 0.0 s – 2.5 s | Title | `DON'T MAKE THIS MISTAKE!`, all capital letters |
| 0 s – 14 s | Spine line | **Red** line from the hips up to the neck, with 2 points (one at the hips, one at the neck) |
| 0 s – 14 s | Label 1 (middle right) | `CORE` in white + `INACTIVE`, where `IN` is red and `ACTIVE` is black |
| 0 s – 14 s | Label 2 (directly under label 1) | `LOWER BACK` in white + `OVERACTIVE`, where `OVER` is red and `ACTIVE` is black |
| 14 s – end | Spine line | Changes to **green**, and its curve follows the spine as it moves in the video |
| 14 s – end | Label 1 (same place) | `CORE` in white + `ACTIVE` in green |
| 14 s – end | Label 2 (same place) | `LOWER BACK` in white + `NEUTRAL` in green |

## Open questions to settle when the video arrives

1. **"two point and correct posture"**: I read this as a red line with 2 points, one at the hips and one at the neck. Is the line straight between them for 0–14 s, or does it already follow the body?
2. **Title placement**: is the title centered on screen, or at the top?
3. **Black text on the video**: the black `ACTIVE` in `INACTIVE` and `OVERACTIVE` could be hard to read on a dark background. Add a light backing box or outline?
4. **Spine tracking after 14 s**: draw the curve by hand frame by frame, or track the body automatically with pose detection (hips → spine → neck)?
5. **Does the title also show over the red line and labels during 0–2.5 s, or does the overlay start after the title?**

## Next step

Upload the video, then build the overlay to this spec.
