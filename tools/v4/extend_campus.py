"""Add the rest of the BITS campus around the map that is already built.

The new bounds are the campus box pilani.space walks (Clock Tower at the origin, 600 m west,
900 m east, 520 m north, 1560 m south), in this map's pinned rotation. Tiles, stamps, the front
garden, the hostel streets and both statue roundabouts are copied as they are. New land gets
OSM roads and placeholder buildings; hostels that use the existing bhawan stamp are placed with
it. Nothing inside the original 187 x 230 core is repainted.

  python3 tools/v4/extend_campus.py          (repo root; then tiled_to_game.py)
"""
import json, math, os, shutil
import numpy as np

T = 16
M = 3.0
PPM = T / M
THETA = -8.75
CX0, CY0 = 775.0, 872.5
PHI = math.radians(-THETA)
RX0, RY0 = -279.8035131442727, -344.6119677758056
# pilani.space campus box, in the same OSM metres as data/campus_full.features.json.
# Clock Tower there is (729.18, 719.07); their x is east, their z is south.
CLOCK = (729.18, 719.07)
BOX = (CLOCK[0] - 600, CLOCK[1] - 520, CLOCK[0] + 900, CLOCK[1] + 1560)
MARGIN = 6                         # tiles of lawn past the box
CORE = (187, 230)                  # the original map; never repainted
GRASS = {65, 66, 67, 68}
MAJOR = {'Krishna Marg', 'Gandhi Marg', 'Ram Marg', 'Bhagirath Marg', 'Rana Pratap Marg'}
ROAD_W = {'residential': 4, 'unclassified': 4, 'tertiary': 4, 'secondary': 4, 'service': 3}
PATH_W = {'footway': 1.5, 'steps': 1.5, 'path': 1.5, 'pedestrian': 2, 'cycleway': 1.5}
BHAWAN_W = {'Vishwakarma Bhawan', 'Bhagirath Bhawan', 'Krishna Bhawan', 'Gandhi Bhawan', 'Shankar Bhawan', 'Vyas Bhawan'}
BHAWAN_E = {'Ram Bhawan', 'Budh Bhawan', 'Malviya-A', 'Malviya-B', 'Malviya Bhawan', 'Rana Pratap Bhawan', 'Ashok bhawan'}
BH_W, BH_H = 21 * T, 32 * T
TREE_FIRST = 128
TREES = [(0, 48, 64), (6, 48, 80), (12, 48, 48), (18, 48, 64)]   # whole trees, not canopies
MAP = 'tiled/maps/phase1.tmj'


def rot(p):
    x, y = p[0] - CX0, p[1] - CY0
    return (x * math.cos(PHI) - y * math.sin(PHI), x * math.sin(PHI) + y * math.cos(PHI))


def in_box(x, y):
    return BOX[0] <= x <= BOX[2] and BOX[1] <= y <= BOX[3]


def grass_gid(tx, ty):
    return 65 if (tx * 7 + ty * 13) % 11 == 0 else 66 + (tx + ty) % 3


def main():
    feats = json.load(open('data/campus_full.features.json'))['features']
    corners = [rot(c) for c in ((BOX[0], BOX[1]), (BOX[2], BOX[1]), (BOX[0], BOX[3]), (BOX[2], BOX[3]))]
    minx, miny = min(c[0] for c in corners), min(c[1] for c in corners)
    maxx, maxy = max(c[0] for c in corners), max(c[1] for c in corners)
    M0 = json.load(open(MAP))
    OW, OH = M0['width'], M0['height']
    opx, opy = OW * T, OH * T
    sx = max(0, math.ceil((RX0 - minx) / M)) + MARGIN
    sy = max(0, math.ceil((RY0 - miny) / M)) + MARGIN
    nrx, nry = RX0 - sx * M, RY0 - sy * M
    ex = max(0, math.ceil((maxx - (RX0 + opx / PPM)) / M)) + MARGIN
    ey = max(0, math.ceil((maxy - (RY0 + opy / PPM)) / M)) + MARGIN
    MW, MH = OW + sx + ex, OH + sy + ey
    print(f'extend {OW}x{OH} -> {MW}x{MH} tiles, old map at tile ({sx}, {sy})')

    def P(p):
        x, y = rot(p)
        return ((x - nrx) * PPM, (y - nry) * PPM)

    # --- copy the existing map onto the bigger canvas
    layers = {L['name']: L for L in M0['layers']}
    ground = np.array(layers['ground']['data'], np.int64).reshape(OH, OW)
    decor = np.array(layers['decor']['data'], np.int64).reshape(OH, OW)
    above = np.array(layers['above']['data'], np.int64).reshape(OH, OW)
    xs = np.arange(MW)[None, :]
    ys = np.arange(MH)[:, None]
    new_g = np.where((xs * 7 + ys * 13) % 11 == 0, 65, 66 + (xs + ys) % 3).astype(np.int64)
    new_d = np.zeros((MH, MW), np.int64)
    new_a = np.zeros((MH, MW), np.int64)
    new_g[sy:sy + OH, sx:sx + OW] = ground
    new_d[sy:sy + OH, sx:sx + OW] = decor
    new_a[sy:sy + OH, sx:sx + OW] = above
    dx, dy = sx * T, sy * T
    for L in M0['layers']:
        if L['type'] != 'objectgroup':
            continue
        for o in L.get('objects', []):
            o['x'] = o.get('x', 0) + dx
            o['y'] = o.get('y', 0) + dy
    print(f'shifted objects by ({dx}, {dy}) px')

    # --- roads and paths on the new land, and on blank grass outside the original core
    road = np.zeros((MH, MW), bool)
    path = np.zeros((MH, MW), bool)

    def stamp(mask, pts, width_px):
        r = width_px / 2
        r2 = r * r
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            n = max(1, int(math.hypot(bx - ax, by - ay) / 8))
            for i in range(n + 1):
                x = ax + (bx - ax) * i / n
                y = ay + (by - ay) * i / n
                x0, x1 = int((x - r) / T) - 1, int((x + r) / T) + 2
                y0, y1 = int((y - r) / T) - 1, int((y + r) / T) + 2
                for ty in range(max(0, y0), min(MH, y1)):
                    cy = (ty + 0.5) * T
                    for tx in range(max(0, x0), min(MW, x1)):
                        if (x - (tx + 0.5) * T) ** 2 + (y - cy) ** 2 <= r2:
                            mask[ty, tx] = True

    n_roads = 0
    for f in feats:
        t = f['tags']
        if f['kind'] != 'line' or 'highway' not in t or t.get('junction') == 'roundabout':
            continue
        hw = t['highway']
        pts = [P(p) for p in f['pts']]
        if not any(-200 <= x < MW * T + 200 and -200 <= y < MH * T + 200 for x, y in pts):
            continue
        if hw in ROAD_W:
            w = (4 if t.get('name') in MAJOR else ROAD_W[hw]) * T
            stamp(road, pts, w)
            n_roads += 1
        elif hw in PATH_W:
            stamp(path, pts, PATH_W[hw] * T)

    def disk(mask, cx, cy, r):
        x0, x1 = max(0, int((cx - r) / T) - 1), min(MW, int((cx + r) / T) + 2)
        y0, y1 = max(0, int((cy - r) / T) - 1), min(MH, int((cy + r) / T) + 2)
        r2 = r * r
        for ty in range(y0, y1):
            cy2 = ((ty + 0.5) * T - cy) ** 2
            for tx in range(x0, x1):
                if ((tx + 0.5) * T - cx) ** 2 + cy2 <= r2:
                    mask[ty, tx] = True

    for f in feats:
        if f['tags'].get('junction') != 'roundabout':
            continue
        ring = f.get('pts') or f['outer'][0]
        pts = [P(p) for p in ring]
        if not pts or not any(0 <= x < MW * T and 0 <= y < MH * T for x, y in pts):
            continue
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        disk(road, cx, cy, max(math.hypot(p[0] - cx, p[1] - cy) for p in pts) + 2 * T)
    path &= ~road
    print(f'roads stamped from {n_roads} ways')

    outside = np.ones((MH, MW), bool)
    outside[sy:sy + OH, sx:sx + OW] = False
    core = np.zeros((MH, MW), bool)
    core[sy:sy + CORE[1], sx:sx + CORE[0]] = True
    old_grass = np.zeros((MH, MW), bool)
    old_grass[sy:sy + OH, sx:sx + OW] = np.isin(ground, list(GRASS)) & (decor == 0) & (above == 0)
    writable = ~core & (outside | old_grass)

    p = np.pad(road, 1)
    TL = p[0:MH, 0:MW] | p[0:MH, 1:MW + 1] | p[1:MH + 1, 0:MW] | p[1:MH + 1, 1:MW + 1]
    TR = p[0:MH, 1:MW + 1] | p[0:MH, 2:MW + 2] | p[1:MH + 1, 1:MW + 1] | p[1:MH + 1, 2:MW + 2]
    BL = p[1:MH + 1, 0:MW] | p[1:MH + 1, 1:MW + 1] | p[2:MH + 2, 0:MW] | p[2:MH + 2, 1:MW + 1]
    BR = p[1:MH + 1, 1:MW + 1] | p[1:MH + 1, 2:MW + 2] | p[2:MH + 2, 1:MW + 1] | p[2:MH + 2, 2:MW + 2]
    bits = TL.astype(np.int64) * 8 + TR.astype(np.int64) * 4 + BL.astype(np.int64) * 2 + BR.astype(np.int64)
    q = np.pad(path, 1)
    pTL = q[0:MH, 0:MW] | q[0:MH, 1:MW + 1] | q[1:MH + 1, 0:MW] | q[1:MH + 1, 1:MW + 1]
    pTR = q[0:MH, 1:MW + 1] | q[0:MH, 2:MW + 2] | q[1:MH + 1, 1:MW + 1] | q[1:MH + 1, 2:MW + 2]
    pBL = q[1:MH + 1, 0:MW] | q[1:MH + 1, 1:MW + 1] | q[2:MH + 2, 0:MW] | q[2:MH + 2, 1:MW + 1]
    pBR = q[1:MH + 1, 1:MW + 1] | q[1:MH + 1, 2:MW + 2] | q[2:MH + 2, 1:MW + 1] | q[2:MH + 2, 2:MW + 2]
    pbits = pTL.astype(np.int64) * 8 + pTR.astype(np.int64) * 4 + pBL.astype(np.int64) * 2 + pBR.astype(np.int64)
    # inside the old map, only tiles the road actually covers (not a one-tile fringe beside a road
    # that is already drawn). outside, the fringe too, so the new roads get an edge.
    road_write = writable & (road | (outside & (bits > 0)))
    path_write = writable & ~road_write & (path | (outside & (pbits > 0)))
    new_g[road_write] = np.where(road, 16, bits + 1)[road_write]
    new_g[path_write] = np.where(path, 32, pbits + 17)[path_write]
    print(f'painted {int(road_write.sum())} road tiles, {int(path_write.sum())} path tiles')

    # --- buildings already on the map (after the shift)
    bld = layers['buildings']
    taken = []
    names = set()
    for o in bld['objects']:
        names.add(o.get('name', ''))
        w, h = o.get('width') or 0, o.get('height') or 0
        if w < 8 or h < 8:
            continue
        top = o['y'] - h if 'gid' in o else o['y']
        taken.append([o['x'], top, w, h])

    def hits(rect):
        ax, ay, aw, ah = rect
        area = aw * ah
        if area <= 0:
            return True
        for bx, by, bw, bh in taken:
            ix0, iy0 = max(ax, bx), max(ay, by)
            ix1, iy1 = min(ax + aw, bx + bw), min(ay + ah, by + bh)
            if ix1 > ix0 and iy1 > iy0 and (ix1 - ix0) * (iy1 - iy0) > 0.25 * area:
                return True
        return False

    oid = M0['nextobjectid']
    events = layers['events']
    zones = [(o.get('name', ''), o['x'] + o.get('width', 0) / 2, o['y'] + o.get('height', 0) / 2)
             for o in events['objects'] if o.get('type') == 'zone' or o.get('class') == 'zone']
    new_slots = []
    n_stamp = n_slot = 0

    def add_zone(name, x, y, w, h):
        nonlocal oid
        if not name or name == 'building':
            return
        cx, cy = x + w / 2, y + h / 2
        for n, zx, zy in zones:
            if n == name and math.hypot(zx - cx, zy - cy) < 80:
                return
        events['objects'].append({'id': oid, 'name': name, 'type': 'zone', 'x': int(x), 'y': int(y),
                                  'width': int(w), 'height': int(h), 'rotation': 0, 'visible': True})
        zones.append((name, cx, cy))
        oid += 1

    buildings = []
    for f in feats:
        t = f['tags']
        if f['kind'] != 'area' or 'building' not in t:
            continue
        ring = f['outer'][0]
        cx = sum(p[0] for p in ring) / len(ring)
        cy = sum(p[1] for p in ring) / len(ring)
        if not in_box(cx, cy):
            continue
        pts = [P(p) for p in ring]
        xs_, ys_ = [p[0] for p in pts], [p[1] for p in pts]
        buildings.append((t, f['id'], pts, min(xs_), min(ys_), max(xs_), max(ys_)))

    for t, fid, pts, x0, y0, x1, y1 in buildings:
        name = t.get('name', '')
        if name not in BHAWAN_W | BHAWAN_E or name in names:
            continue
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        x, y = round(cx - BH_W / 2), round(cy - BH_H / 2)
        if x < 0 or y < 0 or x + BH_W > MW * T or y + BH_H > MH * T:
            continue
        rect = [x, y, BH_W, BH_H]
        if hits(rect):
            continue
        gid = 73 if name in BHAWAN_W else 74
        bld['objects'].append({'id': oid, 'name': name, 'type': 'building', 'gid': gid,
                               'x': x, 'y': y + BH_H, 'width': BH_W, 'height': BH_H,
                               'rotation': 0, 'visible': True,
                               'properties': [{'name': 'type', 'type': 'string', 'value': 'stamp:bhawan' if name in BHAWAN_W else 'stamp:bhawan_m'},
                                              {'name': 'osm', 'type': 'string', 'value': str(fid)}]})
        oid += 1
        taken.append(rect)
        names.add(name)
        add_zone(name, x - T, y - T, BH_W + 2 * T, BH_H + 2 * T)
        new_slots.append({'name': name, 'osm': fid, 'type': 'stamp:bhawan' if name in BHAWAN_W else 'stamp:bhawan_m',
                          'x': x // T, 'y': y // T, 'w': 21, 'h': 32})
        n_stamp += 1

    for t, fid, pts, x0, y0, x1, y1 in buildings:
        name = t.get('name', '') or 'building'
        if name in BHAWAN_W | BHAWAN_E:
            continue
        tx0, ty0 = max(0, round(x0 / T)), max(0, round(y0 / T))
        tx1, ty1 = min(MW, max(tx0 + 1, round(x1 / T))), min(MH, max(ty0 + 1, round(y1 / T)))
        if tx1 - tx0 > 120 or ty1 - ty0 > 120:
            continue
        rect = [tx0 * T, ty0 * T, (tx1 - tx0) * T, (ty1 - ty0) * T]
        if rect[2] < T or rect[3] < T or hits(rect):
            continue
        # only land that was empty: the footprint's centre tile must be outside the old core
        mx, my = (tx0 + tx1) // 2, (ty0 + ty1) // 2
        if core[my, mx]:
            continue
        kind = 'mess' if 'mess' in name.lower() else 'nab' if 'NAB' in name or 'Academic Block' in name else (
            'bhawan' if t.get('building') == 'dormitory' else 'small')
        bld['objects'].append({'id': oid, 'name': name, 'type': 'slot', 'x': rect[0], 'y': rect[1],
                               'width': rect[2], 'height': rect[3], 'rotation': 0, 'visible': True,
                               'properties': [{'name': 'type', 'type': 'string', 'value': kind},
                                              {'name': 'osm', 'type': 'string', 'value': str(fid)}]})
        oid += 1
        taken.append(rect)
        if name != 'building':
            names.add(name)
        add_zone(name, rect[0] - T, rect[1] - T, rect[2] + 2 * T, rect[3] + 2 * T)
        new_slots.append({'name': name, 'osm': fid, 'type': kind, 'x': tx0, 'y': ty0, 'w': tx1 - tx0, 'h': ty1 - ty0})
        n_slot += 1
    print(f'added {n_stamp} hostel stamps, {n_slot} placeholder buildings')

    for f in feats:
        t = f['tags']
        if f['kind'] != 'area':
            continue
        if not (t.get('leisure') or t.get('natural') in ('water', 'wood') or t.get('amenity') in ('swimming_pool',)):
            continue
        name = t.get('name')
        if not name:
            continue
        ring = f['outer'][0]
        cx = sum(p[0] for p in ring) / len(ring)
        cy = sum(p[1] for p in ring) / len(ring)
        if not in_box(cx, cy):
            continue
        pts = [P(p) for p in ring]
        xs_, ys_ = [p[0] for p in pts], [p[1] for p in pts]
        add_zone(name, min(xs_), min(ys_), max(xs_) - min(xs_), max(ys_) - min(ys_))

    # --- trees on new grass beside the new roads (the old map keeps the trees it has)
    props = layers['props']
    n_trees = 0
    for ty in range(MH):
        for tx in range(0, MW, 1):
            if not outside[ty, tx] or not road[ty, tx]:
                continue
            # every fifth tile along the road. ty * 5 is always a multiple of 5, so the
            # old test only looked at x and planted a tree on every tile of a vertical road.
            up = ty > 0 and road[ty - 1, tx]
            down = ty + 1 < MH and road[ty + 1, tx]
            left = tx > 0 and road[ty, tx - 1]
            right = tx + 1 < MW and road[ty, tx + 1]
            if (up or down) and not (left or right):
                if ty % 5:
                    continue
            elif (left or right) and not (up or down):
                if tx % 5:
                    continue
            elif (tx + ty) % 5:
                continue
            for nx, ny in ((tx + 3, ty), (tx - 3, ty), (tx, ty + 3), (tx, ty - 3)):
                if not (0 <= nx < MW and 0 <= ny < MH) or not outside[ny, nx]:
                    continue
                if road[ny, nx] or path[ny, nx] or int(new_g[ny, nx]) not in GRASS:
                    continue
                px, py = nx * T + T // 2, (ny + 1) * T
                tid, tw, th = TREES[(tx * 5 + ty) % len(TREES)]
                rect = [px - tw // 2, py - th, tw, th]
                if hits(rect):
                    continue
                props['objects'].append({'id': oid, 'name': 'tree', 'type': 'prop', 'gid': TREE_FIRST + tid,
                                         'x': rect[0], 'y': py, 'width': tw, 'height': th,
                                         'rotation': 0, 'visible': True})
                oid += 1
                n_trees += 1
                break
            if n_trees >= 4000:
                break
        if n_trees >= 4000:
            break
    print(f'added {n_trees} trees on the new land')

    # --- write
    for L in M0['layers']:
        if L['name'] == 'ground':
            L['data'] = new_g.ravel().tolist()
            L['width'], L['height'] = MW, MH
        elif L['name'] == 'decor':
            L['data'] = new_d.ravel().tolist()
            L['width'], L['height'] = MW, MH
        elif L['name'] == 'above':
            L['data'] = new_a.ravel().tolist()
            L['width'], L['height'] = MW, MH
    M0['width'], M0['height'] = MW, MH
    M0['nextobjectid'] = oid
    shutil.copy(MAP, 'tiled/maps/phase1.backup-extend-campus.tmj')
    json.dump(M0, open(MAP, 'w'))
    frame = {'area': 'phase1', 'theta_deg': THETA, 'cx0': CX0, 'cy0': CY0, 'rx0': nrx, 'ry0': nry,
             'ppm': PPM, 'w': MW * T, 'h': MH * T, 'shift_tiles': [sx, sy]}
    json.dump(frame, open('data/phase1_frame.json', 'w'), indent=1)
    world = json.load(open('tiled/campus.world'))
    world['maps'][0]['width'] = MW * T
    world['maps'][0]['height'] = MH * T
    json.dump(world, open('tiled/campus.world', 'w'), indent=1)

    roads = json.load(open('data/phase1_roads.json'))
    for w in roads['ways']:
        w['pts'] = [[p[0] + dx, p[1] + dy] for p in w['pts']]
    for r in roads.get('roundabouts', []):
        r['cx'] += dx
        r['cy'] += dy
    if 'drive_ends' in roads:
        roads['drive_ends'] = [[p[0] + dx, p[1] + dy] for p in roads['drive_ends']]
    json.dump(roads, open('data/phase1_roads.json', 'w'))
    slots = json.load(open('data/phase1_slots.json'))
    for s in slots:
        s['x'] += sx
        s['y'] += sy
        if 'gate' in s:
            s['gate'][0] += dx
            s['gate'][1] += dy
    slots.extend(new_slots)
    json.dump(slots, open('data/phase1_slots.json', 'w'))
    bty = json.load(open('data/phase1_beautify.json'))
    for a in bty.get('areas', []):
        if 'box' in a:
            a['box'] = [a['box'][0] + sx, a['box'][1] + sy, a['box'][2] + sx, a['box'][3] + sy]
        a['above_cells'] = [[c[0] + sx, c[1] + sy] for c in a.get('above_cells', [])]
    json.dump(bty, open('data/phase1_beautify.json', 'w'))
    rb = json.load(open('data/phase1_roundabout.json'))
    for r in rb.get('roundabouts', []):
        r['centre_tiles'] = [r['centre_tiles'][0] + sx, r['centre_tiles'][1] + sy]
        if 'zone' in r:
            z = r['zone']
            r['zone'] = [z[0] + sx, z[1] + sy, z[2] + sx, z[3] + sy]
    json.dump(rb, open('data/phase1_roundabout.json', 'w'))
    print(f'frame origin ({nrx:.1f}, {nry:.1f}), shift tiles ({sx}, {sy})')
    print('wrote', MAP)


if __name__ == '__main__':
    main()
