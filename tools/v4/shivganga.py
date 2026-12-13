"""Replace the path maze at Shiv Ganga with the circular canal from the Birla Education Trust description.

The Trust's own page (saved under art/reference_shivganga/_look_only/, not shipped) says Shiv Ganga is an
ornamental circular canal, 400 yards around and 40 feet wide, with a cottage and a seated Shiva in the
middle, lawns around it, and the Saraswati temple beside it. The photo shows white bridges and a red walk.

400 yards is the circumference: radius 58.2 m. 40 feet is 12.2 m, so the water is a ring about 4 tiles
wide. The centre is the point on the straight line through the Rotunda and the Saraswati temple
nearest the cottage, and the cottage moves with it so it stays in the middle of the island.
This does not rebuild the map.
"""
import json, math, os, shutil
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)
MAP = 'tiled/maps/phase1.tmj'
T = 16
# 400 yards circumference, 40 feet wide, at 3 m per tile.
R_MID = (400 * 0.9144) / (2 * math.pi) * (T / 3)
HALF = (40 * 0.3048) / 2 * (T / 3)
R_IN = int(round(R_MID - HALF))
R_OUT = int(round(R_MID + HALF))
WALK = 32
BRIDGE = 36
NORTH = 7952          # lawn just south of the Saraswati temple (after push_canal_south)


def main():
    M = json.load(open(MAP))
    bld = next(L for L in M['layers'] if L['name'] == 'buildings')
    events = next(L for L in M['layers'] if L['name'] == 'events')

    def center(o):
        w, h = o.get('width', 0), o.get('height', 0)
        if 'gid' in o:
            return o['x'] + w / 2, o['y'] - h / 2
        return o['x'] + w / 2, o['y'] + h / 2

    def set_center(o, nx, ny):
        w, h = o.get('width', 0), o.get('height', 0)
        if 'gid' in o:
            o['x'], o['y'] = nx - w / 2, ny + h / 2
        else:
            o['x'], o['y'] = nx - w / 2, ny - h / 2

    rot = next(o for o in bld['objects'] if o.get('name') == 'Rotunda')
    temple = next(o for o in bld['objects'] if o.get('name') == 'Saraswati Temple')
    cottage = next(o for o in bld['objects'] if o.get('name') == 'Shiv Ganga')
    rx, ry = center(rot)
    tx, ty = center(temple)
    ox, oy = center(cottage)
    dx, dy = tx - rx, ty - ry
    along = ((ox - rx) * dx + (oy - ry) * dy) / (dx * dx + dy * dy)
    cx, cy = rx + along * dx, ry + along * dy
    print(f'rotunda ({rx:.0f}, {ry:.0f}), temple ({tx:.0f}, {ty:.0f})')
    print(f'cottage was ({ox:.0f}, {oy:.0f}), circle centre ({cx:.0f}, {cy:.0f}), water r {R_IN}–{R_OUT}')
    set_center(cottage, cx, cy)
    for o in events['objects']:
        if o.get('name') == 'Shiv Ganga' and o.get('width', 0) < 300:
            set_center(o, cx, cy)
            print('cottage zone now', round(o['x']), round(o['y']))

    # anything else standing in the water or on the walk moves out past the bank
    moved_osm = {'w418542800'}
    clear_r = R_OUT + WALK + 12
    for o in bld['objects']:
        if o is cottage:
            continue
        px, py = center(o)
        dist = math.hypot(px - cx, py - cy)
        if dist >= clear_r or dist < 1:
            continue
        scale = (R_OUT + WALK + 28) / dist
        set_center(o, cx + (px - cx) * scale, cy + (py - cy) * scale)
        osm = next((p['value'] for p in o.get('properties', []) if p['name'] == 'osm'), '')
        if osm:
            moved_osm.add(osm)
        print('moved off the canal', o.get('name'), round(center(o)[0]), round(center(o)[1]))
    slots = json.load(open('data/phase1_slots.json'))
    for s in slots:
        if s.get('osm') not in moved_osm:
            continue
        match = next((o for o in bld['objects']
                      if any(p.get('name') == 'osm' and p.get('value') == s['osm'] for p in o.get('properties', []))), None)
        if match is None:
            continue
        s['x'], s['y'] = int(match['x']) // T, int(match['y'] if 'gid' not in match else match['y'] - match['height']) // T
    json.dump(slots, open('data/phase1_slots.json', 'w'))

    ts = json.load(open('tiled/tilesets/terrain.tsj'))
    grass = None
    path_ids = set()
    for ws in ts['wangsets']:
        kind = ws['name'].split(' ')[0].lower()
        if grass is None:
            grass = ws['colors'][0]['tile'] + 1          # terrain firstgid is 1
        if kind == 'path':
            path_ids.update(wt['tileid'] + 1 for wt in ws['wangtiles'])
    g = np.array(next(L['data'] for L in M['layers'] if L['name'] == 'ground'), np.int32).reshape(M['height'], M['width'])
    d = np.array(next(L['data'] for L in M['layers'] if L['name'] == 'decor'), np.int32).reshape(M['height'], M['width'])
    # the OSM "water" polygon is the grounds, not the canal. The footway maze inside it is lawn.
    import sys
    sys.path.insert(0, 'tools')
    feats = json.load(open('data/campus_full.features.json'))['features']
    fr = json.load(open('data/phase1_frame.json'))
    phi = math.radians(-fr['theta_deg'])
    def proj(p):
        x, y = p[0] - fr['cx0'], p[1] - fr['cy0']
        rx = x * math.cos(phi) - y * math.sin(phi)
        ry = x * math.sin(phi) + y * math.cos(phi)
        return ((rx - fr['rx0']) * fr['ppm'], (ry - fr['ry0']) * fr['ppm'])
    grounds = [proj(p) for p in next(f['outer'][0] for f in feats if f['id'] == 'r6227730')]

    def in_grounds(x, y):
        c = False
        j = len(grounds) - 1
        for i in range(len(grounds)):
            xi, yi = grounds[i]
            xj, yj = grounds[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi:
                c = not c
            j = i
        return c

    reach = R_OUT + WALK + 64          # a lawn collar around the walk; the path maze used to start at the bank
    cleared_path = cleared_decor = 0
    xs = [p[0] for p in grounds] + [cx - reach, cx + reach]
    ys = [p[1] for p in grounds] + [cy - reach, cy + reach, NORTH - T]
    y0, y1 = int(min(ys) // T), int(max(ys) // T) + 1
    x0, x1 = int(min(xs) // T), int(max(xs) // T) + 1
    for ty in range(max(0, y0), min(M['height'], y1)):
        for tx in range(max(0, x0), min(M['width'], x1)):
            dist = math.hypot(tx * T + T / 2 - cx, ty * T + T / 2 - cy)
            on_spur = abs(tx * T + T / 2 - cx) <= BRIDGE and NORTH - T <= ty * T <= cy - R_OUT
            if dist > reach and not in_grounds(tx * T + T / 2, ty * T + T / 2) and not on_spur:
                continue
            if int(g[ty, tx]) in path_ids and (dist <= reach or in_grounds(tx * T + T / 2, ty * T + T / 2)):
                g[ty, tx] = grass
                cleared_path += 1
            gid = int(d[ty, tx])
            if gid == 0:
                continue
            grass_tuft = 207 <= gid <= 216
            in_water_or_walk = R_IN - 4 <= dist <= R_OUT + WALK
            if grass_tuft and not in_water_or_walk and not on_spur:
                continue
            if 173 <= gid <= 234:
                d[ty, tx] = 0
                cleared_decor += 1
    print(f'cleared {cleared_path} path tiles and {cleared_decor} street tiles')

    props = next(L for L in M['layers'] if L['name'] == 'props')
    kept = []
    for o in props['objects']:
        if o.get('type') == 'canal' or o.get('class') == 'canal':
            continue
        if 'gid' in o:
            dist = math.hypot(o['x'] - cx, o['y'] - cy)
            if R_IN - 4 <= dist <= R_OUT + WALK + 4:
                print('removed prop in the canal', o.get('name'), round(o['x']), round(o['y']))
                continue
        kept.append(o)
    oid = M['nextobjectid']
    kept.append({'id': oid, 'name': 'Shiv Ganga canal', 'type': 'canal', 'x': cx, 'y': cy,
                 'width': 0, 'height': 0, 'rotation': 0, 'visible': True,
                 'properties': [{'name': 'r_in', 'type': 'int', 'value': R_IN},
                                {'name': 'r_out', 'type': 'int', 'value': R_OUT},
                                {'name': 'walk', 'type': 'int', 'value': WALK},
                                {'name': 'bridge', 'type': 'int', 'value': BRIDGE},
                                {'name': 'north', 'type': 'int', 'value': NORTH}]})
    props['objects'] = kept
    M['nextobjectid'] = oid + 1
    for L in M['layers']:
        if L['name'] == 'ground':
            L['data'] = g.ravel().tolist()
        elif L['name'] == 'decor':
            L['data'] = d.ravel().tolist()

    backup = 'tiled/maps/phase1.backup-1710-shivganga.tmj'
    if not os.path.exists(backup):
        shutil.copy(MAP, backup)
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print('wrote', MAP)

    npcs = json.load(open('game/public/sprites/npcs.json'))
    for o in npcs:
        if o['id'] == 'shiv-ganga':
            # the old line ran through the water. The north bank of the walk is just outside the ring.
            bank = int(cy - R_OUT - WALK / 2)
            o['x0'], o['y0'] = int(cx - 90), bank
            o['x1'], o['y1'] = int(cx + 90), bank
            print('walker shiv-ganga now', o['x0'], o['y0'], o['x1'], o['y1'])
    json.dump(npcs, open('game/public/sprites/npcs.json', 'w'), indent=2)


if __name__ == '__main__':
    main()
