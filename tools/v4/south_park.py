"""Clear the lawn trees in South Park and name that rectangle.

  python3 tools/v4/south_park.py

GOD 4269,5801 501×757 (tiles 266,362 33×48). The lawn trees whose feet stand
in the rectangle come out, with the crown tile above each one and the
shadows that belong to those trees. The street rows on the paths either
side stay, and so do the hedges and the shrubs.

Adds a zone named South Park over the same rectangle. Does not rerun
blueprint, beautify, or extend. A later beautify.py plants the lawn trees
again; run this script after it.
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


def inside(px, py):
    x, y, w, h = BOX
    return x <= px <= x + w and y <= py <= y + h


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
    events['objects'].append({
        'id': oid, 'name': NAME, 'type': 'zone', 'rotation': 0, 'visible': True,
        'x': x, 'y': y, 'width': w, 'height': h,
        'properties': [{'name': 'source', 'type': 'string', 'value': 'south_park.py'}],
    })
    M['nextobjectid'] = oid + 1

    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print(f'removed {len(removed)} lawn trees, {len(crowns)} crowns, {dropped_sh} shadows')
    for o in removed:
        print(f"  id={o['id']} ({o['x']:.0f},{o['y']:.0f}) {o['width']:.0f}x{o['height']:.0f}")
    print('crowns', crowns)
    print('zone', NAME, BOX)


if __name__ == '__main__':
    main()
