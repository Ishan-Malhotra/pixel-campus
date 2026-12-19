"""Place the library picture on the north side of the marked lot.

  python3 tools/v4/place_library.py

Art: art/pieces/library.png (saved once; never overwritten).
Border grass is keyed off. The corner sparkle drops. The green fringe
on the shadow drops. The first fit was the largest size inside
GOD 5746,2414 384×298. It is now 1.25× that, grown from the middle,
then shifted 64 px left. The source is a smooth render, so each game
pixel is the average of the pixels it covers, then snapped to the
palette with no dither.

The entrance stairs are on the left of the picture, so it is not mirrored.
The whole picture blocks. Does not rerun blueprint. A later
blueprint.py --force wipes the stamp; run this again after.
The slot stays removed, so that rebuild does not draw the beige block.
"""
import json, os, shutil, sys
from collections import deque
from datetime import datetime
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiled_kit

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

SRC = 'art/pieces/library.png'
INCOMING = (
    '/Users/ishanmalhotra/.cursor/projects/Users-ishanmalhotra-Documents-campus/assets/'
    'image-6c07d8ca-5314-46e4-bb72-77d262c8b841.png'
)
STAMP = 'tiled/stamps/library.png'
COLL = 'tiled/stamps/library_collision.png'
TILESET = 'tiled/tilesets/library.tsj'
MAP = 'tiled/maps/phase1.tmj'
# The box the user marked. The first fit filled it from the top.
BOX = (5746, 2414, 384, 298)
GROW = 1.25
SHIFT_X = -64
# Stay off the west footpath (pavers end at x=5520; shrubs near 5534),
# the south hedge (y=2832), and the lecture theatre (x=6160).
LIMITS = (5568, 2816, 6144)
PAL = np.array(tiled_kit.PAL_IMG.getpalette()[:384], np.int32).reshape(-1, 3)


def flood_from(mask, seeds):
    h, w = mask.shape
    out = np.zeros((h, w), bool)
    q = deque()
    for y, x in seeds:
        if 0 <= y < h and 0 <= x < w and mask[y, x] and not out[y, x]:
            out[y, x] = True
            q.append((y, x))
    while q:
        y, x = q.popleft()
        for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not out[yy, xx]:
                out[yy, xx] = True
                q.append((yy, xx))
    return out


def grow(mask, seed):
    h, w = mask.shape
    cur = np.zeros((h, w), bool)
    y, x = seed
    if not mask[y, x]:
        return cur
    cur[y, x] = True
    while True:
        nxt = cur.copy()
        nxt[1:] |= cur[:-1]
        nxt[:-1] |= cur[1:]
        nxt[:, 1:] |= cur[:, :-1]
        nxt[:, :-1] |= cur[:, 1:]
        nxt &= mask
        if nxt.sum() == cur.sum():
            return nxt
        cur = nxt


def key_building(rgb):
    """Border grass off, then only the building (the sparkle in the corner drops)."""
    h, w = rgb.shape[:2]
    r, g, b = (rgb[:, :, i].astype(int) for i in range(3))
    grass = (g > r + 18) & (g > b + 18) & (g > 95)
    edge = []
    for y in range(h):
        edge.append((y, 0))
        edge.append((y, w - 1))
    for x in range(w):
        edge.append((0, x))
        edge.append((h - 1, x))
    bg = flood_from(grass, edge)
    keep = ~bg
    cy, cx = h // 2, w // 2
    if not keep[cy, cx]:
        found = None
        for rad in range(1, 80):
            for y, x in ((cy - rad, cx), (cy + rad, cx), (cy, cx - rad), (cy, cx + rad)):
                if 0 <= y < h and 0 <= x < w and keep[y, x]:
                    found = (y, x)
                    break
            if found:
                break
        if not found:
            raise SystemExit('no building pixel near the centre of the picture')
        cy, cx = found
    keep = grow(keep, (cy, cx))
    alpha = np.where(keep, 255, 0).astype(np.uint8)
    trans = alpha == 0
    for _ in range(3):
        touch = np.zeros_like(trans)
        touch[1:] |= trans[:-1]
        touch[:-1] |= trans[1:]
        touch[:, 1:] |= trans[:, :-1]
        touch[:, :-1] |= trans[:, 1:]
        fringe = (~trans) & touch & (g > r) & (g >= b)
        n = int(fringe.sum())
        print(f'shadow fringe removed {n}')
        if n > 8000:
            raise SystemExit('fringe cleanup ate the building')
        if n == 0:
            break
        trans[fringe] = True
        alpha[fringe] = 0
    ys, xs = np.nonzero(alpha > 0)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)
    return np.dstack([rgb[y0:y1, x0:x1], alpha[y0:y1, x0:x1]])


def fit(sw, sh):
    """first-fit size inside the marked box, then the grown size"""
    bw, bh = BOX[2], BOX[3]
    base = min(bw / sw, bh / sh)
    nw0 = max(1, int(round(sw * base)))
    nh0 = max(1, int(round(sh * base)))
    nw = max(1, int(round(sw * base * GROW)))
    nh = max(1, int(round(sh * base * GROW)))
    return nw0, nh0, nw, nh


def origin(nw, nh, nw0, nh0):
    bx, by, bw, _bh = BOX
    ox0 = bx + (bw - nw0) // 2
    oy0 = by
    return ox0 - (nw - nw0) // 2 + SHIFT_X, oy0 - (nh - nh0) // 2


def build_stamp():
    raw = np.array(Image.open(SRC).convert('RGB'))
    cut = key_building(raw)
    sh, sw = cut.shape[:2]
    nw0, nh0, nw, nh = fit(sw, sh)
    print(f'keyed building {sw}x{sh} -> {nw}x{nh}')
    if os.path.exists(STAMP):
        existing = np.array(Image.open(STAMP).convert('RGBA'))
        if existing.shape[1] == nw and existing.shape[0] == nh:
            print(f'keeping existing stamp {nw}x{nh}')
            return existing, nw0, nh0
    im = Image.fromarray(cut).resize((nw, nh), Image.BOX)
    arr = np.array(im)
    op = arr[:, :, 3] >= 128
    snapped_rgb = np.array(
        Image.fromarray(arr[:, :, :3]).quantize(
            palette=tiled_kit.PAL_IMG, dither=Image.Dither.NONE
        ).convert('RGB')
    )
    snapped = np.dstack([snapped_rgb, np.where(op, 255, 0).astype(np.uint8)])
    allowed = {tuple(int(v) for v in c) for c in PAL}
    cols = {tuple(int(v) for v in c) for c in snapped[:, :, :3][snapped[:, :, 3] > 0]}
    off = cols - allowed
    if off:
        raise SystemExit(f'stamp has {len(off)} colours outside the palette: {list(off)[:6]}')
    coll = np.zeros_like(snapped)
    coll[:, :, :3][op] = (255, 255, 255)
    coll[:, :, 3] = np.where(op, 255, 0)
    os.makedirs('tiled/stamps', exist_ok=True)
    os.makedirs('data/debug', exist_ok=True)
    Image.fromarray(snapped).save(STAMP)
    Image.fromarray(coll).save(COLL)
    Image.fromarray(snapped).resize((nw * 3, nh * 3), Image.NEAREST).save(
        'data/debug/library_stamp_3x.png'
    )
    return snapped, nw0, nh0


def place(snapped, nw0, nh0):
    nh, nw = snapped.shape[:2]
    ox, oy = origin(nw, nh, nw0, nh0)
    print(f'stamp {nw}x{nh} at ({ox}, {oy}) east {ox + nw} south {oy + nh}')
    west_min, south_max, east_max = LIMITS
    if ox < west_min or oy + nh > south_max or ox + nw > east_max:
        raise SystemExit('stamp reaches the footpath, the south hedge, or the lecture theatre')

    stamp = datetime.now().strftime('%H%M')
    backup = f'tiled/maps/phase1.backup-{stamp}-library.tmj'
    shutil.copy2(MAP, backup)
    print('backup', backup)

    mtime = os.path.getmtime(MAP)
    M = json.load(open(MAP))
    if M['width'] != 612:
        raise SystemExit(f"map is {M['width']}x{M['height']}, expected width 612")
    layers = {l['name'].split(' ')[0]: l for l in M['layers']}

    end = 1
    for ref in M['tilesets']:
        ts = json.load(open(os.path.join('tiled', ref['source'].replace('../', ''))))
        end = max(end, ref['firstgid'] + ts.get('tilecount', 1))
    first = end
    json.dump({
        'type': 'tileset', 'version': '1.10', 'tiledversion': '1.10.2',
        'name': 'library', 'tilewidth': nw, 'tileheight': nh,
        'tilecount': 1, 'columns': 0, 'margin': 0, 'spacing': 0,
        'objectalignment': 'topleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': [{
            'id': 0, 'type': 'stamp',
            'image': '../stamps/library.png',
            'imagewidth': nw, 'imageheight': nh,
            'properties': [
                {'name': 'collision', 'type': 'string', 'value': '../stamps/library_collision.png'},
            ],
        }],
    }, open(TILESET, 'w'), indent=1)
    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('library.tsj')]
    M['tilesets'].append({'firstgid': first, 'source': '../tilesets/library.tsj'})

    def ours(o):
        return any(p.get('name') == 'source' and p.get('value') == 'place_library.py'
                   for p in o.get('properties') or [])

    buildings = [o for o in layers['buildings']['objects'] if not ours(o)]
    for o in buildings:
        if o.get('gid'):
            continue
        x, y = o.get('x', 0), o.get('y', 0)
        w, h = o.get('width') or 0, o.get('height') or 0
        if x < ox + nw and x + w > ox and y < oy + nh and y + h > oy:
            raise SystemExit(f'overlaps {o.get("name")} at ({x}, {y}) {w}x{h}')
    oid = M['nextobjectid']
    buildings.append({
        'id': oid, 'name': 'library', 'type': 'stamp',
        'gid': first, 'x': ox, 'y': oy + nh, 'width': nw, 'height': nh,
        'rotation': 0, 'visible': True,
        'properties': [{'name': 'source', 'type': 'string', 'value': 'place_library.py'}],
    })
    oid += 1
    layers['buildings']['objects'] = buildings

    def on_building(px, py):
        ix, iy = int(px) - ox, int(py) - oy
        return 0 <= ix < nw and 0 <= iy < nh and snapped[iy, ix, 3] > 0

    removed = []
    keep = []
    for o in layers['props']['objects']:
        foot_x = o['x'] + (o.get('width') or 0) / 2
        foot_y = o['y']
        if on_building(foot_x, foot_y):
            removed.append((o.get('id'), o.get('name'), round(foot_x), round(foot_y)))
            continue
        keep.append(o)
    layers['props']['objects'] = keep

    shadows = []
    dropped_sh = 0
    for o in layers['shadows']['objects']:
        cx = o['x'] + o.get('width', 0) / 2
        cy = o['y'] + o.get('height', 0) / 2
        if on_building(cx, cy):
            dropped_sh += 1
            continue
        shadows.append(o)
    layers['shadows']['objects'] = shadows

    # The name follows the building.
    for o in layers['events']['objects']:
        if o.get('name') == 'BITS Library':
            o['x'], o['y'] = ox, oy
            o['width'], o['height'] = nw, nh
            print('zone moved to the stamp')

    if os.path.getmtime(MAP) != mtime:
        raise SystemExit('the map changed while this stamp was being placed; re-run')
    M['nextobjectid'] = oid
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print(f'removed {len(removed)} props', removed, 'shadows', dropped_sh, 'gid', first)


def main():
    if not os.path.exists(SRC):
        if not os.path.exists(INCOMING):
            raise SystemExit(f'missing {SRC} and {INCOMING}')
        Image.open(INCOMING).convert('RGB').save(SRC)
        print('saved', SRC)
    snapped, nw0, nh0 = build_stamp()
    place(snapped, nw0, nh0)


if __name__ == '__main__':
    main()
