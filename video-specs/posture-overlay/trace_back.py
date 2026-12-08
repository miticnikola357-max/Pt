"""Step 3: trace the back from the hips to the base of the neck, in every frame.

Uses the torso axis from the body tracking and the sharp outline from step 2: for 48
levels between the hips and the neck it finds the outermost edge of the body on the
back side, removes glitches (outline spilling onto the dark headrest), and smooths the
result along the back and over time (zero lag, the whole video is known in advance).

Saves WORK/spine.npy (frames, 48, 2) in 1080x1920 pixels, point 0 at the hips and 47 at
the neck, and WORK/spine_normal.npy (frames, 2) = direction out of the back.

    python trace_back.py WORK
"""
import json, sys, numpy as np
from scipy.ndimage import gaussian_filter1d, map_coordinates, median_filter

K = 48            # points along the back
NECK_FRAC = 0.35  # neck end: this far from shoulder level towards ear level
WORK = sys.argv[1]
lmk = np.load(f'{WORK}/landmarks.npy'); N = len(lmk)
conf = np.load(f'{WORK}/person.npy', mmap_mode='r')
cx0, cy0, cx1, cy1 = json.load(open(f'{WORK}/crop.json'))['crop']

def sm(a, sigma):  # zero-phase smoothing over time
    return gaussian_filter1d(a, sigma, axis=0, mode='nearest')

hip = sm((lmk[:, 23, :2] + lmk[:, 24, :2]) / 2, 2.5)
sho = sm((lmk[:, 11, :2] + lmk[:, 12, :2]) / 2, 2.5)
ear = sm((lmk[:, 7, :2] + lmk[:, 8, :2]) / 2, 2.5)
nose = sm(lmk[:, 0, :2], 2.5)
axis = sho - hip
Lt = np.linalg.norm(axis, axis=1)
u = axis / Lt[:, None]
n = np.stack([u[:, 1], -u[:, 0]], 1)
n *= -np.sign(np.sum(n * (nose - (sho + ear) / 2), 1))[:, None]   # normal pointing out of the back
s_ear = np.sum((ear - hip) * u, 1) / Lt
s_neck = sm(1.0 + NECK_FRAC * (s_ear - 1.0), 4)

D = np.arange(-40, 340, 0.5)                          # ray samples (px) along the normal
d_raw = np.full((N, K), np.nan)
for i in range(N):
    s = np.linspace(0, s_neck[i], K)
    P = hip[i] + (s * Lt[i])[:, None] * u[i]
    X = P[:, None, 0] + D[None] * n[i, 0] - cx0; Y = P[:, None, 1] + D[None] * n[i, 1] - cy0
    cv = map_coordinates(conf[i].astype(np.float32), [Y.ravel(), X.ravel()], order=1,
                         mode='constant').reshape(K, -1)
    for k in range(K):
        inside = np.nonzero(cv[k] >= 128)[0]
        if len(inside) == 0 or inside[-1] + 1 >= len(D):
            continue
        j = inside[-1] + 1                            # outermost exit from the body outline
        a, b = cv[k, j - 1], cv[k, j]
        d_raw[i, k] = D[j - 1] + (a - 128) / max(a - b, 1e-6) * (D[j] - D[j - 1])

def drop_outward_spikes(row, k0=24):
    """Near the neck the outline can spill onto the dark headrest (an outward bulge).
    Fit a smooth curve to the upper back that ignores points jumping outward and
    pull those points back onto it. Inward curves (the arch) are left alone."""
    ks = np.arange(k0, K); y = row[k0:].copy(); ok = np.isfinite(y)
    if ok.sum() < 6:
        return row
    w = ok.astype(float)
    for _ in range(6):
        c = np.polyfit(ks[ok], y[ok], 2, w=np.sqrt(w[ok]))
        fit = np.polyval(c, ks)
        r = y - fit
        w = np.where(ok, np.where(r > 6, 0.02, 1.0), 0)
    out = row.copy()
    bad = ok & (r > 8)
    out[k0:][bad] = fit[bad]
    return out

d = d_raw.copy()
for i in range(N):
    d[i] = drop_outward_spikes(d[i])
for i in range(N):                                    # clean up along the back
    row = d[i]; ok = np.isfinite(row)
    if ok.sum() < K // 2:
        d[i] = np.nan; continue
    row = np.interp(np.arange(K), np.nonzero(ok)[0], row[ok])
    row = median_filter(row, 5, mode='nearest')
    d[i] = gaussian_filter1d(row, 1.5, mode='nearest')
bad = ~np.isfinite(d).all(1)
for k in range(K):                                    # fill failed frames from neighbours
    col = d[:, k]; ok = np.isfinite(col)
    d[:, k] = np.interp(np.arange(N), np.nonzero(ok)[0], col[ok])
d = median_filter(d, size=(9, 1), mode='nearest')     # then over time: drop short glitches
top = int(K * 0.75)
d[:, top:] = median_filter(d[:, top:], size=(17, 1), mode='nearest')  # neck area glitches last longer
for i in range(N):                                    # re-smooth along the back after the cut
    d[i] = gaussian_filter1d(d[i], 1.5, mode='nearest')
d = sm(d, 2.0)
s_all = np.linspace(0, 1, K)[None] * s_neck[:, None]
pts = hip[:, None] + (s_all * Lt[:, None])[..., None] * u[:, None] + d[..., None] * n[:, None]
np.save(f'{WORK}/spine.npy', pts.astype(np.float32))
np.save(f'{WORK}/spine_normal.npy', n.astype(np.float32))
print('frames', N, 'frames that needed filling:', int(bad.sum()))
