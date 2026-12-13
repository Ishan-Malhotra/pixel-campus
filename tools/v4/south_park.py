"""Clear the lawn trees in South Park and name that rectangle.

  python3 tools/v4/south_park.py

GOD 4269,5801 501×757 (tiles 266,362 33×48). The lawn trees whose feet stand
in the rectangle come out, with the crown tile above each one and the
shadows that belong to those trees. The street rows on the paths either
side stay, and so do the shrubs. The east hedge stays, except the entrance.

Adds a zone named South Park over the same rectangle, and the same name on
the east entrance, so the banner shows as you step in. The east hedge is
opened there (GOD 4752,5869 57×96): those hedge tiles become the lawn, and
the hedge above and below finishes with an end piece. Seven flower beds cross the south of the lawn, from the marked bands up
through GOD 4310,6138 416×238. The two beds that used to sit furthest north
are gone. Every bed is the same height, the grass lane between each pair is
8 px, and every bed mixes short drifts of pink, orange, yellow, and blue.
The blooms are half the sheet size. tiled_to_game.py plays the two poses
slowly, and the lanes stay walkable. Does not rerun blueprint, beautify, or extend. A later beautify.py plants the
lawn trees again; run this script after it.
"""
import datetime
import json
import os
import shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

MAP = 'tiled/maps/phase1.tmj'
BOX = (4269, 5801, 501, 757)  # the user's rectangle
T = 16
NAME = 'South Park'
# four horizontal bands, south to north. The last one was marked as approximate.
FLOWER_LANES = (
    (4308, 6518, 429, 19),
    (4308, 6471, 431, 19),
    (4312, 6427, 426, 23),
    (4313, 6381, 422, 22),
)
FLOWERS = 'south-park-flowers'
FLOWER_KINDS = ('pink', 'orange', 'yellow', 'blue')
FLOWER_W, FLOWER_H = 16, 8
FLOWER_STEP_X = 12
ROWS_PER_BED = 4
BEDS = 7
LANE = 8                       # the same grass gap between every pair of beds
# the east hedge, where the path meets the lawn. The gap is this box.
ENTRANCE = (4752, 5869, 57, 96)
# the lawn the flowers were extended into. The beds fill up from the south
# bands, so the two that used to be furthest north are the ones left out.
GARDEN = (4310, 6138, 416, 238)
# blooms of one colour before the next. Each bed shifts, so the drifts do not stack.
CLUMP = 5


def inside(px, py):
    x, y, w, h = BOX
    return x <= px <= x + w and y <= py <= y + h


def open_entrance(M, layers):
    """Replace the hedge tiles inside ENTRANCE with the lawn tile to their west.

    The hedge tile just above the gap becomes an end facing down, and the one
    just below an end facing up, so the row reads as a gateway.
    """
    ref = next(r for r in M['tilesets'] if r['source'].endswith('street.tsj'))
    street = json.load(open('tiled/tilesets/street.tsj'))
    first = ref['firstgid']
    type_of, gid_of = {}, {}
    for t in street['tiles']:
        typ = t.get('type') or ''
        type_of[first + t['id']] = typ
        gid_of[typ] = first + t['id']
    decor = layers['decor']
    data = decor['data']
    dw, dh = decor['width'], decor['height']
    x, y, w, h = ENTRANCE
    by_col = {}
    for r in range(dh):
        for c in range(dw):
            if c * T >= x + w or (c + 1) * T <= x or r * T >= y + h or (r + 1) * T <= y:
                continue
            gid = data[r * dw + c] & 0x1FFFFFFF
            if str(type_of.get(gid, '')).startswith('hedge'):
                by_col.setdefault(c, []).append(r)
    opened = 0
    for c, rows in by_col.items():
        for r in rows:
            west = data[r * dw + (c - 1)] & 0x1FFFFFFF if c else 0
            data[r * dw + c] = west if str(type_of.get(west, '')).startswith('grass') else gid_of['grass_0']
            opened += 1
        r0, r1 = min(rows), max(rows)
        if r0 > 0:
            north = data[(r0 - 1) * dw + c] & 0x1FFFFFFF
            if type_of.get(north) in ('hedge_v', 'hedge_post_v'):
                data[(r0 - 1) * dw + c] = gid_of['hedge_end_bottom']
        if r1 + 1 < dh:
            south = data[(r1 + 1) * dw + c] & 0x1FFFFFFF
            if type_of.get(south) in ('hedge_v', 'hedge_post_v'):
                data[(r1 + 1) * dw + c] = gid_of['hedge_end_top']
    decor['data'] = data
    return opened


def opacity(o):
    for p in o.get('properties') or []:
        if p['name'] == 'opacity':
            return p['value']
    return None


def main():
    stamp = datetime.datetime.now().strftime('%H%M')
    backup = f'tiled/maps/phase1.backup-{stamp}-south-park.tmj'
    shutil.copy(MAP, backup)
    print('backup', backup)
    M = json.load(open(MAP))
    layers = {l['name']: l for l in M['layers']}
    trees_ref = next(r for r in M['tilesets'] if r['source'].endswith('trees.tsj'))
    trees = json.load(open('tiled/tilesets/trees.tsj'))
    tree_lo = trees_ref['firstgid']
    tree_hi = tree_lo + trees['tilecount']
    kind_of = {}
    for t in trees['tiles']:
        kind_of[tree_lo + t['id']] = next(
            (p['value'] for p in t.get('properties', []) if p['name'] == 'kind'), '')

    props = layers['props']['objects']
    feet = []  # (cx, foot_y, removed)
    keep = []
    removed = []
    for o in props:
        g = (o.get('gid') or 0) & 0x1FFFFFFF
        w = o.get('width') or 0
        if tree_lo <= g < tree_hi and kind_of.get(g) == 'tree' and w >= 40:
            cx, fy = o['x'] + w / 2, o['y']
            gone = inside(cx, fy)
            feet.append((cx, fy, gone))
            if gone:
                removed.append(o)
                continue
        keep.append(o)
    layers['props']['objects'] = keep

    above = layers['above']
    data = above['data']
    aw = above['width']
    crowns = []
    for o in removed:
        ac, ar = int(o['x']) // T, int(o['y']) // T - 2
        if not (0 <= ar < above['height'] and 0 <= ac < aw):
            continue
        i = ar * aw + ac
        gid = data[i] & 0x1FFFFFFF
        if tree_lo <= gid < tree_hi and kind_of.get(gid) == 'tree':
            data[i] = 0
            crowns.append((ac, ar))
    above['data'] = data

    def nearest_removed(cx, cy):
        best_d, best_gone = None, False
        for fx, fy, gone in feet:
            d = (fx - cx) ** 2 + (fy - cy) ** 2
            if best_d is None or d < best_d:
                best_d, best_gone = d, gone
        if best_d is None:
            return False
        return best_gone and best_d < 60 ** 2

    shadows = []
    dropped_sh = 0
    for o in layers['shadows']['objects']:
        op = opacity(o)
        ow, oh = o.get('width') or 0, o.get('height') or 0
        if op in (0.12, 0.25) and nearest_removed(o['x'] + ow / 2, o['y'] + oh / 2):
            dropped_sh += 1
            continue
        shadows.append(o)
    layers['shadows']['objects'] = shadows

    events = layers['events']
    events['objects'] = [o for o in events['objects'] if o.get('name') != NAME]
    oid = M['nextobjectid']
    x, y, w, h = BOX
    for zx, zy, zw, zh in (BOX, ENTRANCE):
        events['objects'].append({
            'id': oid, 'name': NAME, 'type': 'zone', 'rotation': 0, 'visible': True,
            'x': zx, 'y': zy, 'width': zw, 'height': zh,
            'properties': [{'name': 'source', 'type': 'string', 'value': 'south_park.py'}],
        })
        oid += 1

    opened = open_entrance(M, layers)

    props = layers['props']
    def our_flower(o):
        if o.get('name') != FLOWERS:
            return False
        src = next((p.get('value') for p in o.get('properties') or [] if p.get('name') == 'source'), 'south_park.py')
        return src == 'south_park.py'
    props['objects'] = [o for o in props['objects'] if not our_flower(o)]

    def plant(x, foot_y, kind):
        nonlocal oid
        props['objects'].append({
            'id': oid, 'name': FLOWERS, 'type': 'prop',
            'x': x, 'y': foot_y, 'width': FLOWER_W, 'height': FLOWER_H,
            'rotation': 0, 'visible': True,
            'properties': [
                {'name': 'source', 'type': 'string', 'value': 'south_park.py'},
                {'name': 'flower', 'type': 'string', 'value': kind},
            ],
        })
        oid += 1

    spans = FLOWER_LANES + (GARDEN,)
    x0 = min(x for x, y, w, h in spans)
    x1 = max(x + w for x, y, w, h in spans)
    y_bottom = max(y + h for x, y, w, h in FLOWER_LANES)
    bed_h = ROWS_PER_BED * FLOWER_H
    stack = BEDS * bed_h + (BEDS - 1) * LANE
    y = y_bottom - stack
    planted = 0
    for b in range(BEDS):
        for r in range(ROWS_PER_BED):
            shift = FLOWER_STEP_X // 2 if r % 2 else 0
            x = x0 + shift
            i = 0
            while x + FLOWER_W <= x1:
                kind = FLOWER_KINDS[(i // CLUMP + b) % len(FLOWER_KINDS)]
                plant(x, y + (r + 1) * FLOWER_H, kind)
                planted += 1
                i += 1
                x += FLOWER_STEP_X
        y += bed_h + LANE
    M['nextobjectid'] = oid

    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print(f'removed {len(removed)} lawn trees, {len(crowns)} crowns, {dropped_sh} shadows')
    print(f'flower beds {BEDS}, clumps {planted}')
    for o in removed:
        print(f"  id={o['id']} ({o['x']:.0f},{o['y']:.0f}) {o['width']:.0f}x{o['height']:.0f}")
    print('crowns', crowns)
    print('zone', NAME, BOX, 'entrance', ENTRANCE, 'hedge tiles opened', opened)


if __name__ == '__main__':
    main()
