"""Fill the grass east of the gymkhana with a workers' colony.

GOD 6492,6045 623×2090 (tiles 405,377 40×132). Three houses to a row. Each
drawing is 1.5 times the first colony cell (80×64), so 120×96, inside an 8×6
tile plot. The ground between them stays grass. Trees stand in the side grass.
The houses block. The small house at GOD 6446,5952 100×87 is removed. Does not
rerun blueprint.

  python3 tools/v4/colony.py
  python3 tools/v4/tiled_to_game.py tiled/maps/phase1.tmj
"""
import json, os, shutil, sys
import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

MAP = 'tiled/maps/phase1.tmj'
SLOTS = 'data/phase1_slots.json'
BACKUP = 'tiled/maps/phase1.backup-2150-colony.tmj'
T = 16
# the marked grass
TX, TY, TW, TH = 405, 377, 40, 132
# three houses across. 1.5 times the first cell (5×4 tiles, 80×64 px).
COLS = 3
HW, HH = 8, 6
GAP = 2
DRAW_W, DRAW_H = int(5 * T * 1.5), int(4 * T * 1.5)   # 120 × 96
# the stray cottage just west of the colony
DROP = (6446, 5952, 100, 87)
TRUNK_GID = 130        # tree_round_big_trunk
CANOPY_GID = 152       # tree_round_big_canopy_cell, one tile above the trunk
FLIP_H = 0x80000000


def art_size(name):
    im = Image.open(f'tiled/generated/houses/{name}.png')
    return im.size  # w, h


def fit(aw, ah, cell_w, cell_h):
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


def main():
    names = [
        'purple_door', 'purple_windows', 'red_door', 'pink_door',
        'grey_roof', 'pink_siding', 'blue_door', 'blue_wide',
    ]
    arts = [art_size(n) for n in names]

    cols = COLS
    rows = (TH + GAP) // (HH + GAP)
    grid_w = cols * HW + (cols - 1) * GAP
    grid_h = rows * HH + (rows - 1) * GAP
    ox = (TW - grid_w) // 2
    oy = (TH - grid_h) // 2
    print(f'grid {cols}×{rows} = {cols * rows} houses, origin tile +{ox},+{oy}')

    house_tiles = set()
    houses = []
    for r in range(rows):
        for c in range(cols):
            hx = ox + c * (HW + GAP)
            hy = oy + r * (HH + GAP)
            for dy in range(HH):
                for dx in range(HW):
                    house_tiles.add((TX + hx + dx, TY + hy + dy))
            style = (r * 3 + c * 2) % 8
            aw, ah = arts[style]
            nw, nh = fit(aw, ah, DRAW_W, DRAW_H)
            px = (TX + hx) * T + (HW * T - nw) // 2
            py = (TY + hy) * T + (HH * T - nh) // 2
            houses.append((px, py, nw, nh, style, c % 2 == 1))

    if not os.path.exists(BACKUP):
        shutil.copy2(MAP, BACKUP)
    M = json.load(open(MAP))
    assert (M['width'], M['height']) == (612, 774)
    MW = M['width']
    ground = np.array(next(l['data'] for l in M['layers'] if l['name'] == 'ground'), np.int32).reshape(M['height'], MW)
    decor = np.array(next(l['data'] for l in M['layers'] if l['name'] == 'decor'), np.int32).reshape(M['height'], MW)
    above = np.array(next(l['data'] for l in M['layers'] if l['name'] == 'above'), np.int64).reshape(M['height'], MW)

    # the dirt lanes read as sand; put the original grass back, then clear only under the houses
    B = json.load(open(BACKUP))
    bground = np.array(next(l['data'] for l in B['layers'] if l['name'] == 'ground'), np.int32).reshape(B['height'], B['width'])
    bdecor = np.array(next(l['data'] for l in B['layers'] if l['name'] == 'decor'), np.int32).reshape(B['height'], B['width'])
    ground[TY:TY + TH, TX:TX + TW] = bground[TY:TY + TH, TX:TX + TW]
    decor[TY:TY + TH, TX:TX + TW] = bdecor[TY:TY + TH, TX:TX + TW]
    for tx, ty in house_tiles:
        decor[ty, tx] = 0
    # old tree crowns were left on the grass after their trunks were removed
    above[TY:TY + TH, TX:TX + TW] = 0

    x0, y0 = TX * T, TY * T
    x1, y1 = (TX + TW) * T, (TY + TH) * T

    def in_box(px, py):
        return x0 <= px < x1 and y0 <= py < y1

    layers = {l['name'].split(' ')[0]: l for l in M['layers']}
    buildings = layers['buildings']
    kept = []
    removed_osm = set()
    for o in buildings['objects']:
        kind = o.get('type') or o.get('class') or ''
        if str(o.get('name', '')).startswith('colony-'):
            continue
        if 'gid' in o:
            top = o['y'] - o.get('height', 0)
            cx, cy = o['x'] + o.get('width', 0) / 2, top + o.get('height', 0) / 2
        else:
            cx, cy = o['x'] + o.get('width', 0) / 2, o['y'] + o.get('height', 0) / 2
        in_drop = DROP[0] <= cx < DROP[0] + DROP[2] and DROP[1] <= cy < DROP[1] + DROP[3]
        if (in_box(cx, cy) or in_drop) and kind in ('house', 'slot'):
            for p in o.get('properties') or []:
                if p['name'] == 'osm':
                    removed_osm.add(p['value'])
            continue
        kept.append(o)

    first = next(r['firstgid'] for r in M['tilesets'] if r['source'].endswith('houses.tsj'))
    oid = M['nextobjectid']
    for i, (px, py, nw, nh, style, flip) in enumerate(houses):
        gid = first + style
        if flip:
            gid |= FLIP_H
        kept.append({
            'id': oid, 'name': f'colony-{i}', 'type': 'house', 'gid': gid,
            'x': px, 'y': py + nh, 'width': nw, 'height': nh,
            'rotation': 0, 'visible': True,
            'properties': [
                {'name': 'source', 'type': 'string', 'value': 'colony.py'},
                {'name': 'style', 'type': 'string', 'value': names[style]},
            ],
        })
        oid += 1
    buildings['objects'] = kept

    props = layers['props']
    props['objects'] = [o for o in props['objects']
                        if not ('gid' in o and in_box(o['x'] + o.get('width', 0) / 2, o['y'] - 2))]
    shadows = layers['shadows']
    shadows['objects'] = [o for o in shadows['objects']
                          if not (o.get('ellipse') and in_box(o['x'] + o.get('width', 0) / 2, o['y'] + o.get('height', 0) / 2))]

    # trees in the side grass, clear of the roofs
    planted = 0
    tree_xs = [TX, TX + TW - 3]
    for tx in tree_xs:
        for ty in range(TY + 2, TY + TH - 2, 8):
            if (tx, ty) in house_tiles:
                continue
            if not (TX <= tx < TX + TW):
                continue
            props['objects'].append({
                'id': oid, 'name': 'colony-tree', 'type': 'prop', 'gid': TRUNK_GID,
                'x': tx * T, 'y': (ty + 1) * T, 'width': 48, 'height': 17,
                'rotation': 0, 'visible': True,
            })
            oid += 1
            if ty - 1 >= 0:
                above[ty - 1, tx] = CANOPY_GID
            shadows['objects'].append({
                'id': oid, 'name': 'colony-tree', 'type': 'shadow', 'ellipse': True,
                'x': tx * T - 8, 'y': (ty + 1) * T - 8, 'width': 48, 'height': 20,
                'rotation': 0, 'visible': True,
                'properties': [{'name': 'opacity', 'type': 'float', 'value': 0.25}],
            })
            oid += 1
            planted += 1

    # the old OSM cottages in this grass belong to the colony now
    slots = json.load(open(SLOTS))
    marked = 0
    for s in slots:
        if s.get('osm') == 'w360851324':
            if s.get('type') != 'removed':
                s['type'] = 'removed'
                marked += 1
            continue
        if s.get('osm') in removed_osm or (405 <= s['x'] < 445 and 377 <= s['y'] < 509 and s.get('name') == 'building'):
            if s.get('type') != 'stamp:colony':
                s['type'] = 'stamp:colony'
                marked += 1
    json.dump(slots, open(SLOTS, 'w'), separators=(',', ':'))

    for l in M['layers']:
        if l['name'] == 'ground':
            l['data'] = ground.reshape(-1).tolist()
        elif l['name'] == 'decor':
            l['data'] = decor.reshape(-1).tolist()
        elif l['name'] == 'above':
            l['data'] = above.reshape(-1).tolist()
    M['nextobjectid'] = oid
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print(f'houses {len(houses)} cell {HW}x{HH} trees {planted} old cottages {len(removed_osm)} slots {marked}')


if __name__ == '__main__':
    main()
