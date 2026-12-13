"""Place the Saraswati Temple stamp so its top T covers the user's GOD box.

  python3 tools/v4/place_saraswati_temple.py

GOD 1 4304 7304 467×94 (tiles 269,456 30×7) — the top T must cover this.
Art is art/pieces/saraswati_temple.png (never overwritten). Green border keyed out,
then a single nearest-neighbour resize (no pre-downsample), then palette snap.
Aspect kept; width matches the T GOD so the crossbar spans it; stem continues south.

Removes trees / props / decor under the footprint.
Does not touch the saraswati-entrance stamp to the north. Does not rerun blueprint.
"""
import json, os, shutil, sys
from collections import deque
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiled_kit

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

SRC = 'art/pieces/saraswati_temple.png'
STAMP = 'tiled/stamps/saraswati_temple.png'
COLL = 'tiled/stamps/saraswati_temple_collision.png'
TILESET = 'tiled/tilesets/saraswati_temple.tsj'
MAP = 'tiled/maps/phase1.tmj'
T = 16
# Top T of the temple must cover this box (user GOD 1).
T_GOD = (4304, 7304, 467, 94)
TOP = T_GOD[1]
OX_T = T_GOD[0]
PAL = np.array(tiled_kit.PAL_IMG.getpalette()[:384], np.int32).reshape(-1, 3)


def key_green(rgb):
    """flood grass from the border; return RGBA with bg alpha 0 and content bbox."""
    h, w = rgb.shape[:2]
    r, g, b = rgb[:, :, 0].astype(int), rgb[:, :, 1].astype(int), rgb[:, :, 2].astype(int)
    grass = (g > r + 18) & (g > b + 18) & (g > 95)
    bg = np.zeros((h, w), bool)
    q = deque()
    for y in range(h):
        for x in (0, w - 1):
            if grass[y, x]:
                bg[y, x] = True
                q.append((y, x))
    for x in range(w):
        for y in (0, h - 1):
            if grass[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    while q:
        y, x = q.popleft()
        for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= yy < h and 0 <= xx < w and not bg[yy, xx] and grass[yy, xx]:
                bg[yy, xx] = True
                q.append((yy, xx))
    keep = ~bg
    ys, xs = np.nonzero(keep)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)
    cut = rgb[y0:y1, x0:x1]
    alpha = np.where(keep[y0:y1, x0:x1], 255, 0).astype(np.uint8)
    return np.dstack([cut, alpha])


def walkable_mask(rgb, alpha):
    """courtyard tiles and leftover lawn open; walls and shrine mass solid."""
    r, g, b = rgb[:, :, 0].astype(int), rgb[:, :, 1].astype(int), rgb[:, :, 2].astype(int)
    op = alpha > 0
    # cool grey / blue-grey paving
    stone = op & (np.abs(r - g) <= 30) & (np.abs(g - b) <= 35) & (r > 85) & (r < 200) & (b >= r - 15)
    lawn = op & (g >= 160) & (g > r + 20) & (g > b + 20)
    # pale beige open steps / platforms that read as floor (not tall roofs)
    # keep roofs/walls solid: warm beige with structure — treat warm sand as solid
    return stone | lawn


def build_stamp():
    raw = np.array(Image.open(SRC).convert('RGB'))
    rgba = key_green(raw)
    sh, sw = rgba.shape[:2]
    # T crossbar is full art width — size stamp width to the T GOD.
    nw = T_GOD[2]
    nh = max(1, int(round(sh * (nw / sw))))
    # One NEAREST resize from full keyed art (no STEP subsample — that blurred the stamp).
    im = Image.fromarray(rgba).resize((nw, nh), Image.NEAREST)
    arr = np.array(im)
    op = arr[:, :, 3] >= 128
    rgb = Image.fromarray(arr[:, :, :3])
    snapped_rgb = np.array(
        rgb.quantize(palette=tiled_kit.PAL_IMG, dither=Image.Dither.NONE).convert('RGB')
    )
    snapped = np.dstack([snapped_rgb, np.where(op, 255, 0).astype(np.uint8)])
    cols = {tuple(int(v) for v in c) for c in snapped[:, :, :3][snapped[:, :, 3] > 0]}
    off = cols - {tuple(int(v) for v in c) for c in PAL}
    if off:
        raise SystemExit(f'stamp has {len(off)} colours outside the palette: {list(off)[:5]}')

    walk = walkable_mask(snapped[:, :, :3], snapped[:, :, 3])
    coll = np.zeros_like(snapped)
    solid = (snapped[:, :, 3] > 0) & ~walk
    coll[:, :, :3][solid] = (255, 255, 255)
    coll[:, :, 3] = np.where(solid, 255, 0)

    os.makedirs(os.path.dirname(STAMP), exist_ok=True)
    if os.path.exists(STAMP):
        bak = STAMP + '.backup-quality'
        if not os.path.exists(bak):
            shutil.copy2(STAMP, bak)
    Image.fromarray(snapped).save(STAMP)
    Image.fromarray(coll).save(COLL)
    ox = OX_T
    oy = TOP
    return snapped, ox, oy, int(walk.sum()), int(solid.sum())


def main():
    # copy user art once if missing
    if not os.path.exists(SRC):
        src_in = os.environ.get('CAMPUS_TEMPLE_SRC') or \
            '/Users/ishanmalhotra/.cursor/projects/Users-ishanmalhotra-Documents-campus/assets/image-45dba930-789d-4efc-b72a-522f98337a58.jpg'
        shutil.copy2(src_in, SRC)
        print('saved', SRC)

    sp, ox, oy, n_walk, n_solid = build_stamp()
    nh, nw = sp.shape[:2]
    print(f'stamp {nw}x{nh} at ({ox}, {oy}) .. ({ox + nw}, {oy + nh})')
    print(f'walk {n_walk}px solid {n_solid}px; T GOD {T_GOD}')
    assert ox == T_GOD[0] and oy == T_GOD[1]
    assert nw >= T_GOD[2], 'stamp narrower than T GOD'
    # T crossbar is the top ~20% of the art; must cover GOD height
    assert int(round(nh * 169 / 834)) >= T_GOD[3], 'T band shorter than T GOD'

    backup = 'tiled/maps/phase1.backup-1206-saraswati-temple.tmj'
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
        'name': 'saraswati_temple', 'tilewidth': nw, 'tileheight': nh,
        'tilecount': 1, 'columns': 0, 'margin': 0, 'spacing': 0,
        'objectalignment': 'topleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': [{
            'id': 0, 'type': 'stamp',
            'image': '../stamps/saraswati_temple.png',
            'imagewidth': nw, 'imageheight': nh,
            'properties': [
                {'name': 'name', 'type': 'string', 'value': 'Saraswati Temple'},
                {'name': 'collision', 'type': 'string',
                 'value': '../stamps/saraswati_temple_collision.png'},
            ],
        }],
    }, open(TILESET, 'w'), indent=1)
    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('saraswati_temple.tsj')]
    M['tilesets'].append({'firstgid': first, 'source': '../tilesets/saraswati_temple.tsj'})

    # clear area: T GOD union stamp footprint (and prior narrower stamp)
    clear_x0 = min(T_GOD[0], ox, 4368)
    clear_y0 = min(T_GOD[1], oy)
    clear_x1 = max(T_GOD[0] + T_GOD[2], ox + nw)
    clear_y1 = max(T_GOD[1] + T_GOD[3], oy + nh, 7769)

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
    for ty in range(clear_y0 // T, (clear_y1 + T - 1) // T):
        for tx in range(clear_x0 // T, (clear_x1 + T - 1) // T):
            if not (0 <= tx < MW and 0 <= ty < M['height']):
                continue
            cx, cy = tx * T + T // 2, ty * T + T // 2
            if not (clear_x0 <= cx < clear_x1 and clear_y0 <= cy < clear_y1):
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

    def in_clear(px, py):
        return clear_x0 <= px < clear_x1 and clear_y0 <= py < clear_y1

    trees_ref = next(r for r in M['tilesets'] if r['source'].endswith('trees.tsj'))
    trees = json.load(open('tiled/tilesets/trees.tsj'))
    tree_lo = trees_ref['firstgid']
    tree_hi = tree_lo + trees['tilecount']

    removed = []
    keep = []
    for o in layers['props']['objects']:
        if o.get('name') in ('saraswati-temple', 'saraswati:temple'):
            removed.append((o.get('id'), o.get('name')))
            continue
        # never drop the entrance paint object
        if o.get('type') == 'temple_entrance' or o.get('name') == 'temple-entrance':
            keep.append(o)
            continue
        g_ = (o.get('gid') or 0) & 0x1FFFFFFF
        if not g_:
            keep.append(o)
            continue
        h = o.get('height') or 0
        foot_x = o['x'] + (o.get('width') or 0) / 2
        foot_y = o['y']
        if in_clear(foot_x, foot_y) or in_clear(foot_x, foot_y - h / 2):
            removed.append((o.get('id'), o.get('name'), round(o['x']), round(o['y'])))
            continue
        keep.append(o)

    shadows = []
    dropped_sh = 0
    for o in layers['shadows']['objects']:
        if o.get('name') in ('saraswati-temple', 'saraswati:temple'):
            dropped_sh += 1
            continue
        cx = o['x'] + o.get('width', 0) / 2
        cy = o['y'] + o.get('height', 0) / 2
        if in_clear(cx, cy):
            dropped_sh += 1
            continue
        shadows.append(o)
    layers['shadows']['objects'] = shadows

    buildings = layers['buildings']
    # remove beige placeholder slot and any prior temple stamp
    buildings['objects'] = [
        o for o in buildings['objects']
        if not (o.get('name') == 'Saraswati Temple' and o.get('type') == 'slot')
        and o.get('name') != 'saraswati-temple'
    ]
    oid = M['nextobjectid']
    buildings['objects'].append({
        'id': oid, 'name': 'saraswati-temple', 'type': 'stamp',
        'gid': first, 'x': ox, 'y': oy + nh, 'width': nw, 'height': nh,
        'rotation': 0, 'visible': True,
        'properties': [{'name': 'source', 'type': 'string', 'value': 'place_saraswati_temple.py'}],
    })
    oid += 1

    events = layers['events']
    events['objects'] = [o for o in events['objects'] if o.get('name') != 'Saraswati Temple']
    events['objects'].append({
        'id': oid, 'name': 'Saraswati Temple', 'type': 'zone',
        'x': ox, 'y': oy, 'width': nw, 'height': nh,
        'rotation': 0, 'visible': True,
        'properties': [{'name': 'source', 'type': 'string', 'value': 'place_saraswati_temple.py'}],
    })
    oid += 1

    slots = json.load(open('data/phase1_slots.json'))
    for s in slots:
        if s.get('name') == 'Saraswati Temple':
            s['x'], s['y'] = ox // T, oy // T
            s['w'], s['h'] = (nw + T - 1) // T, (nh + T - 1) // T
            s['type'] = 'stamp:saraswati_temple'
    json.dump(slots, open('data/phase1_slots.json', 'w'))

    try:
        npcs = json.load(open('game/public/sprites/npcs.json'))
        for o in npcs:
            if o.get('id') == 'saraswati-temple':
                o['x0'], o['x1'] = ox + 20, ox + nw - 20
                o['y0'] = o['y1'] = oy + 40
                print('walker', o['x0'], o['y0'], o['x1'], o['y1'])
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
    Image.fromarray(sp).save('data/debug/saraswati_temple_stamp.png')


if __name__ == '__main__':
    main()
