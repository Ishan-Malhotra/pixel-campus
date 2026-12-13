"""Place the eight house facades on unnamed, house-sized buildings.

The drawings in art/pieces/houses/ sit on lawn green. That green, and the pale
fringe on the same edge, is flooded away from the border. Window glass is not
on that edge, so it stays. The cut is snapped to the locked palette.

Named campus buildings are left as placeholders. An unnamed OSM building gets
a facade when it is not a campus-scale block. Every facade is the colony size:
scaled evenly into 120×96, never stretched, and centred on its lot. A house
that would sit inside the drawn main campus, or on a road, a named building,
or another house, is left as a placeholder. Each building keeps a stable
facade from its OSM id. Does not rerun blueprint. The workers' colony is left
alone; colony.py owns those houses.

  python3 tools/v4/small_houses.py
  python3 tools/v4/tiled_to_game.py tiled/maps/phase1.tmj
"""
import json, os, shutil, sys
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiled_kit

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

SRC_DIR = 'art/pieces/houses'
OUT_DIR = 'tiled/generated/houses'
TILESET = 'tiled/tilesets/houses.tsj'
MAP = 'tiled/maps/phase1.tmj'
SLOTS = 'data/phase1_slots.json'
BACKUP = 'tiled/maps/phase1.backup-2126-houses.tmj'
T = 16
FLIP_H = 0x80000000
# the same box colony.py draws into (1.5 times the first 5×4 cell)
DRAW_W, DRAW_H = 120, 96
# the hand-drawn main campus: tile (197, 146), 187 × 230. Houses stay outside it.
CAMPUS = (197 * T, 146 * T, 187 * T, 230 * T)
NAMES = [
    'purple_door', 'purple_windows', 'red_door', 'pink_door',
    'grey_roof', 'pink_siding', 'blue_door', 'blue_wide',
]

PAL = np.array(tiled_kit.PAL_IMG.getpalette()[:384], np.int32).reshape(-1, 3)


def bg_mask(rgb):
    r = rgb[:, :, 0].astype(np.int16)
    g = rgb[:, :, 1].astype(np.int16)
    b = rgb[:, :, 2].astype(np.int16)
    d = np.abs(r - 112) + np.abs(g - 181) + np.abs(b - 151)
    # lawn green and the grey-green fringe. Blue window glass has b above g, so it stays.
    near = (d < 88) & (g + 6 >= b) & (g + 10 >= r)
    green = (g > r + 22) & (g > b + 12) & (g > 140) & (r < 170)
    return near | green


def flood(mask):
    h, w = mask.shape
    cur = np.zeros_like(mask)
    cur[0] = mask[0]
    cur[-1] = mask[-1]
    cur[:, 0] = mask[:, 0]
    cur[:, -1] = mask[:, -1]
    for _ in range(max(h, w)):
        p = np.pad(cur, 1)
        nxt = (p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:] | cur) & mask
        if np.array_equal(nxt, cur):
            break
        cur = nxt
    return cur


def halo(rgb, bg):
    """pale fringe and leftover green specks that touch the cut"""
    for _ in range(4):
        p = np.pad(bg, 1)
        touch = (p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]) & ~bg
        r = rgb[:, :, 0].astype(np.int16)
        g = rgb[:, :, 1].astype(np.int16)
        b = rgb[:, :, 2].astype(np.int16)
        chroma = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
        pale = touch & (np.minimum(np.minimum(r, g), b) > 150) & (chroma < 45)
        speck = touch & (g > r + 10) & (g >= b) & (g > 120)
        extra = pale | speck
        if not extra.any():
            break
        bg = bg | extra
    return bg


def cut_one(name):
    src = np.array(Image.open(os.path.join(SRC_DIR, name + '.png')).convert('RGBA'))
    bg = halo(src[:, :, :3], flood(bg_mask(src[:, :, :3])))
    src[:, :, 3] = np.where(bg, 0, 255)
    ys, xs = np.nonzero(src[:, :, 3] > 0)
    if len(ys) == 0:
        raise SystemExit(f'{name}: background removal deleted the whole picture')
    crop = src[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    op = crop[:, :, 3] > 0
    flat = crop[:, :, :3][op].astype(np.int32)
    idx = np.argmin(((flat[:, None, :] - PAL[None, :, :]) ** 2).sum(2), 1)
    snapped = np.zeros_like(crop)
    snapped[:, :, :3][op] = PAL[idx]
    snapped[:, :, 3] = np.where(op, 255, 0)
    cols = {tuple(int(v) for v in c) for c in snapped[:, :, :3][op]}
    off = cols - {tuple(int(v) for v in c) for c in PAL}
    if off:
        raise SystemExit(f'{name}: {len(off)} colours outside the palette')
    # a kept pixel that is still lawn green is leftover background
    r, g, b = snapped[:, :, 0].astype(np.int16), snapped[:, :, 1].astype(np.int16), snapped[:, :, 2].astype(np.int16)
    still = op & (np.abs(r - 112) + np.abs(g - 181) + np.abs(b - 151) < 30)
    if still.mean() > 0.02:
        raise SystemExit(f'{name}: background still covers {still.mean():.0%} of the picture')
    coll = np.zeros_like(snapped)
    coll[:, :, :3][op] = (255, 255, 255)
    coll[:, :, 3] = np.where(op, 255, 0)
    return snapped, coll, int(bg.sum()), int(still.sum())


def is_house(s):
    """unnamed footprints that can hold one house, not a campus block"""
    if s.get('name') != 'building':
        return False
    if s.get('type') not in ('small', 'stamp:house'):
        return False
    # the workers' colony east of the gymkhana is laid out by colony.py
    if 405 <= s['x'] < 445 and 377 <= s['y'] < 509:
        return False
    # the small house the user removed, just west of that colony
    if s.get('osm') == 'w360851324':
        return False
    # the shed west of VK Bhagirath mess
    if s.get('osm') == 'w360851304':
        return False
    w, h = s['w'], s['h']
    if min(w, h) < 2 or max(w, h) > 22:
        return False
    if w * h < 8 or w * h > 100:
        return False
    return True


def road_tiles(M):
    """ground cells that are road or path, and decor cells that are kerb, hedge or footpath"""
    ground = np.array(next(l['data'] for l in M['layers'] if l['name'] == 'ground'), np.int32)
    decor = np.array(next(l['data'] for l in M['layers'] if l['name'] == 'decor'), np.int32)
    ground = ground.reshape(M['height'], M['width'])
    decor = decor.reshape(M['height'], M['width'])
    street = json.load(open('tiled/tilesets/street.tsj'))
    first = next(r['firstgid'] for r in M['tilesets'] if r['source'].endswith('street.tsj'))
    block = []
    for t in street['tiles']:
        kind = str(t.get('type') or '')
        if kind.startswith(('hedge', 'kerb', 'paver', 'asphalt', 'ramp', 'zebra')):
            block.append(first + t['id'])
    return ground, decor, np.array(block, np.int32)


def occupied(ground, decor, block, x, y, w, h, MW, MH):
    tx0, ty0 = max(0, x // T), max(0, y // T)
    tx1, ty1 = min(MW, (x + w + T - 1) // T), min(MH, (y + h + T - 1) // T)
    if tx1 <= tx0 or ty1 <= ty0:
        return True
    g = ground[ty0:ty1, tx0:tx1]
    d = decor[ty0:ty1, tx0:tx1]
    return bool((((g >= 1) & (g <= 48)) | np.isin(d, block)).any())


def clear_lot(ground, decor, block, x, y, w, h, MW, MH):
    """drop tile rows and columns that sit on a road, a path, a hedge or a footpath"""
    x0, y0, x1, y1 = x, y, x + w, y + h
    for _ in range(8):
        if x1 - x0 <= T * 2 or y1 - y0 <= T * 2:
            break
        moved = False
        if occupied(ground, decor, block, x0, y0, T, y1 - y0, MW, MH):
            x0 += T
            moved = True
        if x1 - x0 > T * 2 and occupied(ground, decor, block, x1 - T, y0, T, y1 - y0, MW, MH):
            x1 -= T
            moved = True
        if y1 - y0 > T * 2 and occupied(ground, decor, block, x0, y0, x1 - x0, T, MW, MH):
            y0 += T
            moved = True
        if y1 - y0 > T * 2 and occupied(ground, decor, block, x0, y1 - T, x1 - x0, T, MW, MH):
            y1 -= T
            moved = True
        if not moved:
            break
    return x0, y0, x1 - x0, y1 - y0


def shift_off(ground, decor, block, x, y, w, h, lot, MW, MH):
    """slide the house inside the lot until it no longer covers a road tile"""
    lx, ly, lw, lh = lot
    for _ in range(20):
        if not occupied(ground, decor, block, x, y, w, h, MW, MH):
            return x, y, w, h
        if occupied(ground, decor, block, x, y, 8, h, MW, MH) and x + w + 4 <= lx + lw:
            x += 4
        elif occupied(ground, decor, block, x + w - 8, y, 8, h, MW, MH) and x - 4 >= lx:
            x -= 4
        elif occupied(ground, decor, block, x, y, w, 8, MW, MH) and y + h + 4 <= ly + lh:
            y += 4
        elif occupied(ground, decor, block, x, y + h - 8, w, 8, MW, MH) and y - 4 >= ly:
            y -= 4
        else:
            return None
    if occupied(ground, decor, block, x, y, w, h, MW, MH):
        return None
    return x, y, w, h


def fit_box(aw, ah, cell_w, cell_h):
    """even scale inside the box. Same rule as colony.py."""
    if cell_w / aw <= cell_h / ah:
        nw = cell_w
        nh = max(1, int(round(nw * ah / aw)))
        if nh > cell_h:
            nh = cell_h
    else:
        nh = cell_h
        nw = max(1, int(round(nh * aw / ah)))
        if nw > cell_w:
            nw = cell_w
    return nw, nh


def rect_of(o):
    w, h = o.get('width', 0), o.get('height', 0)
    if 'gid' in o:
        return (o['x'], o['y'] - h, w, h)
    return (o['x'], o['y'], w, h)


def overlaps(a, b, gap=2):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return not (ax + aw + gap <= bx or bx + bw + gap <= ax or ay + ah + gap <= by or by + bh + gap <= ay)


def hits_campus(x, y, w, h):
    return overlaps((x, y, w, h), CAMPUS, gap=0)


def in_campus(x, y):
    cx, cy, cw, ch = CAMPUS
    return cx <= x < cx + cw and cy <= y < cy + ch


def settle(cx, cy, nw, nh, ground, decor, block, MW, MH, blocked):
    """centre the colony-sized house on the lot, then slide it off roads and other buildings.

    The slide moves away from the main campus. None if it cannot sit clear.
    """
    ccx = CAMPUS[0] + CAMPUS[2] / 2
    ccy = CAMPUS[1] + CAMPUS[3] / 2
    sx = 1 if cx >= ccx else -1
    sy = 1 if cy >= ccy else -1
    shifts = [(0, 0)]
    for dist in (8, 16, 24, 32, 48, 64):
        shifts.append((sx * dist, 0))
        shifts.append((0, sy * dist))
        shifts.append((sx * dist, sy * dist))
    for dx, dy in shifts:
        x = int(round(cx - nw / 2 + dx))
        y = int(round(cy - nh / 2 + dy))
        if x < 0 or y < 0 or x + nw > MW * T or y + nh > MH * T:
            continue
        if hits_campus(x, y, nw, nh):
            continue
        if occupied(ground, decor, block, x, y, nw, nh, MW, MH):
            continue
        rect = (x, y, nw, nh)
        if any(overlaps(rect, r) for r in blocked):
            continue
        return x, y, nw, nh
    return None


def style_of(osm):
    h = 2166136261
    for ch in osm:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h % 8, bool(h & 0x100)


def osm_of(o):
    for p in o.get('properties') or []:
        if p['name'] == 'osm':
            return p['value']
    return ''


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs('data/debug', exist_ok=True)
    stamps = []
    for i, name in enumerate(NAMES):
        img, coll, removed, leftover = cut_one(name)
        Image.fromarray(img).save(f'{OUT_DIR}/{name}.png')
        Image.fromarray(coll).save(f'{OUT_DIR}/{name}_collision.png')
        stamps.append(img)
        print(f'{name}: {img.shape[1]}x{img.shape[0]}  grass px {removed}  leftover lawn {leftover}')

    # proof: the eight cuts on lawn, nearest-neighbour
    thumbs = []
    for img in stamps:
        plate = np.zeros_like(img)
        plate[:, :] = (110, 196, 116, 255)
        op = img[:, :, 3] > 0
        plate[op] = img[op]
        thumbs.append(Image.fromarray(plate[:, :, :3]).resize(
            (100, max(64, int(100 * plate.shape[0] / plate.shape[1]))), Image.NEAREST))
    gap = 6
    sheet = Image.new('RGB', (sum(t.width for t in thumbs) + gap * (len(thumbs) - 1), max(t.height for t in thumbs)), (110, 196, 116))
    x = 0
    for t in thumbs:
        sheet.paste(t, (x, sheet.height - t.height))
        x += t.width + gap
    sheet.save('data/debug/houses_palette.png')

    slots = json.load(open(SLOTS))
    targets = [s for s in slots if is_house(s)]
    by_osm = {}
    for s in targets:
        if s['osm'] in by_osm:
            raise SystemExit(f'duplicate osm {s["osm"]}')
        by_osm[s['osm']] = s
    print(f'houses {len(targets)}  (named and large footprints skipped)')

    if not os.path.exists(BACKUP):
        shutil.copy2(MAP, BACKUP)

    M = json.load(open(MAP))
    assert (M['width'], M['height']) == (612, 774), (M['width'], M['height'])
    MW = M['width']
    MH = M['height']
    existing = next((r for r in M['tilesets'] if r['source'].endswith('houses.tsj')), None)
    if existing:
        first = existing['firstgid']
    else:
        end = 1
        for ref in M['tilesets']:
            ts = json.load(open(os.path.join('tiled', ref['source'].replace('../', ''))))
            end = max(end, ref['firstgid'] + ts.get('tilecount', 1))
        first = end
    tw = max(im.shape[1] for im in stamps)
    th = max(im.shape[0] for im in stamps)
    tiles = []
    for i, name in enumerate(NAMES):
        im = stamps[i]
        tiles.append({
            'id': i,
            'type': 'house',
            'image': f'../generated/houses/{name}.png',
            'imagewidth': int(im.shape[1]),
            'imageheight': int(im.shape[0]),
            'properties': [
                {'name': 'name', 'type': 'string', 'value': name},
                {'name': 'collision', 'type': 'string', 'value': f'../generated/houses/{name}_collision.png'},
            ],
        })
    json.dump({
        'type': 'tileset', 'version': '1.10', 'tiledversion': '1.10.2', 'name': 'houses',
        'tilewidth': tw, 'tileheight': th, 'tilecount': len(NAMES), 'columns': 0,
        'margin': 0, 'spacing': 0, 'objectalignment': 'bottomleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': tiles,
    }, open(TILESET, 'w'), indent=1)
    if existing is None:
        M['tilesets'].append({'firstgid': first, 'source': '../tilesets/houses.tsj'})

    layers = {l['name'].split(' ')[0]: l for l in M['layers']}
    buildings = layers['buildings']
    kept = []
    slot_px = {}
    slot_obj = {}
    for o in buildings['objects']:
        kind = o.get('type') or o.get('class') or ''
        # colony.py and localities.py own these. A later run must not wipe them.
        if str(o.get('name', '')).startswith(('colony-', 'locality-')):
            kept.append(o)
            continue
        if kind == 'house' or str(o.get('name', '')).startswith('house-'):
            continue
        if kind == 'slot' and osm_of(o) in by_osm:
            slot_px[osm_of(o)] = (int(round(o['x'])), int(round(o['y'])), int(round(o['width'])), int(round(o['height'])))
            slot_obj[osm_of(o)] = o
            continue
        kept.append(o)

    ground, decor, block = road_tiles(M)
    oid = M['nextobjectid']
    placed = []
    blocked = [rect_of(o) for o in kept if o.get('width') and o.get('height')]
    counts = [0] * 8
    skipped = 0
    skipped_campus = 0
    on_road = 0
    for s in targets:
        osm = s['osm']
        if osm in slot_px:
            x, y, w, h = slot_px[osm]
        else:
            x, y, w, h = s['x'] * T, s['y'] * T, s['w'] * T, s['h'] * T
        raw_cx, raw_cy = x + w / 2, y + h / 2
        x, y, w, h = clear_lot(ground, decor, block, x, y, w, h, MW, MH)
        style, flip = style_of(osm)
        art = stamps[style]
        if in_campus(raw_cx, raw_cy) or in_campus(x + w / 2, y + h / 2):
            skipped_campus += 1
            fitted = None
        else:
            nw, nh = fit_box(art.shape[1], art.shape[0], DRAW_W, DRAW_H)
            fitted = settle(x + w / 2, y + h / 2, nw, nh, ground, decor, block, MW, MH, blocked)
        if fitted is None:
            skipped += 1
            # too thin once the road is out of the lot: keep the plain block
            if osm in slot_obj:
                kept.append(slot_obj[osm])
            else:
                kept.append({
                    'id': oid, 'name': 'building', 'type': 'slot',
                    'x': s['x'] * T, 'y': s['y'] * T, 'width': s['w'] * T, 'height': s['h'] * T,
                    'rotation': 0, 'visible': True,
                    'properties': [
                        {'name': 'type', 'type': 'string', 'value': 'small'},
                        {'name': 'osm', 'type': 'string', 'value': osm},
                    ],
                })
                oid += 1
            s['type'] = 'small'
            continue
        x, y, w, h = fitted
        if occupied(ground, decor, block, x, y, w, h, MW, M['height']):
            on_road += 1
        counts[style] += 1
        gid = first + style
        if flip:
            gid |= FLIP_H
        kept.append({
            'id': oid, 'name': f'house-{osm}', 'type': 'house', 'gid': gid,
            'x': x, 'y': y + h, 'width': w, 'height': h,
            'rotation': 0, 'visible': True,
            'properties': [
                {'name': 'osm', 'type': 'string', 'value': osm},
                {'name': 'style', 'type': 'string', 'value': NAMES[style]},
                {'name': 'source', 'type': 'string', 'value': 'small_houses.py'},
            ],
        })
        oid += 1
        placed.append((x, y, w, h))
        blocked.append((x, y, w, h))
        s['type'] = 'stamp:house'
    buildings['objects'] = kept
    M['nextobjectid'] = oid

    rects = np.array(placed, np.int32)  # x, y, w, h  top-left
    # trees standing inside a house
    props = layers['props']
    def foot_inside(o):
        fx = o['x'] + o.get('width', 0) / 2
        fy = o['y'] - 2
        return ((rects[:, 0] + 2 <= fx) & (fx <= rects[:, 0] + rects[:, 2] - 2) &
                (rects[:, 1] + 2 <= fy) & (fy <= rects[:, 1] + rects[:, 3] - 2)).any()
    before = len(props['objects'])
    props['objects'] = [o for o in props['objects'] if not (str(o.get('name', '')).startswith('bty:') and 'gid' in o and foot_inside(o))]
    dropped_props = before - len(props['objects'])

    shadows = layers['shadows']
    def shadow_inside(o):
        if not o.get('ellipse'):
            return False
        cx = o['x'] + o.get('width', 0) / 2
        cy = o['y'] + o.get('height', 0) / 2
        return ((rects[:, 0] <= cx) & (cx <= rects[:, 0] + rects[:, 2]) &
                (rects[:, 1] <= cy) & (cy <= rects[:, 1] + rects[:, 3])).any()
    before = len(shadows['objects'])
    shadows['objects'] = [o for o in shadows['objects'] if not shadow_inside(o)]
    dropped_sh = before - len(shadows['objects'])

    trees_ref = next(r for r in M['tilesets'] if r['source'].endswith('trees.tsj'))
    trees = json.load(open('tiled/tilesets/trees.tsj'))
    lo, hi = trees_ref['firstgid'], trees_ref['firstgid'] + trees['tilecount']
    above = layers['above']['data']
    cleared = 0
    for x, y, w, h in placed:
        for ty in range(y // T, (y + h + T - 1) // T):
            for tx in range(x // T, (x + w + T - 1) // T):
                if not (0 <= tx < MW and 0 <= ty < M['height']):
                    continue
                i = ty * MW + tx
                g = above[i] & 0x1FFFFFFF
                if lo <= g < hi:
                    above[i] = 0
                    cleared += 1
    layers['above']['data'] = above

    json.dump(slots, open(SLOTS, 'w'), separators=(',', ':'))
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print(f'placed {len(placed)} skipped {skipped} of which inside the main campus {skipped_campus} still on a road tile {on_road} gid {first} styles {counts}')
    print(f'props removed {dropped_props} shadows {dropped_sh} canopy tiles {cleared}')
    # named blocks must still be slots
    lib = next(s for s in slots if s['name'] == 'BITS Library')
    assert lib['type'] == 'small', lib['type']


if __name__ == '__main__':
    main()
