"""Place the user's Saraswati Temple entrance art inside the hedge, south toward Shiv Ganga.

  python3 tools/v4/temple_entrance.py

GOD 1 4277 6894 508×248 (tiles 267,430 33×17) is the approx box. The drawing is
art/pieces/saraswati_entrance.png (never overwritten).

Rules:
  - do not cover the road, kerb, footpath or north hedge (top of stamp = inner lawn)
  - keep aspect; width = GOD width; grow south toward Shiv Ganga as needed
  - move the temple placeholder south so it sits under the stamp's steps

Sampled on a 2 px art grid, nearest-neighbour to size, palette-snapped.
Does not rerun blueprint, beautify, or extend.
"""
import json, os, shutil, sys
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiled_kit

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

SRC = 'art/pieces/saraswati_entrance.png'
STAMP = 'tiled/stamps/saraswati_entrance.png'
COLL = 'tiled/stamps/saraswati_entrance_collision.png'
TILESET = 'tiled/tilesets/saraswati_entrance.tsj'
MAP = 'tiled/maps/phase1.tmj'
T = 16
BOX = (4277, 6894, 508, 248)       # user's GOD 1 (approx)
# keep the road / kerb / footpath / north hedge. Stamp starts on the inner lawn.
NORTH = 433 * T                    # 6928
CX = BOX[0] + BOX[2] // 2          # 4531 — centre of the GOD box
STEP = 2                           # finer sample = clearer stamp
PAL = np.array(tiled_kit.PAL_IMG.getpalette()[:384], np.int32).reshape(-1, 3)


def walkable_mask(rgb):
    """Bright lawn, dirt, brick path, plaza and steps are open.
    Darker canopy greens, trunks, hedges and pillars block."""
    r, g, b = rgb[:, :, 0].astype(int), rgb[:, :, 1].astype(int), rgb[:, :, 2].astype(int)
    lawn = (g >= 175) & (g > r + 20) & (g > b + 20)
    dirt = (r > 140) & (g > 110) & (b < 190) & (np.abs(r - g) < 70) & (r > b + 10) & (g < 200)
    brick = (r > g + 18) & (r > b + 18) & (r > 110) & (g < 160)
    stone = (np.abs(r - g) <= 30) & (np.abs(g - b) <= 30) & (r > 85) & (r < 210) & (g < 175)
    beige = (r > 170) & (g > 140) & (b > 100) & (np.abs(r - g) < 50) & (g >= 150)
    return lawn | dirt | brick | stone | beige


def build_stamp():
    src = np.array(Image.open(SRC).convert('RGB'))
    sampled = src[STEP // 2::STEP, STEP // 2::STEP]
    sh, sw = sampled.shape[:2]
    nw = BOX[2]                                    # GOD width
    nh = int(round(nw * sh / sw))
    im = Image.fromarray(sampled).resize((nw, nh), Image.NEAREST)
    rgb = np.array(im)
    flat = rgb.reshape(-1, 3).astype(np.int32)
    idx = np.argmin(((flat[:, None, :] - PAL[None, :, :]) ** 2).sum(2), 1)
    snapped = PAL[idx].reshape(rgb.shape).astype(np.uint8)
    rgba = np.dstack([snapped, np.full((nh, nw), 255, np.uint8)])

    walk = walkable_mask(snapped)
    coll = np.zeros((nh, nw, 4), np.uint8)
    solid = ~walk
    coll[:, :, :3][solid] = (255, 255, 255)
    coll[:, :, 3] = np.where(solid, 255, 0)

    os.makedirs(os.path.dirname(STAMP), exist_ok=True)
    Image.fromarray(rgba).save(STAMP)
    Image.fromarray(coll).save(COLL)
    off = {tuple(int(v) for v in c) for c in snapped.reshape(-1, 3)} - {
        tuple(int(v) for v in c) for c in PAL}
    if off:
        raise SystemExit(f'stamp has {len(off)} colours outside the palette')

    ox = int(CX - nw / 2)
    oy = NORTH                                   # flush under the north hedge
    return rgba, ox, oy, int(walk.sum()), int(solid.sum())


def main():
    sp, ox, oy, n_walk, n_solid = build_stamp()
    nh, nw = sp.shape[:2]
    print(f'stamp {nw}x{nh} at ({ox}, {oy}) .. ({ox + nw}, {oy + nh})')
    print(f'walk {n_walk}px solid {n_solid}px; north kept above y={NORTH}')
    assert oy >= NORTH, 'stamp climbed onto the road'
    assert ox + nw <= 9792 and oy + nh <= 12384

    backup = 'tiled/maps/phase1.backup-0201-temple-entrance.tmj'
    if not os.path.exists(backup):
        shutil.copy2(MAP, backup)

    M = json.load(open(MAP))
    assert (M['width'], M['height']) == (612, 774), (M['width'], M['height'])
    MW = M['width']
    layers = {l['name'].split(' ')[0]: l for l in M['layers']}

    end = 1
    for ref in M['tilesets']:
        ts = json.load(open(os.path.join('tiled', ref['source'].replace('../', ''))))
        end = max(end, ref['firstgid'] + ts.get('tilecount', 1))
    first = end
    json.dump({
        'type': 'tileset', 'version': '1.10', 'tiledversion': '1.10.2',
        'name': 'saraswati_entrance', 'tilewidth': nw, 'tileheight': nh,
        'tilecount': 1, 'columns': 0, 'margin': 0, 'spacing': 0,
        'objectalignment': 'topleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': [{
            'id': 0, 'type': 'stamp',
            'image': '../stamps/saraswati_entrance.png',
            'imagewidth': nw, 'imageheight': nh,
            'properties': [
                {'name': 'name', 'type': 'string', 'value': 'Saraswati Temple Entrance'},
                {'name': 'collision', 'type': 'string',
                 'value': '../stamps/saraswati_entrance_collision.png'},
            ],
        }],
    }, open(TILESET, 'w'), indent=1)
    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('saraswati_entrance.tsj')]
    M['tilesets'].append({'firstgid': first, 'source': '../tilesets/saraswati_entrance.tsj'})

    # clear path / decor / canopies under the stamp only (never north of NORTH)
    ts = json.load(open('tiled/tilesets/terrain.tsj'))
    grass = path_ids = None
    for ws in ts['wangsets']:
        kind = ws['name'].split(' ')[0].lower()
        if grass is None:
            grass = ws['colors'][0]['tile'] + 1
        if kind == 'path':
            path_ids = {wt['tileid'] + 1 for wt in ws['wangtiles']}
    g = layers['ground']['data']
    d = layers['decor']['data']
    above = layers['above']['data']
    cleared_path = cleared_decor = cleared_above = 0
    tx0, ty0 = max(0, ox // T), max(NORTH // T, oy // T)
    tx1, ty1 = min(MW, (ox + nw + T - 1) // T), min(M['height'], (oy + nh + T - 1) // T)
    for ty in range(ty0, ty1):
        for tx in range(tx0, tx1):
            if not (ox <= tx * T + T // 2 < ox + nw and oy <= ty * T + T // 2 < oy + nh):
                continue
            if ty * T < NORTH:
                continue
            if g[ty * MW + tx] in path_ids:
                g[ty * MW + tx] = grass
                cleared_path += 1
            if d[ty * MW + tx]:
                d[ty * MW + tx] = 0
                cleared_decor += 1
            if above[ty * MW + tx]:
                above[ty * MW + tx] = 0
                cleared_above += 1

    def under_stamp(px, py):
        return ox <= px < ox + nw and max(oy, NORTH) <= py < oy + nh

    removed = []
    keep = []
    for o in layers['props']['objects']:
        if o.get('type') == 'temple_entrance' or o.get('name') in (
                'temple-entrance', 'temple:entrance', 'saraswati-entrance'):
            removed.append((o.get('id'), o.get('name')))
            continue
        g_ = (o.get('gid') or 0) & 0x1FFFFFFF
        if not g_:
            keep.append(o)
            continue
        h = o.get('height') or 0
        foot_x = o['x'] + (o.get('width') or 0) / 2
        foot_y = o['y']
        # keep sidewalk / hedge-line props north of the stamp
        if foot_y <= NORTH + 2:
            keep.append(o)
            continue
        if under_stamp(foot_x, foot_y) or under_stamp(foot_x, foot_y - h / 2):
            removed.append((o.get('id'), o.get('name'), round(o['x']), round(o['y'])))
            continue
        keep.append(o)

    shadows = []
    dropped_sh = 0
    for o in layers['shadows']['objects']:
        if o.get('name') in ('temple:entrance', 'saraswati-entrance'):
            dropped_sh += 1
            continue
        cx = o['x'] + o.get('width', 0) / 2
        cy = o['y'] + o.get('height', 0) / 2
        if under_stamp(cx, cy):
            dropped_sh += 1
            continue
        shadows.append(o)
    layers['shadows']['objects'] = shadows

    # push the temple placeholder south so the entrance steps meet its north face
    temple_y = oy + nh
    buildings = layers['buildings']
    temple_obj = None
    for o in buildings['objects']:
        if o.get('name') == 'Saraswati Temple' and o.get('type') == 'slot':
            old = o['y']
            o['y'] = temple_y
            temple_obj = o
            print(f'temple placeholder y {old} -> {temple_y}')
    if temple_obj:
        slots = json.load(open('data/phase1_slots.json'))
        for s in slots:
            if s.get('name') == 'Saraswati Temple':
                s['x'] = int(temple_obj['x']) // T
                s['y'] = int(temple_obj['y']) // T
                s['w'] = int(temple_obj['width']) // T
                s['h'] = int(temple_obj['height']) // T
        json.dump(slots, open('data/phase1_slots.json', 'w'))

    # zone for the temple moves with it
    events = layers['events']
    for o in events['objects']:
        if o.get('name') == 'Saraswati Temple' and o.get('type') == 'zone':
            o['y'] = temple_y
            if temple_obj:
                o['x'] = temple_obj['x']
                o['width'] = temple_obj['width']
                o['height'] = temple_obj['height']

    buildings['objects'] = [o for o in buildings['objects'] if o.get('name') != 'saraswati-entrance']
    oid = M['nextobjectid']
    buildings['objects'].append({
        'id': oid, 'name': 'saraswati-entrance', 'type': 'stamp',
        'gid': first, 'x': ox, 'y': oy + nh, 'width': nw, 'height': nh,
        'rotation': 0, 'visible': True,
        'properties': [{'name': 'source', 'type': 'string', 'value': 'temple_entrance.py'}],
    })
    oid += 1
    events['objects'] = [o for o in events['objects'] if o.get('name') != 'Saraswati Temple Entrance']
    events['objects'].append({
        'id': oid, 'name': 'Saraswati Temple Entrance', 'type': 'zone',
        'x': ox, 'y': oy, 'width': nw, 'height': nh,
        'rotation': 0, 'visible': True,
        'properties': [{'name': 'source', 'type': 'string', 'value': 'temple_entrance.py'}],
    })
    oid += 1

    # NPC by the temple: keep them off the stamp if their route sat on the old lawn
    try:
        npcs = json.load(open('game/public/sprites/npcs.json'))
        for o in npcs:
            if o.get('id') == 'saraswati-temple':
                # stand on the plaza just north of the moved temple
                mid = ox + nw // 2
                o['x0'] = mid - 40
                o['x1'] = mid + 40
                o['y0'] = o['y1'] = temple_y - 24
                print('walker saraswati-temple now', o['x0'], o['y0'], o['x1'], o['y1'])
        json.dump(npcs, open('game/public/sprites/npcs.json', 'w'), indent=2)
    except Exception as e:
        print('npc skip', e)

    layers['props']['objects'] = keep
    layers['ground']['data'] = g
    layers['decor']['data'] = d
    layers['above']['data'] = above
    M['nextobjectid'] = oid
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print(f'cleared path {cleared_path} decor {cleared_decor} above {cleared_above}')
    print(f'removed {len(removed)} props, shadows {dropped_sh}, gid {first}')
    Image.fromarray(sp).save('data/debug/temple_stamp_preview.png')


if __name__ == '__main__':
    main()
