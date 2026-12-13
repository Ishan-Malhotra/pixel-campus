"""Road along the north of M Lawns, and one circle at each end of it.

  python3 tools/v4/m_lawns.py

The road is 32 px tall. The strip in front of FD2 (GOD 4851,3575 547×82)
is the same asphalt, up to the steps, and it stops short of Bhagirath's kerb.
One circle stands in front of each FD2
door, also below the steps. The clock-tower terrace is clipped at x=4804
so it stays under the hedges. The garden the user marked at 4813,3664 is
road, and it stops one tile above the south footpath. The spur that used
to run north through that footpath is closed, so the hedge and the pavers
are one piece. Krishna Bhawan is not moved.

Does not rerun blueprint or beautify. A later beautify of this street would
put the hedge and the removed shrubs back; run this script again after it.
"""
import datetime
import json
import os
import shutil

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

MAP = 'tiled/maps/phase1.tmj'
T = 16
SRC = 'm_lawns.py'
# Narrower than the first road (that one was 51 px and ran up to the steps).
# Top is 23 px below the entrance steps, so there is a gap.
# 32 px tall, starting at the steps. The lawn comes up to y=3664.
ROAD = (4888, 3632, 512, 32)
LAWN = (4944, 3664, 424, 171)  # moved up to the thinner road
# one circle where the drive arrives, and one in front of the east entrance.
# Both sit below the steps. The second left circle is gone.
CIRCLES = (
    (4915, 3656, 88, 76, 0.46),    # one circle, in front of the west entrance
    (5267, 3656, 88, 76, 0.46),    # east FD2 entrance, same gap under the steps
)
# the garden that spilled into the road. Road here, above the south footpath.
GARDEN_CUT = (4813, 3664, 155, 112)  # stops at y=3776, one tile above the footpath
FOOT_Y = 3784                         # the south street's footpath starts under this
# old roundabout blob (OSM w418886852). Road here that is not part of the new
# shapes, the drive, or the spur down to the south road, becomes lawn.
OLD = (4784, 3568, 224, 176)  # x, y, w, h
KEEP_DRIVE_X = 4861           # the drive arrives from the west of the circle
KEEP_SPUR_Y = 3710            # the spur continues south of the circle
SHRUB_GID_OFFSET = 23         # shrub_green in trees.tsj


def ellipse(cx, cy, rx, ry, x, y):
    return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0


def circle_geom(box):
    x, y, w, h, frac = box
    return x + w / 2, y + h / 2, w / 2, h / 2, w / 2 * frac, h / 2 * frac


def in_rect(rect, x, y):
    rx, ry, rw, rh = rect
    return rx <= x < rx + rw and ry <= y < ry + rh


def main():
    stamp = datetime.datetime.now().strftime('%H%M')
    backup = f'tiled/maps/phase1.backup-{stamp}-m-lawns.tmj'
    shutil.copy(MAP, backup)
    print('backup', backup)

    M = json.load(open(MAP))
    layers = {l['name'].split(' ')[0]: l for l in M['layers']}
    ground = layers['ground']
    decor = layers['decor']
    MW, MH = ground['width'], ground['height']
    gd = ground['data']
    dd = decor['data']

    street_ref = next(r for r in M['tilesets'] if r['source'].endswith('street.tsj'))
    street = json.load(open('tiled/tilesets/street.tsj'))
    sf = street_ref['firstgid']
    type_of, gid_of = {}, {}
    for t in street['tiles']:
        typ = t.get('type') or ''
        type_of[sf + t['id']] = typ
        gid_of[typ] = sf + t['id']

    trees_ref = next(r for r in M['tilesets'] if r['source'].endswith('trees.tsj'))
    trees = json.load(open('tiled/tilesets/trees.tsj'))
    tree_lo = trees_ref['firstgid']
    tree_hi = tree_lo + trees['tilecount']
    kind_of = {}
    for t in trees['tiles']:
        kind_of[tree_lo + t['id']] = next(
            (p['value'] for p in t.get('properties', []) if p['name'] == 'kind'), '')
    shrub_gid = tree_lo + SHRUB_GID_OFFSET

    # pixel mask over the edit window: 0 keep, 1 road, 2 grass
    X0, Y0, X1, Y1 = 4700, 3500, 5520, 3860
    mask = np.zeros((Y1 - Y0, X1 - X0), np.uint8)

    def at(x, y):
        if X0 <= x < X1 and Y0 <= y < Y1:
            return mask[int(y) - Y0, int(x) - X0]
        return 0

    def paint(x, y, v):
        if X0 <= x < X1 and Y0 <= y < Y1:
            mask[int(y) - Y0, int(x) - X0] = v

    rx, ry, rw, rh = ROAD
    yy, xx = np.mgrid[Y0:Y1, X0:X1]
    # path that keeps going south into the lawn closes. The terrace west of
    # the cut stays; this is only the part past the lawn's north edge.
    into_lawn = (xx >= 4760) & (xx < 4960) & (yy >= ry + rh) & (yy < FOOT_Y)
    for ty in range(int(ry + rh) // T, FOOT_Y // T + 1):
        for tx in range(4760 // T, 4960 // T + 1):
            if not (0 <= tx < MW and 0 <= ty < MH):
                continue
            tid = (gd[ty * MW + tx] & 0x1FFFFFFF) - 1
            if not (16 <= tid < 32):
                continue
            cy, cx = ty * T + T / 2, tx * T + T / 2
            if into_lawn[int(cy) - Y0, int(cx) - X0]:
                y0, y1 = max(Y0, ty * T), min(Y1, (ty + 1) * T)
                x0, x1 = max(X0, tx * T), min(X1, (tx + 1) * T)
                sub = mask[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0]
                sub[sub == 0] = 2
    gx, gy, gw, gh = GARDEN_CUT
    cut = (xx >= gx) & (xx < gx + gw) & (yy >= gy) & (yy < gy + gh)
    road_rect = (xx >= rx) & (xx < rx + rw) & (yy >= ry) & (yy < ry + rh)
    # the straight road, and the garden patch the user marked, as road.
    # The south footpath is below FOOT_Y and is not part of either.
    # the lawn in front of FD2 (GOD 4851,3575 547×82) is not a garden.
    # Same asphalt as the road, up to the steps. Stops short of Bhagirath's kerb.
    apron = (xx >= 4851) & (xx < 5376) & (yy >= 3575) & (yy < ry)
    # GOD 4928,3631 461×32 stays asphalt. It is the road in front of the
    # facade. The kerb of Bhagirath, past x=5376, is not repainted.
    keep_strip = (xx >= 4928) & (xx < 5376) & (yy >= 3631) & (yy < 3663)
    mask[cut | road_rect | apron | keep_strip] = 1
    # GOD 4914,3607 414×75. Below the thinner road the lawn moves up.
    lawn_up = (xx >= 4914) & (xx < 5328) & (yy >= 3664) & (yy < 3712)
    mask[lawn_up] = 2

    # drop the old roundabout where it is not the new road, the drive, or the spur
    ox, oy, ow, oh = OLD
    for ty in range(oy // T, (oy + oh) // T + 1):
        for tx in range(ox // T, (ox + ow) // T + 1):
            if not (0 <= tx < MW and 0 <= ty < MH):
                continue
            tid = (gd[ty * MW + tx] & 0x1FFFFFFF) - 1
            if not (0 <= tid < 16):
                continue
            cx, cy = tx * T + T / 2, ty * T + T / 2
            if cx < KEEP_DRIVE_X or cy >= KEEP_SPUR_Y:
                continue
            if at(cx, cy) == 1:
                continue
            # whole tile outside the new shapes becomes lawn
            if at(cx, cy) == 0:
                y0 = max(Y0, ty * T)
                y1 = min(Y1, (ty + 1) * T)
                x0 = max(X0, tx * T)
                x1 = min(X1, (tx + 1) * T)
                sub = mask[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0]
                sub[sub == 0] = 2

    # corner kinds from the current tiles, then overridden by the mask
    # kind: 'R', 'P', 'G'
    def tid_corners(tid):
        if 0 <= tid < 16:
            return ['R' if (tid >> (3 - i)) & 1 else 'G' for i in range(4)]
        if 16 <= tid < 32:
            b = tid - 16
            return ['P' if (b >> (3 - i)) & 1 else 'G' for i in range(4)]
        return ['G', 'G', 'G', 'G']

    tx0, tx1 = X0 // T, (X1 + T - 1) // T
    ty0, ty1 = Y0 // T, (Y1 + T - 1) // T
    # each tile's top-left corner is the canonical one. The mask overrides it.
    changed_tiles = set()
    corner = {}
    for ty in range(ty0, ty1 + 2):
        for tx in range(tx0, tx1 + 2):
            if 0 <= tx < MW and 0 <= ty < MH:
                tid = (gd[ty * MW + tx] & 0x1FFFFFFF) - 1
                corner[(ty, tx)] = tid_corners(tid)[0]
            else:
                corner[(ty, tx)] = 'G'

    def vote(px, py):
        """road / grass / None from the 5×5 around a tile corner"""
        votes = []
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                v = at(px + dx, py + dy)
                if v:
                    votes.append(v)
        if not votes:
            return None
        return 1 if votes.count(1) >= votes.count(2) else 2

    for ty in range(ty0, ty1 + 2):
        for tx in range(tx0, tx1 + 2):
            v = vote(tx * T, ty * T)
            if v is None:
                continue
            new = 'R' if v == 1 else 'G'
            if corner.get((ty, tx)) != new:
                corner[(ty, tx)] = new
                for dty, dtx in ((0, 0), (0, -1), (-1, 0), (-1, -1)):
                    changed_tiles.add((ty + dty, tx + dtx))

    written = 0
    for ty, tx in changed_tiles:
        if not (0 <= tx < MW and 0 <= ty < MH):
            continue
        c = [corner.get((ty, tx), 'G'), corner.get((ty, tx + 1), 'G'),
             corner.get((ty + 1, tx), 'G'), corner.get((ty + 1, tx + 1), 'G')]
        old = (gd[ty * MW + tx] & 0x1FFFFFFF) - 1
        if 'R' in c:
            bits = sum((1 << (3 - i)) for i, k in enumerate(c) if k == 'R')
            tid = bits
        elif 'P' in c:
            bits = sum((1 << (3 - i)) for i, k in enumerate(c) if k == 'P')
            tid = 16 + bits
        else:
            tid = old if old >= 64 else 64 + ((tx + ty) % 3 == 0)
            if tid < 64:
                tid = 64
        if tid != old:
            gd[ty * MW + tx] = tid + 1
            written += 1
    ground['data'] = gd
    print('ground tiles rewritten', written)

    # GOD 4791,3615 106×64. Grass here sits in the road: a leaf along the
    # verge and a small oval. The same rounded grass runs along the top of
    # each circle. Those tiles become solid asphalt, so the lawn edge stays
    # straight and the circle is the curve.
    def force_road(x0, y0, x1, y1):
        n = 0
        for ty in range(max(0, y0 // T), min(MH, (y1 - 1) // T + 1)):
            for tx in range(max(0, x0 // T), min(MW, (x1 - 1) // T + 1)):
                if (tx + 1) * T <= x0 or tx * T >= x1:
                    continue
                if (ty + 1) * T <= y0 or ty * T >= y1:
                    continue
                gid = dd[ty * MW + tx] & 0x1FFFFFFF
                # the footpath stays. Only the grass lip becomes road.
                if type_of.get(gid, '').startswith(('paver', 'kerb', 'hedge')):
                    continue
                gd[ty * MW + tx] = 16  # every corner road
                if type_of.get(gid, '').startswith('grass'):
                    dd[ty * MW + tx] = 0
                n += 1
        return n

    def force_grass(x0, y0, x1, y1):
        n = 0
        for ty in range(max(0, y0 // T), min(MH, (y1 - 1) // T + 1)):
            for tx in range(max(0, x0 // T), min(MW, (x1 - 1) // T + 1)):
                if (tx + 1) * T <= x0 or tx * T >= x1:
                    continue
                if (ty + 1) * T <= y0 or ty * T >= y1:
                    continue
                gid = dd[ty * MW + tx] & 0x1FFFFFFF
                if type_of.get(gid, '').startswith(('paver', 'kerb', 'hedge')):
                    continue
                gd[ty * MW + tx] = 65  # plain grass, every corner
                n += 1
        return n

    forced = force_road(4791, 3615, 4791 + 106, 3615 + 64)
    # The lip above the lawn was a curve of grass. That band is road.
    # Under it the lawn is a straight block, and the circle disc is the curve.
    for box in CIRCLES:
        bx, by, bw, bh, _frac = box
        forced += force_road(int(bx), int(by), int(bx + bw), ry + rh)
        gx0, gx1 = max(int(bx), 4914), min(int(bx + bw), 5328)
        if gx1 > gx0:
            forced += force_grass(gx0, ry + rh, gx1, int(by + bh))
    ground['data'] = gd
    decor['data'] = dd
    print('road forced over the green lip', forced)

    # decor: grass stays on the islands and the lawn. Hedge, paver and kerb
    # leave wherever the new road or a circle covers the tile. Asphalt stays
    # (Bhagirath Marg already wears it).
    def tile_cover(tx, ty):
        road_n = grass_n = 0
        hit_circle = False
        for py in range(ty * T, ty * T + T, 2):
            for px in range(tx * T, tx * T + T, 2):
                v = at(px, py)
                if v == 1:
                    road_n += 1
                elif v == 2:
                    grass_n += 1
                for box in CIRCLES:
                    cx, cy, orx, ory, irx, iry = circle_geom(box)
                    if ellipse(cx, cy, orx, ory, px, py):
                        hit_circle = True
        return road_n, grass_n, hit_circle

    cleared = 0
    opened_hedge = []
    for ty in range(ty0, ty1):
        for tx in range(tx0, tx1):
            i = ty * MW + tx
            gid = dd[i] & 0x1FFFFFFF
            if not gid:
                continue
            typ = type_of.get(gid, '')
            road_n, grass_n, hit_circle = tile_cover(tx, ty)
            samples = 64  # 8×8 step-2
            if typ.startswith('asphalt'):
                continue
            drop = False
            if typ.startswith(('hedge', 'paver', 'kerb')) and (hit_circle or road_n > 8):
                drop = True
                if typ.startswith('hedge'):
                    opened_hedge.append((tx, ty))
            elif typ.startswith('grass') and road_n > samples * 0.45 and road_n > grass_n:
                drop = True
            if drop:
                dd[i] = 0
                cleared += 1
    # finish a hedge that was cut, so the row does not end on a bare post
    for tx, ty in opened_hedge:
        for ny, want, ok in (
            (ty - 1, 'hedge_end_bottom', ('hedge_v', 'hedge_post_v', 'hedge_end_top')),
            (ty + 1, 'hedge_end_top', ('hedge_v', 'hedge_post_v', 'hedge_end_bottom')),
        ):
            if not (0 <= ny < MH):
                continue
            j = ny * MW + tx
            ng = dd[j] & 0x1FFFFFFF
            if type_of.get(ng) in ok and want in gid_of:
                # only cap a tile we did not just clear
                if (tx, ny) not in opened_hedge:
                    dd[j] = gid_of[want]
    decor['data'] = dd
    print('decor tiles cleared', cleared, 'hedge gaps', len(opened_hedge))

    # The spur at tx 303–310 used to run north through the south footpath
    # into the lawn. Close it: the hedge, the pavers and the kerb copy the
    # lawn edge just to the east, so the footpath is one piece and the road
    # stops above it.
    sealed = 0
    for tx in range(303, 311):
        src = 320 + (tx - 303) % 4
        for ty in range(237, 243):
            gd[ty * MW + tx] = gd[ty * MW + src]
            dd[ty * MW + tx] = dd[ty * MW + src]
            sealed += 1
    ground['data'] = gd
    decor['data'] = dd
    print('footpath sealed across the spur', sealed)

    # GOD 4832,3730 117×171. The hedge and the footpath in this rectangle go,
    # and the ground is one road block, continuous with the asphalt above it.
    bx0, by0, bw, bh = 4832, 3730, 117, 171
    block = 0
    for ty in range(by0 // T, (by0 + bh - 1) // T + 1):
        for tx in range(bx0 // T, (bx0 + bw - 1) // T + 1):
            if not (0 <= tx < MW and 0 <= ty < MH):
                continue
            gd[ty * MW + tx] = 16  # all four corners road
            gid = dd[ty * MW + tx] & 0x1FFFFFFF
            typ = type_of.get(gid, '')
            if typ.startswith(('hedge', 'paver', 'kerb', 'grass')):
                dd[ty * MW + tx] = 0
            block += 1
    ground['data'] = gd
    decor['data'] = dd
    print('hedge block cleared', block)

    def put(tx, ty, name):
        if not (0 <= tx < MW and 0 <= ty < MH) or name not in gid_of:
            print('no tile', name, tx, ty)
            return
        dd[ty * MW + tx] = gid_of[name]

    # GOD 4786,3788 88×131. The west footpath ends on a kerb. The kerb
    # turns the corner and runs down the side, against the road.
    dd[236 * MW + 300] = 0
    dd[236 * MW + 301] = 0
    put(300, 237, 'kerb_t')
    put(301, 237, 'kerb_t')
    put(302, 237, 'kerb_corner_ne')
    put(300, 238, 'hedge_end_top')
    for ty in range(238, 243):
        put(302, ty, 'kerb_r')
    # the lawn meets the road directly. A kerb here read as a footpath.
    for tx in range(306, 334):
        for ty in range(227, 232):
            gid = dd[ty * MW + tx] & 0x1FFFFFFF
            if type_of.get(gid, '').startswith('kerb'):
                dd[ty * MW + tx] = 0
    decor['data'] = dd
    print('boundaries placed')

    def on_new(x, y):
        # grass the road gave back (the gap under the steps, the closed path)
        # is not a reason to remove a tree. Only the new asphalt and the circles.
        if at(x, y) == 1:
            return True
        for box in CIRCLES:
            cx, cy, orx, ory, irx, iry = circle_geom(box)
            if ellipse(cx, cy, orx, ory, x, y):
                return True
        return False

    # the clock-tower terrace stays west of the hedges. Its east edge had
    # run into this road; pull those points back to x=4804. Only this
    # terrace: a paving whose box sits on the front garden.
    clipped = 0
    for o in layers['props']['objects']:
        if o.get('type') != 'paving' or not o.get('polygon'):
            continue
        xs = [o['x'] + p['x'] for p in o['polygon']]
        ys = [o['y'] + p['y'] for p in o['polygon']]
        if min(xs) > 4500 or max(xs) < 4800:
            continue
        if min(ys) < 3400 or max(ys) > 3800:
            continue
        for p in o['polygon']:
            if o['x'] + p['x'] > 4804:
                p['x'] = round(4804 - o['x'], 1)
                clipped += 1
    print('terrace paving points clipped', clipped)

    props = layers['props']
    above = layers['above']
    ad = above['data']
    aw = above['width']

    # trees standing in M Lawns move off it: one into a gap in the south
    # row, the other two onto the grass east of Bhagirath Marg.
    lawn_x0, lawn_y0, lawn_x1, lawn_y1 = 4902, 3676, 4902 + 466, 3676 + 159
    moves = {
        (5272, 3712): (5280, 3864),   # gap in the south path's tree row
        (5352, 3744): (5720, 3744),   # open grass east of Bhagirath
        (5352, 3808): (5720, 3816),
    }
    moved_trees = 0
    for o in props['objects']:
        g = (o.get('gid') or 0) & 0x1FFFFFFF
        w = o.get('width') or 0
        if not (tree_lo <= g < tree_hi and kind_of.get(g) == 'tree' and w >= 40):
            continue
        cx, fy = o['x'] + w / 2, o['y']
        if not (lawn_x0 <= cx <= lawn_x1 and lawn_y0 <= fy <= lawn_y1):
            continue
        if not moves:
            break
        key = min(moves, key=lambda p: (p[0] - cx) ** 2 + (p[1] - fy) ** 2)
        # only the three trees that stood on the lawn. The row under the road
        # is in the same rectangle and must stay.
        if (key[0] - cx) ** 2 + (key[1] - fy) ** 2 > 20 ** 2:
            continue
        nx, ny = moves.pop(key)
        dx, dy = nx - cx, ny - fy
        old_ac, old_ar = int(o['x']) // T, int(o['y']) // T - 2
        o['x'] = round(o['x'] + dx)
        o['y'] = round(o['y'] + dy)
        if 0 <= old_ar < above['height'] and 0 <= old_ac < aw:
            i = old_ar * aw + old_ac
            gid = ad[i] & 0x1FFFFFFF
            if tree_lo <= gid < tree_hi and kind_of.get(gid) == 'tree':
                ad[i] = 0
                nac, nar = int(o['x']) // T, int(o['y']) // T - 2
                if 0 <= nar < above['height'] and 0 <= nac < aw:
                    ad[nar * aw + nac] = gid
        for sh in layers['shadows']['objects']:
            sw, shh = sh.get('width') or 0, sh.get('height') or 0
            sx, sy = sh['x'] + sw / 2, sh['y'] + shh / 2
            if (sx - cx) ** 2 + (sy - fy) ** 2 < 32 ** 2:
                sh['x'] = round(sh['x'] + dx)
                sh['y'] = round(sh['y'] + dy)
        moved_trees += 1
        print(f'  moved tree ({cx:.0f},{fy:.0f}) -> ({nx:.0f},{ny:.0f})')
    above['data'] = ad
    print('lawn trees moved', moved_trees)

    # the two bushes that stood under the tree on the lawn go with it,
    # onto the open grass east of Bhagirath
    shrub_n = 0
    for o in props['objects']:
        g = (o.get('gid') or 0) & 0x1FFFFFFF
        w = o.get('width') or 0
        if o.get('name') == 'm-lawns' or not (tree_lo <= g < tree_hi) or w >= 40:
            continue
        cx, fy = o['x'] + w / 2, o['y']
        if abs(cx - 5320) < 12 and 3730 <= fy <= 3770:
            nx = 5704 + shrub_n * 20
            o['x'] = round(o['x'] + (nx - cx))
            o['y'] = round(o['y'] + (3776 - fy))
            shrub_n += 1
            print(f'  moved shrub ({cx:.0f},{fy:.0f}) -> ({nx},{3776})')
    removed = []
    keep = []
    for o in props['objects']:
        if o.get('name') in ('m-lawns', 'm-lawns-road'):
            continue
        w = o.get('width') or 0
        h = o.get('height') or 0
        if o.get('gid') and w and h:
            cx, fy = o['x'] + w / 2, o['y']
            g = o['gid'] & 0x1FFFFFFF
            # a tree or shrub standing on the new road or a circle comes out.
            # lamps and the south footpath stay: their feet are outside the shapes.
            if tree_lo <= g < tree_hi and on_new(cx, fy - 2):
                removed.append(o)
                continue
        keep.append(o)

    crowns = 0
    for o in removed:
        g = o['gid'] & 0x1FFFFFFF
        if kind_of.get(g) != 'tree':
            continue
        ac, ar = int(o['x']) // T, int(o['y']) // T - 2
        if 0 <= ar < above['height'] and 0 <= ac < aw:
            i = ar * aw + ac
            gid = ad[i] & 0x1FFFFFFF
            if tree_lo <= gid < tree_hi and kind_of.get(gid) == 'tree':
                ad[i] = 0
                crowns += 1
    above['data'] = ad

    # only the shadow of a removed tree. A neighbour's shadow stays, even if it
    # is the closer one.
    gone_feet = [(o['x'] + (o.get('width') or 0) / 2, o['y']) for o in removed]
    kept_feet = []
    for o in keep:
        g = (o.get('gid') or 0) & 0x1FFFFFFF
        w = o.get('width') or 0
        if tree_lo <= g < tree_hi and kind_of.get(g) == 'tree' and w >= 40:
            kept_feet.append((o['x'] + w / 2, o['y']))
    shadows = []
    dropped_sh = 0
    for o in layers['shadows']['objects']:
        if o.get('name') == 'm-lawns':
            continue
        ow, oh = o.get('width') or 0, o.get('height') or 0
        sx, sy = o['x'] + ow / 2, o['y'] + oh / 2
        def nearer(feet):
            if not feet:
                return None
            return min((sx - fx) ** 2 + (sy - fy) ** 2 for fx, fy in feet)
        dg, dk = nearer(gone_feet), nearer(kept_feet)
        if dg is not None and dg < 55 ** 2 and (dk is None or dg < dk):
            dropped_sh += 1
            continue
        shadows.append(o)
    layers['shadows']['objects'] = shadows

    oid = M['nextobjectid']
    # one shrub on each grass island, the planted centre the satellite shows.
    # Each circle is two discs: the road ring (the whole box) and the island.
    for box in CIRCLES:
        x, y, w, h, frac = box
        cx, cy = x + w / 2, y + h / 2
        iw, ih = w * frac, h * frac
        for fill, fx, fy, fw, fh in (
            ('road', x, y, w, h),
            ('garden', cx - iw / 2, cy - ih / 2, iw, ih),
        ):
            keep.append({
                'id': oid, 'name': 'm-lawns', 'type': 'disc',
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
            'id': oid, 'name': 'm-lawns', 'type': 'prop', 'gid': shrub_gid,
            'x': round(cx - 8), 'y': round(cy + 8), 'width': 16, 'height': 16,
            'rotation': 0, 'visible': True,
            'properties': [{'name': 'source', 'type': 'string', 'value': SRC}],
        })
        oid += 1

    # dashed centre line on the straight road, between the two circles
    x_a = CIRCLES[0][0] + CIRCLES[0][2] + 16
    x_b = CIRCLES[1][0] - 16
    y_line = ry + rh / 2
    keep.append({
        'id': oid, 'name': 'm-lawns-road', 'type': 'roadline',
        'x': x_a, 'y': y_line, 'width': 0, 'height': 0,
        'rotation': 0, 'visible': True,
        'polyline': [{'x': 0, 'y': 0}, {'x': round(x_b - x_a, 1), 'y': 0}],
        'properties': [{'name': 'source', 'type': 'string', 'value': SRC}],
    })
    oid += 1

    # a line of trees along GOD 4988,3668 287×38, on the grass just under the
    # road, between the two circles. Feet sit inside the box. The road strip
    # above them is not planted.
    # trunk gid, canopy-cell gid, trunk height
    row_kinds = ((130, 152, 17), (142, 164, 16), (130, 152, 17), (142, 164, 16), (130, 152, 17))
    # feet on a tile boundary, so the crown (drawn from two tiles up) meets the trunk
    foot_y = 3696
    # left edge of each trunk sits on a tile, so the crown cell lines up with it
    centers = (5032, 5080, 5128, 5176, 5224)
    crown_row = foot_y // T - 2
    for col in range(311, 330):
        i = crown_row * aw + col
        gid = ad[i] & 0x1FFFFFFF
        if tree_lo <= gid < tree_hi:
            ad[i] = 0
    for (tg, cg, th), cx in zip(row_kinds, centers):
        left = cx - 24
        keep.append({
            'id': oid, 'name': 'm-lawns', 'type': 'prop', 'gid': tg,
            'x': left, 'y': foot_y, 'width': 48, 'height': th,
            'rotation': 0, 'visible': True,
            'properties': [{'name': 'source', 'type': 'string', 'value': SRC}],
        })
        oid += 1
        ac, ar = left // T, foot_y // T - 2
        if 0 <= ar < above['height'] and 0 <= ac < aw:
            ad[ar * aw + ac] = cg
        # the cast shadow, and a few dapples, the same weights the street trees use
        shadows.append({
            'id': oid, 'name': 'm-lawns', 'type': 'shadow', 'ellipse': True,
            'x': cx - 10, 'y': foot_y - 7, 'width': 32, 'height': 16,
            'rotation': 0, 'visible': True,
            'properties': [{'name': 'opacity', 'type': 'float', 'value': 0.25}],
        })
        oid += 1
        for dx, dy, dw, dh in ((-18, -16, 8, 5), (10, -20, 7, 4), (-6, -28, 9, 5), (16, -12, 6, 4)):
            shadows.append({
                'id': oid, 'name': 'm-lawns', 'type': 'shadow', 'ellipse': True,
                'x': cx + dx, 'y': foot_y + dy, 'width': dw, 'height': dh,
                'rotation': 0, 'visible': True,
                'properties': [{'name': 'opacity', 'type': 'float', 'value': 0.12}],
            })
            oid += 1
    above['data'] = ad
    layers['shadows']['objects'] = shadows
    print('tree row', len(centers), 'feet y', foot_y)
    props['objects'] = keep

    events = layers['events']
    events['objects'] = [o for o in events['objects']
                         if not (o.get('name') == 'M Lawns' and o.get('type') == 'zone')]
    lx, ly, lw, lh = LAWN
    events['objects'].append({
        'id': oid, 'name': 'M Lawns', 'type': 'zone', 'rotation': 0, 'visible': True,
        'x': lx, 'y': ly, 'width': lw, 'height': lh,
        'properties': [{'name': 'source', 'type': 'string', 'value': SRC}],
    })
    oid += 1
    M['nextobjectid'] = oid

    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print('removed props', len(removed), 'crowns', crowns, 'shadows', dropped_sh)
    for o in removed:
        g = o['gid'] & 0x1FFFFFFF
        print(f"  gid {g} kind {kind_of.get(g, '?')} ({o['x']:.0f},{o['y']:.0f})")
    print('zone M Lawns', LAWN)
    print('circles', [circle_geom(b)[:4] for b in CIRCLES])


if __name__ == '__main__':
    main()
