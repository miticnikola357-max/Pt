"""Draw the posture overlay onto the original 4K HDR video.

The frames stay in their original HDR (HLG, BT.2020, 10-bit) form: the graphics are
converted to HLG colors (SDR white -> 75% HLG, as broadcast graphics are) and blended
straight into the Y'CbCr planes, so everything outside the graphics is untouched.

  python render.py VIDEO WORK preview OUTDIR t1 t2 ...   -> PNG previews (tone-mapped for viewing)
  python render.py VIDEO WORK full OUT.mp4               -> the finished video
"""
import json, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.interpolate import CubicSpline

SRC, WORK = sys.argv[1], sys.argv[2]
W, H = 2160, 3840                 # upright 4K frame
FPS = 60000 / 1001
T_TITLE_END = 2.5                 # line and labels start here (title is big until 2.0 s, then moves up)
T_SWITCH = 14.0                   # red -> green
FONT = '/usr/share/fonts/opentype/inter/InterDisplay-Black.otf'

RED = (255, 45, 45)
GREEN = (40, 215, 90)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)

# ---------------------------------------------------------------- colour (SDR -> HLG)
M709_2020 = np.array([[0.6274, 0.3293, 0.0433], [0.0691, 0.9195, 0.0114], [0.0164, 0.0880, 0.8956]])


def hlg_ycc(rgb8, gain=1.0):
    """SDR (BT.709) colour -> 10-bit limited-range BT.2020 HLG Y'CbCr (BT.2408 graphics mapping).
    gain scales the light: 2.0 shows the colour twice as bright as the normal graphics level."""
    v = np.asarray(rgb8, float) / 255.0
    lin = M709_2020 @ (v ** 2.4) * gain           # display light, 1.0 = SDR white
    fd = lin * 203.0 / 1000.0                     # SDR white at 203 nits on a 1000-nit HLG display
    yd = 0.2627 * fd[0] + 0.6780 * fd[1] + 0.0593 * fd[2]
    es = fd * (yd ** ((1 - 1.2) / 1.2)) if yd > 0 else fd   # inverse HLG OOTF (system gamma 1.2)
    a, b, c = 0.17883277, 0.28466892, 0.55991073
    e = np.where(es <= 1 / 12, np.sqrt(3 * es), a * np.log(np.maximum(12 * es - b, 1e-9)) + c)
    y = 0.2627 * e[0] + 0.6780 * e[1] + 0.0593 * e[2]
    cb, cr = (e[2] - y) / 1.8814, (e[0] - y) / 1.4746
    return np.array([64 + 876 * y, 512 + 896 * cb, 512 + 896 * cr], np.float32)


# ---------------------------------------------------------------- layers
class Layer:
    """A flat colour with an alpha mask, placed at (x0, y0) (even numbers, even size)."""

    def __init__(self, alpha, rgb, x0, y0, opacity=1.0, gain=1.0):
        h, w = alpha.shape
        x0e, y0e = x0 - (x0 % 2), y0 - (y0 % 2)
        pad = np.zeros((h + (y0 - y0e) + 1, w + (x0 - x0e) + 1), np.float32)
        pad[y0 - y0e:y0 - y0e + h, x0 - x0e:x0 - x0e + w] = alpha
        pad = pad[:pad.shape[0] // 2 * 2, :pad.shape[1] // 2 * 2]
        self.a = np.clip(pad * opacity, 0, 1)
        self.ac = self.a.reshape(self.a.shape[0] // 2, 2, self.a.shape[1] // 2, 2).mean((1, 3))
        self.x0, self.y0 = x0e, y0e
        self.ycc = hlg_ycc(rgb, gain)


def blend(Y, U, V, L):
    h, w = L.a.shape
    y0, x0 = L.y0, L.x0
    y1, x1 = min(y0 + h, H), min(x0 + w, W)
    a = L.a[:y1 - y0, :x1 - x0]
    reg = Y[y0:y1, x0:x1].astype(np.float32)
    Y[y0:y1, x0:x1] = np.rint(reg + (L.ycc[0] - reg) * a).astype(np.uint16)
    ac = L.ac[:(y1 - y0) // 2, :(x1 - x0) // 2]
    for P, val in ((U, L.ycc[1]), (V, L.ycc[2])):
        reg = P[y0 // 2:y1 // 2, x0 // 2:x1 // 2].astype(np.float32)
        P[y0 // 2:y1 // 2, x0 // 2:x1 // 2] = np.rint(reg + (val - reg) * ac).astype(np.uint16)


# ---------------------------------------------------------------- text
def text_layers(lines, size, x_right, y_center, line_h=1.08, gaps=None, stroke=0.075, shadow=True):
    """lines: list of lines; each line is a list of (text, rgb, outlined) parts.
    Lines are right-aligned at x_right and the block is centred on y_center.
    Black parts get a white outline so they stay readable on the dark wall."""
    font = ImageFont.truetype(FONT, size)
    gaps = gaps or [0] * len(lines)
    asc, desc = font.getmetrics()
    cap = font.getbbox('H')[3] - font.getbbox('H')[1]
    step = size * line_h
    total = step * (len(lines) - 1) + sum(gaps) + cap
    sw = int(round(size * stroke))
    pad = 60
    bw, bh = int(max(font.getlength(''.join(t for t, _, _ in ln)) for ln in lines) + 2 * pad), int(total + 2 * pad + desc)
    x_off, y_off = int(x_right - bw + pad), int(y_center - total / 2 - pad)
    masks = {}                                     # (rgb) -> L image

    def mask_for(key):
        if key not in masks:
            masks[key] = Image.new('L', (bw, bh), 0)
        return masks[key]

    outline = Image.new('L', (bw, bh), 0)
    y = pad - (font.getbbox('H')[1])               # top of capitals at y=pad
    for li, ln in enumerate(lines):
        full = ''.join(t for t, _, _ in ln)
        x = bw - pad - font.getlength(full)
        for pi, (t, rgb, outlined) in enumerate(ln):
            rest = ''.join(tt for tt, _, _ in ln[pi:])
            px = x + font.getlength(full) - font.getlength(rest)   # keeps the kerning of the whole word
            if outlined:
                ImageDraw.Draw(outline).text((px, y), t, font=font, fill=255, stroke_width=sw, stroke_fill=255)
            ImageDraw.Draw(mask_for(rgb)).text((px, y), t, font=font, fill=255)
        y += step + gaps[li]
    layers = []
    if shadow:
        sh = Image.new('L', (bw, bh), 0)
        for m in list(masks.values()) + [outline]:
            sh = Image.fromarray(np.maximum(np.asarray(sh), np.asarray(m)))
        sh = sh.filter(ImageFilter.GaussianBlur(size * 0.09))
        layers.append(Layer(np.asarray(sh, np.float32) / 255, BLACK, x_off + int(size * 0.04), y_off + int(size * 0.06), 0.55))
    if np.asarray(outline).any():
        layers.append(Layer(np.asarray(outline, np.float32) / 255, WHITE, x_off, y_off))
    for rgb, m in masks.items():
        layers.append(Layer(np.asarray(m, np.float32) / 255, rgb, x_off, y_off))
    return layers


def chip_canvas(lines, size, align='left', gap=12, group_gaps=None):
    """Text on rounded background boxes ("chips"), one chip per line, drawn on a canvas.

    lines: list of (parts, chip_rgb, chip_opacity); parts = list of (text, rgb).
    Returns ([(alpha, rgb, opacity), ...] in drawing order, width, height)."""
    font = ImageFont.truetype(FONT, size)
    group_gaps = group_gaps or [0] * len(lines)
    top, bottom = font.getbbox('H')[1], font.getbbox('H')[3]
    cap = bottom - top
    pad_x, pad_y = round(size * 0.32), round(size * 0.27)
    chip_h = cap + 2 * pad_y
    radius = round(chip_h * 0.22)
    widths = [font.getlength(''.join(t for t, _ in parts)) + 2 * pad_x for parts, _, _ in lines]
    total_h = len(lines) * chip_h + (len(lines) - 1) * gap + sum(group_gaps)
    bw, bh = int(max(widths)) + 8, int(total_h) + 8
    SSX = 4                                        # supersample the boxes for smooth corners
    chips, texts = {}, {}
    y = 4
    for li, (parts, chip_rgb, chip_op) in enumerate(lines):
        x = 4 if align == 'left' else (bw - widths[li]) / 2
        key = (chip_rgb, chip_op)
        if key not in chips:
            chips[key] = Image.new('L', (bw * SSX, bh * SSX), 0)
        ImageDraw.Draw(chips[key]).rounded_rectangle(
            [x * SSX, y * SSX, (x + widths[li]) * SSX, (y + chip_h) * SSX], radius=radius * SSX, fill=255)
        full = ''.join(t for t, _ in parts)
        for pi, (t, rgb) in enumerate(parts):
            rest = ''.join(tt for tt, _ in parts[pi:])
            px = x + pad_x + font.getlength(full) - font.getlength(rest)   # keeps the kerning of the whole word
            if rgb not in texts:
                texts[rgb] = Image.new('L', (bw, bh), 0)
            ImageDraw.Draw(texts[rgb]).text((px, y + pad_y - top), t, font=font, fill=255)
        y += chip_h + gap + group_gaps[li]
    out = []
    for (chip_rgb, chip_op), m in chips.items():
        out.append((np.asarray(m.resize((bw, bh), Image.LANCZOS), np.float32) / 255, chip_rgb, chip_op))
    for rgb, m in texts.items():
        out.append((np.asarray(m, np.float32) / 255, rgb, 1.0))
    return out, bw, bh


def chip_layers(lines, size, y_center, x_left=None, x_center=None, gap=12, group_gaps=None):
    """chip_canvas placed in the frame: left-aligned at x_left or centred on x_center,
    vertically centred on y_center. The boxes keep the words readable on the busy wall."""
    parts, bw, bh = chip_canvas(lines, size, 'left' if x_left is not None else 'center', gap, group_gaps)
    x_off = int(x_left) - 4 if x_left is not None else int(x_center - bw / 2)
    y_off = int(y_center - bh / 2)
    return [Layer(a, rgb, x_off, y_off, op) for a, rgb, op in parts]


DARK, DARK_OP = BLACK, 0.80       # box behind white words
LIGHT, LIGHT_OP = WHITE, 1.0      # box behind red / black / green words
GREEN_TEXT = (0, 185, 80)         # a slightly deeper green so it reads on the white box

# Title: big across the frame for 2 s on light gold boxes, then it shrinks and slides up to the
# top (2.0-2.5 s) and stays there, small, until the end.
GOLD_BOX = (245, 222, 160)        # light gold: calmer than red on the thumbnail
GOLD_GAIN = 2.0                   # gold box at 2x SDR white (~300 nits) so it stays light when phones convert HDR to SDR
TITLE_TEXT = BLACK                # dark letters so they read on the light box
TITLE_LINES = [([("DON'T", TITLE_TEXT)], GOLD_BOX, 1.0), ([('MAKE THIS', TITLE_TEXT)], GOLD_BOX, 1.0),
               ([('MISTAKE!', TITLE_TEXT)], GOLD_BOX, 1.0)]
_f100 = ImageFont.truetype(FONT, 100)
# Widest box as a share of the frame width. Phones that fill a tall screen crop ~9% off each
# side of a 9:16 video, so the title stays well inside the middle 82%.
TITLE_FRAC = 0.68
TITLE_SIZE = int(TITLE_FRAC * W / (_f100.getlength('MAKE THIS') / 100 + 0.64))
TITLE_PARTS, TITLE_W, TITLE_H = chip_canvas(TITLE_LINES, TITLE_SIZE, 'center', gap=round(TITLE_SIZE * 0.08))
T_BIG_END, T_MOVE_END = 2.0, 2.5
BIG_CENTER = (W / 2, 1750)
SMALL_SIZE = 115                  # letter size once it has moved to the top
SMALL_SCALE = SMALL_SIZE / TITLE_SIZE
SMALL_CENTER = (W / 2, 590)
_title_cache = {}


def title_layers(t):
    if t <= T_BIG_END:
        k = 0.0
    elif t >= T_MOVE_END:
        k = 1.0
    else:                                          # ease in and out
        u = (t - T_BIG_END) / (T_MOVE_END - T_BIG_END)
        k = 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2
    key = round(k, 5)
    if key not in _title_cache:
        sc = 1 + (SMALL_SCALE - 1) * k
        cx = BIG_CENTER[0] + (SMALL_CENTER[0] - BIG_CENTER[0]) * k
        cy = BIG_CENTER[1] + (SMALL_CENTER[1] - BIG_CENTER[1]) * k
        w, h = max(2, round(TITLE_W * sc)), max(2, round(TITLE_H * sc))
        x0, y0 = round(cx - w / 2), round(cy - h / 2)
        _title_cache[key] = [Layer(a if k == 0 else cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA),
                                   rgb, x0, y0, op, GOLD_GAIN if rgb == GOLD_BOX else 1.0)
                             for a, rgb, op in TITLE_PARTS]
    return _title_cache[key]


# Labels: middle right, starting just right of the body (moved towards the centre)
X_LEFT = 1310
Y_CENTER = 1620
LABELS_BAD = chip_layers([([('CORE', WHITE)], DARK, DARK_OP),
                          ([('IN', RED), ('ACTIVE', BLACK)], LIGHT, LIGHT_OP),
                          ([('LOWER BACK', WHITE)], DARK, DARK_OP),
                          ([('OVER', RED), ('ACTIVE', BLACK)], LIGHT, LIGHT_OP)],
                         size=104, y_center=Y_CENTER, x_left=X_LEFT, group_gaps=[0, 40, 0, 0])
LABELS_GOOD = chip_layers([([('CORE', WHITE)], DARK, DARK_OP),
                           ([('ACTIVE', GREEN_TEXT)], LIGHT, LIGHT_OP),
                           ([('LOWER BACK', WHITE)], DARK, DARK_OP),
                           ([('NEUTRAL', GREEN_TEXT)], LIGHT, LIGHT_OP)],
                          size=104, y_center=Y_CENTER, x_left=X_LEFT, group_gaps=[0, 40, 0, 0])

# ---------------------------------------------------------------- spine line
SPINE = np.load(f'{WORK}/spine.npy') * 2.0          # analysis -> 4K
NORMAL = np.load(f'{WORK}/spine_normal.npy')
LINE_W = 24             # px at 4K
INSET = 24              # move the line onto the back (away from the pad)
DOT_R = 30
RING = 8
SS = 16                 # OpenCV sub-pixel shift (1/16 px)


def spine_layers(i, rgb):
    i = min(i, len(SPINE) - 1)
    p = SPINE[i] - INSET * NORMAL[i]
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    cs = CubicSpline(seg, p, axis=0)
    q = cs(np.linspace(0, seg[-1], 240))
    x0, y0 = int(q[:, 0].min()) - 60, int(q[:, 1].min()) - 60
    x1, y1 = int(q[:, 0].max()) + 60, int(q[:, 1].max()) + 60
    qq = np.rint((q - [x0, y0]) * SS).astype(np.int32)
    line = np.zeros((y1 - y0, x1 - x0), np.uint8)
    cv2.polylines(line, [qq], False, 255, LINE_W, cv2.LINE_AA, shift=4)
    ring = np.zeros_like(line)
    for c in (qq[0], qq[-1]):
        cv2.circle(ring, tuple(int(v) for v in c), (DOT_R + RING) * SS, 255, -1, cv2.LINE_AA, shift=4)
        cv2.circle(line, tuple(int(v) for v in c), DOT_R * SS, 255, -1, cv2.LINE_AA, shift=4)
    a_line = line.astype(np.float32) / 255
    a_ring = ring.astype(np.float32) / 255
    a_ring = np.clip(a_ring - a_line, 0, 1)        # ring only around the dots, under the colour
    shadow = cv2.GaussianBlur(np.maximum(a_line, a_ring), (0, 0), 6)
    return [Layer(shadow, BLACK, x0 + 3, y0 + 5, 0.45), Layer(a_ring, WHITE, x0, y0), Layer(a_line, rgb, x0, y0)]


# ---------------------------------------------------------------- per frame
def overlay(Y, U, V, i):
    t = i / FPS
    layers = []
    if t >= T_TITLE_END:            # the line and labels join once the title has moved up
        if t < T_SWITCH:
            layers += spine_layers(i, RED) + LABELS_BAD
        else:
            layers += spine_layers(i, GREEN) + LABELS_GOOD
    layers += title_layers(t)
    for L in layers:
        blend(Y, U, V, L)


FRAME_BYTES = W * H * 3   # yuv420p10le: 1.5 samples per pixel x 2 bytes


def split(buf):
    a = np.frombuffer(buf, np.uint16).copy()
    Y = a[:W * H].reshape(H, W)
    U = a[W * H:W * H * 5 // 4].reshape(H // 2, W // 2)
    V = a[W * H * 5 // 4:].reshape(H // 2, W // 2)
    return a, Y, U, V


def decode_cmd(extra=()):
    return ['ffmpeg', '-v', 'error', *extra, '-i', SRC, '-map', '0:v:0', '-an', '-sn', '-dn',
            '-fps_mode', 'passthrough', '-pix_fmt', 'yuv420p10le', '-f', 'rawvideo', '-']


TONEMAP = ('zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,'
           'zscale=t=bt709:m=bt709:r=tv,format=rgb24')


def preview(outdir, times):
    for t in times:
        i = int(round(t * FPS))
        buf = subprocess.run(decode_cmd(['-ss', f'{i / FPS:.5f}'])[:-3] + ['-frames:v', '1', '-f', 'rawvideo', '-'],
                             capture_output=True).stdout[:FRAME_BYTES]
        a, Y, U, V = split(buf)
        overlay(Y, U, V, i)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'yuv420p10le', '-s', f'{W}x{H}',
                        '-color_primaries', 'bt2020', '-color_trc', 'arib-std-b67', '-colorspace', 'bt2020nc',
                        '-color_range', 'tv', '-i', '-', '-vf', TONEMAP, '-frames:v', '1', f'{outdir}/prev_{t:05.2f}.png'],
                       input=a.tobytes(), check=True)
        print('preview', t, flush=True)


def full(out):
    dec = subprocess.Popen(decode_cmd(), stdout=subprocess.PIPE, bufsize=FRAME_BYTES)
    enc = subprocess.Popen([
        'ffmpeg', '-v', 'error', '-stats', '-y',
        '-f', 'rawvideo', '-pix_fmt', 'yuv420p10le', '-s', f'{W}x{H}', '-r', '60000/1001',
        '-color_primaries', 'bt2020', '-color_trc', 'arib-std-b67', '-colorspace', 'bt2020nc', '-color_range', 'tv',
        '-i', '-', '-i', SRC,
        '-map', '0:v:0', '-map', '1:a:0', '-map_metadata', '1',
        '-c:v', 'libx265', '-preset', 'medium', '-crf', '14', '-pix_fmt', 'yuv420p10le', '-profile:v', 'main10',
        '-x265-params', 'colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc:range=limited:log-level=error',
        '-color_primaries', 'bt2020', '-color_trc', 'arib-std-b67', '-colorspace', 'bt2020nc', '-color_range', 'tv',
        '-tag:v', 'hvc1', '-c:a', 'copy', '-movflags', '+faststart+write_colr', out], stdin=subprocess.PIPE)
    i = 0
    while True:
        buf = dec.stdout.read(FRAME_BYTES)
        if len(buf) < FRAME_BYTES:
            break
        a, Y, U, V = split(buf)
        overlay(Y, U, V, i)
        enc.stdin.write(a.tobytes())
        i += 1
    enc.stdin.close()
    enc.wait()
    dec.wait()
    print('frames written:', i)


if __name__ == '__main__':
    if sys.argv[3] == 'preview':
        preview(sys.argv[4], [float(x) for x in sys.argv[5:]])
    else:
        full(sys.argv[4])
