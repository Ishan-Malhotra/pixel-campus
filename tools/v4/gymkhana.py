"""Draw the gymkhana grounds and place them on the map.

The satellite shows, north to south and west to east: two hard courts (basketball) and two
more (tennis) along the north edge, a concrete skating pad under the tennis, the running
track with the football pitch inside it, a sand volleyball court east of the track, and a
hockey field south of that sand. Shapes come from the OSM pitches. The skating pad and the
hockey field have no polygon, so they sit in the open grass the satellite shows, anchored
on the skating node and on the gap east of the track.

The locked palette has no blue. The basketball courts are the slate grey; the tennis courts
are the deep teal. Lines are the palette white. Hard edges, no anti-aliasing.

Walkable. Trees standing on a playing surface are removed. Roads, kerbs and hedges are not
covered. Does not rerun blueprint.

  python3 tools/v4/gymkhana.py
  python3 tools/v4/tiled_to_game.py tiled/maps/phase1.tmj
"""
import json, math, os, shutil, sys
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiled_kit

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

MAP = 'tiled/maps/phase1.tmj'
FEATS = 'data/campus_full.features.json'
FRAME = 'data/phase1_frame.json'
OUT_PNG = 'tiled/generated/grounds/gymkhana.png'
OUT_COLL = 'tiled/generated/grounds/gymkhana_collision.png'
TILESET = 'tiled/tilesets/gymkhana.tsj'
BACKUP = 'tiled/maps/phase1.backup-0228-gymkhana.tmj'
T = 16
PPM = T / 3.0

# exact locked-palette colours
LINE = (246, 240, 219)
TRACK = (183, 154, 117)
TRACK_DK = (164, 126, 105)
PITCH_A = (80, 150, 59)
PITCH_B = (93, 180, 62)
WORN = (163, 138, 120)
HOCK_A = (62, 145, 48)
HOCK_B = (79, 128, 48)
BASKET = (145, 151, 164)
TENNIS = (69, 155, 123)
APRON = (216, 212, 210)
SAND = (228, 211, 123)
SAND_DK = (211, 181, 135)
CONCRETE = (173, 177, 180)
CONCRETE_DK = (154, 155, 160)
LAWN = (110, 213, 149)
NET = (95, 91, 91)

TRACK_ID = 'w1190082404'
BASKET_IDS = ('w417296498', 'w417296495')  # west, then east
TENNIS_ID = 'w417296500'
VOLLEY_ID = 'w1470182372'
SKATE_ID = 'n13483167431'
BLOCK_PREFIX = ('hedge', 'kerb', 'paver', 'asphalt', 'ramp', 'zebra')


def palette_ok():
    pal = np.array(tiled_kit.PAL_IMG.getpalette()[:384], np.int32).reshape(-1, 3)
    have = {tuple(int(v) for v in c) for c in pal}
    for c in (LINE, TRACK, TRACK_DK, PITCH_A, PITCH_B, WORN, HOCK_A, HOCK_B,
              BASKET, TENNIS, APRON, SAND, SAND_DK, CONCRETE, CONCRETE_DK, LAWN, NET):
        if c not in have:
            raise SystemExit(f'colour {c} is not in the locked palette')


def projector():
    fr = json.load(open(FRAME))
    th = math.radians(-fr['theta_deg'])
    cx0, cy0, rx0, ry0, ppm = fr['cx0'], fr['cy0'], fr['rx0'], fr['ry0'], fr['ppm']

    def P(p):
        x, y = p[0] - cx0, p[1] - cy0
        rx = x * math.cos(th) - y * math.sin(th)
        ry = x * math.sin(th) + y * math.cos(th)
        return np.array(((rx - rx0) * ppm, (ry - ry0) * ppm), float)
    return P


def ring_pts(feat, P):
    pts = [P(p) for p in feat['outer'][0]]
    if np.allclose(pts[0], pts[-1]):
        pts = pts[:-1]
    return np.array(pts, float)


def erode(mask, n):
    a = mask
    for _ in range(n):
        p = np.pad(a, 1, constant_values=False)
        a = a & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return a


def band(mask, dist, thick):
    return erode(mask, dist) & ~erode(mask, dist + thick)


def paint(canvas, mask, col):
    canvas[mask, :3] = col
    canvas[mask, 3] = 255


def fill_poly(shape, pts):
    im = Image.new('L', (shape[1], shape[0]), 0)
    ImageDraw.Draw(im).polygon([tuple(p) for p in pts], fill=255)
    return np.array(im) > 0


def quad_corners(pts):
    """NW, NE, SW of a 4-point pitch. Length runs north to south."""
    i = np.argsort(pts[:, 1])
    north = pts[i[:2]][np.argsort(pts[i[:2]][:, 0])]
    south = pts[i[-2:]][np.argsort(pts[i[-2:]][:, 0])]
    return north[0], north[1], south[0], south[1]


def new_rgba(h, w):
    return np.zeros((h, w, 4), np.uint8)


def fill_rect(im, x0, y0, x1, y1, col):
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(im.shape[1], x1), min(im.shape[0], y1)
    if x1 > x0 and y1 > y0:
        im[y0:y1, x0:x1, :3] = col
        im[y0:y1, x0:x1, 3] = 255


def hline(im, y, x0, x1, col, t=2):
    fill_rect(im, x0, y, x1, y + t, col)


def vline(im, x, y0, y1, col, t=2):
    fill_rect(im, x, y0, x + t, y1, col)


def ring(im, cx, cy, r, col, t=2, y_lo=None, y_hi=None, x_lo=None, x_hi=None):
    h, w = im.shape[:2]
    yy, xx = np.ogrid[:h, :w]
    d2 = (xx - cx) ** 2 + (yy - cy) ** 2
    m = (d2 <= r * r) & (d2 >= (r - t) * (r - t))
    if y_lo is not None:
        m &= yy >= y_lo
    if y_hi is not None:
        m &= yy < y_hi
    if x_lo is not None:
        m &= xx >= x_lo
    if x_hi is not None:
        m &= xx < x_hi
    im[m, :3] = col
    im[m, 3] = 255


def draw_basketball(w, h):
    """One court. Width is east-west, height is the length, north at the top."""
    im = new_rgba(h, w)
    fill_rect(im, 0, 0, w, h, APRON)
    m = 4
    fill_rect(im, m, m, w - m, h - m, BASKET)
    hline(im, m, m, w - m, LINE)
    hline(im, h - m - 2, m, w - m, LINE)
    vline(im, m, m, h - m, LINE)
    vline(im, w - m - 2, m, h - m, LINE)
    hline(im, h // 2 - 1, m, w - m, LINE)
    ring(im, w / 2, h / 2, max(6, 1.8 / 28 * h), LINE)
    kw = 4.9 / 15 * (w - 2 * m)
    kd = 5.8 / 28 * (h - 2 * m)
    kx = (w - kw) / 2
    rft = max(5, 1.8 / 28 * h)
    r3 = 6.75 / 28 * (h - 2 * m)
    binset = 1.575 / 28 * (h - 2 * m)
    for sign, base in ((1, m), (-1, h - m)):
        y_ft = base + sign * kd
        y0, y1 = (base, y_ft) if sign > 0 else (y_ft, base)
        hline(im, y_ft if sign > 0 else y_ft - 2, kx, kx + kw, LINE)
        vline(im, kx, min(y0, y1), max(y0, y1), LINE)
        vline(im, kx + kw - 2, min(y0, y1), max(y0, y1), LINE)
        if sign > 0:
            ring(im, w / 2, y_ft, rft, LINE, y_lo=y_ft)
        else:
            ring(im, w / 2, y_ft, rft, LINE, y_hi=y_ft)
        by = base + sign * binset
        if sign > 0:
            ring(im, w / 2, by, r3, LINE, y_lo=by, x_lo=m + 2, x_hi=w - m - 2)
            vline(im, w / 2 - r3, base, by, LINE)
            vline(im, w / 2 + r3 - 2, base, by, LINE)
        else:
            ring(im, w / 2, by, r3, LINE, y_hi=by, x_lo=m + 2, x_hi=w - m - 2)
            vline(im, w / 2 - r3, by, base, LINE)
            vline(im, w / 2 + r3 - 2, by, base, LINE)
        fill_rect(im, w / 2 - 6, by - 1, w / 2 + 6, by + 2, LINE)
    return im


def draw_one_tennis(im, x0, y0, x1, y1):
    fill_rect(im, x0, y0, x1, y1, TENNIS)
    L = y1 - y0
    W = x1 - x0
    if L < 16 or W < 12:
        return
    hline(im, y0, x0, x1, LINE)
    hline(im, y1 - 2, x0, x1, LINE)
    vline(im, x0, y0, y1, LINE)
    vline(im, x1 - 2, y0, y1, LINE)
    inset = max(3, int(0.125 * W))
    vline(im, x0 + inset, y0, y1, LINE)
    vline(im, x1 - inset - 2, y0, y1, LINE)
    mid = y0 + L // 2
    hline(im, mid - 1, x0, x1, NET)
    hline(im, mid + 1, x0, x1, LINE)
    svc = 6.40 / 23.77 * L
    for sy in (mid - svc, mid + svc):
        hline(im, sy, x0 + inset, x1 - inset, LINE)
    vline(im, x0 + W // 2, mid - svc, mid + svc, LINE)


def draw_tennis(w, h):
    im = new_rgba(h, w)
    fill_rect(im, 0, 0, w, h, APRON)
    gap = 6
    half = (w - gap) // 2
    draw_one_tennis(im, 3, 3, half, h - 3)
    draw_one_tennis(im, half + gap, 3, w - 3, h - 3)
    return im


def paint_para(canvas, src, nw, ne, sw):
    """Map src onto the parallelogram nw → ne (width) and nw → sw (length)."""
    U = ne - nw
    V = sw - nw
    det = U[0] * V[1] - U[1] * V[0]
    if abs(det) < 1e-3:
        return
    se = nw + U + V
    pts = np.vstack([nw, ne, sw, se])
    x0 = max(0, int(math.floor(pts[:, 0].min())))
    y0 = max(0, int(math.floor(pts[:, 1].min())))
    x1 = min(canvas.shape[1], int(math.ceil(pts[:, 0].max())) + 1)
    y1 = min(canvas.shape[0], int(math.ceil(pts[:, 1].max())) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    sh, swd = src.shape[:2]
    yy, xx = np.mgrid[y0:y1, x0:x1]
    dx = xx + 0.5 - nw[0]
    dy = yy + 0.5 - nw[1]
    u = (dx * V[1] - dy * V[0]) / det
    v = (U[0] * dy - U[1] * dx) / det
    inside = (u >= -0.002) & (u <= 1.002) & (v >= -0.002) & (v <= 1.002)
    ui = np.clip(np.round(np.clip(u, 0, 1) * (swd - 1)).astype(int), 0, swd - 1)
    vi = np.clip(np.round(np.clip(v, 0, 1) * (sh - 1)).astype(int), 0, sh - 1)
    patch = src[vi, ui]
    take = inside & (patch[..., 3] > 0)
    sub = canvas[y0:y1, x0:x1]
    sub[take] = patch[take]


def court_on_quad(canvas, pts, drawer):
    nw, ne, sw, se = quad_corners(pts)
    err = np.hypot(*(nw + (ne - nw) + (sw - nw) - se))
    U = ne - nw
    V = sw - nw
    lw = max(8, int(round(np.hypot(*U))))
    lh = max(8, int(round(np.hypot(*V))))
    paint_para(canvas, drawer(lw, lh), nw, ne, sw)
    return err, (lw, lh)


def stripe(canvas, mask, vertical, c0, c1, period=8):
    h, w = mask.shape
    yy, xx = np.mgrid[:h, :w]
    band = ((xx if vertical else yy) // period) & 1
    paint(canvas, mask & (band == 0), c0)
    paint(canvas, mask & (band == 1), c1)


def ellipse(shape, cx, cy, rx, ry):
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    return ((xx - cx) / max(rx, 1)) ** 2 + ((yy - cy) / max(ry, 1)) ** 2 <= 1


def stroke_rect(canvas, x, y, w, h, col, mask, t=2):
    x, y, w, h = int(x), int(y), int(w), int(h)
    m = np.zeros(mask.shape, bool)
    m[y:y + t, x:x + w] = True
    m[y + h - t:y + h, x:x + w] = True
    m[y:y + h, x:x + t] = True
    m[y:y + h, x + w - t:x + w] = True
    paint(canvas, m & mask, col)


def goal_u(canvas, x, y, w, depth, col, mask, downward):
    """A goal mouth. downward True means the posts run toward +y."""
    t = 2
    x, y, w, depth = int(x), int(y), int(w), int(depth)
    m = np.zeros(mask.shape, bool)
    if downward:
        m[y:y + t, x:x + w] = True
        m[y:y + depth, x:x + t] = True
        m[y:y + depth, x + w - t:x + w] = True
    else:
        m[y + depth - t:y + depth, x:x + w] = True
        m[y:y + depth, x:x + t] = True
        m[y:y + depth, x + w - t:x + w] = True
    paint(canvas, m & mask, col)


def fit_pitch(mask):
    ys, xs = np.nonzero(mask)
    if len(xs) < 100:
        return None
    cy, cx = int(ys.mean()), int(xs.mean())
    row = np.where(mask[cy])[0]
    col = np.where(mask[:, cx])[0]
    iw = int(row[-1] - row[0])
    ih = int(col[-1] - col[0])
    pw = max(40, iw - 28)
    ph = int(pw * 105 / 68)
    if ph > ih - 60:
        ph = max(40, ih - 60)
        pw = int(ph * 68 / 105)
    for _ in range(40):
        x = int(cx - pw / 2)
        y = int(cy - ph / 2)
        if y >= 0 and x >= 0 and y + ph <= mask.shape[0] and x + pw <= mask.shape[1]:
            sub = mask[y:y + ph, x:x + pw]
            if sub[0].all() and sub[-1].all() and sub[:, 0].all() and sub[:, -1].all():
                return x, y, pw, ph
        pw = int(pw * 0.96)
        ph = int(ph * 0.96)
        if pw < 40 or ph < 40:
            break
    return None


def draw_football(canvas, mask):
    box = fit_pitch(mask)
    if box is None:
        print('football pitch did not fit the infield')
        return None
    x, y, w, h = box
    cx, cy = x + w / 2, y + h / 2
    stroke_rect(canvas, x, y, w, h, LINE, mask)
    hline_y = y + h // 2
    band_m = np.zeros(mask.shape, bool)
    band_m[hline_y - 1:hline_y + 1, x:x + w] = True
    paint(canvas, band_m & mask, LINE)
    ring_m_r = 9.15 / 105 * h
    yy, xx = np.mgrid[:mask.shape[0], :mask.shape[1]]
    d2 = (xx - cx) ** 2 + (yy - cy) ** 2
    circ = (d2 <= ring_m_r ** 2) & (d2 >= (ring_m_r - 2) ** 2)
    paint(canvas, circ & mask, LINE)
    paint(canvas, ellipse(mask.shape, cx, cy, 3, 3) & mask, LINE)
    box_d = 16.5 / 105 * h
    box_w = 40.32 / 68 * w
    six_d = 5.5 / 105 * h
    six_w = 18.32 / 68 * w
    for top in (True, False):
        by = y if top else y + h - box_d
        bx = x + (w - box_w) / 2
        stroke_rect(canvas, bx, by, box_w, box_d, LINE, mask)
        sy = y if top else y + h - six_d
        sx = x + (w - six_w) / 2
        stroke_rect(canvas, sx, sy, six_w, six_d, LINE, mask)
        spot_y = (y + 11 / 105 * h) if top else (y + h - 11 / 105 * h)
        paint(canvas, ellipse(mask.shape, cx, spot_y, 2, 2) & mask, LINE)
        arc_r = 9.15 / 105 * h
        d2 = (xx - cx) ** 2 + (yy - spot_y) ** 2
        arc = (d2 <= arc_r ** 2) & (d2 >= (arc_r - 2) ** 2)
        box_far = by + box_d if top else by
        arc &= (yy >= box_far) if top else (yy < by)
        paint(canvas, arc & mask, LINE)
        gw = max(10, int(7.32 / 68 * w))
        gx = int(cx - gw / 2)
        if top:
            goal_u(canvas, gx, y, gw, 8, LINE, mask, True)
        else:
            goal_u(canvas, gx, y + h - 8, gw, 8, LINE, mask, False)
    return box


def draw_hockey(canvas, x, y, w, h, free):
    m = np.zeros(canvas.shape[:2], bool)
    m[y:y + h, x:x + w] = True
    m &= free
    if m.sum() < 100:
        return None
    stripe(canvas, m, True, HOCK_A, HOCK_B, 8)
    stroke_rect(canvas, x, y, w, h, LINE, m)
    mid = y + h // 2
    for fy in (0, 22.9 / 91.4, -22.9 / 91.4):
        yy = int(mid + fy * h)
        band_m = np.zeros(m.shape, bool)
        band_m[yy - 1:yy + 1, x:x + w] = True
        paint(canvas, band_m & m, LINE)
    r = 14.63 / 91.4 * h
    yy, xx = np.mgrid[:m.shape[0], :m.shape[1]]
    cx = x + w / 2
    for gy, inward in ((y, 1), (y + h, -1)):
        d2 = (xx - cx) ** 2 + (yy - gy) ** 2
        arc = (d2 <= r * r) & (d2 >= (r - 2) ** 2)
        arc &= (yy >= y) & (yy < y + h)
        arc &= (yy >= gy) if inward > 0 else (yy <= gy)
        paint(canvas, arc & m, LINE)
        gw = max(8, int(3.66 / 55 * w))
        goal_u(canvas, int(cx - gw / 2), gy if inward > 0 else gy - 8, gw, 8, LINE, m, inward > 0)
    return m


def round_rect(shape, x0, y0, x1, y1, r):
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    m = (xx >= x0 + r) & (xx < x1 - r) & (yy >= y0) & (yy < y1)
    m |= (yy >= y0 + r) & (yy < y1 - r) & (xx >= x0) & (xx < x1)
    r2 = r * r
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)):
        m |= (xx - cx) ** 2 + (yy - cy) ** 2 <= r2
    return m


def draw_skating(canvas, x, y, w, h, free):
    outer = round_rect(canvas.shape[:2], x, y, x + w, y + h, 14) & free
    inner = round_rect(canvas.shape[:2], x + 3, y + 3, x + w - 3, y + h - 3, 12) & free
    line = round_rect(canvas.shape[:2], x + 8, y + 8, x + w - 8, y + h - 8, 10)
    line = line & ~round_rect(canvas.shape[:2], x + 10, y + 10, x + w - 10, y + h - 10, 8)
    paint(canvas, outer, CONCRETE_DK)
    paint(canvas, inner, CONCRETE)
    paint(canvas, line & outer, LINE)
    mid = np.zeros(canvas.shape[:2], bool)
    mid[y + h // 2 - 1:y + h // 2 + 1, x + 10:x + w - 10] = True
    paint(canvas, mid & inner, LINE)
    return outer


def draw_volleyball(canvas, pts, free):
    sand = fill_poly(canvas.shape[:2], pts) & free
    edge = sand & ~erode(sand, 2)
    paint(canvas, sand, SAND)
    paint(canvas, edge, SAND_DK)
    ys, xs = np.nonzero(sand)
    if len(xs) < 20:
        return sand
    # two courts inside the sand, with a margin so the lines are not cut off
    sx0, sx1 = int(xs.min()) + 8, int(xs.max()) - 7
    sy0, sy1 = int(ys.min()) + 8, int(ys.max()) - 7
    gap = 8
    cw = min(96, sx1 - sx0)
    ch = min(48, (sy1 - sy0 - gap) // 2)
    total_h = ch * 2 + gap
    x0 = sx0 + max(0, (sx1 - sx0 - cw) // 2)
    y0 = sy0 + max(0, (sy1 - sy0 - total_h) // 2)
    for i in range(2):
        yy = y0 + i * (ch + gap)
        court = np.zeros(sand.shape, bool)
        court[yy:yy + ch, x0:x0 + cw] = True
        court &= sand
        outline = court & ~erode(court, 2)
        paint(canvas, outline, LINE)
        net_x = x0 + cw // 2
        net = np.zeros(sand.shape, bool)
        net[yy:yy + ch, net_x - 1:net_x + 1] = True
        paint(canvas, net & court, NET)
        atk = 16
        for ax in (net_x - atk, net_x + atk):
            a = np.zeros(sand.shape, bool)
            a[yy:yy + ch, ax:ax + 1] = True
            paint(canvas, a & court, LINE)
    return sand


def blocking_tiles(M):
    street_first = next(r['firstgid'] for r in M['tilesets'] if r['source'].endswith('street.tsj'))
    street = json.load(open('tiled/tilesets/street.tsj'))
    block = set()
    for t in street['tiles']:
        kind = str(t.get('type') or '')
        if kind.startswith(BLOCK_PREFIX):
            block.add(street_first + t['id'])
    return block


def apply_blocks(canvas, origin, M, block_gids):
    """Drop pixels that sit on a road, a path, or a hedge / kerb / footpath tile."""
    ground = np.array(next(L['data'] for L in M['layers'] if L['name'] == 'ground'), np.int32)
    decor = np.array(next(L['data'] for L in M['layers'] if L['name'] == 'decor'), np.int32)
    MW = M['width']
    ground = ground.reshape(M['height'], MW)
    decor = decor.reshape(M['height'], MW)
    ox, oy = origin
    ys, xs = np.nonzero(canvas[..., 3] > 0)
    wx = xs + ox
    wy = ys + oy
    tx = wx // T
    ty = wy // T
    valid = (ty >= 0) & (ty < M['height']) & (tx >= 0) & (tx < MW)
    g = np.ones(len(xs), np.int32)
    d = np.zeros(len(xs), np.int32)
    g[valid] = ground[ty[valid], tx[valid]]
    d[valid] = decor[ty[valid], tx[valid]]
    bad = ((g >= 1) & (g <= 48)) | np.isin(d, np.fromiter(block_gids, np.int32, len(block_gids)))
    bld = next(L for L in M['layers'] if L['name'] == 'buildings')
    slot_drop = 0
    for o in bld['objects']:
        if o.get('type') != 'slot' and o.get('class') != 'slot':
            continue
        sx, sy, sw, sh = int(o['x']), int(o['y']), int(o['width']), int(o['height'])
        hit = (wx >= sx) & (wx < sx + sw) & (wy >= sy) & (wy < sy + sh)
        slot_drop += int((hit & ~bad).sum())
        bad |= hit
    canvas[ys[bad], xs[bad], 3] = 0
    return int(bad.sum()) - slot_drop, slot_drop


def save_previews(stamp, origin):
    os.makedirs('data/debug', exist_ok=True)
    flat = np.zeros_like(stamp)
    flat[..., :3] = LAWN
    flat[..., 3] = 255
    flat[stamp[..., 3] > 0] = stamp[stamp[..., 3] > 0]
    Image.fromarray(flat[..., :3]).save('data/debug/gymkhana_flat.png')
    ox, oy = origin
    h, w = stamp.shape[:2]

    def crop2(name, x0, y0, x1, y1):
        a = max(0, x0 - ox)
        b = max(0, y0 - oy)
        c = min(w, x1 - ox)
        d = min(h, y1 - oy)
        if c <= a or d <= b:
            print('skip crop', name)
            return
        view = flat[b:d, a:c, :3]
        Image.fromarray(view).resize((view.shape[1] * 2, view.shape[0] * 2), Image.NEAREST).save(name)

    crop2('data/debug/gym_courts_2x.png', 5650, 5620, 6320, 6280)
    crop2('data/debug/gym_track_n_2x.png', 5440, 5980, 6000, 6520)
    crop2('data/debug/gym_track_s_2x.png', 5440, 6480, 6000, 7000)
    crop2('data/debug/gym_east_2x.png', 5920, 5880, 6400, 7100)


def main():
    palette_ok()
    P = projector()
    feats = {f['id']: f for f in json.load(open(FEATS))['features']}
    track_pts = ring_pts(feats[TRACK_ID], P)
    baskets = [ring_pts(feats[i], P) for i in BASKET_IDS]
    tennis_pts = ring_pts(feats[TENNIS_ID], P)
    volley_pts = ring_pts(feats[VOLLEY_ID], P)
    skate_pt = P(feats[SKATE_ID]['pt'])

    all_pts = np.vstack([track_pts, *baskets, tennis_pts, volley_pts, skate_pt.reshape(1, 2)])
    origin = (int(math.floor(all_pts[:, 0].min())) - 40, int(math.floor(all_pts[:, 1].min())) - 20)
    # room for the hockey field, which runs south of the volleyball court
    far = (int(math.ceil(all_pts[:, 0].max())) + 80, int(math.ceil(volley_pts[:, 1].max())) + 560)
    canvas = new_rgba(far[1] - origin[1], far[0] - origin[0])

    def local(pts):
        return pts - np.array(origin, float)

    track = fill_poly(canvas.shape[:2], local(track_pts))
    paint(canvas, track, TRACK)
    paint(canvas, band(track, 0, 2), TRACK_DK)
    for d in (7, 14, 21, 28, 35):
        paint(canvas, band(track, d, 1), LINE)
    paint(canvas, band(track, 40, 2), LINE)
    infield = erode(track, 42)
    stripe(canvas, infield, True, PITCH_A, PITCH_B, 8)
    pitch = draw_football(canvas, infield)
    # finish line across the east straight
    tys, txs = np.nonzero(track)
    mid_y = int(tys.mean())
    fin = np.zeros(track.shape, bool)
    fin[mid_y - 1:mid_y + 1, :] = True
    fin &= track & ~infield
    fin[:, :int(txs.mean())] = False
    paint(canvas, fin, LINE)

    free = canvas[..., 3] == 0
    terr = court_on_quad(canvas, local(tennis_pts), draw_tennis)
    bask_info = [court_on_quad(canvas, local(b), draw_basketball) for b in baskets]

    # skating pad: just south of the tennis courts, centred on the OSM node
    tny = int(tennis_pts[:, 1].max()) - origin[1]
    voly0 = int(volley_pts[:, 1].min()) - origin[1]
    sw, sh = int(round(28 * PPM)), int(round(42 * PPM))
    sx = int(round(skate_pt[0] - origin[0] - sw / 2))
    sy = tny + 12
    if sy + sh > voly0 - 12:
        sh = max(48, voly0 - 12 - sy)
    # keep it east of the track
    track_right = int(np.nonzero(track)[1].max())
    if sx < track_right + 16:
        sx = track_right + 16
    skate_mask = draw_skating(canvas, sx, sy, sw, sh, canvas[..., 3] == 0)

    free = canvas[..., 3] == 0
    sand = draw_volleyball(canvas, local(volley_pts), free)

    # hockey field: south of the sand, east of the track, west of the perimeter hedge
    hy0 = int(volley_pts[:, 1].max()) - origin[1] + 14
    hx0 = track_right + 24
    # gymkhana's east edge is x=6369; stay off the perimeter hedge
    hx1 = 6348 - origin[0]
    hy1 = hy0 + int(round(91.4 * PPM)) + 8
    hy1 = min(hy1, canvas.shape[0] - 4)
    aw, ah = 55 * PPM, 91.4 * PPM
    bw, bh = hx1 - hx0, hy1 - hy0
    scale = min(bw / aw, bh / ah, 1.0)
    hw, hh = int(aw * scale), int(ah * scale)
    hx = hx0 + max(0, (bw - hw) // 2)
    hy = hy0 + max(0, (bh - hh) // 2)
    hock = draw_hockey(canvas, hx, hy, hw, hh, canvas[..., 3] == 0)

    M = json.load(open(MAP))
    assert (M['width'], M['height']) == (612, 774), (M['width'], M['height'])
    block = blocking_tiles(M)
    dropped, slot_drop = apply_blocks(canvas, origin, M, block)

    ys, xs = np.nonzero(canvas[..., 3] > 0)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
    stamp = canvas[y0:y1, x0:x1].copy()
    world = (origin[0] + x0, origin[1] + y0)
    os.makedirs(os.path.dirname(OUT_PNG), exist_ok=True)
    Image.fromarray(stamp).save(OUT_PNG)
    Image.fromarray(np.zeros_like(stamp)).save(OUT_COLL)
    save_previews(stamp, world)

    if not os.path.exists(BACKUP):
        shutil.copy2(MAP, BACKUP)

    nh, nw = stamp.shape[:2]
    end = 1
    for ref in M['tilesets']:
        if ref['source'].endswith('gymkhana.tsj'):
            continue
        ts = json.load(open(os.path.join('tiled', ref['source'].replace('../', ''))))
        end = max(end, ref['firstgid'] + ts.get('tilecount', 1))
    first = end
    json.dump({
        'type': 'tileset', 'version': '1.10', 'tiledversion': '1.10.2', 'name': 'gymkhana',
        'tilewidth': nw, 'tileheight': nh, 'tilecount': 1, 'columns': 0, 'margin': 0, 'spacing': 0,
        'objectalignment': 'bottomleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': [{
            'id': 0, 'type': 'grounds',
            'image': '../generated/grounds/gymkhana.png', 'imagewidth': nw, 'imageheight': nh,
            'properties': [
                {'name': 'name', 'type': 'string', 'value': 'Gymkhana grounds'},
                {'name': 'collision', 'type': 'string', 'value': '../generated/grounds/gymkhana_collision.png'},
            ],
        }],
    }, open(TILESET, 'w'), indent=1)
    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('gymkhana.tsj')]
    M['tilesets'].append({'firstgid': first, 'source': '../tilesets/gymkhana.tsj'})

    layers = {l['name'].split(' ')[0]: l for l in M['layers']}
    buildings = layers['buildings']
    buildings['objects'] = [o for o in buildings['objects'] if o.get('name') != 'gymkhana']
    oid = M['nextobjectid']
    buildings['objects'].append({
        'id': oid, 'name': 'gymkhana', 'type': 'grounds', 'rotation': 0, 'visible': True,
        'gid': first, 'x': world[0], 'y': world[1] + nh, 'width': nw, 'height': nh,
    })
    oid += 1

    def zone(name, x, y, w, h):
        nonlocal oid
        events['objects'].append({
            'id': oid, 'name': name, 'type': 'zone', 'rotation': 0, 'visible': True,
            'x': int(x), 'y': int(y), 'width': int(w), 'height': int(h),
            'properties': [{'name': 'source', 'type': 'string', 'value': 'gymkhana.py'}],
        })
        oid += 1

    events = layers['events']
    events['objects'] = [o for o in events['objects']
                         if not any(p.get('name') == 'source' and p.get('value') == 'gymkhana.py'
                                    for p in o.get('properties') or [])]
    # football: the track's own box. basketball / tennis / skating / hockey are the surfaces just drawn.
    tb = track_pts
    zone('BITS Football Ground', tb[:, 0].min(), tb[:, 1].min(),
         tb[:, 0].max() - tb[:, 0].min(), tb[:, 1].max() - tb[:, 1].min())
    bb = np.vstack(baskets)
    zone('BITS Basketball Court', bb[:, 0].min(), bb[:, 1].min(),
         bb[:, 0].max() - bb[:, 0].min(), bb[:, 1].max() - bb[:, 1].min())
    zone('Tennis Courts', tennis_pts[:, 0].min(), tennis_pts[:, 1].min(),
         tennis_pts[:, 0].max() - tennis_pts[:, 0].min(), tennis_pts[:, 1].max() - tennis_pts[:, 1].min())
    zone('Skating Area', world[0] + sx - x0, world[1] + sy - y0, sw, sh)
    if hock is not None:
        zone('Hockey Ground', world[0] + hx - x0, world[1] + hy - y0, hw, hh)

    def on_stamp(px, py):
        ix, iy = int(px) - world[0], int(py) - world[1]
        return 0 <= iy < nh and 0 <= ix < nw and stamp[iy, ix, 3] > 0

    removed = []
    keep = []
    for o in layers['props']['objects']:
        if 'gid' not in o:
            keep.append(o)
            continue
        w = o.get('width') or 0
        fx, fy = o['x'] + w / 2, o['y']
        if on_stamp(fx, fy):
            removed.append(o.get('id'))
            continue
        keep.append(o)
    layers['props']['objects'] = keep

    shadows = []
    dropped_sh = 0
    for o in layers['shadows']['objects']:
        cx = o['x'] + o.get('width', 0) / 2
        cy = o['y'] + o.get('height', 0) / 2
        if on_stamp(cx, cy):
            dropped_sh += 1
            continue
        shadows.append(o)
    layers['shadows']['objects'] = shadows

    above = layers['above']['data']
    cleared = 0
    for i, g in enumerate(list(above)):
        if not g:
            continue
        c, r = i % M['width'], i // M['width']
        if on_stamp(c * T + T / 2, r * T + T / 2):
            above[i] = 0
            cleared += 1
    layers['above']['data'] = above

    M['nextobjectid'] = oid
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))

    print(f'stamp {nw}x{nh} at {world} gid {first}')
    print(f'track px {int(track.sum())} infield {int(infield.sum())} pitch {pitch}')
    print(f'tennis para err {terr[0]:.1f}px size {terr[1]} basketball {[(round(e,1), s) for e, s in bask_info]}')
    print(f'skating local {sx, sy, sw, sh} sand {int(sand.sum())} hockey {None if hock is None else int(hock.sum())}')
    print(f'blocked edge px {dropped} slot px {slot_drop} props {len(removed)} shadows {dropped_sh} canopies {cleared}')


if __name__ == '__main__':
    main()
