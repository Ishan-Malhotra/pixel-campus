"""Fill the town blocks around the campus from the OpenStreetMap streets.

The satellite of this map is dense housing west, south, and north of the
campus, on the streets OSM already drew. A tile is in a locality when a road
lies within 22 tiles on every side, so open fields (a road on one side only)
stay empty. The drawn main campus, the gymkhana, the forest, and the workers'
colony are left as they are. Houses are the colony size, 120×96, on an 8×6
plot with a 2-tile grass gap. Named buildings stay. Does not rerun blueprint.

  python3 tools/v4/localities.py
  python3 tools/v4/tiled_to_game.py tiled/maps/phase1.tmj
"""
import json, os, shutil
import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

MAP = 'tiled/maps/phase1.tmj'
SLOTS = 'data/phase1_slots.json'
BACKUP = 'tiled/maps/phase1.backup-2237-localities.tmj'
T = 16
DRAW_W, DRAW_H = 120, 96
REACH = 36
# drawn main campus, tile (197, 146), 187×230
CAMPUS = (197, 146, 187, 230)
# gymkhana stamp, with a one-tile skirt
GYM = (344, 353, 50, 85)
FOREST = ((432, 248, 32, 140), (250, 476, 180, 108))
COLONY = (405, 377, 40, 132)
HW, HH = 8, 6
GAP = 2
FLIP_H = 0x80000000
NAMES = [
    'purple_door', 'purple_windows', 'red_door', 'pink_door',
    'grey_roof', 'pink_siding', 'blue_door', 'blue_wide',
]


def fit_box(aw, ah, cell_w, cell_h):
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


def tilebox(box):
    x, y, w, h = box
    return x * T, y * T, w * T, h * T


def main():
    sizes = []
    for name in NAMES:
        im = Image.open(f'tiled/generated/houses/{name}.png')
        sizes.append(fit_box(im.size[0], im.size[1], DRAW_W, DRAW_H))

    if not os.path.exists(BACKUP):
        shutil.copy2(MAP, BACKUP)

    M = json.load(open(MAP))
    H, W = M['height'], M['width']
    assert (W, H) == (612, 774), (W, H)
    g = np.array(next(l['data'] for l in M['layers'] if l['name'] == 'ground'), np.int32).reshape(H, W)
    decor = np.array(next(l['data'] for l in M['layers'] if l['name'] == 'decor'), np.int32).reshape(H, W)
    road = (g >= 1) & (g <= 48)
    street = json.load(open('tiled/tilesets/street.tsj'))
    first = next(r['firstgid'] for r in M['tilesets'] if r['source'].endswith('street.tsj'))
    block = []
    for t in street['tiles']:
        kind = str(t.get('type') or '')
        if kind.startswith(('hedge', 'kerb', 'paver', 'asphalt', 'ramp', 'zebra')):
            block.append(first + t['id'])
    block = np.array(block, np.int32)
    solid = road | np.isin(decor, block)

    INF = np.int16(9999)
    left = np.full((H, W), INF)
    right = np.full((H, W), INF)
    up = np.full((H, W), INF)
    down = np.full((H, W), INF)
    for y in range(H):
        last = -9999
        for x in range(W):
            if road[y, x]:
                last = x
            left[y, x] = x - last
        last = 9999
        for x in range(W - 1, -1, -1):
            if road[y, x]:
                last = x
            right[y, x] = last - x
    for x in range(W):
        last = -9999
        for y in range(H):
            if road[y, x]:
                last = y
            up[y, x] = y - last
        last = 9999
        for y in range(H - 1, -1, -1):
            if road[y, x]:
                last = y
            down[y, x] = last - y
    # a street block: the grass between two roads is at most 36 tiles across.
    # open fields are wider than that on both axes, so they stay empty.
    span_x = left.astype(np.int32) + right.astype(np.int32)
    span_y = up.astype(np.int32) + down.astype(np.int32)
    between = ((span_x <= REACH) & (left < 9000) & (right < 9000)) | ((span_y <= REACH) & (up < 9000) & (down < 9000))
    enclosed = between & ~road & (g != 0)

    def wipe(box):
        x, y, w, h = box
        enclosed[y:y + h, x:x + w] = False

    wipe(CAMPUS)
    wipe(GYM)
    wipe(COLONY)
    for b in FOREST:
        wipe(b)

    layers = {l['name'].split(' ')[0]: l for l in M['layers']}
    buildings = layers['buildings']
    # a rerun replaces the previous fill instead of stacking on it
    buildings['objects'] = [o for o in buildings['objects'] if not str(o.get('name', '')).startswith('locality-')]
    blocked = []
    for o in buildings['objects']:
        name = str(o.get('name') or '')
        if name.startswith(('colony-', 'house-', 'locality-')) or o.get('type') == 'house':
            blocked.append(rect_of(o))
            continue
        if name in ('', 'building'):
            continue
        x, y, w, h = rect_of(o)
        blocked.append((x - T, y - T, w + 2 * T, h + 2 * T))

    houses_gid = next(r['firstgid'] for r in M['tilesets'] if r['source'].endswith('houses.tsj'))
    oid = M['nextobjectid']
    placed = []
    step_x, step_y = HW + GAP, HH + GAP
    for ty in range(2, H - HH, step_y):
        for tx in range(2, W - HW, step_x):
            style = (ty // step_y * 3 + tx // step_x * 2) % 8
            nw, nh = sizes[style]
            x = tx * T + (HW * T - nw) // 2
            y = ty * T + (HH * T - nh) // 2
            tx0, ty0 = x // T, y // T
            tx1, ty1 = (x + nw + T - 1) // T, (y + nh + T - 1) // T
            if tx0 < 0 or ty0 < 0 or tx1 > W or ty1 > H:
                continue
            if not enclosed[ty0:ty1, tx0:tx1].all():
                continue
            if solid[ty0:ty1, tx0:tx1].any():
                continue
            rect = (x, y, nw, nh)
            if any(overlaps(rect, r, 4) for r in blocked):
                continue
            gid = houses_gid + style
            if (tx + ty) & 4:
                gid |= FLIP_H
            buildings['objects'].append({
                'id': oid, 'name': f'locality-{oid}', 'type': 'house', 'gid': gid,
                'x': x, 'y': y + nh, 'width': nw, 'height': nh,
                'rotation': 0, 'visible': True,
                'properties': [
                    {'name': 'style', 'type': 'string', 'value': NAMES[style]},
                    {'name': 'source', 'type': 'string', 'value': 'localities.py'},
                ],
            })
            oid += 1
            placed.append(rect)
            blocked.append(rect)
    M['nextobjectid'] = oid

    # the big unnamed slabs in these blocks are the lots the houses replace
    kept = []
    dropped = []
    for o in buildings['objects']:
        name = str(o.get('name') or '')
        kind = o.get('type') or ''
        if kind == 'slot' and name == 'building':
            x, y, w, h = rect_of(o)
            cx, cy = int((x + w / 2) // T), int((y + h / 2) // T)
            if 0 <= cx < W and 0 <= cy < H and enclosed[cy, cx]:
                dropped.append(o)
                continue
        kept.append(o)
    buildings['objects'] = kept

    slots = json.load(open(SLOTS))
    dropped_osm = set()
    for o in dropped:
        for p in o.get('properties') or []:
            if p['name'] == 'osm':
                dropped_osm.add(p['value'])
    marked = 0
    for s in slots:
        if s.get('osm') in dropped_osm and s.get('type') in ('small', 'stamp:house'):
            s['type'] = 'stamp:locality'
            marked += 1
    json.dump(slots, open(SLOTS, 'w'), separators=(',', ':'))
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))

    # proof: enclosed grass in green, new houses in the facade tan, campus left grey
    scale = 4
    sub_road = road[::scale, ::scale]
    sub = enclosed[::scale, ::scale]
    img = np.zeros(sub_road.shape + (3,), np.uint8)
    img[:] = (40, 70, 48)
    img[sub_road] = (90, 96, 104)
    img[sub] = (120, 176, 96)
    for x, y, w, h in placed:
        x0, y0 = x // T // scale, y // T // scale
        x1, y1 = (x + w) // T // scale + 1, (y + h) // T // scale + 1
        img[max(0, y0):y1, max(0, x0):x1] = (196, 164, 112)
    Image.fromarray(img).save('data/debug/localities_mask.png')
    print(f'placed {len(placed)}  unnamed slabs removed {len(dropped)}  slots marked {marked}')


if __name__ == '__main__':
    main()
