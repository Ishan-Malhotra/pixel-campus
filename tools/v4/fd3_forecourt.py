"""The FD 2 forecourt, mirrored in front of FD 3.

  python3 tools/v4/fd3_forecourt.py

FD 3 is the west wing. Its two doors are the mirror of FD 2's, so the
road, the two circles, and the tree row sit on those doors. The south
footpath and the curved road to the east are left as they are.
"""
import datetime
import json
import os
import shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

MAP = 'tiled/maps/phase1.tmj'
T = 16
SRC = 'fd3_forecourt.py'
NAME = 'fd3-forecourt'
# 32 px, from the steps, across both FD 3 doors. Stops where the curved
# road to the east already is.
ROAD = (3712, 3632, 456, 32)
# centred on the two columned doors (map x 3770 and 4123)
CIRCLES = (
    (3726, 3656, 88, 76, 0.46),
    (4079, 3656, 88, 76, 0.46),
)
SHRUB_GID_OFFSET = 23


def main():
    stamp = datetime.datetime.now().strftime('%H%M')
    backup = f'tiled/maps/phase1.backup-{stamp}-fd3-forecourt.tmj'
    shutil.copy(MAP, backup)
    print('backup', backup)

    M = json.load(open(MAP))
    layers = {l['name'].split(' ')[0]: l for l in M['layers']}
    ground, decor = layers['ground'], layers['decor']
    MW, MH = ground['width'], ground['height']
    gd, dd = ground['data'], decor['data']

    street = json.load(open('tiled/tilesets/street.tsj'))
    sf = next(r['firstgid'] for r in M['tilesets'] if r['source'].endswith('street.tsj'))
    type_of = {sf + t['id']: (t.get('type') or '') for t in street['tiles']}

    trees = json.load(open('tiled/tilesets/trees.tsj'))
    tree_lo = next(r['firstgid'] for r in M['tilesets'] if r['source'].endswith('trees.tsj'))
    tree_hi = tree_lo + trees['tilecount']
    shrub_gid = tree_lo + SHRUB_GID_OFFSET

    rx, ry, rw, rh = ROAD
    painted = 0
    for ty in range(ry // T, (ry + rh) // T):
        for tx in range(rx // T, (rx + rw) // T):
            if not (0 <= tx < MW and 0 <= ty < MH):
                continue
            tid = (gd[ty * MW + tx] & 0x1FFFFFFF) - 1
            if 16 <= tid < 32:
                continue
            gd[ty * MW + tx] = 16
            gid = dd[ty * MW + tx] & 0x1FFFFFFF
            if type_of.get(gid, '').startswith('grass'):
                dd[ty * MW + tx] = 0
            painted += 1
    ground['data'] = gd
    decor['data'] = dd
    print('road tiles', painted)

    props = layers['props']
    above = layers['above']
    ad = above['data']
    aw = above['width']
    shadows = [o for o in layers['shadows']['objects'] if o.get('name') != NAME]
    keep = [o for o in props['objects'] if o.get('name') != NAME]

    oid = M['nextobjectid']
    for box in CIRCLES:
        x, y, w, h, frac = box
        cx, cy = x + w / 2, y + h / 2
        iw, ih = w * frac, h * frac
        for fill, fx, fy, fw, fh in (
            ('road', x, y, w, h),
            ('garden', cx - iw / 2, cy - ih / 2, iw, ih),
        ):
            keep.append({
                'id': oid, 'name': NAME, 'type': 'disc',
                'x': round(fx, 1), 'y': round(fy, 1),
                'width': round(fw, 1), 'height': round(fh, 1),
                'rotation': 0, 'visible': True,
                'properties': [
                    {'name': 'source', 'type': 'string', 'value': SRC},
                    {'name': 'fill', 'type': 'string', 'value': fill},
                ],
            })
            oid += 1
        keep.append({
            'id': oid, 'name': NAME, 'type': 'prop', 'gid': shrub_gid,
            'x': round(cx - 8), 'y': round(cy + 8), 'width': 16, 'height': 16,
            'rotation': 0, 'visible': True,
            'properties': [{'name': 'source', 'type': 'string', 'value': SRC}],
        })
        oid += 1

    x_a = CIRCLES[0][0] + CIRCLES[0][2] + 16
    x_b = CIRCLES[1][0] - 16
    y_line = ry + rh / 2
    keep.append({
        'id': oid, 'name': NAME, 'type': 'roadline',
        'x': x_a, 'y': y_line, 'width': 0, 'height': 0,
        'rotation': 0, 'visible': True,
        'polyline': [{'x': 0, 'y': 0}, {'x': round(x_b - x_a, 1), 'y': 0}],
        'properties': [{'name': 'source', 'type': 'string', 'value': SRC}],
    })
    oid += 1

    row_kinds = ((130, 152, 17), (142, 164, 16), (130, 152, 17), (142, 164, 16), (130, 152, 17))
    foot_y = 3696
    # left edge of each trunk on a tile, in the gap between the circles
    lefts = (3824, 3872, 3920, 3968, 4016)
    crown_row = foot_y // T - 2
    for col in range(lefts[0] // T, lefts[-1] // T + 1):
        i = crown_row * aw + col
        gid = ad[i] & 0x1FFFFFFF
        if tree_lo <= gid < tree_hi:
            ad[i] = 0
    for (tg, cg, th), left in zip(row_kinds, lefts):
        cx = left + 24
        keep.append({
            'id': oid, 'name': NAME, 'type': 'prop', 'gid': tg,
            'x': left, 'y': foot_y, 'width': 48, 'height': th,
            'rotation': 0, 'visible': True,
            'properties': [{'name': 'source', 'type': 'string', 'value': SRC}],
        })
        oid += 1
        ac, ar = left // T, foot_y // T - 2
        if 0 <= ar < above['height'] and 0 <= ac < aw:
            ad[ar * aw + ac] = cg
        shadows.append({
            'id': oid, 'name': NAME, 'type': 'shadow', 'ellipse': True,
            'x': cx - 10, 'y': foot_y - 7, 'width': 32, 'height': 16,
            'rotation': 0, 'visible': True,
            'properties': [{'name': 'opacity', 'type': 'float', 'value': 0.25}],
        })
        oid += 1
        for dx, dy, dw, dh in ((-18, -16, 8, 5), (10, -20, 7, 4), (-6, -28, 9, 5), (16, -12, 6, 4)):
            shadows.append({
                'id': oid, 'name': NAME, 'type': 'shadow', 'ellipse': True,
                'x': cx + dx, 'y': foot_y + dy, 'width': dw, 'height': dh,
                'rotation': 0, 'visible': True,
                'properties': [{'name': 'opacity', 'type': 'float', 'value': 0.12}],
            })
            oid += 1

    above['data'] = ad
    layers['shadows']['objects'] = shadows
    props['objects'] = keep
    M['nextobjectid'] = oid
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print('circles', [(c[0] + c[2] / 2, c[1] + c[3] / 2) for c in CIRCLES])
    print('trees', len(lefts), 'feet', foot_y)


if __name__ == '__main__':
    main()
