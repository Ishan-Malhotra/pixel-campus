"""Place the user's picture on the building in front of the messes.

  python3 tools/v4/place_warden.py

Art: art/pieces/warden.png (saved once; never overwritten).
Border grass is keyed off. The corner sparkle drops. The green fringe
on the shadow drops. The picture is 1.25× the first fit (100×130).
The source is a smooth render, so each game pixel is the average of
the pixels it covers, then snapped to the palette with no dither.
Nearest-neighbour was picking the fringe and breaking the outline.
South windows stay on the south edge of the lot. The east edge stays
at the footpath (x=4096). The extra width grows west, clear of the mess.
A left-right mirror of the same picture sits in front of KG mess and
Shankar Vyas mess, west edge on their west footpath, steps toward the road.

No zone is added, so the map does not name it.

The hedge immediately south of the lot, column 255 from row 302 through
307, is the hedge in front of the building. Those tiles become the lawn
beside them. Row 308 keeps a finished hedge end, and the hedge from
there south stays.

The whole picture blocks. Does not rerun blueprint. A later
blueprint.py --force wipes the stamp; run this again after.
"""
import json, os, shutil, sys
from collections import deque
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiled_kit

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

SRC = 'art/pieces/warden.png'
INCOMING = (
    '/Users/ishanmalhotra/.cursor/projects/Users-ishanmalhotra-Documents-campus/assets/'
    'Frame_1-3aac4624-374f-496d-9398-c0ba44feca5b.jpg'
)
STAMP = 'tiled/stamps/warden.png'
COLL = 'tiled/stamps/warden_collision.png'
TILESET = 'tiled/tilesets/warden.tsj'
MAP = 'tiled/maps/phase1.tmj'
T = 16
# OSM way w360846141, east of Ram-Budh mess, west of the footpath.
LOT = (4016, 4624, 80, 208)
# The footpath starts here. The asphalt is further east. Stay off both.
ROAD_X = 4096
# First fit was the lot width. This is that size plus a quarter.
SCALE = 1.25
# Ram-Budh mess ends at x=3953. Leave a gap.
MESS_RIGHT = 3961
# Hedge in front of the south face: the run that starts at the lot's
# south edge and stops at Budh's north edge (row 308).
HEDGE_COL = 255
HEDGE_ROWS = range(302, 308)
HEDGE_END_ROW = 308
HEDGE_END_TOP = 229
OSM = 'w360846141'
FLIP_H = 0x80000000
# Same picture, flipped. West edge on the footpath (x=4976). South edge
# lines up with the mess. The road is to the west, so the mirror faces it.
MIRRORS = (
    # name, osm slot to replace, x, y (top)
    ('kg', 'w360846146', 4976, 4686),
    ('sv', 'w360846143', 4976, 6334),
)
# Hedge in front of each mirror: the west column, from the south edge
# down to the next hostel. The lawn tile is the one to the east.
MIRROR_HEDGES = (
    # col, rows to clear, row that becomes the hedge end
    (311, range(301, 308), 308),
    (311, range(404, 412), 412),
)
# Same facing as the Ram-Budh copy. East of RP mess. East edge on the
# footpath (pavers start at x=6288), so the steps face the road.
SAME = (
    # name, osm slot to replace, x, y (top)
    ('rp', 'w360851309', 6188, 4702),
)
# Hedge in front of that copy. The lawn is to the west.
SAME_HEDGES = (
    (392, range(302, 308), 308),
)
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


def build_stamp():
    raw = np.array(Image.open(SRC).convert('RGB'))
    cut = key_building(raw)
    sh, sw = cut.shape[:2]
    print(f'keyed building {sw}x{sh}')
    # First fit used the lot width. 1.25× that, aspect kept.
    base_w = LOT[2]
    base_h = max(1, int(round(sh * base_w / sw)))
    nw = max(1, int(round(base_w * SCALE)))
    nh = max(1, int(round(base_h * SCALE)))
    # Average the source pixels in each game pixel, then snap. The render
    # has thousands of edge colours; nearest was skipping the outline.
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
    Image.fromarray(snapped).resize((nw * 4, nh * 4), Image.NEAREST).save(
        'data/debug/warden_stamp_4x.png'
    )
    return snapped


def place(snapped):
    nh, nw = snapped.shape[:2]
    # South edge stays. East edge stays on the footpath. The extra size
    # grows west and north, still clear of the mess and the road.
    south = LOT[1] + LOT[3]
    ox = ROAD_X - nw
    oy = south - nh
    print(f'stamp {nw}x{nh} at ({ox}, {oy}) east {ox + nw} south {oy + nh}')
    if ox < MESS_RIGHT or oy + nh != south or ox + nw != ROAD_X:
        raise SystemExit('stamp reaches the mess or the road')

    backup = 'tiled/maps/phase1.backup-1742-warden-rp.tmj'
    if not os.path.exists(backup):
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
        'name': 'warden', 'tilewidth': nw, 'tileheight': nh,
        'tilecount': 1, 'columns': 0, 'margin': 0, 'spacing': 0,
        'objectalignment': 'topleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': [{
            'id': 0, 'type': 'stamp',
            'image': '../stamps/warden.png',
            'imagewidth': nw, 'imageheight': nh,
            'properties': [
                {'name': 'collision', 'type': 'string', 'value': '../stamps/warden_collision.png'},
            ],
        }],
    }, open(TILESET, 'w'), indent=1)
    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('warden.tsj')]
    M['tilesets'].append({'firstgid': first, 'source': '../tilesets/warden.tsj'})

    drop_osm = {OSM} | {osm for _, osm, _, _ in MIRRORS} | {osm for _, osm, _, _ in SAME}

    def ours(o):
        if any(p.get('name') == 'source' and p.get('value') == 'place_warden.py'
               for p in o.get('properties') or []):
            return True
        if o.get('type') != 'slot':
            return False
        return any(p.get('name') == 'osm' and p.get('value') in drop_osm
                   for p in o.get('properties') or [])

    buildings = [o for o in layers['buildings']['objects'] if not ours(o)]
    oid = M['nextobjectid']
    placed = [(ox, oy, False)]
    buildings.append({
        'id': oid, 'name': '', 'type': 'stamp',
        'gid': first, 'x': ox, 'y': oy + nh, 'width': nw, 'height': nh,
        'rotation': 0, 'visible': True,
        'properties': [{'name': 'source', 'type': 'string', 'value': 'place_warden.py'}],
    })
    oid += 1
    for tag, _osm, mx, my in MIRRORS:
        buildings.append({
            'id': oid, 'name': '', 'type': 'stamp',
            'gid': first | FLIP_H, 'x': mx, 'y': my + nh, 'width': nw, 'height': nh,
            'rotation': 0, 'visible': True,
            'properties': [
                {'name': 'source', 'type': 'string', 'value': 'place_warden.py'},
                {'name': 'mirror', 'type': 'bool', 'value': True},
                {'name': 'where', 'type': 'string', 'value': tag},
            ],
        })
        oid += 1
        placed.append((mx, my, True))
        print(f'mirror {tag} {nw}x{nh} at ({mx}, {my})')
    for tag, _osm, mx, my in SAME:
        if mx < 6169 or mx + nw > 6288:
            raise SystemExit(f'{tag} reaches the mess or the road')
        buildings.append({
            'id': oid, 'name': '', 'type': 'stamp',
            'gid': first, 'x': mx, 'y': my + nh, 'width': nw, 'height': nh,
            'rotation': 0, 'visible': True,
            'properties': [
                {'name': 'source', 'type': 'string', 'value': 'place_warden.py'},
                {'name': 'where', 'type': 'string', 'value': tag},
            ],
        })
        oid += 1
        placed.append((mx, my, False))
        print(f'same {tag} {nw}x{nh} at ({mx}, {my})')
    layers['buildings']['objects'] = buildings

    def on_building(px, py):
        for bx, by, mirror in placed:
            ix, iy = int(px) - bx, int(py) - by
            if not (0 <= ix < nw and 0 <= iy < nh):
                continue
            sx = (nw - 1 - ix) if mirror else ix
            if snapped[iy, sx, 3] > 0:
                return True
        return False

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

    decor = layers['decor']['data']
    mw = M['width']
    cleared = 0
    for r in HEDGE_ROWS:
        i = r * mw + HEDGE_COL
        west = decor[r * mw + (HEDGE_COL - 1)]
        if west == 0:
            raise SystemExit(f'no lawn tile west of the hedge at row {r}')
        decor[i] = west
        cleared += 1
    end_i = HEDGE_END_ROW * mw + HEDGE_COL
    decor[end_i] = HEDGE_END_TOP
    for col, rows, end_row in MIRROR_HEDGES:
        for r in rows:
            i = r * mw + col
            lawn = decor[r * mw + col + 1]
            if lawn == 0:
                raise SystemExit(f'no lawn tile east of the hedge at row {r}')
            decor[i] = lawn
            cleared += 1
        decor[end_row * mw + col] = HEDGE_END_TOP
    for col, rows, end_row in SAME_HEDGES:
        for r in rows:
            i = r * mw + col
            lawn = decor[r * mw + col - 1]
            if lawn == 0:
                raise SystemExit(f'no lawn tile west of the hedge at row {r}')
            decor[i] = lawn
            cleared += 1
        decor[end_row * mw + col] = HEDGE_END_TOP

    slots = json.load(open('data/phase1_slots.json'))
    origins = {OSM: (ox, oy, False)}
    for _tag, osm, mx, my in MIRRORS:
        origins[osm] = (mx, my, True)
    for _tag, osm, mx, my in SAME:
        origins[osm] = (mx, my, False)
    for s in slots:
        hit = origins.get(s.get('osm'))
        if not hit:
            continue
        sx, sy, mirror = hit
        s['x'], s['y'] = sx // T, sy // T
        s['w'], s['h'] = (nw + T - 1) // T, (nh + T - 1) // T
        s['type'] = 'stamp:warden_m' if mirror else 'stamp:warden'
    json.dump(slots, open('data/phase1_slots.json', 'w'))

    if os.path.getmtime(MAP) != mtime:
        raise SystemExit('the map changed while this stamp was being placed; re-run')
    M['nextobjectid'] = oid
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print(f'removed {len(removed)} props', removed, 'shadows', dropped_sh,
          'hedge tiles', cleared, 'gid', first)


def main():
    if not os.path.exists(SRC):
        if not os.path.exists(INCOMING):
            raise SystemExit(f'missing {SRC} and {INCOMING}')
        Image.open(INCOMING).convert('RGB').save(SRC)
        print('saved', SRC)
    snapped = build_stamp()
    place(snapped)


if __name__ == '__main__':
    main()
